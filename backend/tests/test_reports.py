import datetime as dt

from app.services.reports import month_range


def make_account(client, headers, name, initial=0):
    response = client.post(
        "/accounts",
        json={"name": name, "initial_balance_cents": initial},
        headers=headers,
    )
    return response.json()["id"]


def category_id(client, headers, name):
    categories = client.get("/categories", headers=headers).json()
    return next(c["id"] for c in categories if c["name"] == name)


def add_transaction(client, headers, account, category, type_, cents, date):
    response = client.post(
        "/transactions",
        json={
            "amount_cents": cents,
            "date": date,
            "type": type_,
            "account_id": account,
            "category_id": category,
        },
        headers=headers,
    )
    assert response.status_code == 201


def seed(client, headers):
    """Cenário com valores fechados:

    Conta Corrente: saldo inicial 100000
    Carteira:       saldo inicial 5000
    Dezembro/2026:  Salário +500000, Alimentação -12050, Alimentação -7999,
                    Lazer -3001 (todas na Conta Corrente)
    Novembro/2026:  Moradia -150000 (Carteira, fora do mês de dezembro)
    """
    cc = make_account(client, headers, "Conta Corrente", 100_000)
    wallet = make_account(client, headers, "Carteira", 5_000)
    salary = category_id(client, headers, "Salário")
    food = category_id(client, headers, "Alimentação")
    leisure = category_id(client, headers, "Lazer")
    housing = category_id(client, headers, "Moradia")

    add_transaction(client, headers, cc, salary, "income", 500_000, "2026-12-01")
    add_transaction(client, headers, cc, food, "expense", 12_050, "2026-12-03")
    add_transaction(client, headers, cc, food, "expense", 7_999, "2026-12-31")
    add_transaction(client, headers, cc, leisure, "expense", 3_001, "2026-12-15")
    add_transaction(client, headers, wallet, housing, "expense", 150_000, "2026-11-30")


def test_month_range_handles_month_lengths():
    assert month_range(2026, 12) == (dt.date(2026, 12, 1), dt.date(2026, 12, 31))
    assert month_range(2026, 2) == (dt.date(2026, 2, 1), dt.date(2026, 2, 28))
    assert month_range(2028, 2) == (dt.date(2028, 2, 1), dt.date(2028, 2, 29))


def test_balance_is_initial_plus_income_minus_expense(client, auth_headers):
    headers = auth_headers("a@example.com")
    seed(client, headers)

    body = client.get("/reports/balance", headers=headers).json()

    by_name = {a["name"]: a["balance_cents"] for a in body["accounts"]}
    # 100000 + 500000 - 12050 - 7999 - 3001
    assert by_name["Conta Corrente"] == 576_950
    # 5000 - 150000
    assert by_name["Carteira"] == -145_000
    assert body["total_balance_cents"] == 431_950


def test_balance_without_transactions_is_initial_balance(client, auth_headers):
    headers = auth_headers("a@example.com")
    make_account(client, headers, "Conta", 2_500)

    body = client.get("/reports/balance", headers=headers).json()

    assert body["total_balance_cents"] == 2_500


def test_monthly_summary_uses_only_the_given_month(client, auth_headers):
    headers = auth_headers("a@example.com")
    seed(client, headers)

    december = client.get(
        "/reports/monthly-summary?year=2026&month=12", headers=headers
    ).json()
    november = client.get(
        "/reports/monthly-summary?year=2026&month=11", headers=headers
    ).json()
    empty = client.get(
        "/reports/monthly-summary?year=2026&month=10", headers=headers
    ).json()

    assert december["income_cents"] == 500_000
    assert december["expense_cents"] == 23_050
    assert december["balance_cents"] == 476_950
    assert november["income_cents"] == 0
    assert november["expense_cents"] == 150_000
    assert november["balance_cents"] == -150_000
    assert (empty["income_cents"], empty["expense_cents"], empty["balance_cents"]) == (0, 0, 0)


def test_monthly_summary_rejects_invalid_month(client, auth_headers):
    headers = auth_headers("a@example.com")

    response = client.get("/reports/monthly-summary?year=2026&month=13", headers=headers)

    assert response.status_code == 422


def test_expenses_by_category_are_summed_and_sorted(client, auth_headers):
    headers = auth_headers("a@example.com")
    seed(client, headers)

    response = client.get(
        "/reports/expenses-by-category?start=2026-12-01&end=2026-12-31",
        headers=headers,
    )

    assert response.status_code == 200
    totals = [(c["name"], c["total_cents"]) for c in response.json()]
    # receita (Salário) e despesas de outro mês ficam de fora
    assert totals == [("Alimentação", 20_049), ("Lazer", 3_001)]


def test_expenses_by_category_rejects_inverted_period(client, auth_headers):
    headers = auth_headers("a@example.com")

    response = client.get(
        "/reports/expenses-by-category?start=2026-12-31&end=2026-12-01",
        headers=headers,
    )

    assert response.status_code == 422


def test_reports_are_isolated_between_users(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    seed(client, headers_a)

    balance = client.get("/reports/balance", headers=headers_b).json()
    summary = client.get(
        "/reports/monthly-summary?year=2026&month=12", headers=headers_b
    ).json()
    by_category = client.get(
        "/reports/expenses-by-category?start=2026-01-01&end=2026-12-31",
        headers=headers_b,
    ).json()

    assert balance == {"total_balance_cents": 0, "accounts": []}
    assert summary["income_cents"] == 0 and summary["expense_cents"] == 0
    assert by_category == []


def test_reports_require_authentication(client):
    assert client.get("/reports/balance").status_code == 401
    assert client.get("/reports/monthly-summary").status_code == 401
    assert client.get("/reports/expenses-by-category").status_code == 401


def test_previous_months_crosses_year_boundary():
    from app.services.reports import previous_months

    assert previous_months(2027, 2, 4) == [(2026, 11), (2026, 12), (2027, 1), (2027, 2)]
    assert previous_months(2026, 12, 1) == [(2026, 12)]
    assert previous_months(2026, 1, 13) == [(2025, m) for m in range(1, 13)] + [(2026, 1)]


def test_monthly_history_includes_empty_months_in_order(client, auth_headers):
    headers = auth_headers("a@example.com")
    seed(client, headers)

    response = client.get(
        "/reports/monthly-history?months=4&year=2027&month=1", headers=headers
    )

    assert response.status_code == 200
    history = [
        (m["year"], m["month"], m["income_cents"], m["expense_cents"], m["balance_cents"])
        for m in response.json()
    ]
    assert history == [
        (2026, 10, 0, 0, 0),
        (2026, 11, 0, 150_000, -150_000),
        (2026, 12, 500_000, 23_050, 476_950),
        (2027, 1, 0, 0, 0),
    ]


def test_monthly_history_matches_monthly_summary(client, auth_headers):
    headers = auth_headers("a@example.com")
    seed(client, headers)

    history = client.get(
        "/reports/monthly-history?months=2&year=2026&month=12", headers=headers
    ).json()
    summary = client.get(
        "/reports/monthly-summary?year=2026&month=12", headers=headers
    ).json()

    assert history[-1] == summary


def test_monthly_history_validates_and_isolates(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    seed(client, headers_a)

    assert client.get("/reports/monthly-history?months=0", headers=headers_a).status_code == 422
    assert client.get("/reports/monthly-history?months=25", headers=headers_a).status_code == 422
    other = client.get(
        "/reports/monthly-history?months=3&year=2026&month=12", headers=headers_b
    ).json()
    assert all(m["income_cents"] == 0 and m["expense_cents"] == 0 for m in other)
    assert client.get("/reports/monthly-history").status_code == 401
