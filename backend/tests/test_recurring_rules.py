import datetime as dt

from app.models import RecurringRule
from app.services.recurring import occurrence_date


def rule_payload(client, headers, **overrides):
    account = client.post("/accounts", json={"name": "CC"}, headers=headers).json()
    categories = client.get("/categories", headers=headers).json()
    housing = next(c for c in categories if c["name"] == "Moradia")
    payload = {
        "amount_cents": 150_000,
        "type": "expense",
        "description": "Aluguel",
        "day_of_month": 5,
        "start_date": "2026-01-01",
        "account_id": account["id"],
        "category_id": housing["id"],
    }
    return {**payload, **overrides}


def create_rule(client, headers, **overrides):
    payload = rule_payload(client, headers, **overrides)
    response = client.post("/recurring-rules", json=payload, headers=headers)
    assert response.status_code == 201
    return response.json()


def transactions(client, headers):
    return client.get("/transactions", headers=headers).json()


def test_occurrence_date_clamps_to_last_day_of_month():
    rule = RecurringRule(day_of_month=31)

    assert occurrence_date(rule, 2026, 12) == dt.date(2026, 12, 31)
    assert occurrence_date(rule, 2026, 11) == dt.date(2026, 11, 30)
    assert occurrence_date(rule, 2026, 2) == dt.date(2026, 2, 28)
    assert occurrence_date(rule, 2028, 2) == dt.date(2028, 2, 29)


def test_generate_creates_transaction_for_the_month(client, auth_headers):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers)

    response = client.post(
        "/recurring-rules/generate?year=2026&month=12", headers=headers
    )

    assert response.json() == {"year": 2026, "month": 12, "created": 1}
    [transaction] = transactions(client, headers)
    assert transaction["date"] == "2026-12-05"
    assert transaction["amount_cents"] == 150_000
    assert transaction["type"] == "expense"
    assert transaction["recurring_rule_id"] == rule["id"]


def test_generate_is_idempotent(client, auth_headers):
    headers = auth_headers("a@example.com")
    create_rule(client, headers)
    url = "/recurring-rules/generate?year=2026&month=12"

    first = client.post(url, headers=headers).json()
    second = client.post(url, headers=headers).json()

    assert first["created"] == 1
    assert second["created"] == 0
    assert len(transactions(client, headers)) == 1


def test_generate_respects_period_and_active_flag(client, auth_headers):
    headers = auth_headers("a@example.com")
    create_rule(client, headers, start_date="2026-03-01", end_date="2026-05-31")
    create_rule(client, headers, description="Pausada", active=False)

    def generate(month):
        url = f"/recurring-rules/generate?year=2026&month={month}"
        return client.post(url, headers=headers).json()["created"]

    assert generate(2) == 0  # antes do início
    assert generate(3) == 1
    assert generate(5) == 1
    assert generate(6) == 0  # depois do fim
    assert {t["description"] for t in transactions(client, headers)} == {"Aluguel"}


def test_generate_skips_occurrence_before_start_date(client, auth_headers):
    headers = auth_headers("a@example.com")
    create_rule(client, headers, day_of_month=5, start_date="2026-12-10")

    response = client.post(
        "/recurring-rules/generate?year=2026&month=12", headers=headers
    )

    assert response.json()["created"] == 0


def test_generated_transactions_feed_the_reports(client, auth_headers):
    headers = auth_headers("a@example.com")
    create_rule(client, headers)
    client.post("/recurring-rules/generate?year=2026&month=12", headers=headers)

    summary = client.get(
        "/reports/monthly-summary?year=2026&month=12", headers=headers
    ).json()

    assert summary["expense_cents"] == 150_000


def test_rule_validation(client, auth_headers):
    headers = auth_headers("a@example.com")
    base = rule_payload(client, headers)

    def status_of(**overrides):
        body = {**base, **overrides}
        return client.post("/recurring-rules", json=body, headers=headers).status_code

    assert status_of(day_of_month=0) == 422
    assert status_of(day_of_month=32) == 422
    assert status_of(amount_cents=0) == 422
    assert status_of(end_date="2025-12-31") == 422
    assert status_of(type="income") == 422  # categoria é de despesa


def test_update_and_delete_rule_keeps_generated_transactions(client, auth_headers):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers)
    client.post("/recurring-rules/generate?year=2026&month=12", headers=headers)
    url = f"/recurring-rules/{rule['id']}"
    body = {k: v for k, v in rule.items() if k != "id"}

    updated = client.put(url, json={**body, "amount_cents": 160_000}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["amount_cents"] == 160_000

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get("/recurring-rules", headers=headers).json() == []
    [transaction] = transactions(client, headers)
    assert transaction["recurring_rule_id"] is None


def test_cannot_delete_account_or_category_used_by_a_rule(client, auth_headers):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers)

    account = client.delete(f"/accounts/{rule['account_id']}", headers=headers)
    category = client.delete(f"/categories/{rule['category_id']}", headers=headers)

    assert account.status_code == 409
    assert category.status_code == 409


def test_rules_are_isolated_between_users(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    rule = create_rule(client, headers_a)
    url = f"/recurring-rules/{rule['id']}"
    body = {k: v for k, v in rule.items() if k != "id"}

    assert client.get("/recurring-rules", headers=headers_b).json() == []
    assert client.put(url, json=body, headers=headers_b).status_code == 404
    assert client.delete(url, headers=headers_b).status_code == 404
    # B não consegue criar regra usando a conta/categoria de A
    assert client.post("/recurring-rules", json=body, headers=headers_b).status_code == 404

    created = client.post(
        "/recurring-rules/generate?year=2026&month=12", headers=headers_b
    ).json()["created"]
    assert created == 0
    assert transactions(client, headers_b) == []
    assert len(client.get("/recurring-rules", headers=headers_a).json()) == 1


def test_recurring_endpoints_require_authentication(client):
    assert client.get("/recurring-rules").status_code == 401
    assert client.post("/recurring-rules/generate").status_code == 401


def test_edit_rule_changes_future_generation_only_by_default(client, auth_headers):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers)
    client.post("/recurring-rules/generate?year=2026&month=11", headers=headers)
    categories = {c["name"]: c["id"] for c in client.get("/categories", headers=headers).json()}
    body = {k: v for k, v in rule.items() if k != "id"}

    edited = client.put(
        f"/recurring-rules/{rule['id']}",
        json={**body, "description": "Aluguel apto", "category_id": categories["Lazer"]},
        headers=headers,
    )
    assert edited.status_code == 200
    assert edited.json()["description"] == "Aluguel apto"

    client.post("/recurring-rules/generate?year=2026&month=12", headers=headers)
    by_date = {t["date"]: t for t in transactions(client, headers)}
    # novembro (gerado antes) não muda; dezembro já sai com os dados novos
    assert by_date["2026-11-05"]["description"] == "Aluguel"
    assert by_date["2026-11-05"]["category_id"] == categories["Moradia"]
    assert by_date["2026-12-05"]["description"] == "Aluguel apto"
    assert by_date["2026-12-05"]["category_id"] == categories["Lazer"]


def test_edit_rule_can_update_already_generated_classification(client, auth_headers):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers)
    client.post("/recurring-rules/generate?year=2026&month=11", headers=headers)
    client.post("/recurring-rules/generate?year=2026&month=12", headers=headers)
    categories = {c["name"]: c["id"] for c in client.get("/categories", headers=headers).json()}
    other_account = client.post("/accounts", json={"name": "Outra"}, headers=headers).json()["id"]
    body = {k: v for k, v in rule.items() if k != "id"}

    response = client.put(
        f"/recurring-rules/{rule['id']}?apply_to_existing=true",
        json={
            **body,
            "description": "Aluguel apto",
            "category_id": categories["Lazer"],
            "account_id": other_account,
            "amount_cents": 180_000,
        },
        headers=headers,
    )

    assert response.status_code == 200
    generated = transactions(client, headers)
    assert len(generated) == 2
    for transaction in generated:
        assert transaction["description"] == "Aluguel apto"
        assert transaction["category_id"] == categories["Lazer"]
        assert transaction["account_id"] == other_account
        assert transaction["amount_cents"] == 150_000  # valor antigo preservado no histórico


def test_edit_rule_does_not_touch_other_transactions(client, auth_headers):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers)
    categories = {c["name"]: c["id"] for c in client.get("/categories", headers=headers).json()}
    manual = client.post(
        "/transactions",
        json={
            "amount_cents": 999,
            "date": "2026-12-01",
            "type": "expense",
            "description": "Avulso",
            "account_id": rule["account_id"],
            "category_id": categories["Moradia"],
        },
        headers=headers,
    ).json()
    body = {k: v for k, v in rule.items() if k != "id"}

    client.put(
        f"/recurring-rules/{rule['id']}?apply_to_existing=true",
        json={**body, "category_id": categories["Lazer"]},
        headers=headers,
    )

    untouched = next(t for t in transactions(client, headers) if t["id"] == manual["id"])
    assert untouched["category_id"] == categories["Moradia"]


def test_edit_rule_rejects_type_change(client, auth_headers):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers)
    salary = next(
        c["id"] for c in client.get("/categories", headers=headers).json() if c["type"] == "income"
    )
    body = {k: v for k, v in rule.items() if k != "id"}

    response = client.put(
        f"/recurring-rules/{rule['id']}",
        json={**body, "type": "income", "category_id": salary},
        headers=headers,
    )

    assert response.status_code == 422


# --- vencimentos futuros ---------------------------------------------------

import pytest

from app.dependencies import get_today
from app.main import app as fastapi_app


@pytest.fixture
def today_is():
    """Fixa a data de "hoje" vista pela API."""

    def _set(day: dt.date):
        fastapi_app.dependency_overrides[get_today] = lambda: day

    yield _set
    fastapi_app.dependency_overrides.pop(get_today, None)


def test_future_occurrence_is_not_generated_before_its_date(client, auth_headers, today_is):
    # O caso real: internet todo dia 23, começando em 23/12, e hoje é 07/12.
    headers = auth_headers("a@example.com")
    create_rule(client, headers, description="Internet", day_of_month=23, start_date="2026-12-23")

    today_is(dt.date(2026, 12, 7))
    early = client.post("/recurring-rules/generate", headers=headers).json()
    assert early == {"year": 2026, "month": 12, "created": 0}
    assert transactions(client, headers) == []
    balance = client.get("/reports/balance", headers=headers).json()
    assert balance["total_balance_cents"] == 0  # nada saiu do saldo ainda

    today_is(dt.date(2026, 12, 23))
    on_time = client.post("/recurring-rules/generate", headers=headers).json()
    assert on_time["created"] == 1
    [transaction] = transactions(client, headers)
    assert transaction["date"] == "2026-12-23"


def test_upcoming_lists_what_is_still_due_this_month(client, auth_headers, today_is):
    headers = auth_headers("a@example.com")
    create_rule(client, headers, description="Aluguel", day_of_month=5, start_date="2026-11-01")
    create_rule(client, headers, description="Internet", day_of_month=23, start_date="2026-12-23")
    create_rule(client, headers, description="Pausada", day_of_month=20, active=False)
    today_is(dt.date(2026, 12, 7))
    client.post("/recurring-rules/generate", headers=headers)  # lança o aluguel do dia 5

    upcoming = client.get("/recurring-rules/upcoming", headers=headers).json()

    assert [(u["description"], u["date"], u["amount_cents"]) for u in upcoming] == [
        ("Internet", "2026-12-23", 150_000)
    ]
    # O aluguel (já lançado) e a regra pausada não aparecem como "a vencer".


def test_upcoming_for_past_and_future_months(client, auth_headers, today_is):
    headers = auth_headers("a@example.com")
    create_rule(client, headers, description="Aluguel", day_of_month=5, start_date="2026-01-01")
    today_is(dt.date(2026, 12, 7))

    past = client.get("/recurring-rules/upcoming?year=2026&month=11", headers=headers).json()
    future = client.get("/recurring-rules/upcoming?year=2027&month=1", headers=headers).json()

    assert past == []  # mês que já passou não tem nada "a vencer"
    assert [u["date"] for u in future] == ["2027-01-05"]


def test_generate_for_a_future_month_creates_nothing(client, auth_headers, today_is):
    headers = auth_headers("a@example.com")
    create_rule(client, headers, day_of_month=5, start_date="2026-01-01")
    today_is(dt.date(2026, 12, 7))

    result = client.post("/recurring-rules/generate?year=2027&month=1", headers=headers).json()

    assert result["created"] == 0
    assert transactions(client, headers) == []


def test_upcoming_is_isolated_and_requires_auth(client, auth_headers, today_is):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    create_rule(client, headers_a, day_of_month=23, start_date="2026-12-01")
    today_is(dt.date(2026, 12, 7))

    assert client.get("/recurring-rules/upcoming", headers=headers_b).json() == []
    assert client.get("/recurring-rules/upcoming").status_code == 401


def test_concurrent_generation_does_not_fail_or_duplicate(client, auth_headers, today_is, monkeypatch):
    """Simula outra requisição lançando a mesma ocorrência no meio desta."""
    import app.services.recurring as recurring
    from app.models import Transaction

    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers, description="Aluguel", day_of_month=5, start_date="2026-11-01")
    today_is(dt.date(2026, 12, 7))

    original = recurring.pending_occurrences
    calls = {"n": 0}

    def racing(db, user_id, year, month):
        pending = original(db, user_id, year, month)
        calls["n"] += 1
        if calls["n"] == 1:
            # "Outra aba" grava a mesma ocorrência e confirma antes desta.
            db.add(
                Transaction(
                    amount_cents=rule["amount_cents"],
                    date=dt.date(2026, 12, 5),
                    type="expense",
                    description="Aluguel",
                    account_id=rule["account_id"],
                    category_id=rule["category_id"],
                    user_id=user_id,
                    recurring_rule_id=rule["id"],
                )
            )
            db.commit()
        return pending

    monkeypatch.setattr(recurring, "pending_occurrences", racing)

    response = client.post("/recurring-rules/generate", headers=headers)

    assert response.status_code == 200
    assert response.json()["created"] == 0  # a outra "aba" já tinha lançado
    assert [t["date"] for t in transactions(client, headers)] == ["2026-12-05"]


def test_deleted_generated_transaction_is_not_recreated(client, auth_headers, today_is):
    headers = auth_headers("a@example.com")
    create_rule(client, headers, description="Internet", day_of_month=5, start_date="2026-12-01")
    today_is(dt.date(2026, 12, 10))
    client.post("/recurring-rules/generate", headers=headers)
    [transaction] = transactions(client, headers)

    assert client.delete(f"/transactions/{transaction['id']}", headers=headers).status_code == 204

    again = client.post("/recurring-rules/generate", headers=headers).json()
    assert again["created"] == 0
    assert transactions(client, headers) == []
    # Nem como "a vencer": a ocorrência foi dispensada.
    assert client.get("/recurring-rules/upcoming", headers=headers).json() == []


def test_bulk_delete_also_skips_recurring_occurrences(client, auth_headers, today_is):
    headers = auth_headers("a@example.com")
    create_rule(client, headers, description="Internet", day_of_month=5, start_date="2026-12-01")
    today_is(dt.date(2026, 12, 10))
    client.post("/recurring-rules/generate", headers=headers)
    ids = [t["id"] for t in transactions(client, headers)]

    client.post("/transactions/bulk-delete", json={"ids": ids}, headers=headers)

    assert client.post("/recurring-rules/generate", headers=headers).json()["created"] == 0


def test_skip_only_affects_that_month_and_deleting_the_rule_cleans_up(client, auth_headers, today_is):
    headers = auth_headers("a@example.com")
    rule = create_rule(client, headers, description="Internet", day_of_month=5, start_date="2026-11-01")
    today_is(dt.date(2026, 11, 10))
    client.post("/recurring-rules/generate?year=2026&month=11", headers=headers)
    [november] = transactions(client, headers)
    client.delete(f"/transactions/{november['id']}", headers=headers)

    # Dezembro continua sendo gerado normalmente.
    today_is(dt.date(2026, 12, 10))
    assert client.post("/recurring-rules/generate", headers=headers).json()["created"] == 1

    # Excluir a regra não deixa lixo nem quebra por chave estrangeira.
    assert client.delete(f"/recurring-rules/{rule['id']}", headers=headers).status_code == 204


def test_deleting_a_manual_transaction_records_no_skip(client, auth_headers):
    headers = auth_headers("a@example.com")
    account = client.post("/accounts", json={"name": "CC"}, headers=headers).json()
    category = client.get("/categories", headers=headers).json()[0]
    created = client.post(
        "/transactions",
        json={"amount_cents": 1000, "date": "2026-12-01", "type": category["type"],
              "account_id": account["id"], "category_id": category["id"]},
        headers=headers,
    ).json()
    assert client.delete(f"/transactions/{created['id']}", headers=headers).status_code == 204
