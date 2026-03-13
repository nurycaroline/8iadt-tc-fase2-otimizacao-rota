from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.api.schemas.vehicles import VeiculoCreate, VeiculoResponse
from app.db.repositories import veiculo_repo

router = APIRouter(prefix="/veiculos", tags=["veiculos"])


@router.get("/", response_model=list[VeiculoResponse])
async def list_veiculos(db: AsyncSession = Depends(get_db)):
    return await veiculo_repo.get_veiculos(db)


@router.get("/{veiculo_id}", response_model=VeiculoResponse)
async def read_veiculo(veiculo_id: int, db: AsyncSession = Depends(get_db)):
    veiculo = await veiculo_repo.get_veiculo(db, veiculo_id)
    if veiculo is None:
        raise HTTPException(status_code=404, detail="Veículo não encontrado")
    return veiculo


@router.post("/", response_model=VeiculoResponse, status_code=201)
async def create_veiculo(veiculo: VeiculoCreate, db: AsyncSession = Depends(get_db)):
    return await veiculo_repo.create_veiculo(db, veiculo)


@router.put("/{veiculo_id}", response_model=VeiculoResponse)
async def update_veiculo(
    veiculo_id: int, veiculo: VeiculoCreate, db: AsyncSession = Depends(get_db)
):
    updated = await veiculo_repo.update_veiculo(db, veiculo_id, veiculo)
    if updated is None:
        raise HTTPException(status_code=404, detail="Veículo não encontrado")
    return updated


@router.delete("/{veiculo_id}", status_code=204)
async def delete_veiculo(veiculo_id: int, db: AsyncSession = Depends(get_db)):
    deleted = await veiculo_repo.delete_veiculo(db, veiculo_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Veículo não encontrado")
