from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Insumo, Veiculo
from app.schemas.supplies import InsumoCreate
from app.schemas.vehicles import VeiculoCreate


async def get_insumos(db: AsyncSession) -> list[Insumo]:
    result = await db.execute(select(Insumo))
    return list(result.scalars().all())


async def get_insumo(db: AsyncSession, insumo_id: int) -> Insumo | None:
    return await db.get(Insumo, insumo_id)


async def create_insumo(db: AsyncSession, insumo: InsumoCreate) -> Insumo:
    db_insumo = Insumo(**insumo.model_dump())
    db.add(db_insumo)
    await db.commit()
    await db.refresh(db_insumo)
    return db_insumo


async def update_insumo(db: AsyncSession, insumo_id: int, insumo: InsumoCreate) -> Insumo | None:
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


async def get_veiculos(db: AsyncSession) -> list[Veiculo]:
    result = await db.execute(select(Veiculo))
    return list(result.scalars().all())


async def get_veiculo(db: AsyncSession, veiculo_id: int) -> Veiculo | None:
    return await db.get(Veiculo, veiculo_id)


async def create_veiculo(db: AsyncSession, veiculo: VeiculoCreate) -> Veiculo:
    db_veiculo = Veiculo(**veiculo.model_dump())
    db.add(db_veiculo)
    await db.commit()
    await db.refresh(db_veiculo)
    return db_veiculo


async def update_veiculo(db: AsyncSession, veiculo_id: int, veiculo: VeiculoCreate) -> Veiculo | None:
    db_veiculo = await db.get(Veiculo, veiculo_id)
    if db_veiculo is None:
        return None
    for key, value in veiculo.model_dump().items():
        setattr(db_veiculo, key, value)
    await db.commit()
    await db.refresh(db_veiculo)
    return db_veiculo


async def delete_veiculo(db: AsyncSession, veiculo_id: int) -> bool:
    db_veiculo = await db.get(Veiculo, veiculo_id)
    if db_veiculo is None:
        return False
    await db.delete(db_veiculo)
    await db.commit()
    return True
