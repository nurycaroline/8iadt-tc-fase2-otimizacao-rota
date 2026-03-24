from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.api.schemas.deliveries import (
    RoteirizacaoCreate,
    RoteirizacaoResponse,
    RoteirizacaoSummaryResponse,
)
from app.db.repositories import roteirizacao_repo
from app.db.repositories.insumo_repo import get_insumos
from app.db.repositories.veiculo_repo import get_veiculos
from app.ga.model.insumo_data import InsumoData
from app.ga.model.veiculo_data import VeiculoData
from app.ga.nsga2.config import NSGA2Config
from app.ga.tps_multi.tps_config import TPSConfig
from app.services.optimization import create_optimization_job

router = APIRouter(prefix="/roteirizacoes", tags=["roteirizacoes"])

ORIGENS_POR_CIDADE: dict[str, tuple[float, float]] = {
    "sao_paulo": (-23.5505, -46.6333),
    "florianopolis": (-27.6002, -48.5430),
    "blumenau": (-26.9155, -49.0709),
    "curitiba": (-25.4290, -49.2671),
}


def _origin_for_city(cidade_origem: str) -> tuple[float, float]:
    cidade = cidade_origem.strip().lower()
    origin = ORIGENS_POR_CIDADE.get(cidade)
    if origin is None:
        raise HTTPException(status_code=422, detail=f"Cidade de origem inválida: {cidade_origem}")
    return origin


@router.get("/", response_model=list[RoteirizacaoSummaryResponse])
async def list_roteirizacoes(db: AsyncSession = Depends(get_db)):
    return await roteirizacao_repo.get_roteirizacoes(db)


@router.get("/{roteirizacao_id}", response_model=RoteirizacaoResponse)
async def get_roteirizacao(roteirizacao_id: int, db: AsyncSession = Depends(get_db)):
    r = await roteirizacao_repo.get_roteirizacao(db, roteirizacao_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Roteirização não encontrada")
    return r


@router.post(
    "/otimizar",
    response_model=RoteirizacaoSummaryResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def otimizar_roteirizacao(body: RoteirizacaoCreate, db: AsyncSession = Depends(get_db)):
    existente = await roteirizacao_repo.get_roteirizacao_por_data_e_cidade(
        db, body.data_programada, body.cidade_origem
    )
    if existente is not None:
        if not body.forcar_substituicao:
            raise HTTPException(
                status_code=409,
                detail=f"Já existe uma roteirização (#{existente.id}) para {body.cidade_origem} em "
                f"{body.data_programada}. Envie forcar_substituicao=true para substituí-la.",
            )
        await roteirizacao_repo.delete_roteirizacao(db, existente.id)

    origin = _origin_for_city(body.cidade_origem)
    all_veiculos = await get_veiculos(db)
    veiculo_map = {v.id: v for v in all_veiculos}
    veiculo_data: list[VeiculoData] = []
    for vid in body.veiculo_ids:
        veic = veiculo_map.get(vid)
        if veic is None:
            raise HTTPException(status_code=404, detail=f"Veículo {vid} não encontrado")
        veiculo_data.append(
            VeiculoData(
                id=int(veic.id),
                capacidade_kg=float(veic.capacidade_kg),
                volume_m3=float(veic.volume_m3),
                custo_por_km=float(veic.custo_por_km),
                velocidade_media_kmh=float(veic.velocidade_media_kmh),
            )
        )

    all_insumos = await get_insumos(db)
    insumo_map = {i.id: i for i in all_insumos}
    insumo_data: list[InsumoData] = []
    for iid in body.insumo_ids:
        ins = insumo_map.get(iid)
        if ins is None:
            raise HTTPException(status_code=404, detail=f"Insumo {iid} não encontrado")
        insumo_data.append(
            InsumoData(
                id=ins.id,
                latitude=ins.latitude,
                longitude=ins.longitude,
                prioridade=ins.prioridade,
                volume_m3=ins.volume_m3,
                peso_gr=ins.peso_gr,
            )
        )

    return await create_optimization_job(
        db,
        insumo_data=insumo_data,
        veiculo_data=veiculo_data,
        insumo_ids=body.insumo_ids,
        data_programada=body.data_programada,
        cidade_origem=body.cidade_origem,
        origin=origin,
        nsga2_config=NSGA2Config(),
        tsp_config=TPSConfig(),
    )


@router.delete("/{roteirizacao_id}", status_code=204)
async def delete_roteirizacao(roteirizacao_id: int, db: AsyncSession = Depends(get_db)):
    deleted = await roteirizacao_repo.delete_roteirizacao(db, roteirizacao_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Roteirização não encontrada")
    return Response(status_code=204)
