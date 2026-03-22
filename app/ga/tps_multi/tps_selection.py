import numpy as np
import random
import copy

from app.ga.tps_multi.tps_config import TPSConfig


def roulette_selection(population, fitnesses):
    """Seleção por roleta (proporcional ao inverso do fitness)."""
    # Menor fitness deve ter MAIOR probabilidade
    fitness_array = np.array(fitnesses, dtype=float)

    # Evita divisão por zero ou valores negativos
    fitness_array[fitness_array <= 0] = 1e-10

    weights = 1.0 / fitness_array
    prob = weights / weights.sum()

    indices = np.random.choice(len(population), size=2, p=prob, replace=False)
    return population[indices[0]], population[indices[1]]


def tournament_selection(population, fitnesses, k=3):
    """Seleção por torneio entre k indivíduos."""

    def select_one():
        # Sorteia k índices aleatórios
        candidates = random.sample(range(len(population)), k)
        # O vencedor é o que tem o MENOR fitness
        winner_idx = min(candidates, key=lambda i: fitnesses[i])
        return population[winner_idx]

    return select_one(), select_one()


def rank_selection(population, fitnesses):
    """Seleção por ranking (posição na lista ordenada)."""
    # Ordena a população baseada no fitness (melhores primeiro)
    indexed_pop = sorted(range(len(population)), key=lambda i: fitnesses[i])

    n = len(population)
    # Pesos decrescentes: o primeiro (melhor) ganha peso n, o último ganha 1
    weights = np.linspace(n, 1, n)

    # Sorteia baseado na posição (rank)
    idx1, idx2 = random.choices(indexed_pop, weights=weights, k=2)
    return population[idx1], population[idx2]


def fitness_probability_selection(population, fitnesses):
    """Seleção probabilística simples por peso inverso."""
    # Similar à roleta, mas usando random.choices nativo
    weights = 1.0 / (np.array(fitnesses) + 1e-10)
    parents = random.choices(population, weights=weights, k=2)
    return parents[0], parents[1]


def select_parents(population, fitnesses, config: TPSConfig, pair_idx: int = 0):
    """
    Ponto de entrada que decide o metodo baseado no TPSConfig.
    """
    method = config.selection_method
    k = config.tournament_k
    size = config.population_size

    if method == "hybrid":
        # Determinamos o limite da fatia de elite (ex: 70% da população)
        threshold_elite = int(size * config.selection_hybrid_elite_prob)

        if pair_idx < threshold_elite:
            # Fatia de Elite: Sempre Torneio
            p1, p2 = tournament_selection(population, fitnesses, k=k)
        else:
            # Fatia de Diversidade: Alterna entre os outros métodos baseados no índice
            # Isso garante que teremos uma mistura equilibrada de Rank e Roleta no resto
            sub_methods = ["roulette", "rank", "fitness_probability"]
            sub_method = sub_methods[pair_idx % len(sub_methods)]

            # Criamos um config temporário para evitar recursão infinita no hybrid
            temp_config = copy.copy(config)
            temp_config.selection_method = sub_method
            p1, p2 = select_parents(population, fitnesses, temp_config, pair_idx)

    elif method == "roulette":
        p1, p2 = roulette_selection(population, fitnesses)
    elif method == "tournament":
        p1, p2 = tournament_selection(population, fitnesses, k=k)
    elif method == "rank":
        p1, p2 = rank_selection(population, fitnesses)
    elif method == "fitness_probability":
        p1, p2 = fitness_probability_selection(population, fitnesses)
    else:
        p1, p2 = tournament_selection(population, fitnesses, k=k)

    return copy.deepcopy(p1), copy.deepcopy(p2)