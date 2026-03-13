from random import choices
from typing import List, Tuple


Route = List[Tuple[float, float]]


def select_random_top_parents(population: List[Route], top_n: int = 10) -> Tuple[Route, Route]:
    """
    Select two parent routes from the population.

    Parents are sampled (with replacement) from the top `top_n` individuals,
    assuming the first individuals in the population are the best performing.
    """
    if not population:
        raise ValueError("Population must not be empty.")

    pool = population[:top_n] if len(population) > top_n else population
    parent1, parent2 = choices(pool, k=2)
    return parent1, parent2


def select_roulette_parents(
    population: List[Route],
    population_fitness: List[float],
    eps: float = 1e-9,
) -> Tuple[Route, Route]:
    """
    Select two parents using roulette-wheel selection.

    Lower fitness is better, so fitness values are inverted to obtain
    selection probabilities (better individuals get higher probability).
    """
    if not population or len(population) != len(population_fitness):
        raise ValueError("Population and fitness lists must be non-empty and same length.")
    weights = [1.0 / (f if f > 0 else eps) for f in population_fitness]
    parent1, parent2 = choices(population, weights=weights, k=2)
    return parent1, parent2

