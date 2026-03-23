import pytest
from unittest.mock import patch, MagicMock
from app.ga.tps_multi.tps_crossover import crossover, split_by_delimiters
from app.ga.tps_multi.tps_config import TPSConfig


def test_split_by_delimiters_boundary_indices(mock_insumos):
    """
    Testa se a partição da rota respeita os índices exatos das quebras.
    Se a quebra é no índice 2, o primeiro cluster deve ter os itens 0 e 1.
    """
    individual = {"rota": mock_insumos, "quebras": [2, 5]}  # Mock insumos tem 10 itens
    clusters = split_by_delimiters(individual)

    assert len(clusters) == 3
    assert len(clusters[0]) == 2  # [0, 1]
    assert len(clusters[1]) == 3  # [2, 3, 4]
    assert len(clusters[2]) == 5  # [5, 6, 7, 8, 9]


def test_crossover_hybrid_routing_to_ox(mock_ind):
    """
    Valida a fatia OX: child_idx < limit_ox.
    Com pop_size=10 e hybrid_ox_prob=0.3, o limit_ox é 3.
    """
    config = TPSConfig(population_size=10, hybrid_ox_prob=0.3)
    # child_idx = 2 está dentro do limite OX (0, 1, 2)
    with patch('app.ga.tps_multi.tps_crossover.crossover_ox') as mock_method:
        crossover(mock_ind, mock_ind, MagicMock(), {}, config, child_idx=2)
        assert mock_method.called


def test_crossover_hybrid_routing_to_bri(mock_ind, mock_dist_matrix):
    """
    Valida a fatia BRI: child_idx >= limit_cluster.
    """
    config = TPSConfig(population_size=10, hybrid_ox_prob=0.1, hybrid_cluster_prob=0.1)
    # limit_ox = 1, limit_cluster = 2. child_idx = 5 deve cair no BRI.
    with patch('app.ga.tps_multi.tps_crossover.crossover_bri') as mock_method:
        crossover(mock_ind, mock_ind, mock_dist_matrix, {}, config, child_idx=5)
        assert mock_method.called