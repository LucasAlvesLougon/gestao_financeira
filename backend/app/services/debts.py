import datetime as dt

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Debt, Transaction
from app.models.enums import TransactionType
from app.schemas.debt import DebtRead

DEBT_CATEGORY_NAME = "Dívidas"
DEBT_CATEGORY_COLOR = "#6D4C41"


def months_left(today: dt.date, target: dt.date) -> int:
    """Meses de pagamento até a data-alvo, contando o mês atual e o do prazo.

    Ex.: hoje em dez/2026 e prazo em mar/2027 -> dez, jan, fev, mar = 4.
    Prazo já vencido -> 0.
    """
    if target < today:
        return 0
    return (target.year * 12 + target.month) - (today.year * 12 + today.month) + 1


def ceil_div(numerator: int, denominator: int) -> int:
    """Divisão inteira arredondada para cima (sem float)."""
    return -(-numerator // denominator)


def summarize(
    debt: Debt,
    paid_with_transactions: int,
    payments_count: int,
    last_payment: dt.date | None,
    today: dt.date,
) -> DebtRead:
    paid = debt.paid_before_cents + paid_with_transactions
    remaining = max(debt.total_cents - paid, 0)
    progress = min(10_000, paid * 10_000 // debt.total_cents)

    left: int | None = None
    suggested: int | None = None
    if debt.target_date is not None:
        left = months_left(today, debt.target_date)
        # Se a parcela deste mês já foi paga, o restante se divide a partir do
        # próximo mês (sem isso, pagar baixaria a sugestão como se faltasse pagar
        # de novo neste mês). No mês do prazo, o próprio mês continua contando.
        paid_this_month = last_payment is not None and (
            (last_payment.year, last_payment.month) == (today.year, today.month)
        )
        if paid_this_month and left > 1:
            left -= 1
        if remaining > 0 and left > 0:
            suggested = ceil_div(remaining, left)

    if remaining == 0:
        status = "paid"
    elif debt.target_date is not None and debt.target_date < today:
        status = "overdue"
    else:
        status = "active"

    return DebtRead(
        id=debt.id,
        name=debt.name,
        creditor=debt.creditor,
        total_cents=debt.total_cents,
        paid_before_cents=debt.paid_before_cents,
        start_date=debt.start_date,
        target_date=debt.target_date,
        paid_cents=paid,
        remaining_cents=remaining,
        progress_bp=progress,
        payments_count=payments_count,
        last_payment_date=last_payment,
        months_left=left,
        suggested_monthly_cents=suggested,
        status=status,
    )


def payment_totals(
    db: Session, user_id: int, debt_ids: list[int]
) -> dict[int, tuple[int, int, dt.date | None]]:
    """debt_id -> (total pago em lançamentos, quantidade, data do último)."""
    if not debt_ids:
        return {}
    rows = db.execute(
        select(
            Transaction.debt_id,
            func.coalesce(func.sum(Transaction.amount_cents), 0),
            func.count(Transaction.id),
            func.max(Transaction.date),
        )
        .where(
            Transaction.user_id == user_id,
            Transaction.debt_id.in_(debt_ids),
            Transaction.type == TransactionType.EXPENSE,
        )
        .group_by(Transaction.debt_id)
    ).all()
    return {debt_id: (total, count, last) for debt_id, total, count, last in rows}


def summarize_many(
    db: Session, user_id: int, debts: list[Debt], today: dt.date | None = None
) -> list[DebtRead]:
    today = today or dt.date.today()
    totals = payment_totals(db, user_id, [debt.id for debt in debts])
    return [summarize(debt, *totals.get(debt.id, (0, 0, None)), today) for debt in debts]


def debt_category(db: Session, user_id: int) -> Category:
    """A categoria de despesa "Dívidas" do usuário, criada na primeira vez."""
    category = db.scalar(
        select(Category).where(
            Category.user_id == user_id,
            Category.name == DEBT_CATEGORY_NAME,
            Category.type == TransactionType.EXPENSE,
        )
    )
    if category is None:
        category = Category(
            name=DEBT_CATEGORY_NAME,
            type=TransactionType.EXPENSE,
            color=DEBT_CATEGORY_COLOR,
            user_id=user_id,
        )
        db.add(category)
        db.flush()
    return category
