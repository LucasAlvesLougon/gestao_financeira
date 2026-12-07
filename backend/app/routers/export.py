import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.services.export import statement_rows, stream_csv

router = APIRouter(prefix="/export", tags=["export"])


@router.get("/transactions.csv")
def export_transactions(
    start: dt.date | None = None,
    end: dt.date | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if start and end and start > end:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "A data inicial não pode ser maior que a final",
        )
    # As linhas são lidas antes de responder: a sessão do banco é fechada
    # assim que a rota termina, então o streaming não pode depender dela.
    rows = statement_rows(db, user.id, start, end)

    suffix = f"-{start or 'inicio'}-{end or 'hoje'}" if (start or end) else ""
    return StreamingResponse(
        stream_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="extrato{suffix}.csv"'},
    )
