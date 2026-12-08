"""Copia todos os dados de um banco para outro (ex.: SQLite local -> PostgreSQL do Railway).

Uso (dentro de backend/):

    # 1) Simulação: só confere e mostra o que seria copiado
    DESTINO_DATABASE_URL='postgresql://...' uv run python -m app.copiar_banco --dry-run

    # 2) Cópia de verdade
    DESTINO_DATABASE_URL='postgresql://...' uv run python -m app.copiar_banco

A URL de destino vem de variável de ambiente (e não de argumento) para não ficar no
histórico do terminal. Nunca é impressa: só o servidor e o nome do banco aparecem.

Garantias:
- o destino precisa estar com o schema criado (migrações aplicadas) e **vazio**;
- origem e destino precisam estar na mesma versão de migração;
- tudo roda numa única transação: se algo falhar ou a conferência não bater, nada é gravado;
- os IDs originais são preservados e, no PostgreSQL, as sequências são reajustadas.
"""

import argparse
import os
import sys

from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import OperationalError

from app.config import normalize_database_url
from app.database import Base
import app.models  # noqa: F401  (registra as tabelas no metadata)

CHUNK = 500


class CopiaErro(Exception):
    """Erro esperado (pré-condição não atendida); a mensagem é para o usuário."""


def descrever(engine: Engine) -> str:
    url = engine.url
    if url.get_backend_name() == "sqlite":
        return f"sqlite ({url.database})"
    return f"{url.get_backend_name()} ({url.host}/{url.database})"


def _versao(engine: Engine) -> str | None:
    if "alembic_version" not in inspect(engine).get_table_names():
        return None
    with engine.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()


def _tabelas() -> list:
    # sorted_tables respeita as chaves estrangeiras (pais antes dos filhos).
    return list(Base.metadata.sorted_tables)


def verificar(origem: Engine, destino: Engine) -> dict[str, int]:
    """Valida as pré-condições e devolve a contagem de linhas da origem por tabela."""
    if origem.url == destino.url:
        raise CopiaErro("Origem e destino são o mesmo banco.")

    for nome, eng in (("origem", origem), ("destino", destino)):
        existentes = set(inspect(eng).get_table_names())
        faltam = [t.name for t in _tabelas() if t.name not in existentes]
        if faltam:
            raise CopiaErro(
                f"No {nome} faltam as tabelas: {', '.join(faltam)}. "
                "Aplique as migrações (alembic upgrade head) antes."
            )

    v_origem, v_destino = _versao(origem), _versao(destino)
    if v_origem != v_destino:
        raise CopiaErro(
            f"Versões de migração diferentes (origem={v_origem}, destino={v_destino}). "
            "Rode `uv run alembic upgrade head` no banco que estiver atrasado."
        )

    contagens: dict[str, int] = {}
    with origem.connect() as o, destino.connect() as d:
        for t in _tabelas():
            contagens[t.name] = o.execute(select(func.count()).select_from(t)).scalar_one()
            no_destino = d.execute(select(func.count()).select_from(t)).scalar_one()
            if no_destino:
                raise CopiaErro(
                    f"O destino já tem dados na tabela '{t.name}' ({no_destino} linhas). "
                    "Esvazie-o (ex.: apague a conta de teste) antes de copiar."
                )
    return contagens


def _soma_valores(conn, tabela) -> int:
    return conn.execute(select(func.coalesce(func.sum(tabela.c.amount_cents), 0))).scalar_one()


def _reajustar_sequencias(conn) -> None:
    """No PostgreSQL, inserir IDs explícitos não avança o contador: sem isto, o próximo
    lançamento novo falharia com chave duplicada."""
    for t in _tabelas():
        if "id" not in t.c:
            continue
        novo = conn.execute(
            text(
                "SELECT setval(pg_get_serial_sequence(:tabela, 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {t.name}), 1), "
                f"(SELECT MAX(id) FROM {t.name}) IS NOT NULL)"
            ),
            {"tabela": t.name},
        ).scalar()
        if novo is None:  # tabela sem sequência: o próximo INSERT colidiria
            raise CopiaErro(f"Não achei a sequência de ID de '{t.name}'. Nada foi gravado.")


def copiar(origem: Engine, destino: Engine) -> dict[str, int]:
    """Copia tudo numa transação única e confere o resultado antes de confirmar."""
    contagens = verificar(origem, destino)
    with origem.connect() as o, destino.begin() as d:
        for t in _tabelas():
            resultado = o.execute(select(t).execution_options(yield_per=CHUNK))
            for bloco in resultado.mappings().partitions(CHUNK):
                d.execute(t.insert(), [dict(linha) for linha in bloco])

        # Conferência: contagem por tabela e soma dos valores em centavos.
        for t in _tabelas():
            copiadas = d.execute(select(func.count()).select_from(t)).scalar_one()
            if copiadas != contagens[t.name]:
                raise CopiaErro(
                    f"Conferência falhou em '{t.name}': origem {contagens[t.name]}, "
                    f"destino {copiadas}. Nada foi gravado."
                )
        tx = Base.metadata.tables["transactions"]
        if _soma_valores(o, tx) != _soma_valores(d, tx):
            raise CopiaErro("A soma dos valores em centavos difere. Nada foi gravado.")

        if destino.url.get_backend_name() == "postgresql":
            _reajustar_sequencias(d)
    return contagens


def url_invalida(url: str) -> str | None:
    """Explica por que a URL não serve, sem repeti-la (ela traz a senha)."""
    url = url.strip()
    if not url:
        return "está vazia."
    if "<" in url or ">" in url or "${{" in url:
        return (
            "parece um texto de exemplo ou uma referência do Railway (`<...>` ou `${{...}}`). "
            "Cole o valor real, que começa com postgresql://"
        )
    try:
        make_url(normalize_database_url(url))
    except Exception:
        return (
            "não foi possível interpretá-la. O formato é "
            "postgresql://usuario:senha@servidor:porta/banco, sem espaços nem aspas dentro "
            "do valor (se a senha tiver @, / ou #, ela precisa estar codificada)."
        )
    parsed = make_url(normalize_database_url(url))
    if parsed.get_backend_name() not in {"sqlite", "postgresql"}:
        return "só SQLite e PostgreSQL são aceitos."
    if (parsed.host or "").endswith(".railway.internal"):
        return (
            "esse é o endereço INTERNO do Railway, que só funciona dentro da rede deles. "
            "Do seu computador use a DATABASE_PUBLIC_URL (serviço do Postgres → Variables), "
            "cujo servidor termina em .proxy.rlwy.net"
        )
    return None


def _engine(url: str) -> Engine:
    return create_engine(normalize_database_url(url), pool_pre_ping=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument(
        "--origem",
        default="sqlite:///./financeiro.db",
        help="URL do banco de origem (padrão: sqlite:///./financeiro.db)",
    )
    ap.add_argument("--dry-run", action="store_true", help="só confere, não grava nada")
    args = ap.parse_args(argv)

    destino_url = (os.environ.get("DESTINO_DATABASE_URL") or "").strip()
    if not destino_url:
        print("Defina DESTINO_DATABASE_URL (a URL pública do PostgreSQL de destino).", file=sys.stderr)
        return 2
    if make_url(args.origem).get_backend_name() == "sqlite":
        arquivo = make_url(args.origem).database
        if arquivo and not os.path.exists(arquivo):
            print(f"Arquivo de origem não encontrado: {arquivo}", file=sys.stderr)
            return 2

    for rotulo, url in (("origem", args.origem), ("DESTINO_DATABASE_URL", destino_url)):
        erro = url_invalida(url)
        if erro:
            # Nunca imprime o valor: a URL contém a senha do banco.
            print(f"A URL de {rotulo} não é válida: {erro}", file=sys.stderr)
            return 2

    origem, destino = _engine(args.origem), _engine(destino_url)
    print(f"Origem : {descrever(origem)}")
    print(f"Destino: {descrever(destino)}")

    try:
        if args.dry_run:
            contagens = verificar(origem, destino)
        else:
            contagens = copiar(origem, destino)
    except CopiaErro as erro:
        print(f"\nERRO: {erro}", file=sys.stderr)
        return 1
    except OperationalError as erro:
        # Só a causa curta do driver (sem a URL, que traz a senha) e sem traceback.
        causa = str(erro.orig).strip().splitlines()[0] if erro.orig else "falha de conexão"
        print(f"\nERRO: não consegui conectar a um dos bancos: {causa}", file=sys.stderr)
        return 1

    print()
    for nome, n in contagens.items():
        print(f"  {nome:<18} {n:>6} linhas")
    print(
        "\nSimulação concluída: nada foi gravado. Rode sem --dry-run para copiar."
        if args.dry_run
        else "\nCópia concluída e conferida (contagens e soma em centavos)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
