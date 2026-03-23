import pytest
from app.ga.nsga2.individual import Individual
from app.ga.individual import Stop, Separator


def test_decode_routes_with_separators():
    """
    Testa se o cromossomo é dividido corretamente em rotas
    usando os tokens Separator.
    """
    s1 = Stop(id=1, coord=(0, 0), priority=1)
    s2 = Stop(id=2, coord=(1, 1), priority=2)
    s3 = Stop(id=3, coord=(2, 2), priority=1)
    sep = Separator(index=0)

    # Cromossomo: [S1, S2, SEP, S3] -> Deve gerar duas rotas: [[S1, S2], [S3]]
    ind = Individual(chromosome=[s1, s2, sep, s3])
    routes = ind.decode_routes()

    assert len(routes) == 2
    assert routes[0] == [s1, s2]
    assert routes[1] == [s3]


def test_decode_routes_empty_and_trailing_separator():
    """Testa casos de borda como separadores no final ou cromossomo vazio."""
    sep = Separator(index=0)
    # Cromossomo termina com separador -> Gera uma lista vazia no final
    ind = Individual(chromosome=[sep])
    routes = ind.decode_routes()
    assert len(routes) == 2
    assert routes[0] == []
    assert routes[1] == []


def test_dominates_logic():
    """
    Valida a lógica de dominância de Pareto (Minimização).
    Um indivíduo domina outro se for melhor ou igual em tudo E estritamente melhor em um.
    """
    # Indivíduo A: Distância 100, Penalidade 10
    a = Individual(chromosome=[], objectives=(100.0, 10.0))

    # Indivíduo B: Distância 120, Penalidade 15 (Pior em tudo)
    b = Individual(chromosome=[], objectives=(120.0, 15.0))

    # Indivíduo C: Distância 100, Penalidade 15 (Igual em dist, pior em pen)
    c = Individual(chromosome=[], objectives=(100.0, 15.0))

    # Indivíduo D: Distância 120, Penalidade 5 (Trade-off: Melhor em pen, pior em dist)
    d = Individual(chromosome=[], objectives=(120.0, 5.0))

    # Asserts de Dominância
    assert a.dominates(b) is True  # A é estritamente melhor que B
    assert a.dominates(c) is True  # A é igual em um e melhor no outro
    assert b.dominates(a) is False  # B é pior
    assert a.dominates(d) is False  # A não domina D (D é melhor em penalidade)
    assert d.dominates(a) is False  # D não domina A (A é melhor em distância)
    assert a.dominates(a) is False  # Um indivíduo não domina a si mesmo (precisa de um < estrito)


def test_properties_mapping():
    """Verifica se os aliases total_distance e total_priority_penalty estão corretos."""
    ind = Individual(chromosome=[], objectives=(500.5, 2.0))
    assert ind.total_distance == 500.5
    assert ind.total_priority_penalty == 2.0