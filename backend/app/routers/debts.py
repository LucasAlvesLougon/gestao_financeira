from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Debt, Transaction, User
from app.models.enums import TransactionType
from app.routers.accounts import get_owned_account
from app.routers.categories import get_owned_category
from app.schemas.debt import DebtCreate, DebtPaymentCreate, DebtRead
from app.schemas.transaction import TransactionRead
from app.services.debts import debt_category, summarize_many

router = APIRouter(prefix="/debts", tags=["debts"])


def get_owned_debt(db: Session, debt_id: int, user: User) -> Debt:
    debt = db.scalar(select(Debt).where(Debt.id == debt_id, Debt.user_id == user.id))
    if debt is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Dívida não encontrada")
    return debt


def read_one(db: Session, debt: Debt, user: User) -> DebtRead:
    return summarize_many(db, user.id, [debt])[0]


@router.get("", response_model=list[DebtRead])
def list_debts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    debts = db.scalars(
        select(Debt).where(Debt.user_id == user.id).order_by(Debt.start_date, Debt.id)
    ).all()
    return summarize_many(db, user.id, list(debts))


@router.post("", response_model=DebtRead, status_code=status.HTTP_201_CREATED)
def create_debt(
    data: DebtCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    debt = Debt(**data.model_dump(), user_id=user.id)
    db.add(debt)
    db.commit()
    db.refresh(debt)
    return read_one(db, debt, user)


@router.get("/{debt_id}", response_model=DebtRead)
def get_debt(debt_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return read_one(db, get_owned_debt(db, debt_id, user), user)


@router.put("/{debt_id}", response_model=DebtRead)
def update_debt(
    debt_id: int,
    data: DebtCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    debt = get_owned_debt(db, debt_id, user)
    for field, value in data.model_dump().items():
        setattr(debt, field, value)
    db.commit()
    db.refresh(debt)
    return read_one(db, debt, user)


@router.delete("/{debt_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_debt(debt_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    debt = get_owned_debt(db, debt_id, user)
    # Os pagamentos aconteceram de verdade: continuam no extrato, só sem o vínculo.
    db.execute(
        update(Transaction).where(Transaction.debt_id == debt.id).values(debt_id=None)
    )
    db.delete(debt)
    db.commit()


@router.get("/{debt_id}/payments", response_model=list[TransactionRead])
def list_payments(
    debt_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    debt = get_owned_debt(db, debt_id, user)
    return db.scalars(
        select(Transaction)
        .where(Transaction.debt_id == debt.id, Transaction.user_id == user.id)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
    ).all()


@router.post(
    "/{debt_id}/payments",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
)
def add_payment(
    debt_id: int,
    data: DebtPaymentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Registra um pagamento: vira uma despesa no extrato, ligada à dívida."""
    debt = get_owned_debt(db, debt_id, user)
    account = get_owned_account(db, data.account_id, user)
    if data.category_id is None:
        category = debt_category(db, user.id)
    else:
        category = get_owned_category(db, data.category_id, user)
        if category.type != TransactionType.EXPENSE:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                "O pagamento de uma dívida precisa de uma categoria de despesa",
            )

    transaction = Transaction(
        amount_cents=data.amount_cents,
        date=data.date,
        type=TransactionType.EXPENSE,
        description=(data.description or "").strip() or f"Pagamento: {debt.name}",
        account_id=account.id,
        category_id=category.id,
        user_id=user.id,
        debt_id=debt.id,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction
