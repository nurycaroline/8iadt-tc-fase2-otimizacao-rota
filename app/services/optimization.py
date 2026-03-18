"""Serviço de otimização de rotas usando algoritmo genético."""

from dataclasses import dataclass
from typing import Tuple

from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import (
    calculate_distance,
    calculate_fitness,
    calculate_normalized_priority_fitness,
    get_positional_fitness_limits,
)
from app.ga.genetic_algorithm import process_generation, sort_population
from app.ga.individual import Individual, Stop
from app.ga.population import generate_random_population

# Parâmetros fixos do GA
POPULATION_SIZE = 180
MUTATION_PROBABILITY = 0.5
DISTANCE_WEIGHT = 0.3
PRIORITY_WEIGHT = 0.7
N_GENERATIONS = 1000
TOP_N = 3

# Origem fixa (primeira linha do data.csv)
ORIGIN: Tuple[float, float] = (-23.5505, -46.6333)


@dataclass
class RotaResult:
    """Resultado de uma rota otimizada para um veículo."""

    veiculo_id: int
    ranking: int
    insumo_ids_ordenados: list[str]
    coordenadas: list[list[float]]
    distancia_total_km: float
    prioridade_fitness: float
    fitness: float


@dataclass
class InsumoData:
    """Dados mínimos de um insumo para otimização."""

    id: int
    latitude: float
    longitude: float
    prioridade: int


def distribute_insumos(
    insumos: list[InsumoData],
    veiculo_ids: list[int],
) -> dict[int, list[InsumoData]]:
    """Distribui insumos entre veículos via round-robin por prioridade (alta primeiro)."""
    sorted_insumos = sorted(insumos, key=lambda i: i.prioridade)
    buckets: dict[int, list[InsumoData]] = {vid: [] for vid in veiculo_ids}
    veiculo_cycle = list(veiculo_ids)
    for idx, insumo in enumerate(sorted_insumos):
        vid = veiculo_cycle[idx % len(veiculo_cycle)]
        buckets[vid].append(insumo)
    return buckets


def _build_routes(insumos_por_veiculo: dict[int, list[InsumoData]]) -> dict[int, list[Stop]]:
    """Convert InsumoData assignments into Stop-keyed routes."""
    return {
        vid: [
            Stop(id=str(insumo.id), coord=(insumo.latitude, insumo.longitude), priority=insumo.prioridade)
            for insumo in insumos
        ]
        for vid, insumos in insumos_por_veiculo.items()
        if insumos
    }


def run_optimization(
    insumos_por_veiculo: dict[int, list[InsumoData]],
    origin: Tuple[float, float] = ORIGIN,
) -> dict[int, list[RotaResult]]:
    """Executa o GA para cada veículo e retorna as 3 melhores rotas por veículo."""
    routes = _build_routes(insumos_por_veiculo)
    if not routes:
        return {}

    all_coords = [origin] + [s.coord for stops in routes.values() for s in stops]
    distance_matrix = DistanceMatrix(all_coords, coordinate_type="gps")

    priority_limits: dict[int, tuple[float, float]] = {
        vid: get_positional_fitness_limits([s.priority for s in stops])
        for vid, stops in routes.items()
    }

    population = generate_random_population(routes, POPULATION_SIZE)
    best_fitness_values: list[float] = []
    best_distance_values: list[float] = []
    best_priority_fitness_values: list[float] = []

    for _ in range(N_GENERATIONS):
        population, best_fitness_values, best_distance_values, best_priority_fitness_values = (
            process_generation(
                population=population,
                origin=origin,
                distance_matrix=distance_matrix,
                priority_limits=priority_limits,
                distance_weight=DISTANCE_WEIGHT,
                priority_weight=PRIORITY_WEIGHT,
                mutation_probability=MUTATION_PROBABILITY,
                population_size=POPULATION_SIZE,
                best_fitness_values=best_fitness_values,
                best_distance_values=best_distance_values,
                best_priority_fitness_values=best_priority_fitness_values,
            )
        )

    population = sort_population(population)

    seen: set[tuple] = set()
    top_individuals: list[Individual] = []
    for ind in population:
        key = tuple(tuple(s.id for s in stops) for stops in ind.routes.values())
        if key not in seen:
            seen.add(key)
            top_individuals.append(ind)
        if len(top_individuals) == TOP_N:
            break

    results: dict[int, list[RotaResult]] = {}

    for ranking, individual in enumerate(top_individuals, start=1):
        for vid, stops in individual.routes.items():
            route_coords = [s.coord for s in stops]
            dist = calculate_distance(route_coords, origin, distance_matrix=distance_matrix)
            path_priorities = [s.priority for s in stops]
            min_prio, max_prio = priority_limits[vid]
            prio_fit = calculate_normalized_priority_fitness(path_priorities, min_prio, max_prio)

            min_dist = min(
                calculate_distance([s.coord for s in ind.routes[vid]], origin, distance_matrix=distance_matrix)
                for ind in top_individuals
            )
            max_dist = max(
                calculate_distance([s.coord for s in ind.routes[vid]], origin, distance_matrix=distance_matrix)
                for ind in top_individuals
            )

            fit = calculate_fitness(
                distance=dist,
                path_priorities=path_priorities,
                distance_weight=DISTANCE_WEIGHT,
                priority_weight=PRIORITY_WEIGHT,
                min_distance=min_dist,
                max_distance=max_dist,
                min_priority_fitness=min_prio,
                max_priority_fitness=max_prio,
            )

            coordenadas = [[origin[0], origin[1]]]
            insumo_ids_ordenados: list[str] = []
            for stop in stops:
                coordenadas.append([stop.coord[0], stop.coord[1]])
                insumo_ids_ordenados.append(stop.id)
            coordenadas.append([origin[0], origin[1]])

            results.setdefault(vid, []).append(RotaResult(
                veiculo_id=vid,
                ranking=ranking,
                insumo_ids_ordenados=insumo_ids_ordenados,
                coordenadas=coordenadas,
                distancia_total_km=round(dist / 1000, 2),
                prioridade_fitness=round(prio_fit, 4),
                fitness=round(fit, 4),
            ))

    return results
