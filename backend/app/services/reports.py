import calendar
import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Account, Category, Transaction
from app.models.enums import TransactionType
from app.schemas.report import (
    AccountBalance,
    BalanceReport,
    CategoryExpense,
    MonthlySummary,
)


def month_range(year: int, month: int) -> tuple[dt.date, dt.date]:
    last_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, 1), dt.date(year, month, last_day)


def signed_total(income_cents: int, expense_cents: int) -> int:
    return income_cents - expense_cents


def balance_report(db: Session, user_id: int) -> BalanceReport:
    accounts = db.scalars(
        select(Account).where(Account.user_id == user_id).order_by(Account.name)
    ).all()

    rows = db.execute(
        select(
            Transaction.account_id,
            Transaction.type,
            func.coalesce(func.sum(Transaction.amount_cents), 0),
        )
        .where(Transaction.user_id == user_id)
        .group_by(Transaction.account_id, Transaction.type)
    ).all()

    movement: dict[int, int] = {}
    for account_id, type_, total in rows:
        sign = 1 if type_ == TransactionType.INCOME else -1
        movement[account_id] = movement.get(account_id, 0) + sign * total

    balances = [
        AccountBalance(
            account_id=account.id,
            name=account.name,
            balance_cents=account.initial_balance_cents + movement.get(account.id, 0),
        )
        for account in accounts
    ]
    return BalanceReport(
        total_balance_cents=sum(item.balance_cents for item in balances),
        accounts=balances,
    )


def monthly_summary(db: Session, user_id: int, year: int, month: int) -> MonthlySummary:
    start, end = month_range(year, month)
    rows = db.execute(
        select(
            Transaction.type,
            func.coalesce(func.sum(Transaction.amount_cents), 0),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .group_by(Transaction.type)
    ).all()

    totals = {type_: total for type_, total in rows}
    income = totals.get(TransactionType.INCOME, 0)
    expense = totals.get(TransactionType.EXPENSE, 0)
    return MonthlySummary(
        year=year,
        month=month,
        income_cents=income,
        expense_cents=expense,
        balance_cents=signed_total(income, expense),
    )


def previous_months(year: int, month: int, count: int) -> list[tuple[int, int]]:
    """Os `count` meses que terminam em (year, month), do mais antigo ao mais novo."""
    last = year * 12 + (month - 1)
    return [
        (index // 12, index % 12 + 1) for index in range(last - count + 1, last + 1)
    ]


def monthly_history(
    db: Session, user_id: int, year: int, month: int, months: int
) -> list[MonthlySummary]:
    """Receitas, despesas e saldo de cada mês do período, incluindo meses vazios.

    Soma por dia no banco e agrupa os meses em Python: assim a consulta não
    depende de funções de data, que mudam entre SQLite e PostgreSQL.
    """
    periods = previous_months(year, month, months)
    start, _ = month_range(*periods[0])
    _, end = month_range(*periods[-1])

    rows = db.execute(
        select(
            Transaction.date,
            Transaction.type,
            func.sum(Transaction.amount_cents),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .group_by(Transaction.date, Transaction.type)
    ).all()

    totals = {period: {TransactionType.INCOME: 0, TransactionType.EXPENSE: 0} for period in periods}
    for day, type_, amount in rows:
        totals[(day.year, day.month)][type_] += amount

    return [
        MonthlySummary(
            year=y,
            month=m,
            income_cents=totals[(y, m)][TransactionType.INCOME],
            expense_cents=totals[(y, m)][TransactionType.EXPENSE],
            balance_cents=signed_total(
                totals[(y, m)][TransactionType.INCOME],
                totals[(y, m)][TransactionType.EXPENSE],
            ),
        )
        for y, m in periods
    ]


def expenses_by_category(
    db: Session, user_id: int, start: dt.date, end: dt.date
) -> list[CategoryExpense]:
    total = func.sum(Transaction.amount_cents)
    rows = db.execute(
        select(Category.id, Category.name, Category.color, total)
        .join(Transaction, Transaction.category_id == Category.id)
        .where(
            Transaction.user_id == user_id,
            Transaction.type == TransactionType.EXPENSE,
            Transaction.date >= start,
            Transaction.date <= end,
        )
        .group_by(Category.id, Category.name, Category.color)
        .order_by(total.desc(), Category.name)
    ).all()

    return [
        CategoryExpense(category_id=id_, name=name, color=color, total_cents=amount)
        for id_, name, color, amount in rows
    ]
