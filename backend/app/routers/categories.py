from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Category, RecurringRule, Transaction, User
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["categories"])


def get_owned_category(db: Session, category_id: int, user: User) -> Category:
    category = db.scalar(
        select(Category).where(Category.id == category_id, Category.user_id == user.id)
    )
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada")
    return category


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    data: CategoryCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = Category(**data.model_dump(), user_id=user.id)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.get("", response_model=list[CategoryRead])
def list_categories(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = select(Category).where(Category.user_id == user.id).order_by(Category.name)
    return db.scalars(query).all()


@router.get("/{category_id}", response_model=CategoryRead)
def get_category(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return get_owned_category(db, category_id, user)


@router.patch("/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: int,
    data: CategoryUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = get_owned_category(db, category_id, user)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(category, field, value)
    db.commit()
    db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = get_owned_category(db, category_id, user)
    has_transactions = db.scalar(
        select(Transaction.id).where(Transaction.category_id == category.id).limit(1)
    )
    has_rules = db.scalar(
        select(RecurringRule.id)
        .where(RecurringRule.category_id == category.id)
        .limit(1)
    )
    if has_transactions or has_rules:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "A categoria possui transações ou regras recorrentes e não pode ser excluída",
        )
    db.delete(category)
    db.commit()