"""NSGA-II non-dominated sorting and crowding distance assignment."""

from __future__ import annotations

from app.ga.nsga2.individual import Individual


def fast_non_dominated_sort(population: list[Individual]) -> list[list[Individual]]:
    """
    Assign Pareto ranks to every individual.  Returns a list of fronts
    where fronts[0] is the Pareto-optimal set (rank 0).

    Standard O(M * N^2) algorithm from Deb et al. (2002).
    """
    n = len(population)
    dominated_by_count: list[int] = [0] * n
    dominates_set: list[list[int]] = [[] for _ in range(n)]
    fronts: list[list[int]] = [[]]

    for p in range(n):
        for q in range(n):
            if p == q:
                continue
            if population[p].dominates(population[q]):
                dominates_set[p].append(q)
            elif population[q].dominates(population[p]):
                dominated_by_count[p] += 1

        if dominated_by_count[p] == 0:
            population[p].rank = 0
            fronts[0].append(p)

    i = 0
    while fronts[i]:
        next_front: list[int] = []
        for p in fronts[i]:
            for q in dominates_set[p]:
                dominated_by_count[q] -= 1
                if dominated_by_count[q] == 0:
                    population[q].rank = i + 1
                    next_front.append(q)
        i += 1
        fronts.append(next_front)

    # Remove trailing empty front
    if not fronts[-1]:
        fronts.pop()

    return [[population[idx] for idx in front] for front in fronts]


def crowding_distance_assignment(front: list[Individual]) -> None:
    """
    Compute and assign crowding distance for a single front (in-place).
    Boundary solutions receive infinity.
    """
    n = len(front)
    if n == 0:
        return

    for ind in front:
        ind.crowding_distance = 0.0

    num_objectives = len(front[0].objectives)

    for m in range(num_objectives):
        front.sort(key=lambda ind: ind.objectives[m])
        obj_min = front[0].objectives[m]
        obj_max = front[-1].objectives[m]
        front[0].crowding_distance = float("inf")
        front[-1].crowding_distance = float("inf")

        span = obj_max - obj_min
        if span == 0:
            continue

        for i in range(1, n - 1):
            front[i].crowding_distance += (
                front[i + 1].objectives[m] - front[i - 1].objectives[m]
            ) / span
