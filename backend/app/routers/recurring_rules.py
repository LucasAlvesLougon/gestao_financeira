import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, get_today
from app.models import RecurringRule, Transaction, User
from app.routers.transactions import validate_references
from app.schemas.recurring_rule import (
    GenerationResult,
    UpcomingItem,
    RecurringRuleCreate,
    RecurringRuleRead,
)
from app.services.recurring import forget_skips, generate_for_month, upcoming_for_month

router = APIRouter(prefix="/recurring-rules", tags=["recurring-rules"])


def get_owned_rule(db: Session, rule_id: int, user: User) -> RecurringRule:
    rule = db.scalar(
        select(RecurringRule).where(
            RecurringRule.id == rule_id, RecurringRule.user_id == user.id
        )
    )
    if rule is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regra não encontrada")
    return rule


@router.post("", response_model=RecurringRuleRead, status_code=status.HTTP_201_CREATED)
def create_rule(
    data: RecurringRuleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    validate_references(db, data, user)
    rule = RecurringRule(**data.model_dump(), user_id=user.id)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.get("", response_model=list[RecurringRuleRead])
def list_rules(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = select(RecurringRule).where(RecurringRule.user_id == user.id)
    return db.scalars(query.order_by(RecurringRule.day_of_month, RecurringRule.id)).all()


@router.post("/generate", response_model=GenerationResult)
def generate(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    today: dt.date = Depends(get_today),
):
    """Lança as recorrentes do mês que já venceram. Datas futuras ficam para depois."""
    year, month = year or today.year, month or today.month
    created = generate_for_month(db, user.id, year, month, today)
    return GenerationResult(year=year, month=month, created=created)


@router.get("/upcoming", response_model=list[UpcomingItem])
def upcoming(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    today: dt.date = Depends(get_today),
):
    """Recorrentes do mês que ainda vão cair (não entram no saldo)."""
    year, month = year or today.year, month or today.month
    return [
        UpcomingItem(
            rule_id=rule.id,
            description=rule.description,
            type=rule.type,
            amount_cents=rule.amount_cents,
            date=when,
            category_id=rule.category_id,
            account_id=rule.account_id,
        )
        for rule, when in upcoming_for_month(db, user.id, year, month, today)
    ]


@router.put("/{rule_id}", response_model=RecurringRuleRead)
def update_rule(
    rule_id: int,
    data: RecurringRuleCreate,
    apply_to_existing: bool = Query(
        default=False,
        description="Também atualiza descrição, categoria e conta dos lançamentos já gerados",
    ),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rule = get_owned_rule(db, rule_id, user)
    if data.type != rule.type:
        # Trocar despesa por receita deixaria os lançamentos já gerados incoerentes.
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "O tipo de uma recorrente não pode ser alterado. Crie uma nova recorrente.",
        )
    validate_references(db, data, user)
    for field, value in data.model_dump().items():
        setattr(rule, field, value)

    if apply_to_existing:
        # Só a classificação muda no histórico. Valor e data ficam como foram:
        # um aluguel que subiu não pode reescrever o que já foi pago antes.
        db.execute(
            update(Transaction)
            .where(Transaction.recurring_rule_id == rule.id, Transaction.user_id == user.id)
            .values(
                description=data.description,
                category_id=data.category_id,
                account_id=data.account_id,
            )
        )
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rule = get_owned_rule(db, rule_id, user)
    # As transações já geradas continuam no extrato, só perdem o vínculo.
    db.execute(
        update(Transaction)
        .where(Transaction.recurring_rule_id == rule.id)
        .values(recurring_rule_id=None)
    )
    forget_skips(db, rule.id)
    db.delete(rule)
    db.commit()
