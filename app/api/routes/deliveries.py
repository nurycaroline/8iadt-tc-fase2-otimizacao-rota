from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.db.repositories import entrega_repo
from app.api.schemas.deliveries import EntregaCreate, EntregaResponse

router = APIRouter(prefix="/entregas", tags=["entregas"])


@router.get("/", response_model=list[EntregaResponse])
async def list_entregas(db: AsyncSession = Depends(get_db)):
    return await entrega_repo.get_entregas(db)


@router.post("/", response_model=EntregaResponse, status_code=201)
async def create_entrega(entrega: EntregaCreate, db: AsyncSession = Depends(get_db)):
    created = await entrega_repo.create_entrega(db, entrega)
    if created is None:
        raise HTTPException(status_code=404, detail="Veículo ou insumo não encontrado")
    return created
