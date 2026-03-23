import pytest
from unittest.mock import MagicMock, patch

from app.ga.genetic_algorithm import _individual_distance, sort_population, evaluate_population, process_generation
from app.ga.individual import Individual, Stop


@pytest.fixture
def mock_distance_matrix():
    return MagicMock()


@pytest.fixture
def sample_individual():
    ind = MagicMock(spec=Individual)
    # Simula duas rotas para o indivíduo
    ind.routes = {
        0: [MagicMock(coord=(10, 10))],
        1: [MagicMock(coord=(20, 20))]
    }
    ind.all_stops = [MagicMock(priority=1), MagicMock(priority=2)]
    ind.fitness = None
    ind.distance = None
    return ind


def create_mock_individual(fit_value):
    ind = MagicMock(spec=Individual)
    ind.fitness = fit_value
    ind.distance = 100.0
    # Usamos Stop real para evitar o erro de comparação do normalize_or_clamp
    s = Stop(id=1, coord=(0,0), priority=1)
    ind.routes = {0: [s]}
    ind.all_stops = [s]
    return ind

# --- Teste de Cálculo de Distância do Indivíduo ---

@patch('app.ga.genetic_algorithm.calculate_distance')
def test_individual_distance_sums_routes(mock_calc_dist, sample_individual, mock_distance_matrix):
    """Verifica se a distância total do indivíduo é a soma de todas as suas rotas."""
    origin = (0, 0)

    # Agora o Python vai interceptar a chamada e retornar 50.0
    mock_calc_dist.return_value = 50.0

    dist = _individual_distance(sample_individual, origin, mock_distance_matrix)

    # Se o sample_individual tiver 2 rotas, 50 + 50 = 100.0
    assert dist == 100.0


# --- Teste de Ordenação ---

def test_sort_population_by_fitness():
    """Garante que a população é ordenada do menor fitness para o maior."""
    ind1 = MagicMock(spec=Individual); ind1.fitness = 100.0
    ind2 = MagicMock(spec=Individual); ind2.fitness = 10.0
    ind3 = MagicMock(spec=Individual); ind3.fitness = 50.0

    sorted_pop = sort_population([ind1, ind2, ind3])

    assert [ind.fitness for ind in sorted_pop] == [10.0, 50.0, 100.0]


# --- Teste de Avaliação da População ---

@patch('app.ga.genetic_algorithm._individual_distance')
@patch('app.ga.genetic_algorithm.calculate_fitness')
def test_evaluate_population_updates_in_place(mock_calc_fit, mock_ind_dist, mock_distance_matrix):
    """Verifica se a avaliação atribui fitness e distância aos objetos da população."""
    ind = MagicMock(spec=Individual)
    ind.all_stops = []
    # IMPORTANTE: Inicialize o fitness como None para garantir que o teste valide a mudança
    ind.fitness = None
    population = [ind]

    mock_ind_dist.return_value = 150.0
    mock_calc_fit.return_value = 0.85

    priority_limits = {0: (0, 10)}

    evaluate_population(population, (0, 0), mock_distance_matrix, priority_limits, 0.5, 0.5)

    # Agora o assert deve passar porque o mock_calc_fit foi injetado corretamente
    assert ind.distance == 150.0
    assert ind.fitness == 0.85
