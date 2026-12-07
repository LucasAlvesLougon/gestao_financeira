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
