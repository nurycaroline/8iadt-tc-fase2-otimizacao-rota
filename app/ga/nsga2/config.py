"""Central configuration for the NSGA-II VRP optimizer."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

from app.ga.nsga2.balance_metrics import BalanceMetric


@dataclass
class NSGA2Config:
    # --- Population -----------------------------------------------------------
    population_size: int = 250
    n_generations: int = 200
    population_strategy: Literal[
        "random", "kmeans_hull", "kmeans_nn", "hybrid"
    ] = "hybrid"
    hybrid_random_rate: float = 0.4
    hybrid_kmeans_nn_rate: float = 0.3
    hybrid_kmeans_hull_rate: float = 0.3

    # --- Genetic operators ----------------------------------------------------
    mutation_probability: float = 0.3

    # --- 2-opt local search ---------------------------------------------------
    two_opt_enabled: bool = True
    two_opt_cadence: int = 1
    two_opt_n_individuals: int = 10

    # --- Objective 2 (priority penalties) -------------------------------------
    #: Weight for delivery-delay penalty (high-urgency items late on long routes).
    delay_weight: float = 1.0

    # --- Results --------------------------------------------------------------
    #: Balance metric for the ``equilibrada`` archetype (see ``balance_metrics``; applied in NSGA-II result selection).
    balance_metric: BalanceMetric = "l2_normalized"

    def to_dict(self) -> dict:
        return asdict(self)
