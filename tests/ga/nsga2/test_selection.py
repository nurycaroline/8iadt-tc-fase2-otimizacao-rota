import pytest
from unittest.mock import MagicMock, patch
from app.ga.nsga2.individual import Individual
from app.ga.nsga2.selection import binary_tournament, tournament_select_parents


@pytest.fixture
def individuals():
    """Cria indivíduos com diferentes ranks e distâncias de aglomeração."""
    # Rank 0 é melhor que Rank 1
    # Crowding Distance maior é melhor (mais diversidade)
    ind_best_rank = Individual(chromosome=[], rank=0, crowding_distance=10.0)
    ind_worst_rank = Individual(chromosome=[], rank=1, crowding_distance=50.0)

    ind_low_crowding = Individual(chromosome=[], rank=0, crowding_distance=5.0)
    ind_high_crowding = Individual(chromosome=[], rank=0, crowding_distance=20.0)

    return {
        "best_rank": ind_best_rank,
        "worst_rank": ind_worst_rank,
        "low_crowding": ind_low_crowding,
        "high_crowding": ind_high_crowding
    }


# --- Testes do binary_tournament ---

def test_binary_tournament_prefers_lower_rank(individuals):
    """Garante que o indivíduo com melhor rank (menor valor) vence."""
    winner = binary_tournament(individuals["best_rank"], individuals["worst_rank"])
    assert winner == individuals["best_rank"]


def test_binary_tournament_prefers_higher_crowding_on_tie(individuals):
    """Se os ranks forem iguais, vence quem tiver maior crowding distance."""
    winner = binary_tournament(individuals["low_crowding"], individuals["high_crowding"])
    assert winner == individuals["high_crowding"]


@patch('random.choice')
def test_binary_tournament_random_on_absolute_tie(mock_choice, individuals):
    """Se rank e crowding forem iguais, deve usar random.choice."""
    ind1 = Individual(chromosome=[], rank=0, crowding_distance=10.0)
    ind2 = Individual(chromosome=[], rank=0, crowding_distance=10.0)

    binary_tournament(ind1, ind2)
    assert mock_choice.called
    mock_choice.assert_called_with([ind1, ind2])


# --- Testes do tournament_select_parents ---

@patch('random.sample')
def test_tournament_select_parents_calls_sample(mock_sample, individuals):
    """Verifica se o processo de seleção sorteia 2 indivíduos da população por vez."""
    pop = [individuals["best_rank"], individuals["worst_rank"], individuals["high_crowding"]]

    # Simulamos o sorteio de pares para os dois torneios (pai 1 e pai 2)
    mock_sample.side_effect = [
        [pop[0], pop[1]],  # Primeiro torneio
        [pop[1], pop[2]]  # Segundo torneio
    ]

    p1, p2 = tournament_select_parents(pop)

    assert isinstance(p1, Individual)
    assert isinstance(p2, Individual)
    assert mock_sample.call_count == 2