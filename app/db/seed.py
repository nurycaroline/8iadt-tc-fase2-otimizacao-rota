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
            )
            db.add(insumo)
    await db.commit()


async def seed_veiculos(db: AsyncSession) -> None:
    result = await db.execute(select(Veiculo).limit(1))
    if result.scalars().first() is not None:
        return

    veiculos_data = [
        {
            "placa": "ABC-1234",
            "capacidade_kg": 4500,
            "volume_m3": 80,
            "velocidade_media_kmh": 60,
            "custo_por_km": 11.2,
        },
        {
            "placa": "DEF-5678",
            "capacidade_kg": 3500,
            "volume_m3": 60,
            "velocidade_media_kmh": 70,
            "custo_por_km": 9.29,
        },
        {
            "placa": "GHI-9012",
            "capacidade_kg": 1200,
            "volume_m3": 35,
            "velocidade_media_kmh": 80,
            "custo_por_km": 7.93,
        },
        {
            "placa": "JKL-3456",
            "capacidade_kg": 1000,
            "volume_m3": 57,
            "velocidade_media_kmh": 90,
            "custo_por_km": 7.73,
        },
        {
            "placa": "MNO-7890",
            "capacidade_kg": 650,
            "volume_m3": 49,
            "velocidade_media_kmh": 100,
            "custo_por_km": 4.27,
        },
        {
            "placa": "PQR-1122",
            "capacidade_kg": 20,
            "volume_m3": 35,
            "velocidade_media_kmh": 70,
            "custo_por_km": 4.27,
        },
        {
            "placa": "STU-3344",
            "capacidade_kg": 4500,
            "volume_m3": 80,
            "velocidade_media_kmh": 90,
            "custo_por_km": 11.2,
        },
        {
            "placa": "VWX-5566",
            "capacidade_kg": 3500,
            "volume_m3": 60,
            "velocidade_media_kmh": 100,
            "custo_por_km": 9.29,
        },
        {
            "placa": "YZA-7788",
            "capacidade_kg": 1200,
            "volume_m3": 49,
            "velocidade_media_kmh": 60,
            "custo_por_km": 7.93,
        },
        {
            "placa": "BCD-9900",
            "capacidade_kg": 1000,
            "volume_m3": 57,
            "velocidade_media_kmh": 80,
            "custo_por_km": 7.73,
        },
        {
            "placa": "EFG-1357",
            "capacidade_kg": 650,
            "volume_m3": 35,
            "velocidade_media_kmh": 70,
            "custo_por_km": 4.27,
        },
        {
            "placa": "HIJ-2468",
            "capacidade_kg": 20,
            "volume_m3": 49,
            "velocidade_media_kmh": 90,
            "custo_por_km": 7.73,
        },
        {
            "placa": "KLM-3691",
            "capacidade_kg": 4500,
            "volume_m3": 60,
            "velocidade_media_kmh": 100,
            "custo_por_km": 11.2,
        },
        {
            "placa": "NOP-4826",
            "capacidade_kg": 3500,
            "volume_m3": 80,
            "velocidade_media_kmh": 60,
            "custo_por_km": 9.29,
        },
        {
            "placa": "QRS-5937",
            "capacidade_kg": 1200,
            "volume_m3": 57,
            "velocidade_media_kmh": 80,
            "custo_por_km": 7.93,
        },
    ]

    for veiculo_data in veiculos_data:
        veiculo = Veiculo(**veiculo_data)
        db.add(veiculo)

    await db.commit()
