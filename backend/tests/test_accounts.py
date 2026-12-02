def create_account(client, headers, name="Conta Corrente", balance=10_000):
    return client.post(
        "/accounts",
        json={"name": name, "initial_balance_cents": balance},
        headers=headers,
    )


def test_create_account(client, auth_headers):
    headers = auth_headers("a@example.com")

    response = create_account(client, headers)

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Conta Corrente"
    assert body["initial_balance_cents"] == 10_000


def test_list_returns_only_own_accounts(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    create_account(client, headers_a, name="Conta A")
    create_account(client, headers_b, name="Conta B")

    response = client.get("/accounts", headers=headers_a)

    assert response.status_code == 200
    assert [account["name"] for account in response.json()] == ["Conta A"]


def test_user_cannot_access_another_users_account(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    account_id = create_account(client, headers_a).json()["id"]
    url = f"/accounts/{account_id}"

    assert client.get(url, headers=headers_b).status_code == 404
    assert client.patch(url, json={"name": "Invadida"}, headers=headers_b).status_code == 404
    assert client.delete(url, headers=headers_b).status_code == 404
    assert client.get("/accounts", headers=headers_b).json() == []

    # a conta de A continua existindo e sem alterações
    response = client.get(url, headers=headers_a)
    assert response.status_code == 200
    assert response.json()["name"] == "Conta Corrente"


def test_accounts_require_authentication(client):
    response = client.get("/accounts")

    assert response.status_code == 401