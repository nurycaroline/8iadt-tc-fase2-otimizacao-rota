from app.ga.utils import normalize_or_clamp

from .distance import calculate_distance
from .priority_penalty import (
    calculate_normalized_priority_fitness,
    delivery_delay_penalty,
    get_positional_fitness_limits,
    weighted_inversion_penalty,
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
    """Legacy weighted fitness. Kept for backward compat with genetic_algorithm.py."""
    norm_distance = normalize_or_clamp(distance, min_distance, max_distance)
    priority_score = calculate_normalized_priority_fitness(
        path_priorities, min_priority_fitness, max_priority_fitness
    )
    return distance_weight * norm_distance + priority_weight * (1 - priority_score)


__all__ = [
    "calculate_distance",
    "weighted_inversion_penalty",
    "delivery_delay_penalty",
    # Legacy (kept for backward compat, unused by NSGA-II)
    "calculate_fitness",
    "calculate_normalized_priority_fitness",
    "get_positional_fitness_limits",
]
