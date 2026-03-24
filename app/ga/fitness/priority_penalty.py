from typing import List, Tuple

from app.ga.utils import normalize_or_clamp


def weighted_inversion_penalty(priorities: list[int]) -> float:
    """
    Sum of weighted pairwise priority inversions.  Returns 0 when the route
    is in perfect priority order (lower value = higher urgency first).

    For each pair (i, j) where i < j in route order, an inversion occurs when
    priorities[i] > priorities[j].  Weight = priorities[i] - priorities[j].
    """
    n = len(priorities)
    if n <= 1:
        return 0.0
    penalty = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            if priorities[i] > priorities[j]:
                penalty += priorities[i] - priorities[j]
    return penalty


def delivery_delay_penalty(priorities: list[int]) -> float:
    """
    Penalize high-urgency items that appear late in the route order.

    For each position ``pos`` with priority ``prio``, urgency is
    ``max(priorities) - prio + 1``; accumulate ``urgency * pos``.
    """
    n = len(priorities)
    if n <= 1:
        return 0.0
    m = max(priorities)
    return sum((m - prio + 1) * pos for pos, prio in enumerate(priorities))


# ---------------------------------------------------------------------------
# Legacy helpers (kept for backward compatibility, unused by NSGA-II)
# ---------------------------------------------------------------------------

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
        return 1.0
    score = _positional_fitness(path_priorities)
    return normalize_or_clamp(score, min_priority_fitness, max_priority_fitness)

