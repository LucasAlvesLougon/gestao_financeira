import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Transaction, User
from app.models.enums import TransactionType
from app.routers.accounts import get_owned_account
from app.routers.categories import get_owned_category
from app.schemas.recurring_rule import RecurringRuleCreate
from app.schemas.transaction import TransactionCreate, TransactionRead

router = APIRouter(prefix="/transactions", tags=["transactions"])


def validate_references(
    db: Session, data: TransactionCreate | RecurringRuleCreate, user: User
) -> None:
    get_owned_account(db, data.account_id, user)
    category = get_owned_category(db, data.category_id, user)
    if category.type != data.type:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "O tipo da categoria não corresponde ao da transação",
        )


def get_owned_transaction(db: Session, transaction_id: int, user: User) -> Transaction:
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user.id
        )
    )
    if transaction is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transação não encontrada")
    return transaction


@router.post("", response_model=TransactionRead, status_code=status.HTTP_201_CREATED)
def create_transaction(
    data: TransactionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    validate_references(db, data, user)
    transaction = Transaction(**data.model_dump(), user_id=user.id)
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.get("", response_model=list[TransactionRead])
def list_transactions(
    start: dt.date | None = None,
    end: dt.date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = select(Transaction).where(Transaction.user_id == user.id)
    if start:
        query = query.where(Transaction.date >= start)
    if end:
        query = query.where(Transaction.date <= end)
    query = query.order_by(Transaction.date.desc(), Transaction.id.desc())
    return db.scalars(query).all()


@router.put("/{transaction_id}", response_model=TransactionRead)
def update_transaction(
    transaction_id: int,
    data: TransactionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = get_owned_transaction(db, transaction_id, user)
    validate_references(db, data, user)
    if transaction.debt_id is not None and data.type != TransactionType.EXPENSE:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Este lançamento é o pagamento de uma dívida e precisa continuar como despesa",
        )
    for field, value in data.model_dump().items():
        setattr(transaction, field, value)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = get_owned_transaction(db, transaction_id, user)
    db.delete(transaction)
    db.commit()
