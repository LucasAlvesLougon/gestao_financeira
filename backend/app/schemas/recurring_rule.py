import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import TransactionType


class RecurringRuleCreate(BaseModel):
    amount_cents: int = Field(gt=0, strict=True)
    type: TransactionType
    description: str | None = Field(default=None, max_length=255)
    day_of_month: int = Field(ge=1, le=31)
    start_date: dt.date = Field(default_factory=dt.date.today)
    end_date: dt.date | None = None
    active: bool = True
    account_id: int
    category_id: int

    @model_validator(mode="after")
    def check_period(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date não pode ser anterior a start_date")
        return self


class RecurringRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount_cents: int
    type: TransactionType
    description: str | None
    day_of_month: int
    start_date: dt.date
    end_date: dt.date | None
    active: bool
    account_id: int
    category_id: int


class GenerationResult(BaseModel):
    year: int
    month: int
    created: int


class UpcomingItem(BaseModel):
    rule_id: int
    description: str | None
    type: TransactionType
    amount_cents: int
    date: dt.date
    category_id: int
    account_id: int
