from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.vehicles import VeiculoCreate
from app.db.models import Veiculo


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