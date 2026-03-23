import pytest
from app.ga.nsga2.individual import Individual
from app.ga.nsga2.sorting import fast_non_dominated_sort, crowding_distance_assignment


@pytest.fixture
def pareto_population():
    """
    Cria uma população com objetivos claros para testar os frontes.
    Lembrando: Minimização (Distância, Penalidade).
    """
    # Fronte 0 (Os melhores - ninguém domina estes)
    p0_a = Individual(chromosome=[], objectives=(10.0, 100.0))  # Curto, muita penalidade
    p0_b = Individual(chromosome=[], objectives=(50.0, 50.0))  # Médio, média penalidade
    p0_c = Individual(chromosome=[], objectives=(100.0, 10.0))  # Longo, pouca penalidade

    # Fronte 1 (Dominados pelos de cima)
    p1_a = Individual(chromosome=[], objectives=(60.0, 60.0))  # Dominado por p0_b
    p1_b = Individual(chromosome=[], objectives=(110.0, 20.0))  # Dominado por p0_c

    # Fronte 2 (O pior)
    p2_a = Individual(chromosome=[], objectives=(200.0, 200.0))  # Dominado por todos

    return [p0_a, p0_b, p0_c, p1_a, p1_b, p2_a]


# --- Testes de Fast Non-Dominated Sort ---

def test_fast_non_dominated_sort_ranks(pareto_population):
    """Verifica se os indivíduos recebem os ranks corretos (0, 1, 2)."""
    fronts = fast_non_dominated_sort(pareto_population)

    # Esperamos 3 frontes
    assert len(fronts) == 3

    # Valida Rank 0
    assert len(fronts[0]) == 3
    for ind in fronts[0]:
        assert ind.rank == 0

    # Valida Rank 1
    assert len(fronts[1]) == 2
    for ind in fronts[1]:
        assert ind.rank == 1


def test_fast_non_dominated_sort_empty():
    """Garante que não quebra com lista vazia."""
    assert fast_non_dominated_sort([]) == []


# --- Testes de Crowding Distance ---

def test_crowding_distance_boundaries_inf(pareto_population):
    """As extremidades do fronte (melhor e pior de cada objetivo) devem ser Infinito."""
    front_0 = pareto_population[:3]  # p0_a, p0_b, p0_c
    crowding_distance_assignment(front_0)

    # No nosso setup:
    # p0_a é o melhor em distância (10.0) -> Infinito
    # p0_c é o melhor em penalidade (10.0) -> Infinito
    # p0_b está no meio -> Valor finito

    # Precisamos encontrar quem ficou com Inf por causa da ordenação interna
    inf_count = sum(1 for ind in front_0 if ind.crowding_distance == float("inf"))
    assert inf_count >= 2


def test_crowding_distance_single_individual():
    """Um único indivíduo no fronte deve ser considerado isolado (Infinito)."""
    ind = Individual(chromosome=[], objectives=(10.0, 10.0))
    crowding_distance_assignment([ind])
    assert ind.crowding_distance == float("inf")


def test_crowding_distance_same_objectives():
    """Se todos forem iguais, a distância não deve explodir (divisão por zero)."""
    ind1 = Individual(chromosome=[], objectives=(100.0, 100.0))
    ind2 = Individual(chromosome=[], objectives=(100.0, 100.0))

    # O span será 0, o código deve tratar isso (continue)
    crowding_distance_assignment([ind1, ind2])
    assert ind1.crowding_distance == float("inf")
    assert ind2.crowding_distance == float("inf")