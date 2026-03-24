import pytest

from app.ga.fitness import delivery_delay_penalty, weighted_inversion_penalty
from app.ga.fitness.priority_penalty import _positional_fitness, get_positional_fitness_limits, \
    calculate_normalized_priority_fitness


def test_weighted_inversion_penalty_perfect_order():
    """Uma rota perfeitamente ordenada (1 antes de 2 antes de 3) deve ter penalidade 0."""
    priorities = [1, 1, 2, 2, 3]
    assert weighted_inversion_penalty(priorities) == 0.0


def test_weighted_inversion_penalty_single_inversion():
    """
    Testa uma inversão simples: [2, 1].
    Como 2 > 1 e aparece antes, a penalidade deve ser (2 - 1) = 1.0.
    """
    assert weighted_inversion_penalty([2, 1]) == 1.0


def test_weighted_inversion_penalty_multiple_inversions():
    """
    Testa [3, 1, 2].
    Pares (i, j) onde i < j:
    (3, 1): 3 > 1 -> Penalidade += 2
    (3, 2): 3 > 2 -> Penalidade += 1
    (1, 2): 1 < 2 -> Penalidade += 0
    Total esperado: 3.0
    """
    assert weighted_inversion_penalty([3, 1, 2]) == 3.0


def test_weighted_inversion_penalty_empty_or_single():
    """Listas vazias ou com um item não podem ter inversões."""
    assert weighted_inversion_penalty([]) == 0.0
    assert weighted_inversion_penalty([1]) == 0.0


def test_weighted_inversion_penalty_ties_no_inversion():
    """Prioridades iguais em sequência não geram inversões (não há par com i<j e prio[i]>prio[j])."""
    assert weighted_inversion_penalty([2, 2, 2]) == 0.0


# --- delivery_delay_penalty -------------------------------------------------


def test_delivery_delay_penalty_empty_or_single():
    assert delivery_delay_penalty([]) == 0.0
    assert delivery_delay_penalty([5]) == 0.0


def test_delivery_delay_penalty_two_stops():
    """[a, b]: só posição 1 contribui: (max - b + 1) * 1."""
    # max=4: pos0 -> 0; pos1 -> (4-1+1)*1 = 4
    assert delivery_delay_penalty([4, 1]) == 4.0


def test_delivery_delay_penalty_example_three_stops():
    """
    [3, 1, 2], max=3:
    pos0 prio3: (3-3+1)*0 = 0
    pos1 prio1: (3-1+1)*1 = 3
    pos2 prio2: (3-2+1)*2 = 4
    total = 7
    """
    assert delivery_delay_penalty([3, 1, 2]) == 7.0


def test_delivery_delay_penalty_sorted_increasing():
    """Ordem não-decrescente de prioridade: contribuições só por posição (urgência menor nas primeiras posições)."""
    # [1, 2, 3], max=3: 0 + 2*1 + 1*2 = 4
    assert delivery_delay_penalty([1, 2, 3]) == 4.0


def test_delivery_delay_penalty_uniform_priorities():
    """Todas as prioridades iguais: urgência 1 em cada posição -> sum(pos) = n(n-1)/2 para n>=2."""
    assert delivery_delay_penalty([2, 2, 2]) == 3.0  # 0+1+2
    assert delivery_delay_penalty([7, 7]) == 1.0


# --- Testes das Funções Legadas (Legacy Helpers) ---

def test_positional_fitness_calculation():
    """Valida se o score posicional dá mais peso para itens no início."""
    # seq: [1, 2], n=2
    # i=0, v=1: (2-0)/1 = 2
    # i=1, v=2: (2-1)/2 = 0.5
    # Total: 2.5
    assert _positional_fitness([1, 2]) == 2.5


def test_get_positional_fitness_limits():
    """Valida se os limites (min/max) são calculados corretamente baseados na ordenação."""
    priorities = [1, 3]
    # Melhor cenário (max): [1, 3] -> (2-0)/1 + (2-1)/3 = 2 + 0.333 = 2.333
    # Pior cenário (min): [3, 1] -> (2-0)/3 + (2-1)/1 = 0.666 + 1 = 1.666
    min_f, max_f = get_positional_fitness_limits(priorities)
    assert max_f > min_f
    assert pytest.approx(max_f, rel=1e-3) == 2.333
    assert pytest.approx(min_f, rel=1e-3) == 1.666


def test_calculate_normalized_priority_fitness_normalization():
    """Testa se o score normalizado fica entre 0 e 1."""
    priorities = [1, 2, 3]
    min_f, max_f = get_positional_fitness_limits(priorities)

    # Caso ideal (ordenado) deve ser 1.0
    assert calculate_normalized_priority_fitness([1, 2, 3], min_f, max_f) == 1.0

    # Caso pior (invertido) deve ser 0.0
    assert calculate_normalized_priority_fitness([3, 2, 1], min_f, max_f) == 0.0