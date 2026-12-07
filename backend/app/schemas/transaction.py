import datetime as dt

from pydantic import BaseModel, ConfigDict, Field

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
