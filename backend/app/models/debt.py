import datetime as dt

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Debt(Base):
    """Uma dívida a quitar. Os pagamentos são transações de despesa com `debt_id`."""

    __tablename__ = "debts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120))
    creditor: Mapped[str | None] = mapped_column(String(120), default=None)
    total_cents: Mapped[int]
    # Quanto já tinha sido pago antes de a dívida ser cadastrada no sistema.
    paid_before_cents: Mapped[int] = mapped_column(default=0)
    start_date: Mapped[dt.date]
    target_date: Mapped[dt.date | None] = mapped_column(default=None)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
