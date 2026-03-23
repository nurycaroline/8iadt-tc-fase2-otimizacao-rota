from dataclasses import dataclass, field
from typing import Union


@dataclass(frozen=True)
class Stop:
    id: int
    coord: tuple[float, float]
    priority: int
    peso_gr: float = 0.0
    volume_m3: float = 0.0


@dataclass(frozen=True)
class Separator:
    index: int


Gene = Union[Stop, Separator]


@dataclass
class Individual:
    routes: dict[int, list[Stop]]
    fitness: float | None = field(default=None, compare=False, repr=False)
    distance: float | None = field(default=None, compare=False, repr=False)

    @property
    def stops(self) -> list[Stop]:
        """Convenience accessor for single-vehicle individuals."""
        if len(self.routes) != 1:
            raise ValueError("stops is only valid for single-vehicle individuals")
        return next(iter(self.routes.values()))

    @property
    def all_stops(self) -> list[Stop]:
        """All stops across all vehicle routes, flattened."""
        return [s for stops in self.routes.values() for s in stops]
