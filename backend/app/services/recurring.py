import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RecurringRule, Transaction
from app.services.reports import month_range


def occurrence_date(rule: RecurringRule, year: int, month: int) -> dt.date:
    """Data da cobrança no mês; dia 31 em mês curto cai no último dia."""
    _, last_day = month_range(year, month)
    return dt.date(year, month, min(rule.day_of_month, last_day.day))


def generate_for_month(db: Session, user_id: int, year: int, month: int) -> int:
    """Cria as transações que faltam para o mês. Idempotente.

    Retorna quantas transações novas foram criadas.
    """
    first_day, last_day = month_range(year, month)
    rules = db.scalars(
        select(RecurringRule).where(
            RecurringRule.user_id == user_id,
            RecurringRule.active.is_(True),
            RecurringRule.start_date <= last_day,
        )
    ).all()
    if not rules:
        return 0

    existing = set(
        db.execute(
            select(Transaction.recurring_rule_id, Transaction.date).where(
                Transaction.user_id == user_id,
                Transaction.recurring_rule_id.in_([rule.id for rule in rules]),
                Transaction.date >= first_day,
                Transaction.date <= last_day,
            )
        ).all()
    )

    created = 0
    for rule in rules:
        when = occurrence_date(rule, year, month)
        if when < rule.start_date:
            continue
        if rule.end_date is not None and when > rule.end_date:
            continue
        if (rule.id, when) in existing:
            continue
        db.add(
            Transaction(
                amount_cents=rule.amount_cents,
                date=when,
                type=rule.type,
                description=rule.description,
                account_id=rule.account_id,
                category_id=rule.category_id,
                user_id=user_id,
                recurring_rule_id=rule.id,
            )
        )
        created += 1

    db.commit()
    return created
