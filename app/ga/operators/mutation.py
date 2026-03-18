import random

from app.ga.individual import Individual, Stop


def _mutate_stops(stops: list[Stop], mutation_probability: float) -> list[Stop]:
    # Check if mutation should occur or there are enough stops to mutate
    if random.random() >= mutation_probability or len(stops) < 2:
        return list(stops)

    mutated = list(stops)
    # Select a random index (excluding the last index) for swapping
    index = random.randint(0, len(stops) - 2)
    # Swap the stops at the selected index and the next index
    mutated[index], mutated[index + 1] = mutated[index + 1], mutated[index]
    return mutated


def mutate(individual: Individual, mutation_probability: float) -> Individual:
    """
    Mutate an individual by swapping adjacent stops with a given probability.

    For multi-vehicle individuals, mutation is applied independently per vehicle route.
    Returns a new Individual with fitness=None.

    # TODO: implement mutation_intensity to invert longer segments instead of adjacent swap.
    """
    mutated_routes = {
        vid: _mutate_stops(stops, mutation_probability)
        for vid, stops in individual.routes.items()
    }
    return Individual(routes=mutated_routes)
