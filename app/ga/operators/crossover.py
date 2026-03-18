import random

from app.ga.individual import Individual, Stop


def _order_crossover_stops(sequence1: list[Stop], sequence2: list[Stop]) -> list[Stop]:
    """
    Apply order crossover (OX) to a single sequence of stops.
    
    Preserves the relative order of stops from sequence2 while maintaining
    the positions of a subsequence from sequence1.
    """
    length = len(sequence1)
    # Select a random segment from sequence1 to preserve
    start = random.randint(0, length - 1)
    end = random.randint(start + 1, length)

    # Extract the segment from sequence1
    preserved_segment = sequence1[start:end]
    # Get remaining stops from sequence2 that are not in the segment
    remaining = [s for s in sequence2 if s not in preserved_segment]

    # Initialize result with placeholders
    result: list[Stop] = [None] * length  # type: ignore[list-item]
    # Place the preserved segment at its original positions
    for i in range(start, end):
        result[i] = preserved_segment[i - start]

    # Fill remaining positions with stops from sequence2, maintaining their order
    fill_positions = [i for i in range(length) if i < start or i >= end]
    for pos, stop in zip(fill_positions, remaining):
        result[pos] = stop

    return result


def order_crossover(parent1: Individual, parent2: Individual) -> Individual:
    """
    Perform order crossover (OX) between two individuals.

    For multi-vehicle individuals, OX is applied independently per vehicle route.
    Returns a new Individual with fitness=None.
    """
    child_routes: dict[int, list[Stop]] = {}
    for vid in parent1.routes:
        child_routes[vid] = _order_crossover_stops(
            parent1.routes[vid],
            parent2.routes[vid],
        )
    return Individual(routes=child_routes)
