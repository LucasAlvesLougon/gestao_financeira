import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import TransactionType


class TransactionCreate(BaseModel):
    amount_cents: int = Field(gt=0, strict=True)
    date: dt.date = Field(default_factory=dt.date.today)
    type: TransactionType
    description: str | None = Field(default=None, max_length=255)
    account_id: int
    category_id: int


class TransactionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount_cents: int
    date: dt.date
    type: TransactionType
    description: str | None
    account_id: int
    category_id: int
    recurring_rule_id: int | None = None
    external_id: str | None = None
    debt_id: int | None = None


MAX_BULK = 5000


class BulkSelection(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=MAX_BULK)


class BulkUpdate(BulkSelection):
    """Campos a aplicar em todos os lançamentos selecionados (ao menos um)."""

    category_id: int | None = None
    account_id: int | None = None

    @model_validator(mode="after")
    def check_any_change(self):
        if self.category_id is None and self.account_id is None:
            raise ValueError("Informe a categoria ou a conta a aplicar")
        return self


class BulkResult(BaseModel):
    affected: int
