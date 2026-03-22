import pytest
from unittest.mock import MagicMock, patch
from app.ga.nsga2.individual import Individual
from app.ga.nsga2.config import NSGA2Config
# Ajuste o import para o caminho real onde reside o nsga2_generation
from app.ga.nsga2.engine import evaluate, nsga2_generation


@pytest.fixture
def mock_dependencies():
    """Cria objetos básicos para os testes."""
    origin = (0.0, 0.0)
    config = NSGA2Config(
        population_size=4,
        mutation_probability=0.1,
        two_opt_enabled=False
    )
    # Mock da matriz de distância para não fazer cálculos reais
    distance_matrix = MagicMock()
    distance_matrix.get_distance.return_value = 10.0
    return origin, config, distance_matrix


def test_evaluate_updates_objectives(mock_dependencies):
    """Verifica se a função evaluate preenche a tupla de objetivos do indivíduo."""
    origin, _, dist_matrix = mock_dependencies

    # Criar um indivíduo com um cromossomo simples
    # (Supondo que Gene tenha coord e priority como no seu contexto.txt)
    mock_gene = MagicMock()
    mock_gene.coord = (1.0, 1.0)
    mock_gene.priority = 1

    ind = Individual(chromosome=[mock_gene])

    # Mock do decode_routes para retornar uma rota com o gene
    with patch.object(Individual, 'decode_routes', return_value=[[mock_gene]]):
        result_ind = evaluate(ind, origin, dist_matrix)

        assert result_ind.objectives is not None
        assert len(result_ind.objectives) == 2
        assert isinstance(result_ind.objectives[0], float)  # Distância
        assert isinstance(result_ind.objectives[1], float)  # Penalidade


@patch('app.ga.nsga2.engine.tournament_select_parents')
@patch('app.ga.nsga2.engine._order_crossover_stops')
@patch('app.ga.nsga2.engine._mutate_genes')
@patch('app.ga.nsga2.engine.fast_non_dominated_sort')
@patch('app.ga.nsga2.engine.crowding_distance_assignment')
def test_nsga2_generation_flow(
        mock_crowding, mock_sort, mock_mutate, mock_cross, mock_select,
        mock_dependencies
):
    """
    Testa se o fluxo principal da geração executa os passos:
    Seleção -> Crossover -> Mutação -> Sort -> Seleção da nova População.
    """
    origin, config, dist_matrix = mock_dependencies

    # Setup de população inicial (4 indivíduos)
    population = [Individual(chromosome=[]) for _ in range(4)]

    # Mock do retorno do sort: 2 frentes com 4 indivíduos totais
    front0 = [Individual(chromosome=[]) for _ in range(2)]
    front1 = [Individual(chromosome=[]) for _ in range(2)]
    mock_sort.return_value = [front0, front1]

    # Mock do crossover/seleção
    mock_select.return_value = (population[0], population[1])
    mock_cross.return_value = []
    mock_mutate.return_value = []

    # Executa uma geração
    next_gen = nsga2_generation(population, origin, dist_matrix, config, generation=1)

    # Asserts de fluxo
    assert len(next_gen) == 4
    assert mock_select.called
    assert mock_sort.called
    assert mock_crowding.called

@patch('app.ga.nsga2.engine.tournament_select_parents')
@patch('app.ga.nsga2.engine._order_crossover_stops')
@patch('app.ga.nsga2.engine.fast_non_dominated_sort')
def test_nsga2_generation_size_consistency(mock_sort,
                                           mock_cross,
                                           mock_select):
    # 1. Setup básico
    origin = (0.0, 0.0)
    dist_matrix = MagicMock()
    config = NSGA2Config(population_size=4, two_opt_enabled=False)

    # Criamos uma população inicial de 4 indivíduos
    population = []
    for _ in range(4):
        ind = MagicMock(spec=Individual)
        # DEFINIMOS O ATRIBUTO QUE ESTAVA FALTANDO:
        ind.chromosome = []
        population.append(ind)

    # Simulamos que a seleção sempre retorna os dois primeiros da nossa lista
    mock_select.return_value = (population[0], population[1])

    # Simulamos o Sort retornando uma frente com 8 indivíduos (4 pais + 4 filhos)
    combined_pop = []
    for i in range(8):
        ind = MagicMock(spec=Individual)
        ind.chromosome = []
        ind.crowding_distance = float(i)
        combined_pop.append(ind)

    mock_sort.return_value = [combined_pop]

    # 2. Execução
    next_gen = nsga2_generation(population, origin, dist_matrix, config, generation=1)

    # 3. Asserts
    assert len(next_gen) == 4
    assert mock_select.call_count == 4
    assert mock_cross.called