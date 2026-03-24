import csv
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Insumo, Veiculo


async def seed_insumos(db: AsyncSession) -> None:
    result = await db.execute(select(Insumo).limit(1))
    if result.scalars().first() is not None:
        return

    csv_path = Path(__file__).resolve().parent.parent.parent / "data" / "insumos.csv"
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            insumo = Insumo(
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                remedio=row["remedio"],
                prioridade=int(row["prioridade"]),
                volume_m3=float(row["volume_m3"]),
                peso_gr=float(row["peso_gr"]),
                cidade=(row.get("cidade") or "").strip().lower() or None,
                endereco=(row.get("endereco") or "").strip() or None,
            )
            db.add(insumo)
    await db.commit()


async def seed_veiculos(db: AsyncSession) -> None:
    result = await db.execute(select(Veiculo).limit(1))
    if result.scalars().first() is not None:
        return

    csv_path = Path(__file__).resolve().parent.parent.parent / "data" / "vehicles.csv"
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            veiculo = Veiculo(
                placa=row["placa"],
                capacidade_kg=int(row["capacidade_kg"]),
                volume_m3=float(row["volume_m3"]),
                velocidade_media_kmh=float(row["velocidade_media_kmh"]),
                custo_por_km=float(row["custo_por_km"]),
            )
            db.add(veiculo)

    await db.commit()
