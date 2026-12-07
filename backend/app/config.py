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


def validate_secret_key(secret: str, production: bool) -> str:
    """Em produção a chave do JWT precisa ser própria, longa e não pode ser a de dev."""
    if production and (secret == DEV_SECRET_KEY or len(secret) < MIN_SECRET_KEY_LENGTH):
        raise RuntimeError(
            "SECRET_KEY inválida para produção: defina uma chave aleatória com pelo menos "
            f"{MIN_SECRET_KEY_LENGTH} caracteres (ex.: python -c 'import secrets; "
            "print(secrets.token_hex(32))')."
        )
    return secret


def parse_origins(raw: str) -> list[str]:
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


ENVIRONMENT = os.environ.get("ENVIRONMENT", "development")
IS_PRODUCTION = ENVIRONMENT == "production"

SECRET_KEY = validate_secret_key(os.environ.get("SECRET_KEY", DEV_SECRET_KEY), IS_PRODUCTION)
DATABASE_URL = normalize_database_url(
    os.environ.get("DATABASE_URL", "sqlite:///./financeiro.db")
)

# Em produção a lista começa vazia: só as origens declaradas podem chamar a API pelo navegador.
CORS_ORIGINS = parse_origins(
    os.environ.get(
        "CORS_ORIGINS", "" if IS_PRODUCTION else "http://localhost:5173,http://localhost:3000"
    )
)

ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
LOGIN_MAX_ATTEMPTS = int(os.environ.get("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_SECONDS = int(os.environ.get("LOGIN_WINDOW_SECONDS", "900"))
