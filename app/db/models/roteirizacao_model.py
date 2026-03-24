from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum as SAEnum, Float, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.enums import RoteirizacaoStatus


class Roteirizacao(Base):
    __tablename__ = "roteirizacoes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    status: Mapped[RoteirizacaoStatus] = mapped_column(
        SAEnum(
            RoteirizacaoStatus,
            values_callable=lambda obj: [e.value for e in obj],
            native_enum=False,
        ),
        default=RoteirizacaoStatus.PENDENTE,
        nullable=False,
    )
    origem_lat: Mapped[float] = mapped_column(Float, nullable=False)
    origem_lon: Mapped[float] = mapped_column(Float, nullable=False)
    config_algoritmo: Mapped[dict] = mapped_column(JSON, nullable=False)
    veiculo_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    insumo_ids: Mapped[list[int]] = mapped_column(JSON, nullable=False)
    error_message: Mapped[str | None] = mapped_column(String, nullable=True)
    data_programada: Mapped[date | None] = mapped_column(Date, nullable=True)
    cidade_origem: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    solucoes: Mapped[list["Solucao"]] = relationship(
        "Solucao",
        back_populates="roteirizacao",
        cascade="all, delete-orphan",
    )
