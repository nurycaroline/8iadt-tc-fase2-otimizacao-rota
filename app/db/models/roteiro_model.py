from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Roteiro(Base):
    __tablename__ = "roteiros"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    solucao_id: Mapped[int] = mapped_column(Integer, ForeignKey("solucoes.id"), nullable=False)
    veiculo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    distancia_total_km: Mapped[float] = mapped_column(Float, nullable=False)
    prioridade_penalty: Mapped[float] = mapped_column(Float, nullable=False)

    solucao: Mapped["Solucao"] = relationship("Solucao", back_populates="roteiros")
    paradas: Mapped[list["Parada"]] = relationship(
        "Parada",
        back_populates="roteiro",
        cascade="all, delete-orphan",
    )
