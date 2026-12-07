import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DebtCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    creditor: str | None = Field(default=None, max_length=120)
    total_cents: int = Field(gt=0, strict=True)
    paid_before_cents: int = Field(default=0, ge=0, strict=True)
    start_date: dt.date = Field(default_factory=dt.date.today)
    target_date: dt.date | None = None

    @model_validator(mode="after")
    def check(self):
        if self.paid_before_cents > self.total_cents:
            raise ValueError("O valor já pago não pode ser maior que o total da dívida")
        if self.target_date is not None and self.target_date < self.start_date:
            raise ValueError("A data para quitar não pode ser antes do início")
        return self


DebtStatus = Literal["active", "overdue", "paid"]


class DebtRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    creditor: str | None
    total_cents: int
    paid_before_cents: int
    start_date: dt.date
    target_date: dt.date | None
    # calculados
    paid_cents: int
    remaining_cents: int
    progress_bp: int  # progresso em pontos-base: 10000 = 100%
    payments_count: int
    last_payment_date: dt.date | None
    months_left: int | None
    suggested_monthly_cents: int | None
    status: DebtStatus


class DebtPaymentCreate(BaseModel):
    amount_cents: int = Field(gt=0, strict=True)
    date: dt.date = Field(default_factory=dt.date.today)
    account_id: int
    category_id: int | None = None  # se omitida, usa (ou cria) a categoria "Dívidas"
    description: str | None = Field(default=None, max_length=255)
