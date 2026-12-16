"""Tabela `roteiros`: viagens planejadas, cada uma pertencente a um usuário."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.usuario import Usuario


class Roteiro(Base):
    __tablename__ = "roteiros"
    __table_args__ = (Index("ix_roteiros_usuario_criado", "usuario_id", "criado_em"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    usuario_id: Mapped[str] = mapped_column(ForeignKey("usuarios.id", ondelete="CASCADE"))
    origem: Mapped[str | None] = mapped_column(String(120))
    destino: Mapped[str | None] = mapped_column(String(120))
    dias_estadia: Mapped[int | None]
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    # Documento completo (RoteiroResponse): guia, rota, clima e atrativos visitados.
    dados: Mapped[dict[str, Any]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))

    usuario: Mapped["Usuario"] = relationship(back_populates="roteiros")
