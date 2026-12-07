import csv
import datetime as dt
import io
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, Category, Transaction
from app.models.enums import TransactionType

CSV_HEADER = ["Data", "Tipo", "Categoria", "Conta", "Descrição", "Valor (R$)"]
TYPE_LABELS = {TransactionType.INCOME: "Receita", TransactionType.EXPENSE: "Despesa"}
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def format_cents(cents: int) -> str:
    """Centavos para texto pt-BR (ex.: -1050 -> '-10,50'), sem usar float."""
    sign = "-" if cents < 0 else ""
    reais, centavos = divmod(abs(cents), 100)
    return f"{sign}{reais},{centavos:02d}"


def sanitize_cell(value: str) -> str:
    """Impede que planilhas interpretem texto do usuário como fórmula."""
    if value.startswith(FORMULA_PREFIXES):
        return "'" + value
    return value


def statement_rows(
    db: Session, user_id: int, start: dt.date | None, end: dt.date | None
) -> list[list[str]]:
    query = (
        select(Transaction, Category.name, Account.name)
        .join(Category, Transaction.category_id == Category.id)
        .join(Account, Transaction.account_id == Account.id)
        .where(Transaction.user_id == user_id)
    )
    if start:
        query = query.where(Transaction.date >= start)
    if end:
        query = query.where(Transaction.date <= end)
    query = query.order_by(Transaction.date, Transaction.id)

    rows = []
    for transaction, category_name, account_name in db.execute(query).all():
        signed = (
            transaction.amount_cents
            if transaction.type == TransactionType.INCOME
            else -transaction.amount_cents
        )
        rows.append(
            [
                transaction.date.strftime("%d/%m/%Y"),
                TYPE_LABELS[transaction.type],
                sanitize_cell(category_name),
                sanitize_cell(account_name),
                sanitize_cell(transaction.description or ""),
                format_cents(signed),
            ]
        )
    return rows


def stream_csv(rows: list[list[str]]) -> Iterator[str]:
    """Gera o CSV aos poucos: BOM, cabeçalho e uma linha por vez."""
    yield "﻿"  # BOM: o Excel reconhece UTF-8 e mostra os acentos corretamente
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    for row in [CSV_HEADER, *rows]:
        writer.writerow(row)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
