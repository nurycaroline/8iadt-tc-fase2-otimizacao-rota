import pytest
from unittest.mock import MagicMock
from app.ga.tps_multi.tps_population import (
    nearest_neighbor,
    convex_hull,
    build_route, generate_initial_population_delimiter
)
from app.ga.tps_multi.tps_config import TPSConfig


# --- Testes de Algoritmos de Rota ---

def test_nearest_neighbor_visits_all_points(mock_insumos, mock_dist_matrix):
    """Garante que o vizinho mais próximo não esquece nenhum ponto e não duplica."""
    route = nearest_neighbor(mock_insumos, mock_dist_matrix)

    assert len(route) == len(mock_insumos)
    assert set(ins.id for ins in route) == set(ins.id for ins in mock_insumos)


def test_convex_hull_logic(mock_insumos):
    """
    Verifica se o algoritmo de Convex Hull processa os pontos.
    Nota: O Convex Hull padrão retorna apenas a borda.
    Se seus mocks são colineares, ele retornará apenas 2 pontos.
    """
    route = convex_hull(mock_insumos)

    # Validação correta para Convex Hull:
    assert len(route) >= 2
    # Garante que os pontos retornados pertencem ao conjunto original
    for p in route:
        assert p in mock_insumos


def test_build_route_strategies(mock_insumos, mock_dist_matrix):
    """Testa se a função mestre build_route direciona corretamente para as estratégias."""
    # Testando 'random'
    route_rnd = build_route(mock_insumos, mock_dist_matrix, "random")
    assert len(route_rnd) == len(mock_insumos)

    # Testando 'nearest'
    route_near = build_route(mock_insumos, mock_dist_matrix, "nearest")
    assert len(route_near) == len(mock_insumos)


# --- Testes de Geração de População ---

def test_generate_initial_population_hybrid_distribution(mock_insumos, mock_vehicles, mock_dist_matrix):
    """
    Valida se a população gerada respeita o tamanho definido no config
    e se as quebras de rota condizem com o número de veículos.
    """
    config = TPSConfig(population_size=20, population_strategy="hybrid")

    population = generate_initial_population_delimiter(
        mock_insumos, mock_vehicles, mock_dist_matrix, config
    )

    assert len(population) == 20
    for individual in population:
        assert "rota" in individual
        assert "quebras" in individual
        # Com 2 veículos, deve haver exatamente 1 quebra (ponto de divisão)
        assert len(individual["quebras"]) == len(mock_vehicles) - 1
        # A soma total de itens na rota deve ser igual ao número de insumos
        assert len(individual["rota"]) == len(mock_insumos)


def test_generate_initial_population_empty_insumos(mock_vehicles, mock_dist_matrix):
    """Garante que o sistema não quebra se receber uma lista vazia de insumos."""
    config = TPSConfig(population_size=10)
    origin = {'latitude': 0, 'longitude': 0}

    population = generate_initial_population_delimiter([], mock_vehicles, mock_dist_matrix, config)
    assert len(population) == 10
    assert population[0]["rota"] == []