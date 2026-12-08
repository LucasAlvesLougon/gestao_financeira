import os

ALGORITHM = "HS256"
DEV_SECRET_KEY = "dev-only-secret-key-change-me-in-production-0123456789"
MIN_SECRET_KEY_LENGTH = 32


def normalize_database_url(url: str) -> str:
    """Hospedagens costumam entregar `postgres://...`; o SQLAlchemy precisa do driver."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


def describe_environment(environ) -> str:
    """Pistas para achar uma variável no lugar errado, sem revelar nenhum valor.

    Lista só os NOMES das variáveis parecidas (repr mostra espaços e caracteres
    invisíveis) e, se houver, o ambiente e o serviço da hospedagem.
    """
    parecidas = sorted(
        name for name in environ if "SECRET" in name.upper() or "KEY" in name.upper()
    )
    partes = [f"variáveis com SECRET/KEY no nome: {[repr(n) for n in parecidas] or 'nenhuma'}"]
    for rotulo, nome in (("ambiente", "RAILWAY_ENVIRONMENT_NAME"), ("serviço", "RAILWAY_SERVICE_NAME")):
        if environ.get(nome):
            partes.append(f"{rotulo} da hospedagem: {environ[nome]}")
    partes.append(f"total de variáveis visíveis: {len(environ)}")
    return " [" + "; ".join(partes) + "]"


def diagnose_secret_key(secret: str | None) -> str | None:
    """Explica por que a chave não serve (sem nunca revelar o valor); None se estiver ok."""
    if secret is None:
        return (
            "a variável SECRET_KEY não chegou ao processo (ausente neste serviço)"
            + describe_environment(os.environ)
        )
    if secret == "":
        return "a variável SECRET_KEY existe, mas está vazia"
    if secret == DEV_SECRET_KEY:
        return "o valor é a chave de desenvolvimento"
    if len(secret) < MIN_SECRET_KEY_LENGTH:
        return (
            f"o valor tem {len(secret)} caracteres (mínimo {MIN_SECRET_KEY_LENGTH})"
            + _formatting_hint(secret)
        )
    return None


def _formatting_hint(secret: str) -> str:
    hints = []
    if secret != secret.strip():
        hints.append("há espaços ou quebra de linha nas pontas")
    if secret[:1] in "\"'" or secret[-1:] in "\"'":
        hints.append("há aspas nas pontas; cole só o valor, sem aspas")
    return f" ({'; '.join(hints)})" if hints else ""


def validate_secret_key(secret: str | None, production: bool) -> str:
    """Em produção a chave do JWT precisa ser própria, longa e não pode ser a de dev.

    `secret=None` significa que a variável de ambiente não existe.
    """
    if not production:
        return DEV_SECRET_KEY if secret is None else secret
    problem = diagnose_secret_key(secret)
    if problem:
        raise RuntimeError(
            f"SECRET_KEY inválida para produção: {problem}. Defina, no serviço do app, uma "
            f"chave aleatória com pelo menos {MIN_SECRET_KEY_LENGTH} caracteres (ex.: python -c "
            "'import secrets; print(secrets.token_hex(32))')."
        )
    return secret


def parse_origins(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


ENVIRONMENT = os.environ.get("ENVIRONMENT", "development")
IS_PRODUCTION = ENVIRONMENT == "production"

SECRET_KEY = validate_secret_key(os.environ.get("SECRET_KEY"), IS_PRODUCTION)
DATABASE_URL = normalize_database_url(
    os.environ.get("DATABASE_URL", "sqlite:///./financeiro.db")
)

# Em produção a lista começa vazia: só as origens declaradas podem chamar a API pelo navegador.
CORS_ORIGINS = parse_origins(
    os.environ.get(
        "CORS_ORIGINS", "" if IS_PRODUCTION else "http://localhost:5173,http://localhost:3000"
    )
)

# Com ALLOW_REGISTRATION=false o cadastro de novas contas fica desligado (app de uso pessoal
# publicado na internet: sem isso, qualquer pessoa com a URL cria uma conta).
ALLOW_REGISTRATION = os.environ.get("ALLOW_REGISTRATION", "true").strip().lower() not in {
    "0", "false", "no", "nao", "não", "off",
}

ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_SECONDS = int(os.environ.get("LOGIN_WINDOW_SECONDS", "900"))
