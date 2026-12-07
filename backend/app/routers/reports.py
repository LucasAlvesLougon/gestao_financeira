import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas.report import BalanceReport, CategoryExpense, MonthlySummary
from app.services import reports

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/balance", response_model=BalanceReport)
def get_balance(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return reports.balance_report(db, user.id)


@router.get("/monthly-summary", response_model=MonthlySummary)
def get_monthly_summary(
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    today = dt.date.today()
    return reports.monthly_summary(
        db, user.id, year or today.year, month or today.month
    )


@router.get("/monthly-history", response_model=list[MonthlySummary])
def get_monthly_history(
    months: int = Query(default=6, ge=1, le=24),
    year: int | None = Query(default=None, ge=2000, le=2100),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Evolução mensal: os `months` meses que terminam em year/month (padrão: mês atual)."""
    today = dt.date.today()
    return reports.monthly_history(
        db, user.id, year or today.year, month or today.month, months
    )


@router.get("/expenses-by-category", response_model=list[CategoryExpense])
def get_expenses_by_category(
    start: dt.date | None = None,
    end: dt.date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if start is None or end is None:
        today = dt.date.today()
        default_start, default_end = reports.month_range(today.year, today.month)
        start, end = start or default_start, end or default_end
    if start > end:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "A data inicial não pode ser maior que a final",
        )
    return reports.expenses_by_category(db, user.id, start, end)
