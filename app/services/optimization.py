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
from app.ga.nsga2.balance_metrics import (
    BalanceMetric,
    l2_normalized_balance_score,
    sum_normalized_balance_score,
)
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
# Funções puras usadas ao persistir solução (custos, cumulativos por trecho, percentis P1).
from app.services.solution_metrics import (
    p1_solution_percentiles,
    route_cost_and_time,
    route_leg_cumulatives,
)

logger = logging.getLogger(__name__)

ORIGIN: Tuple[float, float] = (-23.5505, -46.6333)


def _archetype_label_sort_key(lab: str) -> tuple[int, int]:
    """Order rows: distancia → prioridade → equilibrada; ambos first when paired with equilibrada."""
    return {
        "distancia": (0, 0),
        "prioridade": (0, 1),
        "ambos": (0, 0),
        "equilibrada": (1, 0),
    }[lab]


def collect_nsga2_archetype_pairs(
    unique: list[Individual],
    *,
    balance_metric: BalanceMetric,
) -> list[tuple[Individual, str]]:
    """
    At most three (Individual, objetivo_destaque) pairs from the full deduped rank-0 front.

    Labels per index: ``distancia``, ``prioridade``, ``ambos``, ``equilibrada``, or unlabelled.
    ``equilibrada`` uses :func:`app.ga.nsga2.balance_metrics.sum_normalized_balance_score`
    when ``balance_metric`` is ``\"sum_normalized\"``, matching the NSGA-II visualizer;
    use ``\"l2_normalized\"`` for the older Euclidean rule.
    """
    if not unique:
        return []
    n = len(unique)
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
    if candidates:

        def balance_score(i: int) -> float:
            if balance_metric == "sum_normalized":
                return sum_normalized_balance_score(dists, prios, i)
            return l2_normalized_balance_score(dists, prios, i)

        idx_bal = min(candidates, key=lambda i: (balance_score(i), i))
        labels[idx_bal] = "equilibrada"

    indexed = [
        (i, unique[i], lab)
        for i, lab in enumerate(labels)
        if lab is not None
    ]
    indexed.sort(key=lambda t: (_archetype_label_sort_key(t[2]), t[0]))
    return [(ind, lab) for _, ind, lab in indexed]


def init_nsga2_population(
    insumos: list[InsumoData],
    veiculos: list[VeiculoData],
    origin: Tuple[float, float] = ORIGIN,
    config: NSGA2Config | None = None,
) -> tuple[list[Individual], DistanceMatrix]:
    """
    Build and evaluate the NSGA-II initial population.

    Returns the population and its distance matrix so callers can advance generations externally.
    """
    if config is None:
        config = NSGA2Config()

    if not insumos:
        return [], DistanceMatrix([origin], coordinate_type="gps")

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
        evaluate(ind, origin, distance_matrix, veiculos, config)

    return population, distance_matrix


def init_tps_population(
    insumos: list[InsumoData],
    veiculos: list[VeiculoData],
    origin: Tuple[float, float] = ORIGIN,
    config: TPSConfig | None = None,
) -> tuple[list, DistanceMatrix, FitnessNormalizer, AdaptivePenalty]:
    """
    Build the TPS initial population.

    Returns (population, distance_matrix, normalizer, penalty) so callers can advance generations externally.
    """
    if config is None:
        config = TPSConfig()

    if not insumos:
        return [], DistanceMatrix([origin], coordinate_type="gps"), FitnessNormalizer(), AdaptivePenalty()

    if config.population_size_proportion is not None:
        # Heuristic: population size proportional to number of stops (+1 for origin)
        config.population_size = int(len(insumos) + 1) * config.population_size_proportion

    origem_dict = {
        "id": 0,
        "latitude": origin[0],
        "longitude": origin[1],
        "prioridade": 0,
        "volume_m3": 0,
        "peso_gr": 0,
    }
    insumos_com_origem = [InsumoData(**origem_dict)] + insumos
    all_locations = [(d.latitude, d.longitude) for d in insumos_com_origem]
    distance_matrix = DistanceMatrix(all_locations, coordinate_type="gps")

    population = generate_initial_population_delimiter(insumos, veiculos, distance_matrix, config)

    return population, distance_matrix


def run_nsga2_optimization(
    insumos: list[InsumoData],
    veiculos: list[VeiculoData],
    origin: Tuple[float, float] = ORIGIN,
    config: NSGA2Config | None = None,
) -> list[SolucaoResult]:
    """
    Run a single joint NSGA-II optimization across all vehicles.

    Returns at most three NSGA-II archetypes on the deduplicated Pareto front (rank 0).
    """
    if config is None:
        config = NSGA2Config()

    if not insumos:
        return []

    veiculo_ids = [v.id for v in veiculos]
    population, distance_matrix = init_nsga2_population(insumos, veiculos, origin, config)

    # --- NSGA-II generations --------------------------------------------------
    for gen in range(config.n_generations):
        population = nsga2_generation(population, origin, distance_matrix, config, gen, veiculos)

    # --- Extract Pareto front (rank 0) ----------------------------------------
    fronts = fast_non_dominated_sort(population)
    front_0 = fronts[0] if fronts else []
    front_0.sort(key=lambda ind: ind.total_distance)

    # Deduplicate
    seen: set[tuple] = set()
    unique: list[Individual] = []
    for ind in front_0:
        key = tuple(g.id if isinstance(g, Stop) else f"SEP{g.index}" for g in ind.chromosome)
        if key not in seen:
            seen.add(key)
            unique.append(ind)

    archetype_pairs = collect_nsga2_archetype_pairs(
        unique, balance_metric=config.balance_metric
    )
    results: list[SolucaoResult] = []

    for ranking, (individual, objetivo_destaque) in enumerate(archetype_pairs, start=1):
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

    population, distance_matrix = init_tps_population(
        insumos, veiculos, origin, config
    )

    best_metrics = {}

    normalizer = FitnessNormalizer()
    penalty = AdaptivePenalty()

    for gen in range(config.n_generations):
        population, best_metrics = tps_multi_generation(
            population,
            origin,
            distance_matrix,
            gen,
            config,
            veiculos,
            normalizer,
            penalty,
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


def _aggregate_solution_metrics(
    roteiros: list[Roteiro],
    p1_arrival_minutes: list[float],
) -> tuple[float, float | None, float | None, float | None]:
    """Soma custos dos roteiros e percentis P1 a partir dos tempos de chegada coletados."""
    custo_total = sum(r.custo_total_reais for r in roteiros)
    p1_u, p1_75, p1_90 = p1_solution_percentiles(p1_arrival_minutes)
    return custo_total, p1_u, p1_75, p1_90


def _roteiros_from_solucao_result(
    sr: SolucaoResult,
    *,
    origin: tuple[float, float],
    veiculo_map: dict[int, VeiculoData],
    distance_matrix: DistanceMatrix,
    insumo_data_map: dict[int, InsumoData],
) -> tuple[list[Roteiro], list[float]]:
    """Materializa ORM Roteiro/Parada + lista de minutos cumulativos nas paradas P1 (para agregação)."""
    roteiros_db: list[Roteiro] = []
    p1_arrivals: list[float] = []
    for rr in sr.roteiros:
        v = veiculo_map[rr.veiculo_id]
        custo, tempo_min = route_cost_and_time(
            rr.distancia_total_m, v.custo_por_km, v.velocidade_media_kmh
        )
        paradas_ordered = sorted(rr.paradas, key=lambda p: p.sequencia)
        ordered_coords = [
            (insumo_data_map[pr.insumo_id].latitude, insumo_data_map[pr.insumo_id].longitude)
            for pr in paradas_ordered
        ]
        cumul = (
            route_leg_cumulatives(origin, ordered_coords, distance_matrix, v.velocidade_media_kmh)
            if ordered_coords
            else []
        )
        rot = Roteiro(
            veiculo_id=rr.veiculo_id,
            distancia_total_m=rr.distancia_total_m,
            prioridade_penalty=rr.prioridade_penalty,
            custo_total_reais=custo,
            tempo_viagem_minutos=tempo_min,
        )
        for pr in paradas_ordered:
            dist_km, tempo_c = cumul[pr.sequencia - 1]
            if insumo_data_map[pr.insumo_id].prioridade == 1:
                p1_arrivals.append(tempo_c)
            rot.paradas.append(
                Parada(
                    insumo_id=pr.insumo_id,
                    sequencia=pr.sequencia,
                    distancia_cumulativa_km=dist_km,
                    tempo_cumulativo_minutos=tempo_c,
                )
            )
        roteiros_db.append(rot)
    return roteiros_db, p1_arrivals


async def create_optimization_job(
    db: AsyncSession,
    *,
    insumo_data: list[InsumoData],
    veiculo_data: list[VeiculoData],
    insumo_ids: list[int],
    data_programada: date,
    cidade_origem: str,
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
        cidade_origem=cidade_origem,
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

            # --- Métricas para persistência (mesmos insumos/veículos da otimização) ---
            # id -> VeiculoData enfileirado no job (custo/km e velocidade iguais aos do GA/TSP).
            veiculo_map: dict[int, VeiculoData] = {v.id: v for v in veiculo_data}

            # Matriz GPS origem + paradas: mesma construção conceitual do NSGA-II (legados em metros).
            insumo_coords = [(i.latitude, i.longitude) for i in insumo_data]
            persist_matrix = DistanceMatrix([origin] + insumo_coords, coordinate_type="gps")
            insumo_data_map = {i.id: i for i in insumo_data}

            def _persist_solucoes(
                results: list[SolucaoResult],
                algoritmo: SolucaoAlgoritmo,
                *,
                veiculo_map: dict[int, VeiculoData],
                distance_matrix: DistanceMatrix,
            ) -> None:
                for sr in results:
                    roteiros_db, p1_arrivals = _roteiros_from_solucao_result(
                        sr,
                        origin=origin,
                        veiculo_map=veiculo_map,
                        distance_matrix=distance_matrix,
                        insumo_data_map=insumo_data_map,
                    )
                    custo_sol, p1_u, p1_75, p1_90 = _aggregate_solution_metrics(
                        roteiros_db, p1_arrivals
                    )
                    sol = Solucao(
                        roteirizacao_id=roteirizacao_id,
                        algoritmo=algoritmo,
                        fitness_distancia=sr.fitness_distancia,
                        fitness_prioridade=sr.fitness_prioridade,
                        ranking=sr.ranking,
                        objetivo_destaque=sr.objetivo_destaque,
                        custo_total_reais=custo_sol,
                        p1_ultima_entrega_minutos=p1_u,
                        p1_percentil_75_minutos=p1_75,
                        p1_percentil_90_minutos=p1_90,
                    )
                    for rot in roteiros_db:
                        sol.roteiros.append(rot)
                    db.add(sol)

            # Persistência NSGA-II e TSP (mesma função; difere apenas algoritmo no ORM).
            _persist_solucoes(
                nsga2_results,
                SolucaoAlgoritmo.NSGA2,
                veiculo_map=veiculo_map,
                distance_matrix=persist_matrix,
            )
            _persist_solucoes(
                tsp_results,
                SolucaoAlgoritmo.TSP,
                veiculo_map=veiculo_map,
                distance_matrix=persist_matrix,
            )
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
