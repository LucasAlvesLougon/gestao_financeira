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
