from typing import List, Tuple

from app.ga.utils import normalize_or_clamp


def _positional_fitness(seq: List[int]) -> float:
    """Raw positional score: higher when high-priority (low value) items appear earlier."""
    n = len(seq)
    return sum((n - i) / v for i, v in enumerate(seq))


def get_positional_fitness_limits(priorities: List[int]) -> Tuple[float, float]:
    """Returns (min_fitness, max_fitness) for the given priority list (best=sorted, worst=reverse)."""
    best_scenario = sorted(priorities)
    worst_scenario = sorted(priorities, reverse=True)
    max_fitness = _positional_fitness(best_scenario)
    min_fitness = _positional_fitness(worst_scenario)
    return min_fitness, max_fitness


def calculate_normalized_priority_fitness(
    path_priorities: List[int],
    min_priority_fitness: float,
    max_priority_fitness: float,
) -> float:
    """
    Normalized priority fitness for a path's priority order. Higher is better (ideal = 1).

    Parameters:
    - path_priorities: Priority values in route order (1=highest urgency).
    - min_priority_fitness, max_priority_fitness: Pre-calculated bounds from get_positional_fitness_limits.

    Returns:
    float: Normalized score in [0, 1].
    """
    if min_priority_fitness >= max_priority_fitness:
        return 1.0  # All orderings are equivalent when priorities are uniform
    score = _positional_fitness(path_priorities)
    return normalize_or_clamp(score, min_priority_fitness, max_priority_fitness)

