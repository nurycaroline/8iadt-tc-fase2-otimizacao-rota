import random
from typing import List

from app.ga.model.insumo_data import InsumoData
from app.ga.model.veiculo_data import VeiculoData
from app.ga.tps_multi.tps_config import TPSConfig


def nearest_neighbor(points, distance_matrix):
    if not points:
        return []

    unvisited = points[:]
    current = random.choice(unvisited)
    route = [current]
    unvisited.remove(current)

    while unvisited:
        next_p = min(
            unvisited,
            key=lambda p: distance_matrix.get_distance((current.latitude, current.longitude), (p.latitude, p.longitude))
        )
        route.append(next_p)
        unvisited.remove(next_p)
        current = next_p

    return route


def convex_hull(points):
    points = sorted(points, key=lambda p: (p.latitude, p.longitude))

    def cross(o, a, b):
        return (a.latitude - o.latitude) * (b.longitude - o.longitude) - \
               (a.longitude - o.longitude) * (b.latitude - o.latitude)

    lower = []
    for p in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)

    upper = []
    for p in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)

    return lower[:-1] + upper[:-1]


def insert_inner_points(route, inner_points, distance_matrix):
    route = route[:]

    for p in inner_points:
        best_pos = 0
        best_increase = float('inf')

        for i in range(len(route)):
            a = route[i]
            b = route[(i + 1) % len(route)]
            increase = (distance_matrix.get_distance((a.latitude, a.longitude), (p.latitude, p.longitude)) +
                        distance_matrix.get_distance((p.latitude, p.longitude), (b.latitude, b.longitude)) -
                        distance_matrix.get_distance((a.latitude, a.longitude), (b.latitude, b.longitude)))

            if increase < best_increase:
                best_increase = increase
                best_pos = i + 1

        route.insert(best_pos, p)

    return route


def build_route(points, distance_matrix, strategy_name):
    """
    Constrói uma rota para UM veículo usando a estratégia específica.
    'points' deve ser uma lista de InsumoData.
    """
    if not points:
        return []

    if len(points) < 4:
        pts = points[:]
        random.shuffle(pts)
        return pts

    if strategy_name == "nearest":
        return nearest_neighbor(points, distance_matrix)

    elif strategy_name == "hull":
        # Se convex_hull falhar por falta de pontos únicos, volta pro random
        try:
            hull = convex_hull(points)
            inner = [p for p in points if p not in hull]
            return insert_inner_points(hull, inner, distance_matrix)
        except:
            pts = points[:]
            random.shuffle(pts)
            return pts

    else:  # strategy_name == "random"
        pts = points[:]
        random.shuffle(pts)
        return pts


def generate_initial_population_delimiter(
        deliveries: list[InsumoData],
        vehicles: list[VeiculoData],
        distance_matrix,
        config: TPSConfig
):
    population = []
    n_vehicles = len(vehicles)
    size = config.population_size

    # Determina a estratégia de cada indivíduo antes de começar
    if config.population_strategy == "hybrid":
        n_near = int(size * config.hybrid_population_nearest)
        n_hull = int(size * config.hybrid_population_hull)
        # Lista de estratégias para cada membro da população
        strat_list = (["nearest"] * n_near) + (["hull"] * n_hull)
        strat_list += ["random"] * (size - len(strat_list))
        random.shuffle(strat_list)
    else:
        strat_list = [config.population_strategy] * size

    for idx in range(size):
        current_strategy = strat_list[idx]

        # 1. Distribuição inicial baseada em Prioridade + Aleatoriedade
        rota_sorted = sorted(deliveries, key=lambda x: (x.prioridade, random.random()))

        baldes = [[] for _ in range(n_vehicles)]
        peso_acum = [0.0] * n_vehicles
        vol_acum = [0.0] * n_vehicles

        # 2. Preenchimento dos baldes respeitando capacidade
        for entrega in rota_sorted:
            atribuida = False
            start_v = random.randint(0, n_vehicles - 1)

            for i in range(n_vehicles):
                v_idx = (start_v + i) % n_vehicles
                if (peso_acum[v_idx] + (entrega.peso_gr / 1000) <= vehicles[v_idx].capacidade_kg and
                        vol_acum[v_idx] + entrega.volume_m3 <= vehicles[v_idx].volume_m3):
                    baldes[v_idx].append(entrega)
                    peso_acum[v_idx] += (entrega.peso_gr / 1000)
                    vol_acum[v_idx] += entrega.volume_m3
                    atribuida = True
                    break

            if not atribuida:  # Força no veículo com mais espaço se não couber em nenhum
                v_idx = peso_acum.index(min(peso_acum))
                baldes[v_idx].append(entrega)
                peso_acum[v_idx] += (entrega.peso_gr / 1000)
                vol_acum[v_idx] += entrega.volume_m3

        # 3. CONSTRUÇÃO DA ROTA USANDO A ESTRATÉGIA DEFINIDA
        nova_rota_unificada = []
        quebras = []

        for i in range(n_vehicles):
            # Chama o build_route com os PONTOS do balde e a ESTRATÉGIA do indivíduo
            rota_otimizada = build_route(baldes[i], distance_matrix, current_strategy)
            nova_rota_unificada.extend(rota_otimizada)

            if i < n_vehicles - 1:
                quebras.append(len(nova_rota_unificada))

        # Garante que as quebras existam
        quebras = sorted(list(set(quebras)))
        while len(quebras) < n_vehicles - 1:
            quebras.append(len(nova_rota_unificada))
            quebras.sort()

        population.append({
            "rota": nova_rota_unificada,
            "quebras": quebras
        })

    return population
