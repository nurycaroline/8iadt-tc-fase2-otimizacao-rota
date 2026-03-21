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
class RotaResult:
    """Optimized route result for one vehicle within a Pareto solution."""

    veiculo_id: int
    ranking: int
    insumo_ids_ordenados: list[int]
    coordenadas: list[list[float]]
    distancia_total_km: float
    prioridade_penalty: float


@dataclass
class InsumoData:
    """Minimal supply data for optimization."""

    id: int
    latitude: float
    longitude: float
    prioridade: int


def run_optimization(
    insumos: list[InsumoData],
    veiculo_ids: list[int],
    origin: Tuple[float, float] = ORIGIN,
    config: NSGA2Config | None = None,
) -> list[dict[int, RotaResult]]:
    """
    Run a single joint NSGA-II optimization across all vehicles.

    Returns a list of Pareto-optimal solutions (up to config.top_n_results).
    Each solution is a dict mapping vehicle_id -> RotaResult.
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

    # --- Build results --------------------------------------------------------
    results: list[dict[int, RotaResult]] = []

    for ranking, individual in enumerate(unique, start=1):
        routes = individual.decode_routes()
        solution: dict[int, RotaResult] = {}

        for vehicle_idx, route in enumerate(routes):
            vid = veiculo_ids[vehicle_idx] if vehicle_idx < len(veiculo_ids) else vehicle_idx

            if not route:
                solution[vid] = RotaResult(
                    veiculo_id=vid,
                    ranking=ranking,
                    insumo_ids_ordenados=[],
                    coordenadas=[[origin[0], origin[1]], [origin[0], origin[1]]],
                    distancia_total_km=0.0,
                    prioridade_penalty=0.0,
                )
                continue

            route_coords = [s.coord for s in route]
            dist = calculate_distance(route_coords, origin, distance_matrix=distance_matrix)
            penalty = weighted_inversion_penalty([s.priority for s in route])

            coordenadas: list[list[float]] = [[origin[0], origin[1]]]
            insumo_ids: list[int] = []
            for stop in route:
                coordenadas.append([stop.coord[0], stop.coord[1]])
                insumo_ids.append(stop.id)
            coordenadas.append([origin[0], origin[1]])

            solution[vid] = RotaResult(
                veiculo_id=vid,
                ranking=ranking,
                insumo_ids_ordenados=insumo_ids,
                coordenadas=coordenadas,
                distancia_total_km=round(dist / 1000, 2),
                prioridade_penalty=round(penalty, 4),
            )

        results.append(solution)

    return results
