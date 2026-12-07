def setup_refs(client, headers):
    account = client.post("/accounts", json={"name": "CC"}, headers=headers).json()
    categories = client.get("/categories", headers=headers).json()
    expense = next(c for c in categories if c["type"] == "expense")
    return {
        "amount_cents": 1050,
        "date": "2026-12-02",
        "type": "expense",
        "account_id": account["id"],
        "category_id": expense["id"],
    }


def test_create_and_filter_by_period(client, auth_headers):
    headers = auth_headers("a@example.com")
    payload = setup_refs(client, headers)

    assert client.post("/transactions", json=payload, headers=headers).status_code == 201

    inside = client.get("/transactions?start=2026-12-01&end=2026-12-31", headers=headers)
    outside = client.get("/transactions?start=2027-01-01", headers=headers)
    assert [t["amount_cents"] for t in inside.json()] == [1050]
    assert outside.json() == []


def test_rejects_invalid_amounts(client, auth_headers):
    headers = auth_headers("a@example.com")
    payload = setup_refs(client, headers)

    for amount in [0, -100, 10.5]:
        body = {**payload, "amount_cents": amount}
        assert client.post("/transactions", json=body, headers=headers).status_code == 422


def test_rejects_category_type_mismatch(client, auth_headers):
    headers = auth_headers("a@example.com")
    payload = {**setup_refs(client, headers), "type": "income"}

    assert client.post("/transactions", json=payload, headers=headers).status_code == 422


def test_update_and_delete(client, auth_headers):
    headers = auth_headers("a@example.com")
    payload = setup_refs(client, headers)
    created = client.post("/transactions", json=payload, headers=headers).json()
    url = f"/transactions/{created['id']}"

    updated = client.put(url, json={**payload, "amount_cents": 2000}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["amount_cents"] == 2000

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get("/transactions", headers=headers).json() == []


def test_cannot_use_or_see_another_users_data(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    payload_a = setup_refs(client, headers_a)
    created = client.post("/transactions", json=payload_a, headers=headers_a).json()
    url = f"/transactions/{created['id']}"

    # B tenta lançar usando a conta e a categoria de A
    assert client.post("/transactions", json=payload_a, headers=headers_b).status_code == 404
    assert client.get("/transactions", headers=headers_b).json() == []
    assert client.put(url, json=payload_a, headers=headers_b).status_code == 404
    assert client.delete(url, headers=headers_b).status_code == 404
    assert client.get("/transactions", headers=headers_a).json()[0]["id"] == created["id"]


def test_cannot_delete_account_or_category_with_transactions(client, auth_headers):
    headers = auth_headers("a@example.com")
    payload = setup_refs(client, headers)
    client.post("/transactions", json=payload, headers=headers)

    account = client.delete(f"/accounts/{payload['account_id']}", headers=headers)
    category = client.delete(f"/categories/{payload['category_id']}", headers=headers)

    assert account.status_code == 409
    assert category.status_code == 409
