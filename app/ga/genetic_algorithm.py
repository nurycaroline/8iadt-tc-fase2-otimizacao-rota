import csv
import random
from typing import Dict, List, Tuple

from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import (
    calculate_distance,
    calculate_fitness,
    calculate_normalized_priority_fitness,
)
from app.ga.individual import Individual, Stop
from app.ga.operators.crossover import order_crossover
from app.ga.operators.mutation import mutate
from app.ga.operators.selection import select_parents, select_random_top_parents, select_roulette_parents
from app.ga.population import generate_random_population

default_problems = {
    5: [(733, 251), (706, 87), (546, 97), (562, 49), (576, 253)],
    10:[(470, 169), (602, 202), (754, 239), (476, 233), (468, 301), (522, 29), (597, 171), (487, 325), (746, 232), (558, 136)],
    12:[(728, 67), (560, 160), (602, 312), (712, 148), (535, 340), (720, 354), (568, 300), (629, 260), (539, 46), (634, 343), (491, 135), (768, 161)],
    15:[(512, 317), (741, 72), (552, 50), (772, 346), (637, 12), (589, 131), (732, 165), (605, 15), (730, 38), (576, 216), (589, 381), (711, 387), (563, 228), (494, 22), (787, 288)]
}


def get_coordinates_from_csv(csv_path: str) -> List[Tuple[float, float]]:
    """
    Read coordinates from a CSV file and return them as a list of tuples.
    
    Parameters:
    - csv_path (str): Path to the CSV file containing latitude and longitude columns.
    
    Returns:
    List[Tuple[float, float]]: A list of coordinate tuples (latitude, longitude).
    """
    coordinates = []
    with open(csv_path, 'r') as file:
        csv_reader = csv.DictReader(file)
        for row in csv_reader:
            lat = float(row['latitude'])
            lon = float(row['longitude'])
            coordinates.append((lat, lon))
    return coordinates

def get_csv_data(csv_path: str) -> List[Dict[str, str]]:
    """
    Read coordinates from a CSV file and return them as a list of dictionaries.

    Parameters:
    - csv_path (str): Path to the CSV file containing latitude and longitude columns.

    Returns:
    List[Dict[str, str]]: A list of dictionaries, each representing a row with column names as keys.
    """
    with open(csv_path, 'r') as file:
        csv_reader = csv.DictReader(file)
        return list(csv_reader)

def _individual_distance(
    individual: Individual,
    origin: Tuple[float, float],
    distance_matrix: DistanceMatrix,
) -> float:
    """Sum route distances across all vehicle routes in an individual."""
    return sum(
        calculate_distance([s.coord for s in stops], origin, distance_matrix)
        for stops in individual.routes.values()
    )


def _individual_priority_fitness(
    individual: Individual,
    priority_limits: Dict[int, Tuple[float, float]],
) -> float:
    """Average normalized priority fitness across all vehicle routes."""
    scores = [
        calculate_normalized_priority_fitness(
            [s.priority for s in stops],
            *priority_limits[vid],
        )
        for vid, stops in individual.routes.items()
    ]
    return sum(scores) / len(scores)


def evaluate_population(
    population: list[Individual],
    origin: Tuple[float, float],
    distance_matrix: DistanceMatrix,
    priority_limits: Dict[int, Tuple[float, float]],
    distance_weight: float,
    priority_weight: float,
) -> None:
    """
    Evaluate all individuals in the population, setting fitness and distance in-place.

    Two-pass: distances first (needed for population-wide normalization), then fitness.
    """
    distances = [_individual_distance(ind, origin, distance_matrix) for ind in population]
    min_dist, max_dist = min(distances), max(distances)

    for ind, dist in zip(population, distances):
        ind.distance = dist
        ind.fitness = calculate_fitness(
            distance=dist,
            path_priorities=[s.priority for s in ind.all_stops],
            distance_weight=distance_weight,
            priority_weight=priority_weight,
            min_distance=min_dist,
            max_distance=max_dist,
            min_priority_fitness=min(lo for lo, _ in priority_limits.values()),
            max_priority_fitness=max(hi for _, hi in priority_limits.values()),
        )


def sort_population(population: list[Individual]) -> list[Individual]:
    """Sort population by fitness ascending (lower is better)."""
    return sorted(population, key=lambda ind: ind.fitness or float("inf"))


def process_generation(
    population: list[Individual],
    origin: Tuple[float, float],
    distance_matrix: DistanceMatrix,
    priority_limits: Dict[int, Tuple[float, float]],
    distance_weight: float,
    priority_weight: float,
    mutation_probability: float,
    population_size: int,
    best_fitness_values: List[float],
    best_distance_values: List[float],
    best_priority_fitness_values: List[float],
) -> Tuple[
    list[Individual],
    List[float],
    List[float],
    List[float],
]:
    """
    Run one GA generation step and update population and tracking metrics.

    Pure with respect to inputs/outputs: returns updated population and metric
    histories instead of mutating global state.
    """
    evaluate_population(population, origin, distance_matrix, priority_limits, distance_weight, priority_weight)
    population = sort_population(population)

    best = population[0]
    generation = len(best_fitness_values) + 1
    print(f"Generation {generation}: Best fitness = {round(best.fitness, 2)}")

    best_fitness_values = [*best_fitness_values, best.fitness]
    best_distance_values = [*best_distance_values, best.distance]
    best_priority_fitness_values = [
        *best_priority_fitness_values,
        _individual_priority_fitness(best, priority_limits),
    ]

    new_population: list[Individual] = [best]  # elitism

    while len(new_population) < population_size:
        parent1, parent2 = select_parents(population)
        child = order_crossover(parent1, parent2)
        child = mutate(child, mutation_probability)
        new_population.append(child)

    return new_population, best_fitness_values, best_distance_values, best_priority_fitness_values
