from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Insumo
from app.api.schemas.supplies import InsumoCreate


async def get_insumos(db: AsyncSession, cidade: str | None = None) -> list[Insumo]:
    stmt = select(Insumo)
    if cidade:
        stmt = stmt.where(Insumo.cidade == cidade)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_insumo(db: AsyncSession, insumo_id: int) -> Insumo | None:
    return await db.get(Insumo, insumo_id)


async def create_insumo(db: AsyncSession, insumo: InsumoCreate) -> Insumo:
    db_insumo = Insumo(**insumo.model_dump())
    db.add(db_insumo)
    await db.commit()
    await db.refresh(db_insumo)
    return db_insumo


async def update_insumo(
    db: AsyncSession, insumo_id: int, insumo: InsumoCreate
) -> Insumo | None:
    db_insumo = await db.get(Insumo, insumo_id)
    if db_insumo is None:
        return None
    for key, value in insumo.model_dump().items():
        setattr(db_insumo, key, value)
    await db.commit()
    await db.refresh(db_insumo)
    return db_insumo


async def delete_insumo(db: AsyncSession, insumo_id: int) -> bool:
    db_insumo = await db.get(Insumo, insumo_id)
    if db_insumo is None:
        return False
    await db.delete(db_insumo)
    await db.commit()
    return True
