from __future__ import annotations

from dataclasses import dataclass, field

from app.ga.individual import Gene, Separator, Stop


@dataclass
class Individual:
    chromosome: list[Gene]
    objectives: tuple[float, float] = field(default=(float("inf"), float("inf")))
    rank: int = field(default=0, compare=False, repr=False)
    crowding_distance: float = field(default=0.0, compare=False, repr=False)
    constraint_violation: float = field(default=0.0, compare=False, repr=False)

    @property
    def total_distance(self) -> float:
        return self.objectives[0]

    @property
    def total_priority_penalty(self) -> float:
        return self.objectives[1]

    def decode_routes(self) -> list[list[Stop]]:
        """Split chromosome at Separator tokens into variable-length routes."""
        routes: list[list[Stop]] = [[]]
        for gene in self.chromosome:
            if isinstance(gene, Separator):
                routes.append([])
            else:
                routes[-1].append(gene)
        return routes

    def dominates(self, other: Individual) -> bool:
        """Constraint domination (Deb et al.): feasible beats infeasible; among
        infeasible, less violation wins; among feasible, normal Pareto dominance."""
        if self.constraint_violation == 0 and other.constraint_violation > 0:
            return True
        if self.constraint_violation > 0 and other.constraint_violation == 0:
            return False
        if self.constraint_violation > 0 and other.constraint_violation > 0:
            return self.constraint_violation < other.constraint_violation
        # both feasible: normal Pareto dominance
        all_leq = all(s <= o for s, o in zip(self.objectives, other.objectives))
        any_lt = any(s < o for s, o in zip(self.objectives, other.objectives))
        return all_leq and any_lt
