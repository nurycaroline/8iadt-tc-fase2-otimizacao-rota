from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Veiculo, Entrega, Insumo
from app.api.schemas.deliveries import EntregaCreate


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
