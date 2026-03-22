import copy
import itertools
from typing import List
import logging


from app.ga.model.veiculo_data import VeiculoData
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_crossover import crossover
from app.ga.tps_multi.tps_mutation import mutate
from app.ga.tps_multi.tps_selection import select_parents

generation_counter = itertools.count(start=1)

logger = logging.getLogger(__name__)

def split_routes(individual):
    rota = individual["rota"]
    quebras = individual["quebras"]

    routes = []
    inicio = 0

    for q in quebras:
        routes.append(rota[inicio:q])
        inicio = q

    routes.append(rota[inicio:])
    return routes


def fitness_prioridade(routes, total_entregas):
    """Normaliza o erro de prioridade por entrega para não dominar o score total."""
    if total_entregas == 0: return 0
    penalty = 0
    for route in routes:
        for pos, entrega in enumerate(route):
            urgencia = 10 - entrega.prioridade
            penalty += urgencia * ((pos + 1) ** 2)

    # Dividimos pelo total para ter um "erro médio por entrega"
    return penalty / total_entregas


def fitness_distancia(routes, distance_matrix, origem):
    """
    Calcula a penalidade baseada no desvio quadrático (equilíbrio)
    SOMADO à distância total percorrida (otimização de km).
    """
    distancias = []
    # Garante que origem seja tratada como tupla ou dicionário conforme seu padrão
    deposito = (origem[0], origem[1]) if isinstance(origem, (list, tuple)) else (origem['latitude'],
                                                                                 origem['longitude'])

    distancia_total_km = 0

    for r in routes:
        if not r:
            continue

        # Cálculo da distância da rota (Depósito -> Cliente -> Depósito)
        d = distance_matrix.get_distance(deposito, (r[0].latitude, r[0].longitude))
        for i in range(len(r) - 1):
            d += distance_matrix.get_distance((r[i].latitude, r[i].longitude),
                                              (r[i + 1].latitude, r[i + 1].longitude))
        d += distance_matrix.get_distance((r[-1].latitude, r[-1].longitude), deposito)

        d_km = d / 1000
        distancias.append(d_km)
        distancia_total_km += d_km

    if not distancias:
        return 0

    # 1. Componente de Equilíbrio (Desvio Quadrático Médio)
    # Se houver apenas 1 veículo, o desvio é 0, o que é justo.
    if len(distancias) >= 2:
        media = sum(distancias) / len(distancias)
        variancia = sum((d - media) ** 2 for d in distancias) / len(distancias)
    else:
        variancia = 0

    # 2. Retorno Combinado
    # Somamos a distância total para que o GA sempre queira diminuir o km global,
    # mas a variância garante que ele não jogue tudo em um único veículo.
    return variancia + distancia_total_km


def fitness_capacidade(routes, vehicles: List[VeiculoData]):
    """
    Penalidade quadrática sobre o excesso.
    Pequenos excessos doem pouco, grandes excessos inviabilizam o indivíduo.
    """
    penalty = 0
    for i, r in enumerate(routes):
        v = vehicles[i]
        peso = sum(d.peso_gr / 1000 for d in r)
        if peso > v.capacidade_kg:
            # Ex: (110kg / 100kg) - 1 = 0.1 -> 0.1 ** 2 = 0.01
            penalty += ((peso / v.capacidade_kg) - 1) ** 2
    return penalty


def fitness_ociosidade(routes):
    """Soma 1 ponto para cada veículo que ficar parado na garagem."""
    return sum(1 for r in routes if len(r) == 0)


def fitness_balanceamento(routes):
    """Soma 1 ponto se a diferença entre a maior e menor rota for > 5 paradas."""
    tamanhos = [len(r) for r in routes]
    if not tamanhos: return 0
    desvio = max(tamanhos) - min(tamanhos)
    return 1 if desvio > 5 else 0


def fitness(individual, distance_matrix, vehicles: List[VeiculoData], origem, config: TPSConfig):
    rota_atual = individual.get('rota', [])
    total_entregas = len(rota_atual)
    pesos = config.pesos

    routes = split_routes(individual)

    # Componentes brutos (contagens/km)
    count_prio = fitness_prioridade(routes, total_entregas)
    count_dist = fitness_distancia(routes, distance_matrix, origem)
    count_cap = fitness_capacidade(routes, vehicles)
    count_idle = fitness_ociosidade(routes)
    count_bal = fitness_balanceamento(routes)

    # Cálculo do Fitness Total
    total = (
        (pesos["prioridade"] * count_prio) +
        (pesos["distancia"] * count_dist) +
        (pesos["capacidade"] * count_cap) +
        (pesos["ociosidade"] * count_idle) +
        (pesos["balanceamento"] * count_bal)
    )

    # Criamos um objeto de métricas separado (sem sujar o 'individual')
    metrics = {
        "total": float(total),
        "distancia_km": count_dist,
        "distancia_score": count_dist * pesos["distancia"],
        "prioridade_penalty": count_prio * pesos["prioridade"],
        "capacidade_penalty": count_cap * pesos["capacidade"],
        "ociosidade_penalty": count_idle * pesos["ociosidade"],
        "balanceamento_penalty": count_bal * pesos["balanceamento"]
    }

    return total, metrics


def evaluate_and_sort(population, distance_matrix, vehicles, origin, config: TPSConfig):
    # results será uma lista de tuplas: [(valor, dicionario_metrics), ...]
    results = [fitness(ind, distance_matrix, vehicles, origin, config) for ind in population]

    # Extraímos as métricas e os valores numéricos
    fitness_values = [r[0] for r in results]
    population_metrics = [r[1] for r in results]

    # Ordenamos a população, os valores e as métricas de forma sincronizada
    # (Você precisará ajustar sua sort_population para aceitar a lista de métricas também)
    sorted_data = sorted(
        zip(population, fitness_values, population_metrics),
        key=lambda x: x[1]
    )

    # Desempacota as listas ordenadas
    pop_s, fit_s, met_s = zip(*sorted_data)

    return list(pop_s), list(fit_s), list(met_s)


def tps_multi_generation(
        population,
        origin,
        distance_matrix,
        config: TPSConfig,
        vehicles: List[VeiculoData]
):
    # 1. Avalia e Ordena a população que entrou
    population, population_fitness, population_metrics = evaluate_and_sort(
        population, distance_matrix, vehicles, origin, config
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
        new_population, distance_matrix, vehicles, origin, config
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