from dataclasses import dataclass

from app.ga.model.parada_result import ParadaResult


@dataclass
class RoteiroResult:
    veiculo_id: int
    distancia_total_m: float
    prioridade_penalty: float
    paradas: list[ParadaResult]