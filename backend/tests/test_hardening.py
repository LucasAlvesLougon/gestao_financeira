import pytest

from app.config import (
    DEV_SECRET_KEY,
    normalize_database_url,
    parse_origins,
    validate_secret_key,
)
from app.ratelimit import FailedAttemptLimiter, login_limiter


# --- configuração ---------------------------------------------------------


def test_normalize_database_url_adds_the_postgres_driver():
    assert normalize_database_url("postgres://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    assert normalize_database_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("postgresql+psycopg://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("sqlite:///./financeiro.db") == "sqlite:///./financeiro.db"


def test_production_rejects_default_or_short_secret_key():
    with pytest.raises(RuntimeError):
        validate_secret_key(DEV_SECRET_KEY, production=True)
    with pytest.raises(RuntimeError):
        validate_secret_key("curta", production=True)


def test_production_accepts_a_strong_secret_key():
    strong = "a" * 64
    assert validate_secret_key(strong, production=True) == strong


def test_development_accepts_the_default_secret_key():
    assert validate_secret_key(DEV_SECRET_KEY, production=False) == DEV_SECRET_KEY


def test_parse_origins_ignores_blanks_and_spaces():
    assert parse_origins("https://a.com, https://b.com ,,") == ["https://a.com", "https://b.com"]
    assert parse_origins("") == []


# --- limitador de tentativas ---------------------------------------------


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_blocks_after_max_failures_and_expires_with_the_window():
    clock = FakeClock()
    limiter = FailedAttemptLimiter(max_attempts=3, window_seconds=60, clock=clock)

    for _ in range(2):
        limiter.register_failure("k")
    assert limiter.retry_after("k") == 0

    limiter.register_failure("k")
    assert limiter.retry_after("k") > 0

    clock.now += 61
    assert limiter.retry_after("k") == 0


def test_limiter_is_per_key_and_reset_clears_failures():
    limiter = FailedAttemptLimiter(max_attempts=1, window_seconds=60)

    limiter.register_failure("a")

    assert limiter.retry_after("a") > 0
    assert limiter.retry_after("b") == 0
    limiter.reset("a")
    assert limiter.retry_after("a") == 0


def login(client, email, password):
    return client.post("/auth/login", data={"username": email, "password": password})


def test_login_is_blocked_after_too_many_failures(client):
    client.post("/auth/register", json={"email": "a@example.com", "password": "segredo123"})

    for _ in range(login_limiter.max_attempts):
        assert login(client, "a@example.com", "errada123").status_code == 401

    blocked = login(client, "a@example.com", "errada123")
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    # mesmo com a senha certa, enquanto o bloqueio durar
    assert login(client, "a@example.com", "segredo123").status_code == 429


def test_blocking_one_email_does_not_block_another(client):
    client.post("/auth/register", json={"email": "a@example.com", "password": "segredo123"})
    client.post("/auth/register", json={"email": "b@example.com", "password": "segredo123"})

    for _ in range(login_limiter.max_attempts + 1):
        login(client, "a@example.com", "errada123")

    assert login(client, "b@example.com", "segredo123").status_code == 200


def test_successful_login_resets_the_failure_count(client):
    client.post("/auth/register", json={"email": "a@example.com", "password": "segredo123"})

    for _ in range(login_limiter.max_attempts - 1):
        login(client, "a@example.com", "errada123")
    assert login(client, "a@example.com", "segredo123").status_code == 200

    for _ in range(login_limiter.max_attempts - 1):
        assert login(client, "a@example.com", "errada123").status_code == 401


# --- CORS e saúde ---------------------------------------------------------


def test_cors_allows_declared_origin_and_rejects_others(client):
    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    denied = client.get("/health", headers={"Origin": "https://evil.example"})

    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in denied.headers


def test_cors_preflight_allows_authorization_header(client):
    response = client.options(
        "/accounts",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )

    assert response.status_code == 200
    assert "authorization" in response.headers["access-control-allow-headers"].lower()


def test_readiness_checks_the_database(client):
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


@pytest.mark.parametrize(
    "valor, trecho",
    [
        (None, "não chegou ao processo"),
        ("", "está vazia"),
        (DEV_SECRET_KEY, "chave de desenvolvimento"),
        ("curta", "tem 5 caracteres"),
        ('"' + "a" * 10 + '"', "aspas"),
        ("  abc  ", "espaços"),
    ],
)
def test_mensagem_de_chave_invalida_diz_o_motivo_sem_vazar_o_valor(valor, trecho):
    with pytest.raises(RuntimeError) as erro:
        validate_secret_key(valor, production=True)
    mensagem = str(erro.value)
    assert trecho in mensagem
    if valor and valor != DEV_SECRET_KEY:
        assert valor.strip("\"' ") not in mensagem


def test_sem_variavel_em_desenvolvimento_usa_a_chave_de_dev():
    assert validate_secret_key(None, production=False) == DEV_SECRET_KEY


def test_ambiente_lista_nomes_parecidos_sem_vazar_valores():
    from app.config import describe_environment

    env = {"SECRET_KEY ": "valor-super-secreto", "OUTRA": "x", "RAILWAY_SERVICE_NAME": "app"}
    texto = describe_environment(env)
    assert "'SECRET_KEY '" in texto  # o espaço no fim do nome fica visível
    assert "valor-super-secreto" not in texto
    assert "serviço da hospedagem: app" in texto
    assert "total de variáveis visíveis: 3" in texto


@pytest.mark.parametrize("valor, esperado", [(None, True), ("true", True), ("false", False), (" FALSE ", False), ("0", False)])
def test_allow_registration_le_a_variavel_de_ambiente(valor, esperado, monkeypatch):
    import importlib

    import app.config as config

    if valor is None:
        monkeypatch.delenv("ALLOW_REGISTRATION", raising=False)
    else:
        monkeypatch.setenv("ALLOW_REGISTRATION", valor)
    try:
        assert importlib.reload(config).ALLOW_REGISTRATION is esperado
    finally:
        monkeypatch.delenv("ALLOW_REGISTRATION", raising=False)
        importlib.reload(config)
