import pytest
from unittest.mock import MagicMock, patch
from app.ga.individual import Stop, Individual
from app.ga.operators.mutation import _mutate_genes, mutate


@pytest.fixture
def sample_route():
    """Cria uma rota com 3 paradas para testar a troca."""
    return [
        Stop(id=1, coord=(10, 10), priority=1),
        Stop(id=2, coord=(20, 20), priority=2),
        Stop(id=3, coord=(30, 30), priority=1)
    ]


# --- Testes da Lógica Interna (_mutate_genes) ---

def test_mutate_genes_no_mutation_by_probability():
    """Verifica se a rota permanece igual quando a probabilidade não é atingida."""
    genes = [1, 2, 3]  # Usando ints simples para facilitar
    with patch('random.random', return_value=0.9):
        # Probabilidade de 0.1, mas o random deu 0.9 -> Não deve mudar
        result = _mutate_genes(genes, 0.1)
        assert result == genes
        assert id(result) != id(genes)  # Deve ser uma cópia nova


@patch('random.random')
@patch('random.sample')
def test_mutate_genes_swaps_correctly(mock_sample, mock_random, sample_route):
    """Verifica se dois genes são trocados de posição quando a mutação ocorre."""
    # Forçamos a mutação a ocorrer (random < probabilidade)
    mock_random.return_value = 0.05
    # Forçamos a troca entre os índices 0 e 2 (P1 e P3)
    mock_sample.return_value = [0, 2]

    mutated = _mutate_genes(sample_route, 0.1)

    # O P1 deve estar na posição 2 e o P3 na posição 0
    assert mutated[0].id == 3
    assert mutated[2].id == 1
    assert mutated[1].id == 2  # O do meio continua igual


def test_mutate_genes_short_list():
    """Garante que listas com menos de 2 genes não quebram o sample."""
    gene = [Stop(id=1, coord=(0, 0), priority=1)]
    assert _mutate_genes(gene, 1.0) == gene


# --- Testes da API Pública (mutate) ---

@patch('app.ga.operators.mutation._mutate_genes')
def test_mutate_individual_calls_per_route(mock_mutate_genes):
    """Verifica se a mutação é chamada de forma independente para cada veículo."""
    # Criamos um indivíduo com 2 rotas
    parent = MagicMock(spec=Individual)
    parent.routes = {0: ["rota0"], 1: ["rota1"]}

    # Configuramos o mock para retornar a própria entrada
    mock_mutate_genes.side_effect = lambda x, p: x

    new_ind = mutate(parent, 0.2)

    assert isinstance(new_ind, Individual)
    # Deve chamar a função interna 2 vezes (uma para cada veículo)
    assert mock_mutate_genes.call_count == 2