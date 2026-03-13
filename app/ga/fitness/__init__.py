from app.ga.utils import normalize_or_clamp

from .distance import calculate_distance
from .priority_penalty import (
    calculate_normalized_priority_fitness,
    get_positional_fitness_limits,
)


def calculate_fitness(
    distance: float,
    path_priorities: list[int],
    distance_weight: float,
    priority_weight: float,
    min_distance: float,
    max_distance: float,
    min_priority_fitness: float,
    max_priority_fitness: float,
) -> float:
    """
    Combined fitness (lower is better): weighted sum of normalized distance and inverted priority score.
    """
    norm_distance = normalize_or_clamp(distance, min_distance, max_distance)
    priority_score = calculate_normalized_priority_fitness(
        path_priorities, min_priority_fitness, max_priority_fitness
    )
    return distance_weight * norm_distance + priority_weight * (1 - priority_score)


__all__ = [
    "calculate_distance",
    "calculate_normalized_priority_fitness",
    "get_positional_fitness_limits",
    "calculate_fitness",
]
