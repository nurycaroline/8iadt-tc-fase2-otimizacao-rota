import random
from typing import List, Tuple

import numpy as np
from scipy.spatial import ConvexHull

from app.ga.distance_matrix import DistanceMatrix


def generate_random_population(
    locations: List[Tuple[float, float]],
    population_size: int,
) -> List[List[Tuple[float, float]]]:
    """
    Generate a random population of routes for a given set of locations.

    Parameters:
    - cities_location (List[Tuple[float, float]]): A list of tuples representing the locations,
      where each tuple contains the latitude and longitude.
    - population_size (int): The size of the population, i.e., the number of routes to generate.

    Returns:
    List[List[Tuple[float, float]]]: A list of routes, where each route is represented as a list of locations.
    """
    return [random.sample(locations, len(locations)) for _ in range(population_size)]


def generate_convex_hull_population(
    locations, distance_matrix, population_size
) -> List[List[Tuple[float, float]]]:
    """
    Gera uma população inicial para o algoritmo genético usando
    a heurística baseada em Convex Hull.

    Parameters:
        - locations (List[Tuple[float, float]]): A list of tuples representing the locations,
        where each tuple contains the latitude and longitude.
        - distance_matrix (DistanceMatrix): A precomputed distance matrix for the locations.
        - population_size (int): The size of the population, i.e., the number of routes
        to generate.
    Returns:
        List[List[Tuple[float, float]]]: A list of routes, where each route is
        represented as a list of locations, generated usando a heurística de inserção do Convex Hull.

    Estratégia:
    1. Calcula o Convex Hull das localizações (pontos externos).
    2. Usa essas localizações como base da rota.
    3. Insere as localizações internas na posição que causa o menor aumento
       na distância total da rota.

    """

    population = []

    # Converte lista de localizações para array (necessário para ConvexHull)
    locations_array = np.array(locations)

    for _ in range(population_size):

        # ConvexHull retorna os índices das localizações que formam o polígono convexo externo.
        hull = ConvexHull(locations_array)

        # Lista de índices das localizações do hull
        hull_indices = list(hull.vertices)

        # A rota começa com as localizações do hull
        route_indices = hull_indices.copy()

        remaining_locations = [i for i in range(len(locations)) if i not in route_indices]

        # embaralhar para gerar diversidade na população
        random.shuffle(remaining_locations)

        for location_idx in remaining_locations:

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

        route = [locations[i] for i in route_indices]

        population.append(route)

    return population

def generate_nearest_neighbour_route(locations, distance_matrix, population_size) -> List[
    List[Tuple[float, float]]]:
    """
    Generate a population of routes using the nearest neighbour heuristic.
    Parameters:
        - locations (List[Tuple[float, float]]): A list of tuples representing the locations,
        where each tuple contains the latitude and longitude.
        - distance_matrix (DistanceMatrix): A precomputed distance matrix for the locations.
        - population_size (int): The size of the population, i.e., the number of routes
        to generate.
    Returns:
        List[List[Tuple[float, float]]]: A list of routes, where each route is
        represented as a list of locations, generated using the nearest neighbour heuristic.

    """
    n = len(locations)
    population = []

    # Generate routes using the nearest neighbour heuristic starting from random locations

    for _ in range(population_size):

        start = random.randint(0, n - 1)

        # Using Backtracking to generate a route based on the nearest neighbour heuristic

        visited = [False] * n
        route = []

        current = start
        visited[current] = True
        route.append(locations[current])

        for _ in range(n - 1):

            nearest_location = None
            nearest_distance = float("inf")

            # Find the nearest unvisited location

            for j in range(n):
                if not visited[j]:

                    d = distance_matrix.get_distance(
                        locations[current],
                        locations[j]
                    )

                    if d < nearest_distance:
                        nearest_distance = d
                        nearest_location = j

            visited[nearest_location] = True
            route.append(locations[nearest_location])
            current = nearest_location

        population.append(route)

    return population


def generate_hybrid_population(
    locations,
    distance_matrix,
    population_size,
    *,
    random_rate: float | None = None,
    nearest_neighbor_rate: float | None = None,
    convex_hull_rate: float | None = None,
) -> List[List[Tuple[float, float]]]:
    """
    Gera uma população inicial híbrida usando três estratégias:

    Por padrão: 40% Random, 30% Nearest Neighbor, 30% Convex Hull Insertion.

    Cada metodo já existente é chamado separadamente e as populações
    são combinadas em uma única população final.

    Args:
        locations: Lista de localizações (lat, lon).
        distance_matrix: Matriz de distâncias pré-computada.
        population_size: Tamanho total da população.
        random_rate: Fração da população gerada aleatoriamente (0-1).
        nearest_neighbor_rate: Fração gerada por nearest neighbor (0-1).
        convex_hull_rate: Fração gerada por convex hull insertion (0-1).

    Se qualquer um dos três rates for informado, os outros dois também devem
    ser informados, e a soma dos três deve ser 1.0.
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
        generate_random_population(locations, n_random)
        + generate_nearest_neighbour_route(locations, distance_matrix, n_nearest)
        + generate_convex_hull_population(locations, distance_matrix, n_hull)
    )
