from datetime import date

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.copiar_banco import CopiaErro, copiar, main, verificar
from app.database import Base
from app.models import Account, Category, Transaction, User
from app.models.enums import TransactionType


def _banco(tmp_path, nome, versao="v1"):
    engine = create_engine(f"sqlite:///{tmp_path / nome}")
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        conn.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": versao})
    return engine


def _popular(engine):
    with Session(engine) as s:
        s.add(User(id=7, email="a@b.co", password_hash="hash-argon2"))
        s.add(Account(id=3, name="Nubank", initial_balance_cents=1000, user_id=7))
        s.add(Category(id=5, name="Mercado", type=TransactionType.EXPENSE, color="#ff0000", user_id=7))
        s.add(Transaction(id=11, amount_cents=1050, date=date(2026, 12, 7),
                          type=TransactionType.EXPENSE, description="Pão", account_id=3,
                          category_id=5, user_id=7))
        s.add(Transaction(id=12, amount_cents=99, date=date(2026, 12, 8),
                          type=TransactionType.EXPENSE, account_id=3, category_id=5, user_id=7))
        s.commit()


@pytest.fixture
def bancos(tmp_path):
    origem, destino = _banco(tmp_path, "o.db"), _banco(tmp_path, "d.db")
    _popular(origem)
    return origem, destino


def test_copia_preserva_ids_valores_e_senha(bancos):
    origem, destino = bancos
    contagens = copiar(origem, destino)
    assert contagens["transactions"] == 2
    with Session(destino) as s:
        assert s.get(User, 7).password_hash == "hash-argon2"
        t = s.get(Transaction, 11)
        assert (t.amount_cents, t.date, t.account_id, t.category_id) == (1050, date(2026, 12, 7), 3, 5)
        assert t.type is TransactionType.EXPENSE
        assert s.scalar(select(func.sum(Transaction.amount_cents))) == 1149


def test_dry_run_nao_grava(bancos):
    origem, destino = bancos
    assert verificar(origem, destino)["users"] == 1
    with Session(destino) as s:
        assert s.scalar(select(func.count()).select_from(User)) == 0


def test_recusa_destino_com_dados(bancos):
    origem, destino = bancos
    copiar(origem, destino)
    with pytest.raises(CopiaErro, match="já tem dados"):
        copiar(origem, destino)


def test_recusa_versoes_de_migracao_diferentes(tmp_path):
    origem, destino = _banco(tmp_path, "o.db", "v1"), _banco(tmp_path, "d.db", "v2")
    with pytest.raises(CopiaErro, match="Versões de migração"):
        verificar(origem, destino)


def test_recusa_mesmo_banco(bancos):
    origem, _ = bancos
    with pytest.raises(CopiaErro, match="mesmo banco"):
        verificar(origem, origem)


def test_conferencia_que_falha_desfaz_tudo(bancos, monkeypatch):
    origem, destino = bancos
    chamadas = iter([100, 999])  # soma da origem != soma do destino
    monkeypatch.setattr("app.copiar_banco._soma_valores", lambda conn, t: next(chamadas))
    with pytest.raises(CopiaErro, match="soma dos valores"):
        copiar(origem, destino)
    with Session(destino) as s:  # a transação foi revertida: destino segue vazio
        for modelo in (User, Account, Category, Transaction):
            assert s.scalar(select(func.count()).select_from(modelo)) == 0


def test_main_exige_variavel_de_destino(monkeypatch, capsys):
    monkeypatch.delenv("DESTINO_DATABASE_URL", raising=False)
    assert main([]) == 2
    assert "DESTINO_DATABASE_URL" in capsys.readouterr().err


def test_main_nao_imprime_a_url_de_destino(bancos, tmp_path, monkeypatch, capsys):
    origem, destino = bancos
    monkeypatch.setenv("DESTINO_DATABASE_URL", f"sqlite:///{tmp_path / 'd.db'}")
    assert main(["--origem", f"sqlite:///{tmp_path / 'o.db'}", "--dry-run"]) == 0
    saida = capsys.readouterr().out
    assert "Simulação concluída" in saida and "transactions" in saida


@pytest.mark.parametrize(
    "valor",
    ["<DATABASE_PUBLIC_URL do Postgres>", "${{Postgres.DATABASE_PUBLIC_URL}}", "isso nao e url", "mysql://u:p@h/db"],
)
def test_main_recusa_url_de_destino_invalida_sem_vazar(valor, monkeypatch, capsys):
    monkeypatch.setenv("DESTINO_DATABASE_URL", valor)
    assert main(["--origem", "sqlite:///./financeiro.db"]) == 2
    erro = capsys.readouterr().err
    assert "não é válida" in erro
    assert valor not in erro


def test_main_url_vazia_pede_a_variavel(monkeypatch, capsys):
    monkeypatch.setenv("DESTINO_DATABASE_URL", "   ")
    assert main([]) == 2
    assert "DESTINO_DATABASE_URL" in capsys.readouterr().err


def test_main_recusa_endereco_interno_do_railway(monkeypatch, capsys):
    url = "postgresql://u:segredo@postgres.railway.internal:5432/railway"
    monkeypatch.setenv("DESTINO_DATABASE_URL", url)
    assert main([]) == 2
    erro = capsys.readouterr().err
    assert "INTERNO" in erro and "DATABASE_PUBLIC_URL" in erro
    assert "segredo" not in erro


def test_main_falha_de_conexao_sem_traceback_nem_senha(monkeypatch, capsys):
    monkeypatch.setenv("DESTINO_DATABASE_URL", "postgresql://u:segredo@host-que-nao-existe.invalid:5432/db")
    assert main(["--origem", "sqlite:///./financeiro.db", "--dry-run"]) == 1
    erro = capsys.readouterr().err
    assert "não consegui conectar" in erro
    assert "segredo" not in erro and "Traceback" not in erro
