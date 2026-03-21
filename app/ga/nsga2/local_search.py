"""2-opt local search for improving TSP sub-routes within an Individual."""

from __future__ import annotations

from app.ga.distance_matrix import DistanceMatrix
from app.ga.individual import Gene, Separator, Stop
from app.ga.nsga2.individual import Individual


def two_opt_route(
    route: list[Stop],
    origin: tuple[float, float],
    distance_matrix: DistanceMatrix,
) -> list[Stop]:
    """Improve a single route by repeatedly reversing segments that reduce total distance."""
    if len(route) < 3:
        return list(route)

    def _route_distance(r: list[Stop]) -> float:
        coords = [origin] + [s.coord for s in r] + [origin]
        return sum(
            distance_matrix.get_distance(coords[i], coords[i + 1])
            for i in range(len(coords) - 1)
        )

    best = list(route)
    best_dist = _route_distance(best)
    improved = True

    while improved:
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 2, len(best)):
                candidate = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                d = _route_distance(candidate)
                if d < best_dist:
                    best = candidate
                    best_dist = d
                    improved = True

    return best


def two_opt_individual(
    individual: Individual,
    origin: tuple[float, float],
    distance_matrix: DistanceMatrix,
) -> Individual:
    """Apply 2-opt to each non-empty decoded route, then rebuild the chromosome."""
    routes = individual.decode_routes()
    improved_routes = [
        two_opt_route(r, origin, distance_matrix) if r else r for r in routes
    ]

    chromosome: list[Gene] = []
    for i, route in enumerate(improved_routes):
        chromosome.extend(route)
        if i < len(improved_routes) - 1:
            chromosome.append(Separator(index=i))

    return Individual(chromosome=chromosome)
