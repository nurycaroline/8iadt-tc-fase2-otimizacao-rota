import random
from typing import List, Tuple

import numpy as np
from scipy.spatial import ConvexHull

from app.ga.distance_matrix import DistanceMatrix
from app.ga.individual import Individual, Stop


def generate_random_population(
    routes: dict[int, list[Stop]],
    population_size: int,
) -> list[Individual]:
    """
    Generate a random population by independently shuffling each vehicle's stop list.

    Parameters:
    - routes: base assignment of stops per vehicle (vehicle_id -> ordered stops).
      Stops must already carry their IDs; this function only shuffles order.
    - population_size: number of individuals to generate.
    """
    population = []
    for _ in range(population_size):
        shuffled = {vid: random.sample(stops, len(stops)) for vid, stops in routes.items()}
        population.append(Individual(routes=shuffled))
    return population


def generate_convex_hull_population(
    stops: list[Stop],
    distance_matrix: DistanceMatrix,
    population_size: int,
) -> list[Individual]:
    """
    Generate a population seeded using a convex-hull insertion heuristic.

    Strategy:
    1. Compute the convex hull of all stop coordinates.
    2. Use hull stops as the route skeleton.
    3. Insert remaining stops at the position that causes the smallest distance increase.
    """
    locations = [s.coord for s in stops]
    locations_array = np.array(locations)
    population = []

    for _ in range(population_size):

        # ConvexHull retorna os índices das localizações que formam o polígono convexo externo.
        hull = ConvexHull(locations_array)

        # Lista de índices das localizações do hull
        hull_indices = list(hull.vertices)

        # A rota começa com as localizações do hull
        route_indices = hull_indices.copy()

        remaining = [i for i in range(len(locations)) if i not in route_indices]

        # embaralhar para gerar diversidade na população
        random.shuffle(remaining)


        for location_idx in remaining:
            best_position = None
            best_increase = float("inf")
            
            # testar todas as posições possíveis da rota
            for i in range(len(route_indices)):
                a = route_indices[i]
                b = route_indices[(i + 1) % len(route_indices)]
                increase = (
                    distance_matrix.get_distance(locations[a], locations[location_idx])
                    + distance_matrix.get_distance(locations[location_idx], locations[b])
                    - distance_matrix.get_distance(locations[a], locations[b])
                )

                # verificar se essa é a melhor posição
                if increase < best_increase:
                    best_increase = increase
                    best_position = i + 1

            route_indices.insert(best_position, location_idx)

        route = [stops[i] for i in route_indices]
        population.append(Individual(routes={0: route}))

    return population


def generate_nearest_neighbour_route(
    stops: list[Stop],
    distance_matrix: DistanceMatrix,
    population_size: int,
) -> list[Individual]:
    """
    Generate a population seeded using the nearest-neighbour heuristic.

    Starts from a random stop and greedily visits the closest unvisited stop each step.
    """
    coords = [s.coord for s in stops]
    n = len(coords)
    population = []

    for _ in range(population_size):
        start = random.randint(0, n - 1)

        # Using Backtracking to generate a route based on the nearest neighbour heuristic

        visited = [False] * n
        route_indices = []
        current_stop_idx = start
        visited[current_stop_idx] = True
        route_indices.append(current_stop_idx)

        for _ in range(n - 1):
            nearest_stop_idx = None
            nearest_dist = float("inf")

            # Find the nearest unvisited location
            for j in range(n):
                if not visited[j]:
                    d = distance_matrix.get_distance(coords[current_stop_idx], coords[j]) # type: ignore - current is guaranteed to be set
                    if d < nearest_dist:
                        nearest_dist = d
                        nearest_stop_idx = j
            visited[nearest_stop_idx] = True # type: ignore - nearest is guaranteed to be set in the loop above
            route_indices.append(nearest_stop_idx)
            current_stop_idx = nearest_stop_idx

        route = [stops[i] for i in route_indices]
        population.append(Individual(routes={0: route}))

    return population


def generate_hybrid_population(
    stops: list[Stop],
    distance_matrix: DistanceMatrix,
    population_size: int,
    *,
    random_rate: float | None = None,
    nearest_neighbor_rate: float | None = None,
    convex_hull_rate: float | None = None,
) -> list[Individual]:
    """
    Generate a hybrid population using three seeding strategies.

    Default split: 40% random, 30% nearest-neighbour, 30% convex-hull.
    If any rate is provided, all three must be provided and must sum to 1.0.
    """
    custom_rates = [random_rate, nearest_neighbor_rate, convex_hull_rate]
    n_provided = sum(r is not None for r in custom_rates)

    if 0 < n_provided < 3:
        raise ValueError(
            "Provide rates for all three strategies or none: "
            "random_rate, nearest_neighbor_rate, convex_hull_rate."
        )
    if n_provided == 3:
        for name, r in zip(
            ("random_rate", "nearest_neighbor_rate", "convex_hull_rate"), custom_rates
        ):
            if not (0 <= r <= 1):
                raise ValueError(f"{name} must be between 0 and 1, got {r}.")
        if abs(sum(custom_rates) - 1.0) > 1e-9:
            raise ValueError(f"Rates must sum to 1.0, got {sum(custom_rates)}.")

    r_frac = random_rate or 0.4
    nn_frac = nearest_neighbor_rate or 0.3

    n_random = int(population_size * r_frac)
    n_nearest = int(population_size * nn_frac)
    n_hull = population_size - n_random - n_nearest

    return (
        generate_random_population({0: stops}, n_random)
        + generate_nearest_neighbour_route(stops, distance_matrix, n_nearest)
        + generate_convex_hull_population(stops, distance_matrix, n_hull)
    )
