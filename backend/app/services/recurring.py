import datetime as dt

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import RecurringRule, SkippedOccurrence, Transaction
from app.services.reports import month_range


def occurrence_date(rule: RecurringRule, year: int, month: int) -> dt.date:
    """Data da cobrança no mês; dia 31 em mês curto cai no último dia."""
    _, last_day = month_range(year, month)
    return dt.date(year, month, min(rule.day_of_month, last_day.day))


def pending_occurrences(
    db: Session, user_id: int, year: int, month: int
) -> list[tuple[RecurringRule, dt.date]]:
    """Ocorrências do mês que ainda não viraram lançamento (de regras ativas)."""
    first_day, last_day = month_range(year, month)
    rules = db.scalars(
        select(RecurringRule).where(
            RecurringRule.user_id == user_id,
            RecurringRule.active.is_(True),
            RecurringRule.start_date <= last_day,
        )
    ).all()
    if not rules:
        return []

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

    skipped = set(
        db.execute(
            select(SkippedOccurrence.recurring_rule_id, SkippedOccurrence.date).where(
                SkippedOccurrence.user_id == user_id,
                SkippedOccurrence.date >= first_day,
                SkippedOccurrence.date <= last_day,
            )
        ).all()
    )

    pending = []
    for rule in rules:
        when = occurrence_date(rule, year, month)
        if when < rule.start_date:
            continue
        if rule.end_date is not None and when > rule.end_date:
            continue
        if (rule.id, when) in existing or (rule.id, when) in skipped:
            continue
        pending.append((rule, when))
    return sorted(pending, key=lambda item: (item[1], item[0].id))


def skip_occurrence(db: Session, transaction: Transaction) -> None:
    """Chamar antes de excluir um lançamento: se veio de uma regra recorrente,
    a ocorrência é dispensada e não será recriada. Não faz commit."""
    if transaction.recurring_rule_id is None:
        return
    already = db.scalar(
        select(SkippedOccurrence.id).where(
            SkippedOccurrence.recurring_rule_id == transaction.recurring_rule_id,
            SkippedOccurrence.date == transaction.date,
        )
    )
    if already is None:
        db.add(
            SkippedOccurrence(
                recurring_rule_id=transaction.recurring_rule_id,
                date=transaction.date,
                user_id=transaction.user_id,
            )
        )


def forget_skips(db: Session, rule_id: int) -> None:
    """Remove as dispensas de uma regra que está sendo excluída. Não faz commit."""
    db.execute(
        delete(SkippedOccurrence).where(SkippedOccurrence.recurring_rule_id == rule_id)
    )


def generate_for_month(
    db: Session, user_id: int, year: int, month: int, today: dt.date
) -> int:
    """Lança as ocorrências do mês que já venceram (data <= hoje). Idempotente.

    Uma cobrança futura só vira lançamento quando a data chega: assim o saldo
    mostra o que já aconteceu, e o que ainda vai cair aparece como "a vencer".
    Retorna quantas transações novas foram criadas.

    Duas gerações ao mesmo tempo (app aberto em duas abas, ou o StrictMode do
    React em desenvolvimento) disputam as mesmas linhas. A restrição única
    (recurring_rule_id, date) impede a duplicata; aqui o conflito é tratado:
    desfaz, recalcula o que ainda falta e tenta de novo, em vez de virar erro 500.
    """
    for _attempt in range(3):
        created = 0
        for rule, when in pending_occurrences(db, user_id, year, month):
            if when > today:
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
        try:
            db.commit()
            return created
        except IntegrityError:
            db.rollback()
    return 0


def upcoming_for_month(
    db: Session, user_id: int, year: int, month: int, today: dt.date
) -> list[tuple[RecurringRule, dt.date]]:
    """Ocorrências do mês que ainda vão cair (data > hoje). Não entram no saldo."""
    return [
        (rule, when)
        for rule, when in pending_occurrences(db, user_id, year, month)
        if when > today
    ]
