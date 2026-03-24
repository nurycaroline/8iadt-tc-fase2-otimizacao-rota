from __future__ import annotations

from sqlalchemy import Enum as SAEnum, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import SolucaoAlgoritmo


class Solucao(Base):
    __tablename__ = "solucoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    roteirizacao_id: Mapped[int] = mapped_column(Integer, ForeignKey("roteirizacoes.id"), nullable=False)
    algoritmo: Mapped[SolucaoAlgoritmo] = mapped_column(
        SAEnum(
            SolucaoAlgoritmo,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
        ),
        nullable=False,
    )
    fitness_distancia: Mapped[float] = mapped_column(Float, nullable=False)
    fitness_prioridade: Mapped[float] = mapped_column(Float, nullable=False)
    ranking: Mapped[int] = mapped_column(Integer, nullable=False)
    custo_total_reais: Mapped[float] = mapped_column(Float, nullable=False)
    p1_ultima_entrega_minutos: Mapped[float | None] = mapped_column(Float, nullable=True)
    p1_percentil_75_minutos: Mapped[float | None] = mapped_column(Float, nullable=True)
    p1_percentil_90_minutos: Mapped[float | None] = mapped_column(Float, nullable=True)
    objetivo_destaque: Mapped[str | None] = mapped_column(String, nullable=True)

    roteirizacao: Mapped["Roteirizacao"] = relationship("Roteirizacao", back_populates="solucoes")
    roteiros: Mapped[list["Roteiro"]] = relationship(
        "Roteiro",
        back_populates="solucao",
        cascade="all, delete-orphan",
    )
