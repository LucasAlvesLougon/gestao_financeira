from datetime import date

from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.enums import TransactionType


class Transaction(Base):
    __tablename__ = "transactions"
    # Uma regra recorrente gera no máximo uma transação por data. Lançamentos
    # manuais (recurring_rule_id NULL) não são afetados: NULLs são distintos.
    # Uma linha de extrato importada entra uma única vez em cada conta, mesmo que
    # o mesmo CSV seja enviado de novo. Lançamentos manuais têm external_id NULL.
    __table_args__ = (
        UniqueConstraint("recurring_rule_id", "date", name="uq_transaction_rule_date"),
        UniqueConstraint("account_id", "external_id", name="uq_transaction_account_external"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    amount_cents: Mapped[int]
    date: Mapped[date]
    type: Mapped[TransactionType] = mapped_column(Enum(TransactionType, native_enum=False))
    description: Mapped[str | None] = mapped_column(String(255), default=None)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    recurring_rule_id: Mapped[int | None] = mapped_column(
        ForeignKey("recurring_rules.id"), default=None, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(80), default=None)
    # Preenchido quando o lançamento é o pagamento de uma dívida.
    debt_id: Mapped[int | None] = mapped_column(
        ForeignKey("debts.id"), default=None, index=True
    )
