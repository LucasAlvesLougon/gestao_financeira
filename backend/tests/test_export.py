import csv
import io

from app.services.export import format_cents, sanitize_cell


def parse(response):
    text = response.content.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text), delimiter=";"))


def make_transaction(client, headers, account, category, type_, cents, date, description=None):
    response = client.post(
        "/transactions",
        json={
            "amount_cents": cents,
            "date": date,
            "type": type_,
            "description": description,
            "account_id": account,
            "category_id": category,
        },
        headers=headers,
    )
    assert response.status_code == 201


def seed(client, headers):
    account = client.post("/accounts", json={"name": "Conta Corrente"}, headers=headers)
    account_id = account.json()["id"]
    categories = {c["name"]: c["id"] for c in client.get("/categories", headers=headers).json()}
    make_transaction(client, headers, account_id, categories["Salário"], "income", 500_000, "2026-12-01", "Salário de dezembro")
    make_transaction(client, headers, account_id, categories["Alimentação"], "expense", 12_050, "2026-12-03", "Mercado; padaria")
    make_transaction(client, headers, account_id, categories["Lazer"], "expense", 99, "2026-11-30")
    return account_id, categories


def test_format_cents_uses_integer_math():
    assert format_cents(0) == "0,00"
    assert format_cents(5) == "0,05"
    assert format_cents(1050) == "10,50"
    assert format_cents(-12_050) == "-120,50"
    assert format_cents(123_456_789) == "1234567,89"


def test_sanitize_cell_neutralizes_formulas():
    for dangerous in ["=1+1", "+1", "-1", "@SUM(A1)", '=HYPERLINK("http://x")']:
        assert sanitize_cell(dangerous).startswith("'")
    assert sanitize_cell("Mercado") == "Mercado"
    assert sanitize_cell("") == ""


def test_export_returns_signed_rows_in_chronological_order(client, auth_headers):
    headers = auth_headers("a@example.com")
    seed(client, headers)

    response = client.get("/export/transactions.csv", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'attachment; filename="extrato.csv"' in response.headers["content-disposition"]
    assert response.content.startswith(b"\xef\xbb\xbf")  # BOM do UTF-8
    assert parse(response) == [
        ["Data", "Tipo", "Categoria", "Conta", "Descrição", "Valor (R$)"],
        ["30/11/2026", "Despesa", "Lazer", "Conta Corrente", "", "-0,99"],
        ["01/12/2026", "Receita", "Salário", "Conta Corrente", "Salário de dezembro", "5000,00"],
        ["03/12/2026", "Despesa", "Alimentação", "Conta Corrente", "Mercado; padaria", "-120,50"],
    ]


def test_export_filters_by_period(client, auth_headers):
    headers = auth_headers("a@example.com")
    seed(client, headers)

    response = client.get(
        "/export/transactions.csv?start=2026-12-01&end=2026-12-31", headers=headers
    )

    rows = parse(response)
    assert [row[0] for row in rows[1:]] == ["01/12/2026", "03/12/2026"]
    assert "2026-12-01" in response.headers["content-disposition"]


def test_export_rejects_inverted_period(client, auth_headers):
    headers = auth_headers("a@example.com")

    response = client.get(
        "/export/transactions.csv?start=2026-12-31&end=2026-12-01", headers=headers
    )

    assert response.status_code == 422


def test_export_neutralizes_formula_injection(client, auth_headers):
    headers = auth_headers("a@example.com")
    account_id, categories = seed(client, headers)
    make_transaction(
        client, headers, account_id, categories["Lazer"], "expense", 100,
        "2026-12-10", '=HYPERLINK("http://evil.example","clique")',
    )

    rows = parse(client.get("/export/transactions.csv", headers=headers))

    descriptions = [row[4] for row in rows[1:]]
    assert any(d.startswith("'=HYPERLINK") for d in descriptions)
    assert not any(d.startswith("=") for d in descriptions)


def test_export_only_contains_own_data(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    seed(client, headers_a)

    rows_b = parse(client.get("/export/transactions.csv", headers=headers_b))
    rows_a = parse(client.get("/export/transactions.csv", headers=headers_a))

    assert rows_b == [["Data", "Tipo", "Categoria", "Conta", "Descrição", "Valor (R$)"]]
    assert len(rows_a) == 4


def test_export_requires_authentication(client):
    assert client.get("/export/transactions.csv").status_code == 401
