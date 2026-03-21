from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Solucao(Base):
    __tablename__ = "solucoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    roteirizacao_id: Mapped[int] = mapped_column(Integer, ForeignKey("roteirizacoes.id"), nullable=False)
    fitness_distancia: Mapped[float] = mapped_column(Float, nullable=False)
    fitness_prioridade: Mapped[float] = mapped_column(Float, nullable=False)
    ranking: Mapped[int] = mapped_column(Integer, nullable=False)
    objetivo_destaque: Mapped[str | None] = mapped_column(String, nullable=True)

    roteirizacao: Mapped["Roteirizacao"] = relationship("Roteirizacao", back_populates="solucoes")
    roteiros: Mapped[list["Roteiro"]] = relationship(
        "Roteiro",
        back_populates="solucao",
        cascade="all, delete-orphan",
    )
