"""NSGA-II crowded binary tournament selection."""

from __future__ import annotations

import random

from app.ga.nsga2.individual import Individual


def binary_tournament(a: Individual, b: Individual) -> Individual:
    """Select the winner: prefer lower rank, then higher crowding distance."""
    if a.rank < b.rank:
        return a
    if b.rank < a.rank:
        return b
    if a.crowding_distance > b.crowding_distance:
        return a
    if b.crowding_distance > a.crowding_distance:
        return b
    return random.choice([a, b])


def tournament_select_parents(
    population: list[Individual],
) -> tuple[Individual, Individual]:
    """Select two parents via independent binary tournaments."""
    def _pick() -> Individual:
        a, b = random.sample(population, 2)
        return binary_tournament(a, b)

    return _pick(), _pick()
