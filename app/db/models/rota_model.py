from sqlalchemy import Integer, Float, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Rota(Base):
    __tablename__ = "rotas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entrega_id: Mapped[int] = mapped_column(Integer, ForeignKey("entregas.id"), nullable=False)
    veiculo_id: Mapped[int] = mapped_column(Integer, nullable=False)
    ranking: Mapped[int] = mapped_column(Integer, nullable=False)
    insumo_ids_ordenados: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    coordenadas: Mapped[list[list[float]]] = mapped_column(JSON, nullable=False)
    distancia_total_km: Mapped[float] = mapped_column(Float, nullable=False)
    prioridade_fitness: Mapped[float] = mapped_column(Float, nullable=False)
    fitness: Mapped[float] = mapped_column(Float, nullable=False)

    entrega: Mapped["Entrega"] = relationship("Entrega", back_populates="rotas")
