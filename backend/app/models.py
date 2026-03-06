from sqlalchemy import Integer, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Insumo(Base):
    __tablename__ = "insumos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    remedio: Mapped[str] = mapped_column(String, nullable=False)
    dias_para_entrega: Mapped[int] = mapped_column(Integer, nullable=False)
    prioridade: Mapped[int] = mapped_column(Integer, nullable=False)
