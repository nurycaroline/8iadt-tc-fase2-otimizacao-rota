from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Roteirizacao, Roteiro, Solucao


async def get_roteirizacao_por_data_e_cidade(
    db: AsyncSession, data_programada: date, cidade_origem: str
) -> Roteirizacao | None:
    result = await db.execute(
        select(Roteirizacao).where(
            Roteirizacao.data_programada == data_programada,
            Roteirizacao.cidade_origem == cidade_origem,
        )
    )
    return result.scalars().first()


async def get_roteirizacoes(db: AsyncSession) -> list[Roteirizacao]:
    result = await db.execute(
        select(Roteirizacao).order_by(Roteirizacao.created_at.desc())
    )
    return list(result.scalars().all())


async def get_roteirizacao(db: AsyncSession, roteirizacao_id: int) -> Roteirizacao | None:
    result = await db.execute(
        select(Roteirizacao)
        .options(
            selectinload(Roteirizacao.solucoes)
            .selectinload(Solucao.roteiros)
            .selectinload(Roteiro.paradas),
        )
        .where(Roteirizacao.id == roteirizacao_id)
    )
    return result.scalar_one_or_none()


async def delete_roteirizacao(db: AsyncSession, roteirizacao_id: int) -> bool:
    result = await db.execute(select(Roteirizacao).where(Roteirizacao.id == roteirizacao_id))
    r = result.scalar_one_or_none()
    if r is None:
        return False
    await db.delete(r)
    await db.commit()
    return True
