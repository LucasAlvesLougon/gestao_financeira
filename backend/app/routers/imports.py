from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Category, Transaction, User
from app.models.enums import TransactionType
from app.routers.accounts import get_owned_account
from app.schemas.imports import (
    ImportCommit,
    ImportPreview,
    ImportResult,
    PreviewError,
    PreviewRow,
)
from app.services.importer import (
    MAX_FILE_BYTES,
    ImportFormatError,
    normalize,
    parse_statement,
)

router = APIRouter(prefix="/imports", tags=["imports"])

HISTORY_LIMIT = 5000


def existing_external_ids(db: Session, account_id: int, ids: set[str]) -> set[str]:
    if not ids:
        return set()
    found: set[str] = set()
    pending = list(ids)
    # Em lotes, para não montar um IN gigante.
    for start in range(0, len(pending), 500):
        chunk = pending[start : start + 500]
        found.update(
            db.scalars(
                select(Transaction.external_id).where(
                    Transaction.account_id == account_id,
                    Transaction.external_id.in_(chunk),
                )
            )
        )
    return found


def category_memory(db: Session, user_id: int) -> dict[tuple[str, TransactionType], int]:
    """Descrição já lançada -> categoria usada da última vez (aprende com o uso)."""
    rows = db.execute(
        select(Transaction.description, Transaction.type, Transaction.category_id)
        .where(Transaction.user_id == user_id, Transaction.description.is_not(None))
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    memory: dict[tuple[str, TransactionType], int] = {}
    for description, type_, category_id in rows:
        memory.setdefault((normalize(description), type_), category_id)
    return memory


@router.post("/preview", response_model=ImportPreview)
async def preview(
    file: UploadFile = File(...),
    account_id: int = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    account = get_owned_account(db, account_id, user)
    content = await file.read(MAX_FILE_BYTES + 1)
    try:
        result = parse_statement(content)
    except ImportFormatError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))

    already = existing_external_ids(db, account.id, {row.external_id for row in result.rows})
    memory = category_memory(db, user.id)

    rows = [
        PreviewRow(
            line=row.line,
            date=row.date,
            description=row.description,
            amount_cents=row.amount_cents,
            type=row.type,
            external_id=row.external_id,
            duplicate=row.external_id in already,
            selected=row.external_id not in already and row.skip_reason is None,
            skip_reason=row.skip_reason,
            suggested_category_id=memory.get((normalize(row.description), row.type)),
        )
        for row in result.rows
    ]
    errors = [PreviewError(line=e.line, message=e.message) for e in result.errors]
    return ImportPreview(format=result.format, rows=rows, errors=errors)


@router.post("/commit", response_model=ImportResult, status_code=status.HTTP_201_CREATED)
def commit(
    data: ImportCommit,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    account = get_owned_account(db, data.account_id, user)

    categories = {
        category.id: category
        for category in db.scalars(select(Category).where(Category.user_id == user.id))
    }
    for row in data.rows:
        category = categories.get(row.category_id)
        if category is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Categoria não encontrada")
        if category.type != row.type:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"A categoria '{category.name}' não combina com o tipo do lançamento "
                f"'{row.description}'",
            )

    already = existing_external_ids(db, account.id, {row.external_id for row in data.rows})
    created = 0
    skipped = 0
    for row in data.rows:
        if row.external_id in already:
            skipped += 1
            continue
        already.add(row.external_id)  # também evita repetição dentro do mesmo envio
        db.add(
            Transaction(
                amount_cents=row.amount_cents,
                date=row.date,
                type=row.type,
                description=row.description or None,
                account_id=account.id,
                category_id=row.category_id,
                user_id=user.id,
                external_id=row.external_id,
            )
        )
        created += 1

    try:
        db.commit()
    except IntegrityError:
        # Outra importação do mesmo arquivo terminou no meio desta.
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Parte destes lançamentos acabou de ser importada. Gere a prévia de novo.",
        )
    return ImportResult(created=created, skipped_duplicates=skipped)
