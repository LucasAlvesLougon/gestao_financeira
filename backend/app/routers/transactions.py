import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Transaction, User
from app.models.enums import TransactionType
from app.routers.accounts import get_owned_account
from app.routers.categories import get_owned_category
from app.schemas.recurring_rule import RecurringRuleCreate
from app.services.recurring import skip_occurrence
from app.schemas.transaction import (
    BulkResult,
    BulkSelection,
    BulkUpdate,
    TransactionCreate,
    TransactionRead,
)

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


def get_owned_transactions(db: Session, ids: list[int], user: User) -> list[Transaction]:
    """Todos os lançamentos pedidos, ou 404 se algum não existir ou for de outro usuário.

    Tudo ou nada: uma operação em lote nunca age só sobre parte da seleção.
    """
    wanted = set(ids)
    found: list[Transaction] = []
    pending = list(wanted)
    for start in range(0, len(pending), 500):
        found.extend(
            db.scalars(
                select(Transaction).where(
                    Transaction.id.in_(pending[start : start + 500]),
                    Transaction.user_id == user.id,
                )
            )
        )
    if len(found) != len(wanted):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transação não encontrada")
    return found


@router.post("/bulk-delete", response_model=BulkResult)
def bulk_delete(
    data: BulkSelection,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transactions = get_owned_transactions(db, data.ids, user)
    for transaction in transactions:
        skip_occurrence(db, transaction)
        db.delete(transaction)
    db.commit()
    return BulkResult(affected=len(transactions))


@router.patch("/bulk", response_model=BulkResult)
def bulk_update(
    data: BulkUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transactions = get_owned_transactions(db, data.ids, user)
    if data.account_id is not None:
        get_owned_account(db, data.account_id, user)
    if data.category_id is not None:
        category = get_owned_category(db, data.category_id, user)
        mismatched = sum(1 for t in transactions if t.type != category.type)
        if mismatched:
            kind = "despesa" if category.type == TransactionType.EXPENSE else "receita"
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"A categoria '{category.name}' é de {kind}, mas {mismatched} lançamento(s) "
                "selecionado(s) são do outro tipo",
            )

    for transaction in transactions:
        if data.category_id is not None:
            transaction.category_id = data.category_id
        if data.account_id is not None:
            transaction.account_id = data.account_id
    try:
        db.commit()
    except IntegrityError:
        # Lançamento importado indo para uma conta que já tem a mesma linha do extrato.
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Alguns lançamentos importados já existem na conta de destino",
        )
    return BulkResult(affected=len(transactions))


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
    skip_occurrence(db, transaction)
    db.delete(transaction)
    db.commit()
