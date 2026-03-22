from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Roteirizacao(Base):
    __tablename__ = "roteirizacoes" # execução do algoritmo, contem muitas soluções

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[str] = mapped_column(String, default="pendente", nullable=False) # da otimização
    origem_lat: Mapped[float] = mapped_column(Float, nullable=False)
    origem_lon: Mapped[float] = mapped_column(Float, nullable=False)
    config_algoritmo: Mapped[dict] = mapped_column(JSON, nullable=False)
    veiculo_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    insumo_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    data_programada: Mapped[date | None] = mapped_column(Date, nullable=True) # pra buscar por data
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    solucoes: Mapped[list["Solucao"]] = relationship(
        "Solucao",
        back_populates="roteirizacao",
        cascade="all, delete-orphan",
    )
