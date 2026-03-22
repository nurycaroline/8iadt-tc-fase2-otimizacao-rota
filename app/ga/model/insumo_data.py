from dataclasses import dataclass
from typing import Optional


@dataclass
class InsumoData:
    """Minimal supply data for optimization."""

    id: int
    latitude: float
    longitude: float
    prioridade: int
    volume_m3: Optional[float] = None
    peso_gr: Optional[float] = None