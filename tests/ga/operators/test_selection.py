import pytest
from unittest.mock import MagicMock, patch
from app.ga.nsga2.individual import Individual
from app.ga.operators.selection import select_random_top_parents, select_roulette_parents, tournament_selection, \
    rank_selection, select_parents


@pytest.fixture
def population():
    """Cria uma população de teste com fitness variados (menor é melhor)."""
    # Criamos 4 indivíduos com fitness 10, 20, 30 e 40
    pop = []
    for f in [10.0, 20.0, 30.0, 40.0]:
        ind = MagicMock(spec=Individual)
        ind.fitness = f
        pop.append(ind)
    return pop


# --- Testes de Métodos Específicos ---

def test_select_random_top_parents_limit(population):
    """Verifica se a seleção respeita o limite top_n."""
    # Se pedirmos apenas o top 2, parent1 e parent2 devem ser pop[0] ou pop[1]
    top_n = 2
    with patch('random.choices', return_value=(population[0], population[1])):
        p1, p2 = select_random_top_parents(population, top_n=top_n)
        assert p1.fitness <= 20.0
        assert p2.fitness <= 20.0


def test_select_roulette_parents_weights(population):
    """Valida se a roleta atribui pesos inversamente proporcionais ao fitness."""
    with patch('random.choices') as mock_choices:
        mock_choices.return_value = (population[0], population[1])
        select_roulette_parents(population)

        # O primeiro peso (fitness 10) deve ser 1/10 = 0.1
        # O último peso (fitness 40) deve ser 1/40 = 0.025
        args, kwargs = mock_choices.call_args
        weights = kwargs['weights']
        assert weights[0] > weights[-1]


@patch('random.sample')
def test_tournament_selection_best_wins(mock_sample, population):
    """Garante que no torneio, o indivíduo com menor fitness vence."""
    # Simulamos um torneio entre o índice 0 (fitness 10) e o índice 3 (fitness 40)
    mock_sample.return_value = [0, 3]

    p1, _ = tournament_selection(population, k=2)

    # O vencedor deve ser o de fitness 10
    assert p1.fitness == 10.0


def test_rank_selection_ordering(population):
    """Verifica se a seleção por ranking ordena antes de aplicar pesos."""
    # Embaralhamos a população para testar o sort interno
    shuffled_pop = [population[3], population[0], population[2], population[1]]

    with patch('random.choices') as mock_choices:
        mock_choices.return_value = (population[0], population[1])
        rank_selection(shuffled_pop)

        args, kwargs = mock_choices.call_args
        # Os pesos do rank_selection para 4 indivíduos devem ser [4, 3, 2, 1]
        assert kwargs['weights'] == [4, 3, 2, 1]


# --- Testes do Dispatcher (select_parents) ---

def test_select_parents_dispatcher_calls(population):
    """Testa se o seletor unificado chama o método correto via match/case."""
    with patch('app.ga.operators.selection.tournament_selection') as mock_tourney:
        select_parents(population, method="tournament", tournament_k=5)
        mock_tourney.assert_called_once_with(population, k=5)


@patch('random.random')
def test_select_parents_mixed_elite(mock_random, population):
    """Testa o comportamento 'mixed' quando cai na probabilidade de elite."""
    mock_random.return_value = 0.1  # Menor que elite_prob (0.7)

    with patch('app.ga.operators.selection.tournament_selection') as mock_tourney:
        select_parents(population, method="mixed", elite_prob=0.7)
        assert mock_tourney.called


# --- Testes de Erro ---

def test_selection_empty_population():
    """Garante que as funções levantam erro com população vazia."""
    with pytest.raises(ValueError, match="Population must not be empty"):
        select_random_top_parents([])