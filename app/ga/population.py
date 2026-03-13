from typing import List, Tuple

import random

from app.ga.distance_matrix import DistanceMatrix


def generate_random_population(
    cities_location: List[Tuple[float, float]],
    population_size: int,
) -> List[List[Tuple[float, float]]]:
    """
    Generate a random population of routes for a given set of cities.

    Parameters:
    - cities_location (List[Tuple[float, float]]): A list of tuples representing the locations of cities,
      where each tuple contains the latitude and longitude.
    - population_size (int): The size of the population, i.e., the number of routes to generate.

    Returns:
    List[List[Tuple[float, float]]]: A list of routes, where each route is represented as a list of city locations.
    """
    return [random.sample(cities_location, len(cities_location)) for _ in range(population_size)]


def generate_nearest_neighbour_route(
    cities: List[Tuple[float, float]],
    distance_matrix: DistanceMatrix,
    population_size: int,
) -> List[List[Tuple[float, float]]]:
    """
    TODO: Generate a population seeded using a nearest-neighbour heuristic.
    """
    raise NotImplementedError(
        "generate_nearest_neighbour_route is not implemented yet. "
        "Use generate_random_population for now.",
    )


def generate_convex_hull_population(
    cities: List[Tuple[float, float]],
    distance_matrix: DistanceMatrix,
    population_size: int,
) -> List[List[Tuple[float, float]]]:
    """
    TODO: Generate a population seeded using a convex-hull based heuristic.
    """
    raise NotImplementedError(
        "generate_convex_hull_population is not implemented yet. "
        "Use generate_random_population for now.",
    )


def generate_hybrid_population(
    cities: List[Tuple[float, float]],
    distance_matrix: DistanceMatrix,
    population_size: int,
) -> List[List[Tuple[float, float]]]:
    """
    TODO: Generate a hybrid population combining random, nearest-neighbour, and convex-hull heuristics.
    """
    raise NotImplementedError(
        "generate_hybrid_population is not implemented yet. "
        "Use generate_random_population for now.",
    )

