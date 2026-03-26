from dataclasses import asdict, dataclass, field
from typing import Literal, Dict


@dataclass
class TPSConfig:
    # --- Weights (Pesos da Função de Fitness) ---------------------------------
    pesos: Dict[str, float] = field(default_factory=lambda: {
        "prioridade": 30.0,  # Cada ponto de erro de ordem custa 50
        "distancia": 10.0,  # Custo por KM percorrido
        "capacidade": 50.0,  # Penalidade severa para estouro de peso/volume
        "ociosidade": 5.0,  # Penalidade para veículos muito vazios
        "balanceamento": 2.0  # Equilíbrio de quilometragem entre a frota
    })

    # --- Population -----------------------------------------------------------
    population_size: int = 250
    # Heuristic: population size proportional to number of stops (+1 for origin)
    population_size_proportion: float | None = 3
    n_generations: int = 1000
    population_strategy: Literal[
        "nearest", "random", "hull", "hybrid"
    ] = "hybrid"
    hybrid_population_nearest: float = 0.4
    hybrid_population_hull: float = 0.4
    hybrid_population_random: float = 0.2

    # --- Selection ------------------------------------------------------------
    selection_method: Literal["tournament", "roulette", "rank", "fitness_probability", "hybrid"] = "hybrid"
    tournament_k: int = 3
    # No modo hybrid, define a proporção de elite (Torneio)
    selection_hybrid_elite_prob: float = 0.7

    # --- Crossover ------------------------------------------------------------
    crossover_method: Literal["ox", "cluster", "bri", "hybrid"] = "hybrid"
    # Proporções para o modo 'hybrid' de Crossover
    hybrid_ox_prob: float = 0.3
    hybrid_cluster_prob: float = 0.1
    hybrid_bri_prob: float = 0.6

    # --- Mutation -------------------------------------------------------------
    mutation_probability: float = 0.3
    mutation_method: Literal["swap", "inversion", "relocation", "delimiter", "hybrid"] = "hybrid"
    # Proporções para o modo 'hybrid' de Mutação
    hybrid_mutation_swap: float = 0.1
    hybrid_mutation_inversion: float = 0.1
    hybrid_mutation_relocation: float = 0.4
    hybrid_mutation_delimiter: float = 0.4

    def to_dict(self) -> dict:
        return asdict(self)

