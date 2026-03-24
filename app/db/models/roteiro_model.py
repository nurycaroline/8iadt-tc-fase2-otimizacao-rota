from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.parada_model import Parada
    from app.db.models.solucao_model import Solucao


class Roteiro(Base):
    __tablename__ = "roteiros"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    solucao_id: Mapped[int] = mapped_column(Integer, ForeignKey("solucoes.id"), nullable=False)
    veiculo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    distancia_total_m: Mapped[float] = mapped_column(Float, nullable=False)
    prioridade_penalty: Mapped[float] = mapped_column(Float, nullable=False)
    custo_total_reais: Mapped[float] = mapped_column(Float, nullable=False)
    tempo_viagem_minutos: Mapped[float] = mapped_column(Float, nullable=False)

    solucao: Mapped["Solucao"] = relationship("Solucao", back_populates="roteiros")
    paradas: Mapped[list["Parada"]] = relationship(
        "Parada",
        back_populates="roteiro",
        cascade="all, delete-orphan",
    )
