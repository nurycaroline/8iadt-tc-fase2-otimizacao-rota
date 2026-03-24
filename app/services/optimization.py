"""Route optimization service using NSGA-II with joint multi-vehicle giant-tour encoding."""

from __future__ import annotations
import asyncio
from datetime import date
import logging
from typing import Tuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.enums import RoteirizacaoStatus, SolucaoAlgoritmo
from app.db.models import Parada, Roteirizacao, Roteiro, Solucao
from app.db.session import async_session
from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import calculate_distance, weighted_inversion_penalty
from app.ga.individual import Stop
from app.ga.model.insumo_data import InsumoData
from app.ga.model.parada_result import ParadaResult
from app.ga.model.roteiro_result import RoteiroResult
from app.ga.model.solucao_result import SolucaoResult
from app.ga.model.veiculo_data import VeiculoData
from app.ga.nsga2 import Individual, NSGA2Config, evaluate, nsga2_generation
from app.ga.nsga2.population import (
    generate_hybrid,
    generate_kmeans_convex_hull,
    generate_kmeans_nearest_neighbor,
    generate_random,
)
from app.ga.nsga2.sorting import fast_non_dominated_sort
from app.ga.tps_multi.tps_adaptative_penalty import AdaptivePenalty
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_engine import split_routes, tps_multi_generation
from app.ga.tps_multi.tps_fitness_normalizer import FitnessNormalizer
from app.ga.tps_multi.tps_population import generate_initial_population_delimiter

logger = logging.getLogger(__name__)

ORIGIN: Tuple[float, float] = (-23.5505, -46.6333)


def _assign_objetivo_destaque(unique: list[Individual]) -> list[str | None]:
    """Labels: distancia, prioridade, ambos, equilibrada, or None for remaining."""
    n = len(unique)
    if n == 0:
        return []
    dists = [ind.total_distance for ind in unique]
    prios = [ind.total_priority_penalty for ind in unique]
    idx_dist = min(range(n), key=lambda i: (dists[i], i))
    idx_prio = min(range(n), key=lambda i: (prios[i], i))

    labels: list[str | None] = [None] * n
    if idx_dist == idx_prio:
        labels[idx_dist] = "ambos"
    else:
        labels[idx_dist] = "distancia"
        labels[idx_prio] = "prioridade"

    candidates = [i for i in range(n) if labels[i] is None]
    if not candidates:
        return labels

    d_min, d_max = min(dists), max(dists)
    p_min, p_max = min(prios), max(prios)

    def norm_d(i: int) -> float:
        if d_max == d_min:
            return 0.0
        return (dists[i] - d_min) / (d_max - d_min)

    def norm_p(i: int) -> float:
        if p_max == p_min:
            return 0.0
        return (prios[i] - p_min) / (p_max - p_min)

    def balance_score(i: int) -> float:
        nd, np_ = norm_d(i), norm_p(i)
        return (nd * nd + np_ * np_) ** 0.5

    idx_bal = min(candidates, key=lambda i: (balance_score(i), i))
    labels[idx_bal] = "equilibrada"
    return labels


def run_nsga2_optimization(
    insumos: list[InsumoData],
    veiculos: list[VeiculoData],
    origin: Tuple[float, float] = ORIGIN,
    config: NSGA2Config | None = None,
) -> list[SolucaoResult]:
    """
    Run a single joint NSGA-II optimization across all vehicles.

    Returns a list of Pareto-optimal solutions (up to config.top_n_results).
    """
    if config is None:
        config = NSGA2Config()

    if not insumos:
        return []

    veiculo_ids = [v.id for v in veiculos]
    n_vehicles = len(veiculo_ids)

    stops = [
        Stop(
            id=ins.id,
            coord=(ins.latitude, ins.longitude),
            priority=ins.prioridade,
            peso_gr=ins.peso_gr or 0.0,
            volume_m3=ins.volume_m3 or 0.0,
        )
        for ins in insumos
    ]

    all_coords = [origin] + [s.coord for s in stops]
    distance_matrix = DistanceMatrix(all_coords, coordinate_type="gps")

    # --- Initial population ---------------------------------------------------
    match config.population_strategy:
        case "random":
            population = generate_random(stops, n_vehicles, config.population_size)
        case "kmeans_hull":
            population = generate_kmeans_convex_hull(
                stops, n_vehicles, distance_matrix, config.population_size
            )
        case "kmeans_nn":
            population = generate_kmeans_nearest_neighbor(
                stops, n_vehicles, distance_matrix, config.population_size
            )
        case "hybrid":
            population = generate_hybrid(
                stops,
                n_vehicles,
                distance_matrix,
                config.population_size,
                random_rate=config.hybrid_random_rate,
                kmeans_nn_rate=config.hybrid_kmeans_nn_rate,
                kmeans_hull_rate=config.hybrid_kmeans_hull_rate,
            )

    # Evaluate initial population
    for ind in population:
        evaluate(ind, origin, distance_matrix, veiculos)

    # --- NSGA-II generations --------------------------------------------------
    for gen in range(config.n_generations):
        population = nsga2_generation(population, origin, distance_matrix, config, gen, veiculos)

    # --- Extract Pareto front (rank 0) ----------------------------------------
    fronts = fast_non_dominated_sort(population)
    front_0 = fronts[0] if fronts else []
    front_0.sort(key=lambda ind: ind.total_distance)

    # Deduplicate and pick top N
    seen: set[tuple] = set()
    unique: list[Individual] = []
    for ind in front_0:
        key = tuple(g.id if isinstance(g, Stop) else f"SEP{g.index}" for g in ind.chromosome)
        if key not in seen:
            seen.add(key)
            unique.append(ind)
        if len(unique) == config.top_n_results:
            break

    destaque_labels = _assign_objetivo_destaque(unique)
    results: list[SolucaoResult] = []

    for ranking, (individual, objetivo_destaque) in enumerate(zip(unique, destaque_labels), start=1):
        routes = individual.decode_routes()
        roteiros: list[RoteiroResult] = []

        for vehicle_idx, route in enumerate(routes):
            vid = veiculo_ids[vehicle_idx] if vehicle_idx < len(veiculo_ids) else vehicle_idx

            if not route:
                roteiros.append(
                    RoteiroResult(
                        veiculo_id=vid,
                        distancia_total_m=0.0,
                        prioridade_penalty=0.0,
                        paradas=[],
                    )
                )
                continue

            route_coords = [s.coord for s in route]
            dist = calculate_distance(route_coords, origin, distance_matrix=distance_matrix)
            penalty = weighted_inversion_penalty([s.priority for s in route])

            paradas = [
                ParadaResult(insumo_id=stop.id, sequencia=order)
                for order, stop in enumerate(route, start=1)
            ]

            roteiros.append(
                RoteiroResult(
                    veiculo_id=vid,
                    distancia_total_m=round(dist, 2),
                    prioridade_penalty=round(penalty, 4),
                    paradas=paradas,
                )
            )

        results.append(
            SolucaoResult(
                fitness_distancia=round(individual.total_distance, 2),
                fitness_prioridade=individual.total_priority_penalty,
                ranking=ranking,
                objetivo_destaque=objetivo_destaque,
                roteiros=roteiros,
            )
        )

    return results

def run_tps_optimization(
        insumos: list[InsumoData],
        veiculos: list[VeiculoData],
        origin: Tuple[float, float] = ORIGIN,
        config: TPSConfig | None = None,
) -> list[SolucaoResult]:
    if config is None:
        config = TPSConfig()

    if not insumos:
        return []

    origem_dict = {
        'id': 0, 'latitude': origin[0], 'longitude': origin[1],
        'prioridade': 0, 'volume_m3': 0, 'peso_gr': 0
    }
    insumos_com_origem = [InsumoData(**origem_dict)] + insumos

    all_locations = [(d.latitude, d.longitude) for d in insumos_com_origem]

    config.population_size = len(insumos_com_origem) * 3  # Heuristic: population size proportional to number of cities
    distance_matrix = DistanceMatrix(all_locations, coordinate_type="gps")

    population = generate_initial_population_delimiter(insumos, veiculos, distance_matrix, config)

    best_metrics = {}

    normalizer = FitnessNormalizer()
    penalty = AdaptivePenalty()

    for gen in range(config.n_generations):
        population, best_metrics = tps_multi_generation(
            population, origin, distance_matrix, config, veiculos, normalizer, penalty
        )

    best_individual = population[0]
    routes = split_routes(best_individual)

    roteiros: list[RoteiroResult] = []

    total_distancia_operacao = 0.0
    for vehicle_idx, route in enumerate(routes):
        veiculo_obj = veiculos[vehicle_idx] if vehicle_idx < len(veiculos) else None
        vid = veiculo_obj.id if veiculo_obj else vehicle_idx

        if not route:
            roteiros.append(
                RoteiroResult(
                    veiculo_id=vid,
                    distancia_total_m=0.0,
                    prioridade_penalty=0.0,
                    paradas=[],
                )
            )
            continue

        path_coords = [(s.latitude, s.longitude) for s in route]

        dist_m = calculate_distance(
            path=path_coords,
            origin=origin,
            distance_matrix=distance_matrix
        )

        total_distancia_operacao += dist_m

        priorities_list = [int(s.prioridade) for s in route]

        penalty = weighted_inversion_penalty(priorities_list)

        # Montagem das paradas para o retorno da API
        paradas = [
            ParadaResult(insumo_id=stop.id, sequencia=order)
            for order, stop in enumerate(route, start=1)
        ]

        roteiros.append(
            RoteiroResult(
                veiculo_id=vid,
                distancia_total_m=round(dist_m, 2),
                prioridade_penalty=round(penalty, 4),
                paradas=paradas,
            )
        )

    solucao = SolucaoResult(
        fitness_distancia=round(total_distancia_operacao, 2),
        fitness_prioridade=round(best_metrics.get('prioridade_penalty', 0.0), 4),
        ranking=4,
        objetivo_destaque="tsp",
        roteiros=roteiros,
    )

    return [solucao]

async def create_optimization_job(
    db: AsyncSession,
    *,
    insumo_data: list[InsumoData],
    veiculo_data: list[VeiculoData],
    insumo_ids: list[int],
    data_programada: date,
    origin: tuple[float, float],
    nsga2_config: NSGA2Config | None = None,
    tsp_config: TPSConfig | None = None,
) -> Roteirizacao:
    """Persist a roteirização as *pendente* and schedule background optimization."""
    if nsga2_config is None:
        nsga2_config = NSGA2Config()
    if tsp_config is None:
        tsp_config = TPSConfig()
    roteirizacao = Roteirizacao(
        status=RoteirizacaoStatus.PENDENTE,
        origem_lat=origin[0],
        origem_lon=origin[1],
        config_algoritmo={
            "nsga2": nsga2_config.to_dict(),
            "tsp": tsp_config.to_dict(),
        },
        veiculo_ids=[v.id for v in veiculo_data],
        insumo_ids=insumo_ids,
        data_programada=data_programada,
    )
    db.add(roteirizacao)
    await db.commit()
    await db.refresh(roteirizacao)
    asyncio.create_task(
        process_optimization_job(
            roteirizacao.id,
            insumo_data,
            veiculo_data,
            origin,
            nsga2_config,
            tsp_config,
        )
    )
    return roteirizacao


async def process_optimization_job(
    roteirizacao_id: int,
    insumo_data: list[InsumoData],
    veiculo_data: list[VeiculoData],
    origin: tuple[float, float],
    nsga2_config: NSGA2Config,
    tsp_config: TPSConfig,
) -> None:
    try:
        async with async_session() as db:
            roteirizacao = await db.get(Roteirizacao, roteirizacao_id)
            if roteirizacao is None:
                logger.error(
                    "Roteirização %s não encontrada ao iniciar otimização",
                    roteirizacao_id,
                )
                return
            roteirizacao.status = RoteirizacaoStatus.EXECUTANDO
            await db.commit()

        nsga2_results, tsp_results = await asyncio.gather(
            asyncio.to_thread(run_nsga2_optimization, insumo_data, veiculo_data, origin, nsga2_config),
            asyncio.to_thread(run_tps_optimization, insumo_data, veiculo_data, origin, tsp_config),
        )

        async with async_session() as db:
            roteirizacao = await db.get(Roteirizacao, roteirizacao_id)
            if roteirizacao is None:
                logger.error(
                    "Roteirização %s não encontrada após otimização", roteirizacao_id
                )
                return

            def _persist_solucoes(results: list[SolucaoResult], algoritmo: SolucaoAlgoritmo) -> None:
                for sr in results:
                    sol = Solucao(
                        roteirizacao_id=roteirizacao_id,
                        algoritmo=algoritmo,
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
                            rot.paradas.append(
                                Parada(insumo_id=pr.insumo_id, sequencia=pr.sequencia)
                            )
                        sol.roteiros.append(rot)
                    db.add(sol)

            _persist_solucoes(nsga2_results, SolucaoAlgoritmo.NSGA2)
            _persist_solucoes(tsp_results, SolucaoAlgoritmo.TSP)
            roteirizacao.status = RoteirizacaoStatus.CONCLUIDA
            await db.commit()
    except Exception as exc:
        async with async_session() as db:
            roteirizacao = await db.get(Roteirizacao, roteirizacao_id)
            if roteirizacao is not None:
                roteirizacao.status = RoteirizacaoStatus.FALHA
                roteirizacao.error_message = str(exc)
                await db.commit()
        logger.exception("Otimização falhou para roteirização %s", roteirizacao_id)
