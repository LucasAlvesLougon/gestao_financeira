def test_register_success(client):
    response = client.post(
        "/auth/register",
        json={"email": "lucas@example.com", "password": "segredo123"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "lucas@example.com"
    assert "id" in body
    assert "password_hash" not in body
    assert "password" not in body


def test_register_duplicate_email(client):
    payload = {"email": "lucas@example.com", "password": "segredo123"}
    client.post("/auth/register", json=payload)

    response = client.post("/auth/register", json=payload)

    assert response.status_code == 409


def test_register_short_password(client):
    response = client.post(
        "/auth/register",
        json={"email": "lucas@example.com", "password": "curta"},
    )

    assert response.status_code == 422

def test_login_success(client):
    client.post(
        "/auth/register",
        json={"email": "lucas@example.com", "password": "segredo123"},
    )

    response = client.post(
        "/auth/login",
        data={"username": "lucas@example.com", "password": "segredo123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]


def test_login_wrong_password(client):
    client.post(
        "/auth/register",
        json={"email": "lucas@example.com", "password": "segredo123"},
    )

    response = client.post(
        "/auth/login",
        data={"username": "lucas@example.com", "password": "errada123"},
    )

    assert response.status_code == 401


def test_login_unknown_email(client):
    response = client.post(
        "/auth/login",
        data={"username": "naoexiste@example.com", "password": "segredo123"},
    )

    assert response.status_code == 401

def test_me_with_valid_token(client):
    client.post(
        "/auth/register",
        json={"email": "lucas@example.com", "password": "segredo123"},
    )
    login = client.post(
        "/auth/login",
        data={"username": "lucas@example.com", "password": "segredo123"},
    )
    token = login.json()["access_token"]

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == "lucas@example.com"


def test_me_without_token(client):
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_me_with_invalid_token(client):
    response = client.get("/auth/me", headers={"Authorization": "Bearer lixo"})

    assert response.status_code == 401

def test_cadastro_desativado_responde_403_e_nao_cria_usuario(client, monkeypatch):
    monkeypatch.setattr("app.config.ALLOW_REGISTRATION", False)

    response = client.post(
        "/auth/register",
        json={"email": "intruso@example.com", "password": "segredo123"},
    )

    assert response.status_code == 403
    login = client.post(
        "/auth/login", data={"username": "intruso@example.com", "password": "segredo123"}
    )
    assert login.status_code == 401  # a conta não foi criada


def test_login_continua_funcionando_com_cadastro_desativado(client, monkeypatch):
    client.post("/auth/register", json={"email": "dono@example.com", "password": "segredo123"})
    monkeypatch.setattr("app.config.ALLOW_REGISTRATION", False)

    response = client.post(
        "/auth/login", data={"username": "dono@example.com", "password": "segredo123"}
    )

    assert response.status_code == 200


def test_config_publica_informa_se_o_cadastro_esta_aberto(client, monkeypatch):
    assert client.get("/auth/config").json() == {"registration_open": True}
    monkeypatch.setattr("app.config.ALLOW_REGISTRATION", False)
    assert client.get("/auth/config").json() == {"registration_open": False}
