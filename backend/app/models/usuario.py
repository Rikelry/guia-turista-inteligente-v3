"""Tabela `usuarios`: contas que entraram com o Google (visitantes não são gravados)."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.roteiro import Roteiro


class Usuario(Base):
    __tablename__ = "usuarios"

    # `sub` do JWT do Google: identificador estável da conta.
    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    nome: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(320))
    foto: Mapped[str | None] = mapped_column(String(2048))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )

    roteiros: Mapped[list["Roteiro"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan", passive_deletes=True
    )
