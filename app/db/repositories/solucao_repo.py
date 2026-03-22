from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Roteiro, Solucao


async def get_best_by_objective(
    db: AsyncSession,
    roteirizacao_id: int,
    objetivo: str,
) -> list[Solucao]:
    if objetivo == "equilibrada":
        tags = ["equilibrada"]
    elif objetivo == "tsp":
        tags = ["tsp"]
    else:
        tags = [objetivo]
        if objetivo in ("distancia", "prioridade"):
            tags.append("ambos")
    result = await db.execute(
        select(Solucao)
        .options(
            selectinload(Solucao.roteiros).selectinload(Roteiro.paradas),
        )
        .where(
            Solucao.roteirizacao_id == roteirizacao_id,
            Solucao.objetivo_destaque.in_(tags),
        )
    )
    return list(result.scalars().all())
