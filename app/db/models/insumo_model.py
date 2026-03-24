from sqlalchemy import Integer, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Insumo(Base):
    __tablename__ = "insumos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    remedio: Mapped[str] = mapped_column(String, nullable=False)
    prioridade: Mapped[int] = mapped_column(Integer, nullable=False)
    volume_m3: Mapped[float] = mapped_column(Float, nullable=True)
    peso_gr: Mapped[float] = mapped_column(Float, nullable=True)
    cidade: Mapped[str | None] = mapped_column(String, nullable=True)
    endereco: Mapped[str | None] = mapped_column(String, nullable=True)
