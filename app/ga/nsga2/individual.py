from __future__ import annotations

from dataclasses import dataclass, field

from app.ga.individual import Gene, Separator, Stop


@dataclass
class Individual:
    chromosome: list[Gene]
    objectives: tuple[float, float] = field(default=(float("inf"), float("inf")))
    rank: int = field(default=0, compare=False, repr=False)
    crowding_distance: float = field(default=0.0, compare=False, repr=False)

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
        """True if self <= other on all objectives and strictly < on at least one."""
        all_leq = all(s <= o for s, o in zip(self.objectives, other.objectives))
        any_lt = any(s < o for s, o in zip(self.objectives, other.objectives))
        return all_leq and any_lt
