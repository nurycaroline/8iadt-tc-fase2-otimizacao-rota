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


class Veiculo(Base):
    __tablename__ = "veiculos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    placa: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    capacidade_kg: Mapped[float] = mapped_column(Float, nullable=False)
    volume_m3: Mapped[float] = mapped_column(Float, nullable=False)
    velocidade_media_kmh: Mapped[float] = mapped_column(Float, nullable=False)
    custo_por_km: Mapped[float] = mapped_column(Float, nullable=False)
