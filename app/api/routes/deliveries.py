from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.db.repositories import entrega_repo
from app.db.repositories import rota_repo
from app.db.repositories.insumo_repo import get_insumos
from app.db.repositories.veiculo_repo import get_veiculos
from app.db.models import Entrega, Rota
from app.api.schemas.deliveries import (
    EntregaCreate,
    EntregaResponse,
    OtimizacaoResponse,
    RotaResponse,
)
from app.services.optimization import (
    InsumoData,
    distribute_insumos,
    run_optimization,
)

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


@router.post("/otimizar", response_model=OtimizacaoResponse)
async def otimizar_entrega(entrega: EntregaCreate, db: AsyncSession = Depends(get_db)):
    """Cria entrega com status 'ag. inicio', distribui insumos e roda GA por veículo."""
    # Validar veículos
    all_veiculos = await get_veiculos(db)
    veiculo_map = {v.id: v for v in all_veiculos}
    for vid in entrega.veiculo_ids:
        if vid not in veiculo_map:
            raise HTTPException(status_code=404, detail=f"Veículo {vid} não encontrado")

    # Validar e carregar insumos
    all_insumos = await get_insumos(db)
    insumo_map = {i.id: i for i in all_insumos}
    insumo_data_list: list[InsumoData] = []
    for iid in entrega.insumo_ids:
        ins = insumo_map.get(iid)
        if ins is None:
            raise HTTPException(status_code=404, detail=f"Insumo {iid} não encontrado")
        insumo_data_list.append(InsumoData(
            id=ins.id,
            latitude=ins.latitude,
            longitude=ins.longitude,
            prioridade=ins.prioridade,
        ))

    # Distribuir insumos entre veículos
    insumos_por_veiculo = distribute_insumos(insumo_data_list, entrega.veiculo_ids)

    # Rodar GA (síncrono — CPU-bound)
    optimization_results = run_optimization(insumos_por_veiculo)

    # Criar entrega
    db_entrega = Entrega(
        veiculo_ids=entrega.veiculo_ids,
        insumo_ids=entrega.insumo_ids,
        status="ag. inicio",
    )
    db.add(db_entrega)
    await db.flush()

    # Persistir rotas
    db_rotas: list[Rota] = []
    for veiculo_id, rota_results in optimization_results.items():
        for rr in rota_results:
            db_rotas.append(Rota(
                entrega_id=db_entrega.id,
                veiculo_id=rr.veiculo_id,
                ranking=rr.ranking,
                insumo_ids_ordenados=rr.insumo_ids_ordenados,
                coordenadas=rr.coordenadas,
                distancia_total_km=rr.distancia_total_km,
                prioridade_fitness=rr.prioridade_fitness,
                fitness=rr.fitness,
            ))

    db.add_all(db_rotas)
    await db.commit()
    await db.refresh(db_entrega, attribute_names=["rotas"])
    for r in db_rotas:
        await db.refresh(r)

    return OtimizacaoResponse(
        entrega=db_entrega,
        rotas=db_rotas,
    )


@router.get("/{entrega_id}/rotas", response_model=list[RotaResponse])
async def get_rotas_entrega(entrega_id: int, db: AsyncSession = Depends(get_db)):
    """Retorna rotas persistidas de uma entrega."""
    entrega = await entrega_repo.get_entrega(db, entrega_id)
    if entrega is None:
        raise HTTPException(status_code=404, detail="Entrega não encontrada")
    rotas = await rota_repo.get_rotas_by_entrega(db, entrega_id)
    return rotas


@router.delete("/{entrega_id}", status_code=204)
async def delete_entrega(entrega_id: int, db: AsyncSession = Depends(get_db)):
    """Remove uma entrega e suas rotas associadas."""
    deleted = await entrega_repo.delete_entrega(db, entrega_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Entrega não encontrada")
    return Response(status_code=204)
