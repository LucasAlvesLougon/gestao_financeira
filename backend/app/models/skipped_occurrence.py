import datetime as dt

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SkippedOccurrence(Base):
    """Ocorrência de uma regra recorrente que o usuário excluiu.

    Sem este registro, a geração automática recriaria o lançamento excluído
    na próxima vez que o app fosse aberto.
    """

    __tablename__ = "skipped_occurrences"
    __table_args__ = (
        UniqueConstraint("recurring_rule_id", "date", name="uq_skipped_rule_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    recurring_rule_id: Mapped[int] = mapped_column(
        ForeignKey("recurring_rules.id"), index=True
    )
    date: Mapped[dt.date]
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
