import random

from app.ga.individual import Gene, Individual, Stop


def _mutate_genes(genes: list[Gene], mutation_probability: float) -> list[Gene]:
    """Swap two random positions with the given probability.

    Uses non-adjacent random swap (rather than adjacent-only) so that in
    a giant-tour chromosome a gene can jump across separator boundaries,
    effectively reassigning stops between vehicles or changing route lengths.
    """
    if random.random() >= mutation_probability or len(genes) < 2:
        return list(genes)

    mutated = list(genes)
    i, j = random.sample(range(len(genes)), 2)
    mutated[i], mutated[j] = mutated[j], mutated[i]
    return mutated


def mutate(individual: Individual, mutation_probability: float) -> Individual:
    """
    Mutate an individual by swapping genes with a given probability.

    For multi-vehicle individuals, mutation is applied independently per vehicle route.
    Returns a new Individual with fitness=None.
    """
    mutated_routes = {
        vid: _mutate_genes(stops, mutation_probability)
        for vid, stops in individual.routes.items()
    }
    return Individual(routes=mutated_routes)
