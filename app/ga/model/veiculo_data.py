from dataclasses import dataclass


@dataclass
class VeiculoData:
    id: int
    capacidade_kg: float
    volume_m3: float