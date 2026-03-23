import pytest
from unittest.mock import patch
from app.ga.tps_multi.tps_selection import select_parents
from app.ga.tps_multi.tps_config import TPSConfig


def test_selection_elite_guarantees_tournament():
    """
    Testa se a fatia de elite (pair_idx < threshold) usa Torneio.
    """
    config = TPSConfig(population_size=10, selection_hybrid_elite_prob=0.6)  # threshold = 6
    pop = [{"id": i} for i in range(10)]
    fits = [float(i) for i in range(10)]

    # pair_idx = 0 é elite
    with patch('app.ga.tps_multi.tps_selection.tournament_selection') as mock_tournament:
        mock_tournament.return_value = (pop[0], pop[1])
        select_parents(pop, fits, config, pair_idx=0)
        assert mock_tournament.called


def test_selection_diversity_alternates_methods():
    """
    Testa se após a elite, o sistema alterna entre Roleta, Rank e Fitness Prob.
    sub_methods[pair_idx % len(sub_methods)]
    """
    config = TPSConfig(population_size=10, selection_hybrid_elite_prob=0.2)  # threshold = 2
    pop = [{"id": i} for i in range(10)]
    fits = [float(i) for i in range(10)]

    # pair_idx = 2 (primeiro após elite). 2 % 3 = 2 -> deve ser 'fitness_probability'
    # pair_idx = 3. 3 % 3 = 0 -> deve ser 'roulette'
    with patch('app.ga.tps_multi.tps_selection.roulette_selection') as mock_roulette:
        mock_roulette.return_value = (pop[0], pop[1])
        select_parents(pop, fits, config, pair_idx=3)
        assert mock_roulette.called


def test_roulette_selection_logic_no_negative_fitness():
    """
    Sua roleta inverte o fitness (1/f). Validamos se ela lida com valores pequenos.
    """
    from app.ga.tps_multi.tps_selection import roulette_selection
    pop = [{"id": 1}, {"id": 2}]
    fits = [0.000001, 1000.0]  # O primeiro é absurdamente melhor

    p1, p2 = roulette_selection(pop, fits)
    assert p1 is not None and p2 is not None