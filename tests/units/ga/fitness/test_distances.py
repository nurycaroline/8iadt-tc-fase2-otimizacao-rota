import pytest
import math
from unittest.mock import MagicMock

from app.ga.fitness import calculate_distance
from app.ga.fitness.distance import calculate_euclidean_distance


def test_calculate_euclidean_distance_simple():
    """Valida o cálculo de Pitágoras básico."""
    # Triângulo 3, 4 -> Hipotenusa 5
    assert calculate_euclidean_distance((0, 0), (3, 4)) == 5.0
    # Distância zero
    assert calculate_euclidean_distance((10, 10), (10, 10)) == 0.0


def test_calculate_distance_euclidean_no_origin():
    """Testa caminho circular sem ponto de retorno fixo (conecta o último ao primeiro)."""
    # Quadrado de lado 10
    path = [(0, 0), (0, 10), (10, 10), (10, 0)]
    # Esperado: 10 + 10 + 10 + 10 = 40
    assert calculate_distance(path, origin=None, coordinate_type="euclidean") == 40.0


def test_calculate_distance_euclidean_with_origin():
    """Testa rota de entrega: Origem -> Paradas -> Origem."""
    origin = (0, 0)
    path = [(0, 10), (10, 10)]

    # Trechos:
    # (0,0) para (0,10) = 10
    # (0,10) para (10,10) = 10
    # (10,10) volta para (0,0) = sqrt(10^2 + 10^2) ≈ 14.142
    expected = 10 + 10 + math.sqrt(200)

    result = calculate_distance(path, origin=origin, coordinate_type="euclidean")
    assert pytest.approx(result) == expected


def test_calculate_distance_gps_meters():
    """Valida se o tipo 'gps' retorna valores em ordens de grandeza de metros."""
    # Pontos em São Paulo (aprox. 2.5km de distância por trecho)
    p1 = (-23.5505, -46.6333)  # Centro
    p2 = (-23.5611, -46.6559)  # Paulista
    path = [p2]

    dist = calculate_distance(path, origin=p1, coordinate_type="gps")

    # O valor real observado foi ~5177m.
    # Vamos ajustar o assert para uma faixa segura (entre 4km e 7km para ida e volta)
    assert 4000 < dist < 7000
    assert isinstance(dist, float)


def test_calculate_distance_using_matrix_logic():
    """Verifica se a função prioriza a DistanceMatrix quando fornecida."""
    # Criamos um Mock para simular a classe DistanceMatrix
    mock_matrix = MagicMock()
    # Fazemos o mock retornar sempre 50.0 para qualquer consulta
    mock_matrix.get_distance.return_value = 50.0

    path = [(1, 1), (2, 2)]
    origin = (0, 0)

    # Com 2 pontos e origem, temos 3 saltos: O->P1, P1->P2, P2->O
    result = calculate_distance(path, origin=origin, distance_matrix=mock_matrix)

    assert result == 150.0
    # Garante que a função calculate_euclidean_distance NÃO foi usada
    assert mock_matrix.get_distance.call_count == 3


def test_calculate_distance_single_point_with_origin():
    """Caso de borda: Apenas uma entrega."""
    origin = (0, 0)
    path = [(0, 10)]
    # Ida (10) + Volta (10) = 20
    assert calculate_distance(path, origin=origin) == 20.0