from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.api.schemas.deliveries import (
    RoteirizacaoCreate,
    RoteirizacaoResponse,
    RoteirizacaoSummaryResponse,
)
from app.db.models import Parada, Roteiro, Roteirizacao, Solucao
from app.db.repositories import roteirizacao_repo
from app.db.repositories.insumo_repo import get_insumos
from app.db.repositories.veiculo_repo import get_veiculos
from app.ga.model.insumo_data import InsumoData
from app.ga.model.veiculo_data import VeiculoData
from app.ga.nsga2.config import NSGA2Config
from app.ga.tps_multi.tps_config import TPSConfig
from app.services.optimization import (
    run_optimization,
)
from app.services.tsp_optimization import tsp_run_optimization

router = APIRouter(prefix="/roteirizacoes", tags=["roteirizacoes"])

ORIGENS_POR_CIDADE: dict[str, tuple[float, float]] = {
    "sao_paulo": (-23.5505, -46.6333),
    "florianopolis": (-27.5949, -48.5482),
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


@router.post("/otimizar", response_model=RoteirizacaoResponse)
async def otimizar_roteirizacao(body: RoteirizacaoCreate, db: AsyncSession = Depends(get_db)):
    existente = await roteirizacao_repo.get_roteirizacao_por_data(db, body.data_programada)
    if existente is not None:
        if not body.forcar_substituicao:
            raise HTTPException(
                status_code=409,
                detail=f"Já existe uma roteirização (#{existente.id}) programada para {body.data_programada}. "
                       "Envie forcar_substituicao=true para substituí-la.",
            )
        await roteirizacao_repo.delete_roteirizacao(db, existente.id)

    origin = _origin_for_city(body.cidade_origem)
    all_veiculos = await get_veiculos(db)
    veiculo_map = {v.id: v for v in all_veiculos}
    veiculo_data_tsp: list[VeiculoData] = []
    for vid in body.veiculo_ids:
        veic = veiculo_map.get(vid)
        if vid not in veiculo_map:
            raise HTTPException(status_code=404, detail=f"Veículo {veic} não encontrado")
        veiculo_data_tsp.append(
            VeiculoData(
                id=int(veic.id),
                capacidade_kg=float(veic.capacidade_kg),
                volume_m3=float(veic.volume_m3)
            )
        )

    all_insumos = await get_insumos(db)
    insumo_map = {i.id: i for i in all_insumos}
    insumo_data_list: list[InsumoData] = []
    insumo_data_tsp: list[InsumoData] = []
    for iid in body.insumo_ids:
        ins = insumo_map.get(iid)
        if ins is None:
            raise HTTPException(status_code=404, detail=f"Insumo {iid} não encontrado")
        insumo_data_list.append(
            InsumoData(
                id=ins.id,
                latitude=ins.latitude,
                longitude=ins.longitude,
                prioridade=ins.prioridade,
            )
        )
        insumo_data_tsp.append(
            InsumoData(
                id=ins.id,
                latitude=ins.latitude,
                longitude=ins.longitude,
                prioridade=ins.prioridade,
                volume_m3=ins.volume_m3,
                peso_gr=ins.peso_gr
            )
        )

    config = NSGA2Config()
    pareto = await run_optimization(insumo_data_list, body.veiculo_ids, origin=origin, config=config)

    config_tsp = TPSConfig()
    pareto_tsp = await tsp_run_optimization(insumo_data_tsp, veiculo_data_tsp, origin=origin, config=config_tsp)

    roteirizacao = Roteirizacao(
        status="executando",
        origem_lat=origin[0],
        origem_lon=origin[1],
        config_algoritmo=config.to_dict(),
        veiculo_ids=body.veiculo_ids,
        insumo_ids=body.insumo_ids,
        data_programada=body.data_programada,
    )

    for sr in pareto:
        sol = Solucao(
            fitness_distancia=sr.fitness_distancia,
            fitness_prioridade=sr.fitness_prioridade,
            ranking=sr.ranking,
            objetivo_destaque=sr.objetivo_destaque,
        )
        for rr in sr.roteiros:
            rot = Roteiro(
                veiculo_id=rr.veiculo_id,
                distancia_total_m=rr.distancia_total_m,
                prioridade_penalty=rr.prioridade_penalty,
            )
            for pr in rr.paradas:
                rot.paradas.append(Parada(insumo_id=pr.insumo_id, sequencia=pr.sequencia))
            sol.roteiros.append(rot)
        roteirizacao.solucoes.append(sol)

    for sr_tsp in pareto_tsp:
        sol_tsp = Solucao(
            fitness_distancia=sr_tsp.fitness_distancia,
            fitness_prioridade=sr_tsp.fitness_prioridade,
            ranking=sr_tsp.ranking,
            objetivo_destaque=sr_tsp.objetivo_destaque,
        )
        for rr_tsp in sr_tsp.roteiros:
            rot_tsp = Roteiro(
                veiculo_id=rr_tsp.veiculo_id,
                distancia_total_m=rr_tsp.distancia_total_m,
                prioridade_penalty=rr_tsp.prioridade_penalty,
            )
            for pr in rr_tsp.paradas:
                rot_tsp.paradas.append(Parada(insumo_id=pr.insumo_id, sequencia=pr.sequencia))
            sol_tsp.roteiros.append(rot_tsp)
        roteirizacao.solucoes.append(sol_tsp)

    db.add(roteirizacao)
    await db.commit()
    roteirizacao.status = "concluida"
    await db.commit()
    await db.refresh(roteirizacao)

    full = await roteirizacao_repo.get_roteirizacao(db, roteirizacao.id)
    if full is None:
        raise HTTPException(status_code=500, detail="Falha ao recarregar roteirização")
    return full


@router.delete("/{roteirizacao_id}", status_code=204)
async def delete_roteirizacao(roteirizacao_id: int, db: AsyncSession = Depends(get_db)):
    deleted = await roteirizacao_repo.delete_roteirizacao(db, roteirizacao_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Roteirização não encontrada")
    return Response(status_code=204)
