import datetime as dt

import pytest

from app.models.enums import TransactionType
from app.services.importer import (
    FORMAT_ACCOUNT,
    FORMAT_CARD,
    FORMAT_GENERIC,
    ImportFormatError,
    parse_amount,
    parse_date,
    parse_statement,
)

# Dados fictícios, no formato exportado pelo app do Nubank.
CARD_CSV = """date,title,amount
2026-11-03,Padaria Pão Quente,12.50
2026-11-05,Uber *Trip,23.90
2026-11-05,Uber *Trip,23.90
2026-11-10,Estorno - Loja X,-40.00
2026-11-12,Pagamento recebido,-1500.00
2026-11-15,Netflix.Com,55.90
"""

ACCOUNT_CSV = """Data,Valor,Identificador,Descrição
01/11/2026,5200.00,aaaa-1111,Transferência recebida pelo Pix - EMPRESA LTDA
02/11/2026,-1500.00,bbbb-2222,Pagamento de fatura
03/11/2026,-89.90,cccc-3333,Compra no débito - MERCADO BOM
04/11/2026,-300.00,dddd-4444,Aplicação RDB
"""


# --- leitura de valores e datas -------------------------------------------


@pytest.mark.parametrize(
    ("raw", "cents"),
    [
        ("12.50", 1250),
        ("-1500.00", -150000),
        ("1.234,56", 123456),
        ("-1.234,56", -123456),
        ("1,234.56", 123456),
        ("10,5", 1050),
        ("R$ 0,99", 99),
        ("0.1", 10),
        ("19.99", 1999),
        ("(50,00)", -5000),
        ("1.005", 101),  # 1,005 arredonda meio para cima: 101 centavos
    ],
)
def test_parse_amount_is_exact(raw, cents):
    assert parse_amount(raw) == cents


def test_parse_amount_rejects_garbage():
    with pytest.raises(ValueError):
        parse_amount("abc")
    with pytest.raises(ValueError):
        parse_amount("")


def test_parse_date_accepts_iso_and_brazilian():
    assert parse_date("2026-11-03") == dt.date(2026, 11, 3)
    assert parse_date("03/11/2026") == dt.date(2026, 11, 3)
    with pytest.raises(ValueError):
        parse_date("11/31/2026")


# --- formatos --------------------------------------------------------------


def test_card_statement_signs_and_payment():
    result = parse_statement(CARD_CSV.encode())

    assert result.format == FORMAT_CARD
    assert result.errors == []
    by_description = {}
    for row in result.rows:
        by_description.setdefault(row.description, []).append(row)

    padaria = by_description["Padaria Pão Quente"][0]
    assert (padaria.amount_cents, padaria.type) == (1250, TransactionType.EXPENSE)
    estorno = by_description["Estorno - Loja X"][0]
    assert (estorno.amount_cents, estorno.type) == (4000, TransactionType.INCOME)
    assert estorno.skip_reason is None
    pagamento = by_description["Pagamento recebido"][0]
    assert pagamento.skip_reason is not None


# Formato observado numa fatura real (valores fictícios): vírgula decimal,
# campos entre aspas e sinal separado por espaço no pagamento.
CARD_CSV_BR = '''date,title,amount
2026-11-02,Mercado Exemplo,"99,90"
2026-11-03,Loja Exemplo - Parcela 2/3,"1.234,56"
2026-11-04,Pagamento recebido,"- 2.000,00"
2026-11-05,Cafe Exemplo,"5,00"
'''


def test_card_statement_with_brazilian_number_format():
    result = parse_statement(CARD_CSV_BR.encode())

    assert result.format == FORMAT_CARD
    assert result.errors == []
    assert [(r.amount_cents, r.type, r.skip_reason is not None) for r in result.rows] == [
        (9990, TransactionType.EXPENSE, False),
        (123456, TransactionType.EXPENSE, False),
        (200000, TransactionType.INCOME, True),
        (500, TransactionType.EXPENSE, False),
    ]


def test_identical_lines_are_two_transactions_with_stable_ids():
    first = parse_statement(CARD_CSV.encode())
    again = parse_statement(CARD_CSV.encode())

    uber = [row for row in first.rows if row.description == "Uber *Trip"]
    assert len(uber) == 2
    assert uber[0].external_id != uber[1].external_id
    assert [r.external_id for r in first.rows] == [r.external_id for r in again.rows]


def test_account_statement_uses_identifier_and_skips_transfers():
    result = parse_statement(ACCOUNT_CSV.encode())

    assert result.format == FORMAT_ACCOUNT
    rows = {row.external_id: row for row in result.rows}
    salary = rows["nubank_account:aaaa-1111"]
    assert (salary.type, salary.amount_cents, salary.skip_reason) == (
        TransactionType.INCOME,
        520000,
        None,
    )
    assert rows["nubank_account:bbbb-2222"].skip_reason is not None  # fatura
    assert rows["nubank_account:dddd-4444"].skip_reason is not None  # investimento
    market = rows["nubank_account:cccc-3333"]
    assert (market.type, market.amount_cents) == (TransactionType.EXPENSE, 8990)


def test_generic_csv_with_semicolon_and_latin1():
    content = "Data;Histórico;Valor\n05/11/2026;Farmácia;-35,40\n06/11/2026;Pix recebido;100,00\n"
    result = parse_statement(content.encode("latin-1"))

    assert result.format == FORMAT_GENERIC
    assert [(r.description, r.type, r.amount_cents) for r in result.rows] == [
        ("Farmácia", TransactionType.EXPENSE, 3540),
        ("Pix recebido", TransactionType.INCOME, 10000),
    ]


def test_bad_lines_are_reported_without_stopping_the_import():
    content = "date,title,amount\n2026-11-01,Ok,10.00\nnão é data,X,5\n2026-11-02,Zero,0\n"
    result = parse_statement(content.encode())

    assert len(result.rows) == 1
    assert [e.line for e in result.errors] == [3, 4]


def test_unknown_or_empty_file_is_rejected():
    with pytest.raises(ImportFormatError):
        parse_statement(b"nome,idade\nana,30\n")
    with pytest.raises(ImportFormatError):
        parse_statement(b"")


# --- API: prévia e confirmação ----------------------------------------------


def setup(client, headers):
    account = client.post("/accounts", json={"name": "Cartão Nubank"}, headers=headers).json()
    categories = {c["name"]: c for c in client.get("/categories", headers=headers).json()}
    return account["id"], categories


def preview(client, headers, account_id, content=CARD_CSV):
    return client.post(
        "/imports/preview",
        data={"account_id": str(account_id)},
        files={"file": ("fatura.csv", content.encode(), "text/csv")},
        headers=headers,
    )


def commit_selected(client, headers, account_id, rows, categories):
    payload_rows = [
        {
            "date": row["date"],
            "description": row["description"],
            "amount_cents": row["amount_cents"],
            "type": row["type"],
            "category_id": row["suggested_category_id"]
            or categories["Alimentação" if row["type"] == "expense" else "Salário"]["id"],
            "external_id": row["external_id"],
        }
        for row in rows
        if row["selected"]
    ]
    return client.post(
        "/imports/commit",
        json={"account_id": account_id, "rows": payload_rows},
        headers=headers,
    )


def test_preview_then_commit_then_reimport_is_idempotent(client, auth_headers):
    headers = auth_headers("a@example.com")
    account_id, categories = setup(client, headers)

    first = preview(client, headers, account_id).json()
    selected = [row for row in first["rows"] if row["selected"]]
    assert len(selected) == 5  # tudo menos o pagamento da fatura

    result = commit_selected(client, headers, account_id, first["rows"], categories)
    assert result.status_code == 201
    assert result.json() == {"created": 5, "skipped_duplicates": 0}

    again = preview(client, headers, account_id).json()
    assert all(row["duplicate"] for row in again["rows"] if row["skip_reason"] is None)
    assert not any(row["selected"] for row in again["rows"])

    # Mesmo enviando de novo as mesmas linhas, nada é duplicado.
    repeat = commit_selected(
        client, headers, account_id, [{**r, "selected": True} for r in first["rows"][:2]], categories
    )
    assert repeat.json() == {"created": 0, "skipped_duplicates": 2}
    assert len(client.get("/transactions", headers=headers).json()) == 5


def test_imported_values_feed_reports(client, auth_headers):
    headers = auth_headers("a@example.com")
    account_id, categories = setup(client, headers)
    rows = preview(client, headers, account_id).json()["rows"]
    commit_selected(client, headers, account_id, rows, categories)

    summary = client.get("/reports/monthly-summary?year=2026&month=11", headers=headers).json()

    # despesas: 12,50 + 23,90 + 23,90 + 55,90 ; receita: estorno de 40,00
    assert summary["expense_cents"] == 11_620
    assert summary["income_cents"] == 4_000


def test_preview_suggests_category_from_history(client, auth_headers):
    headers = auth_headers("a@example.com")
    account_id, categories = setup(client, headers)
    client.post(
        "/transactions",
        json={
            "amount_cents": 5590,
            "date": "2026-10-15",
            "type": "expense",
            "description": "NETFLIX.COM",
            "account_id": account_id,
            "category_id": categories["Lazer"]["id"],
        },
        headers=headers,
    )

    rows = preview(client, headers, account_id).json()["rows"]

    netflix = next(row for row in rows if row["description"] == "Netflix.Com")
    assert netflix["suggested_category_id"] == categories["Lazer"]["id"]


def test_commit_validates_category_type(client, auth_headers):
    headers = auth_headers("a@example.com")
    account_id, categories = setup(client, headers)

    response = client.post(
        "/imports/commit",
        json={
            "account_id": account_id,
            "rows": [
                {
                    "date": "2026-11-03",
                    "description": "Padaria",
                    "amount_cents": 1250,
                    "type": "expense",
                    "category_id": categories["Salário"]["id"],
                    "external_id": "x:1",
                }
            ],
        },
        headers=headers,
    )

    assert response.status_code == 422


def test_preview_rejects_unknown_format(client, auth_headers):
    headers = auth_headers("a@example.com")
    account_id, _ = setup(client, headers)

    response = preview(client, headers, account_id, content="nome,idade\nana,30\n")

    assert response.status_code == 422
    assert "formato" in response.json()["detail"]


def test_import_is_isolated_between_users(client, auth_headers):
    headers_a = auth_headers("a@example.com")
    headers_b = auth_headers("b@example.com")
    account_a, _ = setup(client, headers_a)
    _, categories_b = setup(client, headers_b)

    assert preview(client, headers_b, account_a).status_code == 404
    response = client.post(
        "/imports/commit",
        json={
            "account_id": account_a,
            "rows": [
                {
                    "date": "2026-11-03",
                    "description": "Invasão",
                    "amount_cents": 100,
                    "type": "expense",
                    "category_id": categories_b["Lazer"]["id"],
                    "external_id": "x:1",
                }
            ],
        },
        headers=headers_b,
    )
    assert response.status_code == 404
    assert client.get("/transactions", headers=headers_a).json() == []


def test_import_requires_authentication(client):
    assert client.post("/imports/commit", json={}).status_code == 401
