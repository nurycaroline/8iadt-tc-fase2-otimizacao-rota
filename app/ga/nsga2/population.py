"""Population initialization strategies for the separator-based giant-tour encoding."""

from __future__ import annotations

import random

import numpy as np
from scipy.cluster.vq import kmeans2
from scipy.spatial import ConvexHull

from app.ga.distance_matrix import DistanceMatrix
from app.ga.individual import Gene, Separator, Stop
from app.ga.nsga2.individual import Individual


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _cluster_stops(stops: list[Stop], n_vehicles: int) -> list[list[Stop]]:
    """Group stops into *n_vehicles* geographic clusters via k-means."""
    coords = np.array([s.coord for s in stops])
    _, labels = kmeans2(coords, n_vehicles, minit="points")
    clusters: list[list[Stop]] = [[] for _ in range(n_vehicles)]
    for stop, label in zip(stops, labels):
        clusters[int(label)].append(stop)
    # Shuffle cluster order for diversity across repeated calls
    random.shuffle(clusters)
    return clusters


def _build_chromosome(clusters: list[list[Stop]]) -> list[Gene]:
    """Interleave ordered clusters with Separator tokens."""
    chromosome: list[Gene] = []
    for i, cluster in enumerate(clusters):
        chromosome.extend(cluster)
        if i < len(clusters) - 1:
            chromosome.append(Separator(index=i))
    return chromosome


def _convex_hull_order(
    stops: list[Stop], distance_matrix: DistanceMatrix
) -> list[Stop]:
    """Order stops using convex-hull cheapest-insertion heuristic."""
    if len(stops) <= 3:
        result = list(stops)
        random.shuffle(result)
        return result

    coords = [s.coord for s in stops]
    coords_array = np.array(coords)

    try:
        hull = ConvexHull(coords_array)
    except Exception:
        result = list(stops)
        random.shuffle(result)
        return result

    hull_indices = list(hull.vertices)
    route_indices = hull_indices.copy()
    remaining = [i for i in range(len(coords)) if i not in route_indices]
    random.shuffle(remaining)

    for loc_idx in remaining:
        best_position = 0
        best_increase = float("inf")
        for i in range(len(route_indices)):
            a = route_indices[i]
            b = route_indices[(i + 1) % len(route_indices)]
            increase = (
                distance_matrix.get_distance(coords[a], coords[loc_idx])
                + distance_matrix.get_distance(coords[loc_idx], coords[b])
                - distance_matrix.get_distance(coords[a], coords[b])
            )
            if increase < best_increase:
                best_increase = increase
                best_position = i + 1
        route_indices.insert(best_position, loc_idx)

    return [stops[i] for i in route_indices]


def _nearest_neighbor_order(
    stops: list[Stop], distance_matrix: DistanceMatrix
) -> list[Stop]:
    """Order stops using the nearest-neighbor heuristic from a random start."""
    if len(stops) <= 1:
        return list(stops)

    coords = [s.coord for s in stops]
    n = len(coords)
    start = random.randint(0, n - 1)

    visited = [False] * n
    route_indices: list[int] = [start]
    visited[start] = True

    for _ in range(n - 1):
        current = route_indices[-1]
        nearest_idx = -1
        nearest_dist = float("inf")
        for j in range(n):
            if not visited[j]:
                d = distance_matrix.get_distance(coords[current], coords[j])
                if d < nearest_dist:
                    nearest_dist = d
                    nearest_idx = j
        visited[nearest_idx] = True
        route_indices.append(nearest_idx)

    return [stops[i] for i in route_indices]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def generate_random(
    stops: list[Stop],
    n_vehicles: int,
    population_size: int,
) -> list[Individual]:
    """Shuffle all stops and insert V-1 separators at random positions."""
    separators = [Separator(index=i) for i in range(n_vehicles - 1)]
    population: list[Individual] = []

    for _ in range(population_size):
        shuffled_stops = random.sample(stops, len(stops))
        genes: list[Gene] = list(shuffled_stops)
        # Insert separators at random unique positions
        positions = sorted(random.sample(range(len(genes) + 1), len(separators)))
        for offset, (pos, sep) in enumerate(zip(positions, separators)):
            genes.insert(pos + offset, sep)
        population.append(Individual(chromosome=genes))

    return population


def generate_kmeans_convex_hull(
    stops: list[Stop],
    n_vehicles: int,
    distance_matrix: DistanceMatrix,
    population_size: int,
) -> list[Individual]:
    """K-means clustering then convex-hull insertion within each cluster."""
    population: list[Individual] = []
    for _ in range(population_size):
        clusters = _cluster_stops(stops, n_vehicles)
        ordered = [
            _convex_hull_order(c, distance_matrix) if c else c for c in clusters
        ]
        population.append(Individual(chromosome=_build_chromosome(ordered)))
    return population


def generate_kmeans_nearest_neighbor(
    stops: list[Stop],
    n_vehicles: int,
    distance_matrix: DistanceMatrix,
    population_size: int,
) -> list[Individual]:
    """K-means clustering then nearest-neighbor ordering within each cluster."""
    population: list[Individual] = []
    for _ in range(population_size):
        clusters = _cluster_stops(stops, n_vehicles)
        ordered = [
            _nearest_neighbor_order(c, distance_matrix) if c else c for c in clusters
        ]
        population.append(Individual(chromosome=_build_chromosome(ordered)))
    return population


def generate_hybrid(
    stops: list[Stop],
    n_vehicles: int,
    distance_matrix: DistanceMatrix,
    population_size: int,
    *,
    random_rate: float = 0.4,
    kmeans_nn_rate: float = 0.3,
    kmeans_hull_rate: float = 0.3,
) -> list[Individual]:
    """Mix of random, k-means+NN, and k-means+convex-hull strategies."""
    n_random = int(population_size * random_rate)
    n_nn = int(population_size * kmeans_nn_rate)
    n_hull = population_size - n_random - n_nn

    return (
        generate_random(stops, n_vehicles, n_random)
        + generate_kmeans_nearest_neighbor(stops, n_vehicles, distance_matrix, n_nn)
        + generate_kmeans_convex_hull(stops, n_vehicles, distance_matrix, n_hull)
    )
