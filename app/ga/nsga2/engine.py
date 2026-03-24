"""NSGA-II generation loop for joint multi-vehicle route optimization."""

from __future__ import annotations

import logging

from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import (
    calculate_distance,
    delivery_delay_penalty,
    weighted_inversion_penalty,
)
from app.ga.individual import Gene, Separator
from app.ga.model.veiculo_data import VeiculoData
from app.ga.nsga2.config import NSGA2Config
from app.ga.nsga2.individual import Individual
from app.ga.nsga2.local_search import two_opt_individual
from app.ga.nsga2.selection import tournament_select_parents
from app.ga.nsga2.sorting import crowding_distance_assignment, fast_non_dominated_sort
from app.ga.operators.crossover import _order_crossover_stops
from app.ga.operators.mutation import _mutate_genes

logger = logging.getLogger(__name__)


def evaluate(
    individual: Individual,
    origin: tuple[float, float],
    distance_matrix: DistanceMatrix,
    veiculos: list[VeiculoData] | None = None,
    config: NSGA2Config | None = None,
) -> Individual:
    """Compute both raw objectives and capacity constraint violation from decoded routes."""
    routes = individual.decode_routes()
    delay_weight = config.delay_weight if config is not None else 1.0

    total_dist = sum(
        calculate_distance(
            [s.coord for s in route], origin, distance_matrix=distance_matrix
        )
        for route in routes
        if route
    )

    total_penalty = 0.0
    for route in routes:
        if not route:
            continue
        prios = [s.priority for s in route]
        total_penalty += weighted_inversion_penalty(prios) + delay_weight * delivery_delay_penalty(
            prios
        )

    individual.objectives = (total_dist, total_penalty)

    if veiculos:
        violation = 0.0
        for idx, route in enumerate(routes):
            if not route or idx >= len(veiculos):
                continue
            veiculo = veiculos[idx]
            total_kg = sum(s.peso_gr for s in route) / 1000.0
            total_vol = sum(s.volume_m3 for s in route)
            violation += max(0.0, total_kg - veiculo.capacidade_kg)
            violation += max(0.0, total_vol - veiculo.volume_m3)
        individual.constraint_violation = violation

    return individual


def nsga2_generation(
    population: list[Individual],
    origin: tuple[float, float],
    distance_matrix: DistanceMatrix,
    config: NSGA2Config,
    generation: int,
    veiculos: list[VeiculoData] | None = None,
) -> list[Individual]:
    """Run one NSGA-II generation and return the next population of size N."""
    pop_size = len(population)

    # 1. Create N offspring
    offspring: list[Individual] = []
    while len(offspring) < pop_size:
        p1, p2 = tournament_select_parents(population)
        child_chromosome = _order_crossover_stops(p1.chromosome, p2.chromosome)
        child_chromosome = _mutate_genes(child_chromosome, config.mutation_probability)
        child = Individual(chromosome=child_chromosome)
        evaluate(child, origin, distance_matrix, veiculos, config)
        offspring.append(child)

    # 2. Combine parent + offspring
    combined = population + offspring

    # 3. Fast non-dominated sort
    fronts = fast_non_dominated_sort(combined)

    # 4. Fill next generation front-by-front
    next_population: list[Individual] = []
    for front in fronts:
        if len(next_population) + len(front) <= pop_size:
            crowding_distance_assignment(front)
            next_population.extend(front)
        else:
            crowding_distance_assignment(front)
            front.sort(key=lambda ind: -ind.crowding_distance)
            remaining = pop_size - len(next_population)
            next_population.extend(front[:remaining])
            break

    # 5. 2-opt local search on top front individuals
    if config.two_opt_enabled and generation % config.two_opt_cadence == 0:
        front_0 = [ind for ind in next_population if ind.rank == 0]
        front_0.sort(key=lambda ind: ind.total_distance)
        n_improve = min(config.two_opt_n_individuals, len(front_0))
        for i in range(n_improve):
            improved = two_opt_individual(front_0[i], origin, distance_matrix)
            evaluate(improved, origin, distance_matrix, veiculos, config)
            if improved.dominates(front_0[i]) or improved.objectives <= front_0[i].objectives:
                idx = next_population.index(front_0[i])
                next_population[idx] = improved

    # 6. Log progress every 10 generations
    if generation % 10 == 0:
        best_dist = min(ind.total_distance for ind in next_population)
        best_pen = min(ind.total_priority_penalty for ind in next_population)
        logger.info(
            "[NSGA-II] gen=%d best_distance_m=%.1f best_priority_penalty=%.1f",
            generation, best_dist, best_pen,
        )

    return next_population
