import copy
import itertools
from typing import List
import logging

from app.ga.model.veiculo_data import VeiculoData
from app.ga.tps_multi.tps_adaptative_penalty import AdaptivePenalty
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_crossover import crossover
from app.ga.tps_multi.tps_fitness_normalizer import FitnessNormalizer
from app.ga.tps_multi.tps_mutation import mutate
from app.ga.tps_multi.tps_selection import select_parents

generation_counter = itertools.count(start=1)

logger = logging.getLogger(__name__)


def split_routes(individual):
    # Acessa as chaves do dicionário do indivíduo
    rota = individual["rota"]
    quebras = individual["quebras"]

    routes = []
    inicio = 0

    # Divide o Giant-Tour baseado nos delimitadores (quebras) [cite: 49, 51]
    for q in quebras:
        routes.append(rota[inicio:q])
        inicio = q

    routes.append(rota[inicio:])
    return routes


def fitness_prioridade(routes, total_entregas):
    if total_entregas == 0: return 0
    penalty = 0
    for route in routes:
        for pos, entrega in enumerate(route):
            # Penaliza entregas urgentes realizadas tardiamente [cite: 52, 55]
            urgencia = 10 - entrega.prioridade
            penalty += urgencia * ((pos + 1) ** 2)

    return penalty / total_entregas


def fitness_distancia(routes, distance_matrix, origem):
    distancias = []
    deposito = (origem[0], origem[1]) if isinstance(origem, (list, tuple)) else (origem['latitude'],
                                                                                 origem['longitude'])
    distancia_total_km = 0

    for r in routes:
        if not r: continue
        # Calcula distância total (Ida + Entregas + Volta) [cite: 52, 59]
        d = distance_matrix.get_distance(deposito, (r[0].latitude, r[0].longitude))
        for i in range(len(r) - 1):
            d += distance_matrix.get_distance((r[i].latitude, r[i].longitude), (r[i + 1].latitude, r[i + 1].longitude))
        d += distance_matrix.get_distance((r[-1].latitude, r[-1].longitude), deposito)

        d_km = d / 1000
        distancias.append(d_km)
        distancia_total_km += d_km

    if not distancias: return 0

    # Componente de Equilíbrio entre rotas [cite: 60]
    variancia = 0
    if len(distancias) >= 2:
        media = sum(distancias) / len(distancias)
        variancia = sum((d - media) ** 2 for d in distancias) / len(distancias)

    return variancia + distancia_total_km


def fitness_capacidade(routes, vehicles: List[VeiculoData]):
    penalty = 0
    for i, r in enumerate(routes):
        if i >= len(vehicles): break
        v = vehicles[i]
        # Soma peso total da carga por veículo
        peso = sum(d.peso_gr / 1000 for d in r)
        if peso > v.capacidade_kg:
            # Penalidade quadrática sobre o excesso de carga [cite: 52, 56]
            penalty += ((peso / v.capacidade_kg) - 1) ** 2
    return penalty


def fitness_ociosidade(routes):
    return sum(1 for r in routes if len(r) == 0)


def fitness_balanceamento(routes):
    tamanhos = [len(r) for r in routes]
    if not tamanhos: return 0
    desvio = max(tamanhos) - min(tamanhos)
    return 1 if desvio > 5 else 0


def fitness(individual, distance_matrix, vehicles, origem, config,
            normalizer: FitnessNormalizer,
            penalty: AdaptivePenalty):
    rota_atual = individual.get('rota', [])
    total_entregas = len(rota_atual)
    pesos = config.pesos

    routes = split_routes(individual)

    count_prio = fitness_prioridade(routes, total_entregas)
    count_dist = fitness_distancia(routes, distance_matrix, origem)
    count_cap = fitness_capacidade(routes, vehicles)
    count_idle = fitness_ociosidade(routes)
    count_bal = fitness_balanceamento(routes)

    normalizer.update(count_dist, count_prio, count_cap)

    n_dist, n_prio, n_cap = normalizer.normalize(count_dist, count_prio, count_cap)

    n_idle = count_idle
    n_bal = count_bal

    total = (
            (pesos["prioridade"] * n_prio) +
            (pesos["distancia"] * n_dist) +
            (pesos["capacidade"] * n_cap * penalty.cap_factor) +
            (pesos["ociosidade"] * n_idle) +
            (pesos["balanceamento"] * n_bal)
    )

    metrics = {
        "total": float(total),
        "distancia_km": count_dist,
        "distancia_score": n_dist * pesos["distancia"],
        "prioridade_penalty": n_prio * pesos["prioridade"],
        "capacidade_penalty": n_cap * pesos["capacidade"] * penalty.cap_factor,
        "ociosidade_penalty": count_idle * pesos["ociosidade"],
        "balanceamento_penalty": count_bal * pesos["balanceamento"]
    }

    return total, metrics


def evaluate_and_sort(population, distance_matrix, vehicles, origin, config: TPSConfig,
                      normalizer, penalty):
    raw_results = []
    for ind in population:
        total, metrics = fitness(
            ind, distance_matrix, vehicles, origin, config,
            normalizer, penalty
        )
        raw_results.append((ind, total, metrics))

    penalty.update([m for _, _, m in raw_results])

    final_results = []
    for ind, _, _ in raw_results:
        total, metrics = fitness(
            ind, distance_matrix, vehicles, origin, config,
            normalizer, penalty
        )
        final_results.append((ind, total, metrics))

    sorted_data = sorted(final_results, key=lambda x: x[1])

    pop_s, fit_s, met_s = zip(*sorted_data)

    return list(pop_s), list(fit_s), list(met_s)


def tps_multi_generation(
        population,
        origin,
        distance_matrix,
        config: TPSConfig,
        vehicles: List[VeiculoData],
        normalizer, penalty
):
    # 1. Avalia e Ordena a população que entrou
    population, population_fitness, population_metrics = evaluate_and_sort(
        population, distance_matrix, vehicles, origin, config,
                      normalizer, penalty
    )

    generation = next(generation_counter)

    # 2. Inicia a nova população com Elitismo
    new_population = [copy.deepcopy(population[0])]

    # 3. Loop de Evolução (Hibridismo Determinístico)
    while len(new_population) < config.population_size:
        current_idx = len(new_population)

        p1, p2 = select_parents(population, population_fitness, config, pair_idx=current_idx)
        child = crossover(p1, p2, distance_matrix, origin, config, child_idx=current_idx)
        child = mutate(child, config=config, child_idx=current_idx)

        new_population.append(child)

    # 4. Avalia e Ordena a nova população antes de devolver
    new_pop, new_fit, new_met = evaluate_and_sort(
        new_population, distance_matrix, vehicles, origin, config,
                      normalizer, penalty
    )

    if generation % 10 == 0:
        best_metrics = new_met[0]
        best_dist = best_metrics.get('distancia_km', 0.0)
        best_pen = best_metrics.get('prioridade_penalty', 0.0)

        logger.info(
            "[TPS Multi] gen=%d best_distance_m=%.1f best_priority_penalty=%.1f",
            generation, best_dist, best_pen,
        )

    return new_pop, new_met[0]
