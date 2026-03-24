from dataclasses import dataclass


@dataclass
class VeiculoData:
    id: int
    capacidade_kg: float
    volume_m3: float
    custo_por_km: float = 1.0
    velocidade_media_kmh: float = 60.0