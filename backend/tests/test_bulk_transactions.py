def setup(client, headers, count=3):
    account = client.post("/accounts", json={"name": "Conta"}, headers=headers).json()["id"]
    other = client.post("/accounts", json={"name": "Carteira"}, headers=headers).json()["id"]
    categories = {c["name"]: c["id"] for c in client.get("/categories", headers=headers).json()}
    ids = []
    for i in range(count):
        created = client.post(
            "/transactions",
            json={
                "amount_cents": 1000 + i,
                "date": "2026-11-10",
                "type": "expense",
                "account_id": account,
                "category_id": categories["Alimentação"],
            },
            headers=headers,
        ).json()
        ids.append(created["id"])
    return ids, account, other, categories


def listed(client, headers):
    return client.get("/transactions", headers=headers).json()


def test_bulk_delete_removes_only_selected(client, auth_headers):
    headers = auth_headers("a@example.com")
    ids, *_ = setup(client, headers, count=4)

    response = client.post("/transactions/bulk-delete", json={"ids": ids[:3]}, headers=headers)

    assert response.status_code == 200
    assert response.json() == {"affected": 3}
    assert [t["id"] for t in listed(client, headers)] == [ids[3]]


def test_bulk_delete_ignores_repeated_ids(client, auth_headers):
    headers = auth_headers("a@example.com")
    ids, *_ = setup(client, headers, count=2)

    response = client.post("/transactions/bulk-delete", json={"ids": ids + ids}, headers=headers)

    assert response.json() == {"affected": 2}
    assert listed(client, headers) == []


def test_bulk_update_category_and_account(client, auth_headers):
    headers = auth_headers("a@example.com")
    ids, _, other, categories = setup(client, headers)

    response = client.patch(
        "/transactions/bulk",
        json={"ids": ids, "category_id": categories["Lazer"], "account_id": other},
        headers=headers,
    )

    assert response.json() == {"affected": 3}
    for transaction in listed(client, headers):
        assert transaction["category_id"] == categories["Lazer"]
        assert transaction["account_id"] == other
        assert transaction["amount_cents"] in (1000, 1001, 1002)  # valores intactos


def test_bulk_update_rejects_category_of_the_other_type(client, auth_headers):
    headers = auth_headers("a@example.com")
    ids, _, _, categories = setup(client, headers)

    response = client.patch(
        "/transactions/bulk",
        json={"ids": ids, "category_id": categories["Salário"]},
        headers=headers,
    )

    assert response.status_code == 422
    assert all(t["category_id"] == categories["Alimentação"] for t in listed(client, headers))


def test_bulk_update_needs_a_change_and_ids(client, auth_headers):
    headers = auth_headers("a@example.com")
    ids, *_ = setup(client, headers, count=1)

    assert client.patch("/transactions/bulk", json={"ids": ids}, headers=headers).status_code == 422
    assert client.post("/transactions/bulk-delete", json={"ids": []}, headers=headers).status_code == 422


def test_bulk_is_all_or_nothing_across_users(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    ids_a, *_ = setup(client, headers_a, count=2)
    ids_b, _, other_b, categories_b = setup(client, headers_b, count=2)

    # B tenta excluir os seus junto com um de A: nada é excluído.
    mixed = client.post("/transactions/bulk-delete", json={"ids": ids_b + [ids_a[0]]}, headers=headers_b)
    assert mixed.status_code == 404
    assert len(listed(client, headers_b)) == 2
    assert len(listed(client, headers_a)) == 2

    edit = client.patch(
        "/transactions/bulk",
        json={"ids": [ids_a[0]], "category_id": categories_b["Lazer"]},
        headers=headers_b,
    )
    assert edit.status_code == 404
    # A não pode mover os próprios lançamentos para a conta de B.
    move = client.patch("/transactions/bulk", json={"ids": ids_a, "account_id": other_b}, headers=headers_a)
    assert move.status_code == 404


def test_bulk_delete_of_debt_payment_updates_the_debt(client, auth_headers):
    headers = auth_headers("a@example.com")
    account = client.post("/accounts", json={"name": "Conta"}, headers=headers).json()["id"]
    debt = client.post(
        "/debts", json={"name": "Empréstimo", "total_cents": 10_000, "start_date": "2026-01-01"}, headers=headers
    ).json()
    payment = client.post(
        f"/debts/{debt['id']}/payments",
        json={"amount_cents": 4_000, "date": "2026-12-01", "account_id": account},
        headers=headers,
    ).json()

    client.post("/transactions/bulk-delete", json={"ids": [payment["id"]]}, headers=headers)

    assert client.get(f"/debts/{debt['id']}", headers=headers).json()["paid_cents"] == 0


def test_moving_imported_rows_onto_a_duplicate_is_a_conflict(client, auth_headers):
    headers = auth_headers("a@example.com")
    first = client.post("/accounts", json={"name": "A"}, headers=headers).json()["id"]
    second = client.post("/accounts", json={"name": "B"}, headers=headers).json()["id"]
    category = next(
        c["id"] for c in client.get("/categories", headers=headers).json() if c["type"] == "expense"
    )
    row = {
        "date": "2026-11-03",
        "description": "Padaria",
        "amount_cents": 1250,
        "type": "expense",
        "category_id": category,
        "external_id": "nubank_card:mesma-linha",
    }
    client.post("/imports/commit", json={"account_id": first, "rows": [row]}, headers=headers)
    client.post("/imports/commit", json={"account_id": second, "rows": [row]}, headers=headers)
    in_first = [t["id"] for t in listed(client, headers) if t["account_id"] == first]

    response = client.patch(
        "/transactions/bulk", json={"ids": in_first, "account_id": second}, headers=headers
    )

    assert response.status_code == 409
    assert len(listed(client, headers)) == 2


def test_bulk_requires_authentication(client):
    assert client.post("/transactions/bulk-delete", json={"ids": [1]}).status_code == 401
    assert client.patch("/transactions/bulk", json={"ids": [1], "account_id": 1}).status_code == 401
