import pytest
from unittest.mock import MagicMock

from app.ga.tps_multi.tps_adaptative_penalty import AdaptivePenalty
from app.ga.tps_multi.tps_engine import (
    fitness_capacidade,
    evaluate_and_sort,
    tps_multi_generation
)
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_fitness_normalizer import FitnessNormalizer


def test_fitness_capacidade_penalty(mock_vehicles):
    """Valida a penalidade quadrática: ((peso / v.capacidade_kg) - 1) ** 2."""
    # Veículo tem 50kg de capacidade. Vamos colocar 60kg.
    insumo_pesado = MagicMock(peso_gr=60000)  # 60kg
    routes = [[insumo_pesado], []]  # 60kg no veículo 1, 0kg no veículo 2

    # Cálculo: (60/50 - 1) = 0.2 -> 0.2 ** 2 = 0.04
    penalty = fitness_capacidade(routes, mock_vehicles)
    assert pytest.approx(penalty, 0.0001) == 0.04


def test_evaluate_and_sort_logic(mock_insumos, mock_dist_matrix, mock_vehicles):
    config = TPSConfig()
    normalizer = FitnessNormalizer()
    penalty = AdaptivePenalty()
    origin = {'latitude': -23.55, 'longitude': -46.63}

    population = [
        {"rota": mock_insumos, "quebras": [5]},
        {"rota": list(reversed(mock_insumos)), "quebras": [5]}
    ]

    pop_s, fit_s, met_s = evaluate_and_sort(population, mock_dist_matrix, mock_vehicles, origin, config, normalizer, penalty)

    assert len(pop_s) == 2
    assert fit_s[0] <= fit_s[1]
    assert "distancia_km" in met_s[0]


def test_tps_multi_generation_elitism(mock_insumos, mock_vehicles, mock_dist_matrix):
    config = TPSConfig(population_size=4)
    normalizer = FitnessNormalizer()
    penalty = AdaptivePenalty()
    origin = {'latitude': -23.55, 'longitude': -46.63}

    # Criar população inicial com 4 indivíduos
    pop = [{"rota": mock_insumos, "quebras": [5]} for _ in range(4)]

    new_pop, best_met = tps_multi_generation(pop, origin, mock_dist_matrix, 1, config, mock_vehicles, normalizer, penalty)

    assert len(new_pop) == 4
    assert "total" in best_met