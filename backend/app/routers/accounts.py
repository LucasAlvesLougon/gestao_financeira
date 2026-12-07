from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Account, RecurringRule, Transaction, User
from app.schemas.account import AccountCreate, AccountRead, AccountUpdate

router = APIRouter(prefix="/accounts", tags=["accounts"])


def get_owned_account(db: Session, account_id: int, user: User) -> Account:
    account = db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user.id))
    if not account:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conta não encontrada")
    return account


@router.post("", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(data: AccountCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    account = Account(**data.model_dump(), user_id=user.id)
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


@router.get("", response_model=list[AccountRead])
def list_accounts(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.scalars(select(Account).where(Account.user_id == user.id)).all()


@router.get("/{account_id}", response_model=AccountRead)
def get_account(
    account_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return get_owned_account(db, account_id, user)


@router.patch("/{account_id}", response_model=AccountRead)
def update_account(
    account_id: int,
    data: AccountUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    account = get_owned_account(db, account_id, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    account_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    account = get_owned_account(db, account_id, user)
    has_transactions = db.scalar(
        select(Transaction.id).where(Transaction.account_id == account.id).limit(1)
    )
    has_rules = db.scalar(
        select(RecurringRule.id).where(RecurringRule.account_id == account.id).limit(1)
    )
    if has_transactions or has_rules:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A conta possui transações ou regras recorrentes e não pode ser excluída",
        )
    db.delete(account)
    db.commit()