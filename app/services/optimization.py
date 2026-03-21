"""Route optimization service using NSGA-II with joint multi-vehicle giant-tour encoding."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import calculate_distance, weighted_inversion_penalty
from app.ga.individual import Stop
from app.ga.nsga2 import NSGA2Config, Individual, evaluate, nsga2_generation
from app.ga.nsga2.population import (
    generate_hybrid,
    generate_kmeans_convex_hull,
    generate_kmeans_nearest_neighbor,
    generate_random,
)
from app.ga.nsga2.sorting import fast_non_dominated_sort

ORIGIN: Tuple[float, float] = (-23.5505, -46.6333)


@dataclass
class ParadaResult:
    insumo_id: int
    sequencia: int


@dataclass
class RoteiroResult:
    veiculo_id: int
    distancia_total_m: float
    prioridade_penalty: float
    paradas: list[ParadaResult]


@dataclass
class SolucaoResult:
    # Fitness de distância em metros.
    fitness_distancia: float
    fitness_prioridade: float
    ranking: int
    objetivo_destaque: str | None
    roteiros: list[RoteiroResult]


@dataclass
class InsumoData:
    """Minimal supply data for optimization."""

    id: int
    latitude: float
    longitude: float
    prioridade: int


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


def run_optimization(
    insumos: list[InsumoData],
    veiculo_ids: list[int],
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

    n_vehicles = len(veiculo_ids)

    stops = [
        Stop(
            id=ins.id,
            coord=(ins.latitude, ins.longitude),
            priority=ins.prioridade,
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
        evaluate(ind, origin, distance_matrix)

    # --- NSGA-II generations --------------------------------------------------
    for gen in range(config.n_generations):
        population = nsga2_generation(population, origin, distance_matrix, config, gen)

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
