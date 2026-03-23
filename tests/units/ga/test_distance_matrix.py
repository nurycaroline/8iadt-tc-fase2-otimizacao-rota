import pytest
import numpy as np
from unittest.mock import patch
from app.ga.distance_matrix import DistanceMatrix, _euclidean_distance


# --- Teste da Função Auxiliar ---

def test_euclidean_distance_calculation():
    """Valida o cálculo de Pitágoras básico (3, 4, 5)."""
    p1 = (0.0, 0.0)
    p2 = (3.0, 4.0)
    # sqrt(3^2 + 4^2) = 5
    assert _euclidean_distance(p1, p2) == 5.0
    assert _euclidean_distance(p1, p1) == 0.0


# --- Testes da Classe DistanceMatrix ---

def test_distance_matrix_euclidean_initialization():
    """Verifica se a matriz Euclidean é preenchida corretamente e é simétrica."""
    cities = [(0, 0), (0, 10), (10, 10)]
    dm = DistanceMatrix(cities, coordinate_type="euclidean")

    # Distância (0,0) para (0,10) deve ser 10
    dist = dm.get_distance((0, 0), (0, 10))
    assert dist == 10.0

    # Teste de simetria: A -> B deve ser igual a B -> A
    assert dm.get_distance((0, 10), (0, 0)) == 10.0

    # Distância para si mesmo deve ser 0
    assert dm.get_distance((10, 10), (10, 10)) == 0.0


@patch('app.ga.distance_matrix.geodesic')
def test_distance_matrix_gps_calls_geopy(mock_geodesic):
    """Garante que o modo GPS chama a biblioteca geopy e armazena em metros."""
    cities = [(-23.5, -46.6), (-23.6, -46.7)]

    # Mockando o retorno da Geopy: .meters deve retornar 15000.0
    mock_geodesic.return_value.meters = 15000.0

    dm = DistanceMatrix(cities, coordinate_type="gps")

    dist = dm.get_distance(cities[0], cities[1])

    assert dist == 15000.0
    assert mock_geodesic.called


def test_distance_matrix_index_error():
    """Verifica se o sistema levanta erro ao pedir uma cidade que não está na matriz."""
    cities = [(0, 0), (1, 1)]
    dm = DistanceMatrix(cities)

    with pytest.raises(KeyError):
        dm.get_distance((0, 0), (99, 99))  # Cidade inexistente


def test_distance_matrix_internal_numpy_shape():
    """Verifica se a matriz interna do NumPy tem o tamanho N x N correto."""
    cities = [(i, i) for i in range(5)]
    dm = DistanceMatrix(cities)

    assert dm._matrix.shape == (5, 5)
    # A diagonal principal (i, i) deve ser sempre zero
    assert np.all(np.diag(dm._matrix) == 0)