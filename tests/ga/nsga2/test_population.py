import pytest
from unittest.mock import MagicMock, patch
from app.ga.individual import Stop, Separator
from app.ga.nsga2.population import _cluster_stops, _build_chromosome, generate_random, generate_hybrid


@pytest.fixture
def sample_stops():
    return [Stop(id=i, coord=(float(i), float(i)), priority=1) for i in range(4)]


@patch('app.ga.nsga2.population.kmeans2')
@patch('random.shuffle')
def test_cluster_stops_with_mocks(mock_shuffle, mock_kmeans, sample_stops):
    """Testa a clusterização isolando a biblioteca SciPy."""
    n_vehicles = 2
    # Simulamos que o K-means atribuiu: pontos [0,1] ao cluster 0 e [2,3] ao cluster 1
    mock_kmeans.return_value = (None, [0, 0, 1, 1])

    clusters = _cluster_stops(sample_stops, n_vehicles)

    assert len(clusters) == 2
    assert len(clusters[0]) == 2
    assert mock_kmeans.called
    assert mock_shuffle.called


def test_build_chromosome_logic(sample_stops):
    clusters = [[sample_stops[0]], [sample_stops[1]]]
    chromosome = _build_chromosome(clusters)
    assert len(chromosome) == 3
    assert isinstance(chromosome[1], Separator)


@patch('random.sample')
def test_generate_random_deterministic(mock_sample, sample_stops):
    """Testa a geração aleatória controlando o sorteio dos separadores."""
    pop_size = 1
    n_vehicles = 2

    # Simula o shuffle das paradas e depois a escolha da posição do separador (posição 1)
    mock_sample.side_effect = [
        sample_stops,  # Retorno do shuffle das paradas
        [1]  # Retorno da posição do separador
    ]

    population = generate_random(sample_stops, n_vehicles, pop_size)

    # O separador deve estar no índice 1: [Stop, Separator, Stop, Stop, Stop]
    assert isinstance(population[0].chromosome[1], Separator)
    assert len(population[0].chromosome) == 5  # 4 paradas + 1 sep


@patch('app.ga.nsga2.population.generate_random')
@patch('app.ga.nsga2.population.generate_kmeans_nearest_neighbor')
@patch('app.ga.nsga2.population.generate_kmeans_convex_hull')
def test_generate_hybrid_orchestration(mock_hull, mock_nn, mock_rand, sample_stops):
    """Verifica se o Hybrid distribui as chamadas conforme as taxas (rates)."""
    dist_matrix = MagicMock()
    pop_size = 10

    # Executa a função híbrida
    # 40% random (4), 30% NN (3), o resto vai para Hull (3)
    generate_hybrid(sample_stops, 2, dist_matrix, pop_size,
                    random_rate=0.4, kmeans_nn_rate=0.3)

    # 1. Verifica Random: (stops, n_vehicles, population_size)
    mock_rand.assert_called_once_with(sample_stops, 2, 4)

    # 2. Verifica Nearest Neighbor: (stops, n_vehicles, dist_matrix, population_size)
    mock_nn.assert_called_once_with(sample_stops, 2, dist_matrix, 3)

    # 3. Verifica Convex Hull: (stops, n_vehicles, dist_matrix, population_size)
    mock_hull.assert_called_once_with(sample_stops, 2, dist_matrix, 3)