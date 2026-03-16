from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.rota_model import Rota


async def create_rotas(db: AsyncSession, rotas: list[Rota]) -> list[Rota]:
    """Insere múltiplas rotas no banco."""
    db.add_all(rotas)
    await db.commit()
    for rota in rotas:
        await db.refresh(rota)
    return rotas


async def get_rotas_by_entrega(db: AsyncSession, entrega_id: int) -> list[Rota]:
    """Retorna rotas de uma entrega ordenadas por veiculo_id e ranking."""
    result = await db.execute(
        select(Rota)
        .where(Rota.entrega_id == entrega_id)
        .order_by(Rota.veiculo_id, Rota.ranking)
    )
    return list(result.scalars().all())
