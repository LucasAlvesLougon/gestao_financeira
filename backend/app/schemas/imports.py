import datetime as dt

from pydantic import BaseModel, Field

from app.models.enums import TransactionType
from app.services.importer import MAX_ROWS


class PreviewRow(BaseModel):
    line: int
    date: dt.date
    description: str
    amount_cents: int
    type: TransactionType
    external_id: str
    duplicate: bool
    selected: bool
    skip_reason: str | None
    suggested_category_id: int | None


class PreviewError(BaseModel):
    line: int
    message: str


class ImportPreview(BaseModel):
    format: str
    rows: list[PreviewRow]
    errors: list[PreviewError]


class CommitRow(BaseModel):
    date: dt.date
    description: str = Field(max_length=255)
    amount_cents: int = Field(gt=0, strict=True)
    type: TransactionType
    category_id: int
    external_id: str = Field(min_length=1, max_length=80)


class ImportCommit(BaseModel):
    account_id: int
    rows: list[CommitRow] = Field(min_length=1, max_length=MAX_ROWS)


class ImportResult(BaseModel):
    created: int
    skipped_duplicates: int
