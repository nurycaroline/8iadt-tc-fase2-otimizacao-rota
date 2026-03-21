import random
from typing import Literal

import numpy as np

from app.ga.individual import Individual

SelectionMethod = Literal["roulette", "tournament", "rank", "fitness_probability", "mixed"]


def select_random_top_parents(population: list[Individual], top_n: int = 10) -> tuple[Individual, Individual]:
    """
    Select two parent individuals sampled (with replacement) from the top `top_n` individuals,
    assuming the population is already sorted best-first.
    """
    if not population:
        raise ValueError("Population must not be empty.")

    pool = population[:top_n] if len(population) > top_n else population
    parent1, parent2 = random.choices(pool, k=2)
    return parent1, parent2


def select_roulette_parents(
    population: list[Individual],
    eps: float = 1e-9,
) -> tuple[Individual, Individual]:
    """
    Select two parents using roulette-wheel selection.

    Lower fitness is better; fitness values are inverted to obtain selection
    probabilities so better individuals get higher probability.
    Fitness must be evaluated on all individuals before calling this function.
    """
    if not population:
        raise ValueError("Population must not be empty.")

    weights = [1.0 / (ind.fitness if ind.fitness and ind.fitness > 0 else eps) for ind in population]
    parent1, parent2 = random.choices(population, weights=weights, k=2)
    return parent1, parent2


def _tournament_select_one(population: list[Individual], k: int = 3) -> Individual:
    selected = random.sample(range(len(population)), k)
    best = min(selected, key=lambda i: population[i].fitness or float("inf"))
    return population[best]


def tournament_selection(
    population: list[Individual],
    k: int = 3,
) -> tuple[Individual, Individual]:
    """Select two parents via tournament selection (lower fitness wins)."""
    return _tournament_select_one(population, k), _tournament_select_one(population, k)


def rank_selection(population: list[Individual]) -> tuple[Individual, Individual]:
    """Select two parents via rank-based selection (best rank = highest weight)."""
    sorted_pop = sorted(population, key=lambda ind: ind.fitness or float("inf"))
    n = len(sorted_pop)
    weights = list(range(n, 0, -1))
    parent1, parent2 = random.choices(sorted_pop, weights=weights, k=2)
    return parent1, parent2


def fitness_probability_selection(population: list[Individual]) -> tuple[Individual, Individual]:
    """Select two parents proportional to inverse fitness (roulette via numpy)."""
    fitnesses = np.array([ind.fitness or float("inf") for ind in population])
    probability = 1.0 / fitnesses
    parent1, parent2 = random.choices(population, weights=probability.tolist(), k=2)
    return parent1, parent2


def select_parents(
    population: list[Individual],
    method: SelectionMethod = "tournament",
    tournament_k: int = 3,
    elite_prob: float = 0.7,
) -> tuple[Individual, Individual]:
    """
    Unified parent selection dispatcher.

    method:
        roulette          — inverse-fitness roulette wheel
        tournament        — k-tournament (lower fitness wins)
        rank              — rank-based weights
        fitness_probability — numpy inverse-fitness
        mixed             — tournament with probability elite_prob, random otherwise
    """
    match method:
        case "roulette":
            return select_roulette_parents(population)
        case "tournament":
            return tournament_selection(population, k=tournament_k)
        case "rank":
            return rank_selection(population)
        case "fitness_probability":
            return fitness_probability_selection(population)
        case "mixed":
            if random.random() < elite_prob:
                return tournament_selection(population, k=tournament_k)
            method_random: SelectionMethod = random.choice(
                ["roulette", "tournament", "rank"]
            )
            return select_parents(population, method_random, tournament_k)
