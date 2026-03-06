import csv
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Insumo


async def seed_insumos(db: AsyncSession) -> None:
    result = await db.execute(select(Insumo).limit(1))
    if result.scalars().first() is not None:
        return

    csv_path = Path(__file__).resolve().parent.parent / "data" / "data.csv"
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            insumo = Insumo(
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                remedio=row["remedio"],
                dias_para_entrega=int(row["dias_para_entrega"]),
                prioridade=int(row["prioridade"]),
            )
            db.add(insumo)
    await db.commit()
