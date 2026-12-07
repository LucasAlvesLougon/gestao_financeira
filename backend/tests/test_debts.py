import datetime as dt

from app.models import Debt
from app.services.debts import ceil_div, months_left, summarize

TODAY = dt.date(2026, 12, 7)


def make_debt(**overrides):
    values = {
        "id": 1,
        "name": "Empréstimo",
        "creditor": None,
        "total_cents": 1_000_000,
        "paid_before_cents": 0,
        "start_date": dt.date(2026, 1, 1),
        "target_date": dt.date(2027, 3, 31),
        "user_id": 1,
    }
    return Debt(**{**values, **overrides})


# --- cálculo ---------------------------------------------------------------


def test_months_left_counts_current_and_target_month():
    assert months_left(TODAY, dt.date(2027, 3, 31)) == 4  # dez, jan, fev, mar
    assert months_left(TODAY, dt.date(2026, 12, 31)) == 1
    assert months_left(TODAY, dt.date(2026, 12, 7)) == 1
    assert months_left(TODAY, dt.date(2026, 11, 30)) == 0


def test_ceil_div_rounds_up_without_float():
    assert ceil_div(1000, 3) == 334
    assert ceil_div(999, 3) == 333
    assert ceil_div(1, 4) == 1


def test_summary_of_a_debt_in_progress():
    debt = make_debt(paid_before_cents=200_000)

    summary = summarize(debt, 100_000, 2, dt.date(2026, 11, 10), TODAY)

    assert summary.paid_cents == 300_000
    assert summary.remaining_cents == 700_000
    assert summary.progress_bp == 3_000  # 30%
    assert summary.months_left == 4
    assert summary.suggested_monthly_cents == 175_000  # 700000 / 4
    assert summary.status == "active"


def test_paying_this_months_installment_keeps_the_suggestion():
    # 10.000 de dívida, 2.000 já pagos, prazo em mar/2027: 8.000 / 4 = 2.000 por mês.
    debt = make_debt(paid_before_cents=200_000)
    before = summarize(debt, 0, 0, None, TODAY)
    assert (before.months_left, before.suggested_monthly_cents) == (4, 200_000)

    # Paga a parcela de dezembro: faltam 6.000 em jan, fev e mar = 2.000 por mês.
    after = summarize(debt, 200_000, 1, dt.date(2026, 12, 5), TODAY)
    assert (after.months_left, after.suggested_monthly_cents) == (3, 200_000)

    # Pagamento de um mês anterior não muda a contagem.
    older = summarize(debt, 200_000, 1, dt.date(2026, 11, 5), TODAY)
    assert older.months_left == 4


def test_payment_in_the_target_month_still_counts_that_month():
    debt = make_debt(target_date=dt.date(2026, 12, 31))

    summary = summarize(debt, 100_000, 1, dt.date(2026, 12, 2), TODAY)

    assert summary.months_left == 1
    assert summary.suggested_monthly_cents == 900_000


def test_suggested_monthly_rounds_up_so_the_debt_is_paid_on_time():
    debt = make_debt(total_cents=1_000)

    summary = summarize(debt, 0, 0, None, TODAY)

    assert summary.suggested_monthly_cents == 250  # 1000 / 4
    debt_odd = make_debt(total_cents=1_001)
    assert summarize(debt_odd, 0, 0, None, TODAY).suggested_monthly_cents == 251


def test_paid_off_debt_and_overpayment():
    debt = make_debt()

    summary = summarize(debt, 1_200_000, 5, TODAY, TODAY)

    assert summary.remaining_cents == 0
    assert summary.progress_bp == 10_000
    assert summary.status == "paid"
    assert summary.suggested_monthly_cents is None


def test_overdue_and_without_target():
    overdue = summarize(make_debt(target_date=dt.date(2026, 10, 31)), 0, 0, None, TODAY)
    no_target = summarize(make_debt(target_date=None), 0, 0, None, TODAY)

    assert overdue.status == "overdue"
    assert overdue.months_left == 0
    assert overdue.suggested_monthly_cents is None
    assert no_target.status == "active"
    assert no_target.months_left is None
    assert no_target.suggested_monthly_cents is None


# --- API -------------------------------------------------------------------


def create_debt(client, headers, **overrides):
    body = {
        "name": "Empréstimo",
        "creditor": "Banco Exemplo",
        "total_cents": 1_000_000,
        "paid_before_cents": 200_000,
        "start_date": "2026-01-01",
        "target_date": "2030-12-31",
        **overrides,
    }
    response = client.post("/debts", json=body, headers=headers)
    assert response.status_code == 201, response.json()
    return response.json()


def make_account(client, headers):
    return client.post("/accounts", json={"name": "Conta"}, headers=headers).json()["id"]


def pay(client, headers, debt_id, account_id, cents, **extra):
    return client.post(
        f"/debts/{debt_id}/payments",
        json={"amount_cents": cents, "date": "2026-12-05", "account_id": account_id, **extra},
        headers=headers,
    )


def test_create_debt_returns_computed_fields(client, auth_headers):
    headers = auth_headers("a@example.com")

    debt = create_debt(client, headers)

    assert debt["paid_cents"] == 200_000
    assert debt["remaining_cents"] == 800_000
    assert debt["progress_bp"] == 2_000
    assert debt["payments_count"] == 0
    assert debt["status"] == "active"


def test_debt_validation(client, auth_headers):
    headers = auth_headers("a@example.com")
    base = {"name": "X", "total_cents": 1000, "start_date": "2026-01-01"}

    def status_of(**overrides):
        return client.post("/debts", json={**base, **overrides}, headers=headers).status_code

    assert status_of(total_cents=0) == 422
    assert status_of(total_cents=10.5) == 422
    assert status_of(paid_before_cents=1001) == 422
    assert status_of(target_date="2025-12-31") == 422
    assert status_of(name="") == 422


def test_payment_becomes_an_expense_and_updates_the_debt(client, auth_headers):
    headers = auth_headers("a@example.com")
    debt = create_debt(client, headers)
    account_id = make_account(client, headers)

    response = pay(client, headers, debt["id"], account_id, 150_000)

    assert response.status_code == 201
    payment = response.json()
    assert payment["type"] == "expense"
    assert payment["debt_id"] == debt["id"]
    assert payment["description"] == "Pagamento: Empréstimo"

    updated = client.get(f"/debts/{debt['id']}", headers=headers).json()
    assert updated["paid_cents"] == 350_000
    assert updated["remaining_cents"] == 650_000
    assert updated["payments_count"] == 1
    assert updated["last_payment_date"] == "2026-12-05"

    # O pagamento aparece no extrato e nos relatórios como despesa.
    summary = client.get("/reports/monthly-summary?year=2026&month=12", headers=headers).json()
    assert summary["expense_cents"] == 150_000
    categories = client.get("/categories", headers=headers).json()
    debt_category = next(c for c in categories if c["id"] == payment["category_id"])
    assert (debt_category["name"], debt_category["type"]) == ("Dívidas", "expense")


def test_debt_category_is_created_once(client, auth_headers):
    headers = auth_headers("a@example.com")
    debt = create_debt(client, headers)
    account_id = make_account(client, headers)

    pay(client, headers, debt["id"], account_id, 100)
    pay(client, headers, debt["id"], account_id, 100)

    names = [c["name"] for c in client.get("/categories", headers=headers).json()]
    assert names.count("Dívidas") == 1


def test_payment_with_chosen_category_must_be_expense(client, auth_headers):
    headers = auth_headers("a@example.com")
    debt = create_debt(client, headers)
    account_id = make_account(client, headers)
    categories = {c["name"]: c["id"] for c in client.get("/categories", headers=headers).json()}

    ok = pay(client, headers, debt["id"], account_id, 100, category_id=categories["Moradia"])
    bad = pay(client, headers, debt["id"], account_id, 100, category_id=categories["Salário"])

    assert ok.status_code == 201
    assert bad.status_code == 422


def test_editing_or_deleting_the_payment_updates_the_debt(client, auth_headers):
    headers = auth_headers("a@example.com")
    debt = create_debt(client, headers, paid_before_cents=0)
    account_id = make_account(client, headers)
    payment = pay(client, headers, debt["id"], account_id, 100_000).json()
    url = f"/transactions/{payment['id']}"
    body = {
        "amount_cents": 250_000,
        "date": payment["date"],
        "type": "expense",
        "description": payment["description"],
        "account_id": account_id,
        "category_id": payment["category_id"],
    }

    assert client.put(url, json=body, headers=headers).status_code == 200
    assert client.get(f"/debts/{debt['id']}", headers=headers).json()["paid_cents"] == 250_000

    # Um pagamento de dívida não pode virar receita.
    salary = next(
        c["id"] for c in client.get("/categories", headers=headers).json() if c["type"] == "income"
    )
    as_income = {**body, "type": "income", "category_id": salary}
    assert client.put(url, json=as_income, headers=headers).status_code == 422

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get(f"/debts/{debt['id']}", headers=headers).json()["paid_cents"] == 0


def test_paying_off_marks_debt_as_paid(client, auth_headers):
    headers = auth_headers("a@example.com")
    debt = create_debt(client, headers, total_cents=50_000, paid_before_cents=0)
    account_id = make_account(client, headers)

    pay(client, headers, debt["id"], account_id, 60_000)

    updated = client.get(f"/debts/{debt['id']}", headers=headers).json()
    assert updated["status"] == "paid"
    assert updated["remaining_cents"] == 0
    assert updated["progress_bp"] == 10_000


def test_update_and_delete_debt_keeps_payments_in_the_statement(client, auth_headers):
    headers = auth_headers("a@example.com")
    debt = create_debt(client, headers)
    account_id = make_account(client, headers)
    pay(client, headers, debt["id"], account_id, 100_000)
    url = f"/debts/{debt['id']}"

    edited = client.put(
        url,
        json={"name": "Empréstimo com juros", "total_cents": 1_100_000, "start_date": "2026-01-01"},
        headers=headers,
    )
    assert edited.status_code == 200
    assert edited.json()["remaining_cents"] == 1_000_000  # 1.100.000 - 100.000 (paid_before zerou)

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get("/debts", headers=headers).json() == []
    [transaction] = client.get("/transactions", headers=headers).json()
    assert transaction["debt_id"] is None
    assert transaction["amount_cents"] == 100_000


def test_list_payments(client, auth_headers):
    headers = auth_headers("a@example.com")
    debt = create_debt(client, headers)
    account_id = make_account(client, headers)
    pay(client, headers, debt["id"], account_id, 100)
    pay(client, headers, debt["id"], account_id, 200)

    payments = client.get(f"/debts/{debt['id']}/payments", headers=headers).json()

    assert sorted(p["amount_cents"] for p in payments) == [100, 200]


def test_debts_are_isolated_between_users(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    debt = create_debt(client, headers_a)
    account_a = make_account(client, headers_a)
    account_b = make_account(client, headers_b)
    url = f"/debts/{debt['id']}"

    assert client.get("/debts", headers=headers_b).json() == []
    assert client.get(url, headers=headers_b).status_code == 404
    assert client.put(url, json={"name": "X", "total_cents": 1}, headers=headers_b).status_code == 404
    assert client.delete(url, headers=headers_b).status_code == 404
    assert client.get(f"{url}/payments", headers=headers_b).status_code == 404
    # B não paga a dívida de A, nem A paga usando a conta de B
    assert pay(client, headers_b, debt["id"], account_b, 100).status_code == 404
    assert pay(client, headers_a, debt["id"], account_b, 100).status_code == 404
    assert pay(client, headers_a, debt["id"], account_a, 100).status_code == 201


def test_debts_require_authentication(client):
    assert client.get("/debts").status_code == 401
    assert client.post("/debts/1/payments", json={}).status_code == 401
