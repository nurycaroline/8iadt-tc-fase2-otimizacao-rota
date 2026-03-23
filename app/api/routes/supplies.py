from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.api.schemas.supplies import InsumoCreate, InsumoResponse
from app.db.repositories import insumo_repo

router = APIRouter(prefix="/insumos", tags=["insumos"])


@router.get("/", response_model=list[InsumoResponse])
async def list_insumos(
    cidade: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    cidade_normalizada = cidade.strip().lower() if cidade else None
    return await insumo_repo.get_insumos(db, cidade=cidade_normalizada)


@router.get("/{insumo_id}", response_model=InsumoResponse)
async def read_insumo(insumo_id: int, db: AsyncSession = Depends(get_db)):
    insumo = await insumo_repo.get_insumo(db, insumo_id)
    if insumo is None:
        raise HTTPException(status_code=404, detail="Insumo não encontrado")
    return insumo


@router.post("/", response_model=InsumoResponse, status_code=201)
async def create_insumo(insumo: InsumoCreate, db: AsyncSession = Depends(get_db)):
    return await insumo_repo.create_insumo(db, insumo)


@router.put("/{insumo_id}", response_model=InsumoResponse)
async def update_insumo(insumo_id: int, insumo: InsumoCreate, db: AsyncSession = Depends(get_db)):
    updated = await insumo_repo.update_insumo(db, insumo_id, insumo)
    if updated is None:
        raise HTTPException(status_code=404, detail="Insumo não encontrado")
    return updated


@router.delete("/{insumo_id}", status_code=204)
async def delete_insumo(insumo_id: int, db: AsyncSession = Depends(get_db)):
    deleted = await insumo_repo.delete_insumo(db, insumo_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Insumo não encontrado")
