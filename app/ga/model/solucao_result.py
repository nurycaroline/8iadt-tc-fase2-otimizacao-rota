from dataclasses import dataclass

from app.ga.model.roteiro_result import RoteiroResult


@dataclass
class SolucaoResult:
    # Fitness de distância em metros.
    fitness_distancia: float
    fitness_prioridade: float
    ranking: int
    objetivo_destaque: str | None
    roteiros: list[RoteiroResult]