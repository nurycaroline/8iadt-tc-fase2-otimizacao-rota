import pytest
from unittest.mock import MagicMock, patch
from app.ga.individual import Stop, Individual
from app.ga.operators.crossover import _order_crossover_stops, order_crossover


@pytest.fixture
def sample_genes():
    """Cria uma sequência de 5 paradas para testar o crossover."""
    return [Stop(id=i, coord=(float(i), float(i)), priority=1) for i in range(1, 6)]


# --- Testes da Lógica Interna (_order_crossover_stops) ---

@patch('random.randint')
def test_order_crossover_stops_logic(mock_randint, sample_genes):
    """
    Testa se o OX preserva o segmento do Pai 1 e preenche com o resto do Pai 2.
    Setup:
    Pai 1: [1, 2, 3, 4, 5]
    Pai 2: [5, 4, 3, 2, 1]
    Corte: start=1, end=3 (Preserva genes nos índices 1 e 2 -> [2, 3])
    """
    p1_seq = sample_genes  # [1, 2, 3, 4, 5]
    p2_seq = sample_genes[::-1]  # [5, 4, 3, 2, 1]

    # Simula start=1 e end=3 (o end no seu código é usado como range exclusivo ou inclusive)
    # Para o fatiamento [1:3], ele pega os índices 1 e 2.
    mock_randint.side_effect = [1, 3]

    child_seq = _order_crossover_stops(p1_seq, p2_seq)

    # 1. O segmento [2, 3] do Pai 1 deve estar nos índices 1 e 2
    assert child_seq[1].id == 2
    assert child_seq[2].id == 3

    # 2. O restante deve vir do Pai 2 na ordem em que aparecem, pulando os já usados (2, 3)
    # Pai 2 original: [5, 4, 3, 2, 1]. Removendo {2, 3} sobra: [5, 4, 1]
    # Resultado esperado: [5, 2, 3, 4, 1]
    assert [g.id for g in child_seq] == [5, 2, 3, 4, 1]


def test_order_crossover_stops_short_sequence():
    """Verifica se sequências menores que 2 retornam uma cópia simples."""
    gene = Stop(id=1, coord=(0, 0), priority=1)
    assert _order_crossover_stops([gene], [gene]) == [gene]
    assert _order_crossover_stops([], []) == []


# --- Testes da API Pública (order_crossover) ---

def test_order_crossover_multi_vehicle():
    """Garante que o crossover é aplicado de forma independente para cada veículo."""
    # ADICIONADO: priority=1 em ambos os objetos Stop
    s1 = Stop(id=1, coord=(1, 1), priority=1)
    s2 = Stop(id=2, coord=(2, 2), priority=1)

    # Criamos os pais como Mocks para simular o dicionário de rotas
    parent1 = MagicMock(spec=Individual)
    parent1.routes = {0: [s1], 1: [s2]}

    parent2 = MagicMock(spec=Individual)
    parent2.routes = {0: [s1], 1: [s2]}

    # Execução: Fazemos o patch da função interna para ela apenas retornar o que recebeu
    with patch('app.ga.operators.crossover._order_crossover_stops', side_effect=lambda s1, s2: s1):
        # O construtor do Individual espera 'routes' conforme o seu código
        child = order_crossover(parent1, parent2)

        assert isinstance(child, Individual)
        assert 0 in child.routes
        assert 1 in child.routes
        assert child.routes[0] == [s1]
        assert child.routes[1] == [s2]