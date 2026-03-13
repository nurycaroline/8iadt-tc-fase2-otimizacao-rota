from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Entrega, Insumo, Veiculo
from app.schemas.deliveries import EntregaCreate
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


async def get_entregas(db: AsyncSession) -> list[Entrega]:
    result = await db.execute(select(Entrega).order_by(Entrega.created_at.desc()))
    return list(result.scalars().all())


async def create_entrega(db: AsyncSession, entrega: EntregaCreate) -> Entrega | None:
    veiculo_result = await db.execute(select(Veiculo.id).where(Veiculo.id.in_(entrega.veiculo_ids)))
    veiculo_ids_validos = set(veiculo_result.scalars().all())

    insumo_result = await db.execute(select(Insumo.id).where(Insumo.id.in_(entrega.insumo_ids)))
    insumo_ids_validos = set(insumo_result.scalars().all())

    if len(veiculo_ids_validos) != len(set(entrega.veiculo_ids)):
        return None

    if len(insumo_ids_validos) != len(set(entrega.insumo_ids)):
        return None

    db_entrega = Entrega(
        veiculo_ids=entrega.veiculo_ids,
        insumo_ids=entrega.insumo_ids,
    )
    db.add(db_entrega)
    await db.commit()
    await db.refresh(db_entrega)
    return db_entrega
