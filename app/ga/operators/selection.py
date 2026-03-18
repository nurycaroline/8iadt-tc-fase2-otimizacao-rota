import copy
import random
from typing import List, Literal, Tuple, assert_never

SelectionMethod = Literal["roulette", "tournament", "rank", "fitness_probability", "mixed"]

import numpy as np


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
    parent1, parent2 = random.choices(pool, k=2)
    return parent1, parent2


def roulette_selection(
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
    parent1, parent2 = random.choices(population, weights=weights, k=2)
    return parent1, parent2

def tournament_selection(population, fitnesses, k=3):
    def select_one():
        selected = random.sample(range(len(population)), k)
        best = min(selected, key=lambda i: fitnesses[i])
        return copy.deepcopy(population[best])

    return select_one(), select_one()

def rank_selection(population, fitnesses):
    individuals = list(zip(population, fitnesses))
    individuals.sort(key=lambda x: x[1])  # menor fitness = melhor

    sorted_population = [ind for ind, _ in individuals]

    n = len(sorted_population)
    weights = list(range(n, 0, -1))

    parents = random.choices(sorted_population, weights=weights, k=2)

    return copy.deepcopy(parents[0]), copy.deepcopy(parents[1])

def fitness_probability_selection(population, fitnesses):
    probability = 1 / np.array(fitnesses)
    parent1, parent2 = random.choices(population, weights=probability, k=2)
    return copy.deepcopy(parent1), copy.deepcopy(parent2)


def tournament_selection(population, fitnesses, k=3):
    def select_one():
        selected = random.sample(range(len(population)), k)
        best = min(selected, key=lambda i: fitnesses[i])
        return copy.deepcopy(population[best])

    return select_one(), select_one()

def rank_selection(population, fitnesses):
    individuals = list(zip(population, fitnesses))
    individuals.sort(key=lambda x: x[1])  # menor fitness = melhor

    sorted_population = [ind for ind, _ in individuals]

    n = len(sorted_population)
    weights = list(range(n, 0, -1))

    parents = random.choices(sorted_population, weights=weights, k=2)

    return copy.deepcopy(parents[0]), copy.deepcopy(parents[1])

def fitness_probability_selection(population, fitnesses):
    probability = 1 / np.array(fitnesses)
    parent1, parent2 = random.choices(population, weights=probability, k=2)
    return copy.deepcopy(parent1), copy.deepcopy(parent2)


def select_parents(
    population,
    fitnesses,
    method: SelectionMethod = "tournament",
    tournament_k: int = 3,
    elite_prob: float = 0.7,
):
    """
    method:
        roulette
        tournament
        rank
        fitness_probability
        mixed
    elite_prob:
        probabilidade de escolher torneio com modo misto
    """

    match method:

        case "roulette":
            return roulette_selection(population, fitnesses)

        case "tournament":
            return tournament_selection(population, fitnesses, k=tournament_k)

        case "rank":
            return rank_selection(population, fitnesses)

        case "fitness_probability":
            return fitness_probability_selection(population, fitnesses)

        case "mixed":
            if random.random() < elite_prob:
                return tournament_selection(population, fitnesses)
            else:
                method_random = random.choice(["roulette", "tournament", "rank"])
                return select_parents(population, fitnesses, method_random, tournament_k)
        
        case _:
            assert_never(method)