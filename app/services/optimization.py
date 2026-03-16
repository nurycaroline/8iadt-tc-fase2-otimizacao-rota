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
    insumo_ids_ordenados: list[int]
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


def run_optimization(
    insumos_por_veiculo: dict[int, list[InsumoData]],
    origin: Tuple[float, float] = ORIGIN,
) -> dict[int, list[RotaResult]]:
    """Executa o GA para cada veículo e retorna as 3 melhores rotas por veículo."""
    results: dict[int, list[RotaResult]] = {}

    for veiculo_id, insumos in insumos_por_veiculo.items():
        if not insumos:
            continue

        cities = [(ins.latitude, ins.longitude) for ins in insumos]
        priorities = [ins.prioridade for ins in insumos]
        priority_map = {city: prio for city, prio in zip(cities, priorities)}
        coord_to_insumo_id = {(ins.latitude, ins.longitude): ins.id for ins in insumos}

        all_cities = [origin] + cities
        distance_matrix = DistanceMatrix(all_cities, coordinate_type="gps")

        min_prio, max_prio = get_positional_fitness_limits(priorities)

        population = generate_random_population(cities, POPULATION_SIZE)
        best_fitness_values: list[float] = []
        best_distance_values: list[float] = []
        best_priority_fitness_values: list[float] = []

        for _ in range(N_GENERATIONS):
            population, best_fitness_values, best_distance_values, best_priority_fitness_values = (
                process_generation(
                    population=population,
                    origin_city=origin,
                    distance_matrix=distance_matrix,
                    priority_map=priority_map,
                    min_priority_fitness=min_prio,
                    max_priority_fitness=max_prio,
                    distance_weight=DISTANCE_WEIGHT,
                    priority_weight=PRIORITY_WEIGHT,
                    mutation_probability=MUTATION_PROBABILITY,
                    population_size=POPULATION_SIZE,
                    best_fitness_values=best_fitness_values,
                    best_distance_values=best_distance_values,
                    best_priority_fitness_values=best_priority_fitness_values,
                )
            )

        # Ordenar população final por fitness antes de extrair top N
        final_distances = [
            calculate_distance(ind, origin, distance_matrix=distance_matrix)
            for ind in population
        ]
        min_dist, max_dist = min(final_distances), max(final_distances)
        final_fitness = [
            calculate_fitness(
                distance=dist,
                path_priorities=[priority_map[coord] for coord in ind],
                distance_weight=DISTANCE_WEIGHT,
                priority_weight=PRIORITY_WEIGHT,
                min_distance=min_dist,
                max_distance=max_dist,
                min_priority_fitness=min_prio,
                max_priority_fitness=max_prio,
            )
            for dist, ind in zip(final_distances, population)
        ]
        population, final_fitness = sort_population(population, final_fitness)

        # Extrair top N indivíduos únicos
        seen: set[tuple[Tuple[float, float], ...]] = set()
        top_individuals: list[list[Tuple[float, float]]] = []
        for individual in population:
            key = tuple(individual)
            if key not in seen:
                seen.add(key)
                top_individuals.append(individual)
            if len(top_individuals) == TOP_N:
                break

        rotas: list[RotaResult] = []
        for ranking, individual in enumerate(top_individuals, start=1):
            dist = calculate_distance(individual, origin, distance_matrix=distance_matrix)
            path_priorities = [priority_map[coord] for coord in individual]
            prio_fit = calculate_normalized_priority_fitness(path_priorities, min_prio, max_prio)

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
            insumo_ids_ordenados: list[int] = []
            for coord in individual:
                coordenadas.append([coord[0], coord[1]])
                insumo_ids_ordenados.append(coord_to_insumo_id[coord])
            coordenadas.append([origin[0], origin[1]])

            rotas.append(RotaResult(
                veiculo_id=veiculo_id,
                ranking=ranking,
                insumo_ids_ordenados=insumo_ids_ordenados,
                coordenadas=coordenadas,
                distancia_total_km=round(dist / 1000, 2),
                prioridade_fitness=round(prio_fit, 4),
                fitness=round(fit, 4),
            ))

        results[veiculo_id] = rotas

    return results
