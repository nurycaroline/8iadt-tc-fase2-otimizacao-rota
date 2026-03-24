from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Parada(Base):
    __tablename__ = "paradas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    roteiro_id: Mapped[int] = mapped_column(Integer, ForeignKey("roteiros.id"), nullable=False)
    insumo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    sequencia: Mapped[int] = mapped_column(Integer, nullable=False)
    distancia_cumulativa_km: Mapped[float] = mapped_column(Float, nullable=False)
    tempo_cumulativo_minutos: Mapped[float] = mapped_column(Float, nullable=False)

    roteiro: Mapped["Roteiro"] = relationship("Roteiro", back_populates="paradas")
