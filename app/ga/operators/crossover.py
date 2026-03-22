import random

from app.ga.individual import Gene, Individual, Stop


def _order_crossover_stops(sequence1: list[Gene], sequence2: list[Gene]) -> list[Gene]:
    """
    Apply order crossover (OX) to a flat sequence of genes (Stop | Separator).

    Preserves the relative order of genes from sequence2 while maintaining
    the positions of a sub-segment from sequence1.
    """
    length = len(sequence1)
    if length < 2:
        return sequence1[:]
    start = random.randint(0, length - 1)
    end = random.randint(start + 1, length)

    preserved_segment = sequence1[start:end]
    preserved_set = set(preserved_segment)
    remaining = [g for g in sequence2 if g not in preserved_set]

    result: list[Gene] = [None] * length  # type: ignore[list-item]
    for i in range(start, end):
        result[i] = preserved_segment[i - start]

    fill_positions = [i for i in range(length) if i < start or i >= end]
    for pos, gene in zip(fill_positions, remaining):
        result[pos] = gene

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
