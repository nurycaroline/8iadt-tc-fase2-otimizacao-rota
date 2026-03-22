import math

import pytest
from unittest.mock import MagicMock
from app.ga.nsga2.local_search import two_opt_route, two_opt_individual
from app.ga.individual import Stop, Separator


@pytest.fixture
def mock_geo_setup():
    """Configura origem e uma matriz de distância mockada."""
    origin = (0.0, 0.0)
    matrix = MagicMock()

    # Função auxiliar para o mock devolver distância Euclidiana real nos testes
    def side_effect(p1, p2):
        import math
        return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)

    matrix.get_distance.side_effect = side_effect
    return origin, matrix


def test_two_opt_route_untangles_zigzag():
    """
    Testa o 2-opt numa linha reta com "vai-e-vem".
    Pontos: P1(10,10), P2(20,20), P3(30,30), P4(40,40)
    Ordem ineficiente: [P1, P3, P2, P4]
    (Vai ao 10, salta para o 30, volta ao 20, vai ao 40).
    A ordem correta DEVE ser [P1, P2, P3, P4].
    """
    from unittest.mock import MagicMock
    import math

    # Setup do Mock para calcular distância Euclidiana real
    origin = (0.0, 0.0)
    matrix = MagicMock()
    matrix.get_distance.side_effect = lambda p1, p2: math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)

    # Criar paradas em linha reta
    p1 = Stop(id=1, coord=(10.0, 10.0), priority=1)
    p2 = Stop(id=2, coord=(20.0, 20.0), priority=1)
    p3 = Stop(id=3, coord=(30.0, 30.0), priority=1)
    p4 = Stop(id=4, coord=(40.0, 40.0), priority=1)

    # Rota com "nó": 0 -> 10 -> 30 -> 20 -> 40 -> 0
    zigzag_route = [p1, p3, p2, p4]

    improved = two_opt_route(zigzag_route, origin, matrix)

    def get_dist(r):
        coords = [origin] + [s.coord for s in r] + [origin]
        return sum(matrix.get_distance(coords[i], coords[i + 1]) for i in range(len(coords) - 1))

    dist_antes = get_dist(zigzag_route)
    dist_depois = get_dist(improved)

    # Asserts
    assert len(improved) == 4
    # O 2-opt TEM de encontrar uma distância menor aqui
    assert dist_depois < dist_antes
    # A ordem dos IDs deve ser a sequência lógica 1, 2, 3, 4
    assert [s.id for s in improved] == [1, 2, 3, 4]


def test_two_opt_route_too_short(mock_geo_setup):
    """Rotas com menos de 3 pontos não podem ser otimizadas pelo 2-opt."""
    origin, matrix = mock_geo_setup
    p1 = Stop(id=1, coord=(1, 1), priority=1)
    route = [p1]

    result = two_opt_route(route, origin, matrix)
    assert result == route  # Deve retornar uma cópia idêntica


def test_two_opt_individual_rebuilds_chromosome(mock_geo_setup):
    """
    Verifica se o two_opt_individual reconstrói o cromossoma
    corretamente com os Separators.
    """
    origin, matrix = mock_geo_setup
    from app.ga.nsga2.individual import Individual

    p1 = Stop(id=1, coord=(1, 1), priority=1)
    p2 = Stop(id=2, coord=(2, 2), priority=1)
    sep = Separator(index=0)

    # Cromossoma com 2 rotas: [p1] | [p2]
    ind = Individual(chromosome=[p1, sep, p2])

    improved_ind = two_opt_individual(ind, origin, matrix)

    # O novo indivíduo deve manter a estrutura: Gene, Separator, Gene
    assert len(improved_ind.chromosome) == 3
    assert isinstance(improved_ind.chromosome[1], Separator)
    assert improved_ind.chromosome[0].id == 1
    assert improved_ind.chromosome[2].id == 2