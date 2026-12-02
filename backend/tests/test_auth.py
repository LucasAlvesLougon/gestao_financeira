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