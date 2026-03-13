import copy
import csv
from typing import List, Tuple,  Dict
import random
import numpy as np
from scipy.spatial import ConvexHull

def get_csv_data(csv_path: str) -> List[Dict[str, str]]:
    """
    Read coordinates from a CSV file and return them as a list of dictionaries.

    Parameters:
    - csv_path (str): Path to the CSV file containing latitude and longitude columns.

    Returns:
    List[Dict[str, str]]: A list of dictionaries, each representing a row with column names as keys.
    """
    with open(csv_path, 'r') as file:
        csv_reader = csv.DictReader(file)
        return list(csv_reader)


def get_sub_routes(individual, origin):
    """
    Fatia a rota baseada nos pontos de quebra.
    individual['rota'] já contém a lista de DICIONÁRIOS das entregas.
    """
    rota = individual["rota"]
    q = sorted(individual["quebras"])
    indices = [0] + q + [len(rota)]

    sub_routes = []
    for i in range(len(indices) - 1):
        # Fatia a lista de dicionários
        fatia = rota[indices[i]:indices[i + 1]]

        if fatia:
            # Monta a rota do veículo com a origem (dict) nas pontas
            sub_routes.append([origin] + fatia + [origin])
        else:
            # Veículo ocioso
            sub_routes.append([origin, origin])

    return sub_routes


def generate_random_population(cities_location: List[Tuple[float, float]], population_size: int) -> List[
    List[Tuple[float, float]]]:
    """
    Generate a random population of routes for a given set of cities.

    Parameters:
    - cities_location (List[Tuple[float, float]]): A list of tuples representing the locations of cities,
      where each tuple contains the latitude and longitude.
    - population_size (int): The size of the population, i.e., the number of routes to generate.

    Returns:
    List[List[Tuple[float, float]]]: A list of routes, where each route is represented as a list of city locations.
    """
    return [random.sample(cities_location, len(cities_location)) for _ in range(population_size)]


def generate_nearest_neighbour_route(cities, distance_matrix, population_size) -> List[
    List[Tuple[float, float]]]:
    """
    Generate a population of routes using the nearest neighbour heuristic.
    Parameters:
        - cities (List[Tuple[float, float]]): A list of tuples representing the locations
        of cities, where each tuple contains the latitude and longitude.
        - distance_matrix (DistanceMatrix): A precomputed distance matrix for the cities.
        - population_size (int): The size of the population, i.e., the number of routes
        to generate.
    Returns:
        List[List[Tuple[float, float]]]: A list of routes, where each route is
        represented as a list of city locations, generated using the nearest neighbour heuristic.

    """
    n = len(cities)
    population = []

    # Generate routes using the nearest neighbour heuristic starting from random cities

    for _ in range(population_size):

        start = random.randint(0, n - 1)

        # Using Backtracking to generate a route based on the nearest neighbour heuristic

        visited = [False] * n
        route = []

        current = start
        visited[current] = True
        route.append(cities[current])

        for _ in range(n - 1):

            nearest_city = None
            nearest_distance = float("inf")

            # Find the nearest unvisited city

            for j in range(n):
                if not visited[j]:

                    d = distance_matrix.get_distance(
                        cities[current],
                        cities[j]
                    )

                    if d < nearest_distance:
                        nearest_distance = d
                        nearest_city = j

            visited[nearest_city] = True
            route.append(cities[nearest_city])
            current = nearest_city

        population.append(route)

    return population


def generate_convex_hull_population(cities, distance_matrix, population_size) -> List[
    List[Tuple[float, float]]]:
    """
    Gera uma população inicial para o algoritmo genético usando
    a heurística baseada em Convex Hull.

    Parameters:
        - cities (List[Tuple[float, float]]): A list of tuples representing the locations
        of cities, where each tuple contains the latitude and longitude.
        - distance_matrix (DistanceMatrix): A precomputed distance matrix for the cities.
        - population_size (int): The size of the population, i.e., the number of routes
        to generate.
    Returns:
        List[List[Tuple[float, float]]]: A list of routes, where each route is
        represented as a list of city locations, generated usando a heurística de inserção do Convex Hull.

    Estratégia:
    1. Calcula o Convex Hull das cidades (cidades externas).
    2. Usa essas cidades como base da rota.
    3. Insere as cidades internas na posição que causa o menor aumento
       na distância total da rota.

    """

    population = []

    # Converte lista de cidades para array (necessário para ConvexHull)
    cities_array = np.array(cities)

    for _ in range(population_size):

        # ConvexHull retorna os índices das cidades que formam o polígono convexo externo.

        hull = ConvexHull(cities_array)

        # Lista de índices das cidades do hull
        hull_indices = list(hull.vertices)

        # A rota começa com as cidades do hull
        route_indices = hull_indices.copy()

        remaining_cities = [
            i for i in range(len(cities))
            if i not in route_indices
        ]

        # embaralhar para gerar diversidade na população
        random.shuffle(remaining_cities)

        for city_idx in remaining_cities:

            best_position = None
            best_increase = float("inf")

            # testar todas as posições possíveis da rota
            for i in range(len(route_indices)):

                a = route_indices[i]

                b = route_indices[(i + 1) % len(route_indices)]

                increase = (
                        distance_matrix.get_distance(cities[a], cities[city_idx])
                        + distance_matrix.get_distance(cities[city_idx], cities[b])
                        - distance_matrix.get_distance(cities[a], cities[b])
                )

                # verificar se essa é a melhor posição
                if increase < best_increase:
                    best_increase = increase
                    best_position = i + 1

            route_indices.insert(best_position, city_idx)

        route = [cities[i] for i in route_indices]

        population.append(route)

    return population


def generate_hybrid_population(cities, distance_matrix, population_size) -> List[
    List[Tuple[float, float]]]:
    """
    Gera uma população inicial híbrida usando três estratégias:

    40% Random
    30% Nearest Neighbor
    30% Convex Hull Insertion

    Cada metodo já existente é chamado separadamente e as populações
    são combinadas em uma única população final.
    """

    # calcular quantidade de indivíduos por estratégia
    n_random = int(population_size * 0.4)
    n_nearest = int(population_size * 0.3)
    n_hull = population_size - n_random - n_nearest

    # gerar indivíduos random
    random_population = generate_random_population(
        cities,
        n_random
    )

    # gerar indivíduos usando nearest neighbour
    nearest_population = generate_nearest_neighbour_route(
        cities,
        distance_matrix,
        n_nearest
    )

    # gerar indivíduos usando convex hull
    hull_population = generate_convex_hull_population(
        cities,
        distance_matrix,
        n_hull
    )

    # combinar todas as populações
    return (
            random_population +
            nearest_population +
            hull_population
    )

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
            key=lambda p: distance_matrix.get_distance((current["lat"], current["lon"]), (p["lat"], p["lon"]))
        )
        route.append(next_p)
        unvisited.remove(next_p)
        current = next_p

    return route


def convex_hull(points):
    points = sorted(points, key=lambda p: (p['lat'], p['lon']))

    def cross(o, a, b):
        return (a['lat'] - o['lat']) * (b['lon'] - o['lon']) - \
               (a['lon'] - o['lon']) * (b['lat'] - o['lat'])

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
            increase = (distance_matrix.get_distance((a['lat'], a['lon']), (p['lat'], p['lon'])) +
                        distance_matrix.get_distance((p['lat'], p['lon']), (b['lat'], b['lon'])) -
                        distance_matrix.get_distance((a['lat'], a['lon']), (b['lat'], b['lon'])))

            if increase < best_increase:
                best_increase = increase
                best_pos = i + 1

        route.insert(best_pos, p)

    return route


def build_route(points, distance_matrix, strategy):

    if len(points) < 4:
        pts = points[:]
        random.shuffle(pts)
        return pts

    if strategy == "nearest":
        return nearest_neighbor(points, distance_matrix)

    elif strategy == "random":
        pts = points[:]
        random.shuffle(pts)
        return pts

    elif strategy == "hull":
        hull = convex_hull(points)
        inner = [p for p in points if p not in hull]
        return insert_inner_points(hull, inner, distance_matrix,)

    elif strategy == "hybrid":
        r = random.random()
        if r < 0.4:
            return build_route(points, distance_matrix, "hull")
        elif r < 0.7:
            return build_route(points, distance_matrix,"nearest")
        else:
            return build_route(points, distance_matrix,"random")

    else:
        pts = points[:]
        random.shuffle(pts)
        return pts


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


def fitness_prioridade(routes):
    penalty = 0

    for route in routes:
        for pos, entrega in enumerate(route):
            prioridade = entrega["priority"]
            posicao = pos + 1

            # prioridade 1 é urgente
            urgencia = 10 - prioridade  # inverte escala

            penalty += urgencia * (posicao ** 2)

    return penalty


def fitness_distancia(routes, distance_matrix, origem_dict):
    total_dist = 0
    deposito = (origem_dict['lat'], origem_dict['lon'])

    for route in routes:
        # Veículo vazio → penaliza leve (não faz rota)
        if not route:
            total_dist += 1000
            continue

        # Depósito -> primeira entrega
        p_primeira = (route[0]['lat'], route[0]['lon'])
        total_dist += distance_matrix.get_distance(deposito, p_primeira)

        # Entre entregas
        for i in range(len(route) - 1):
            p1 = (route[i]['lat'], route[i]['lon'])
            p2 = (route[i+1]['lat'], route[i+1]['lon'])
            total_dist += distance_matrix.get_distance(p1, p2)

        # Última entrega -> Depósito
        p_ultima = (route[-1]['lat'], route[-1]['lon'])
        total_dist += distance_matrix.get_distance(p_ultima, deposito)

    return total_dist


def fitness_capacidade(routes, vehicles):
    penalty = 0

    for v_idx, route in enumerate(routes):
        v_info = vehicles[v_idx]

        peso_total = sum(d['peso'] for d in route)
        vol_total = sum(d['volume'] for d in route)

        if peso_total > v_info['capacidade_kg']:
            excesso = peso_total - v_info['capacidade_kg']
            penalty += excesso ** 2

        if vol_total > v_info['capacidade_vol']:
            excesso = vol_total - v_info['capacidade_vol']
            penalty += excesso ** 2

    return penalty


def fitness_ociosidade(routes):
    penalty = 0
    for route in routes:
        if len(route) == 0:
            penalty += 5000
    return penalty


def fitness_balanceamento(routes):
    tamanhos = [len(r) for r in routes]
    media = sum(tamanhos) / len(tamanhos)

    penalty = 0
    for t in tamanhos:
        penalty += (t - media) ** 2

    return penalty

def fitness(
    individual,
    distance_matrix,
    vehicles,
    origem_dict,
    pesos=None
):
    if pesos is None:
        pesos = {
            "prioridade": 7.0,
            "distancia": 1.0,
            "capacidade": 5.0,
            "ociosidade": 4.0,
            "balanceamento": 2.0
        }

    routes = split_routes(individual)

    f_prio = fitness_prioridade(routes)
    f_dist = fitness_distancia(routes, distance_matrix, origem_dict)
    f_cap = fitness_capacidade(routes, vehicles)
    f_idle = fitness_ociosidade(routes)
    f_bal = fitness_balanceamento(routes)

    total = (
        pesos["prioridade"] * f_prio +
        pesos["distancia"] * f_dist +
        pesos["capacidade"] * f_cap +
        pesos["ociosidade"] * f_idle +
        pesos["balanceamento"] * f_bal
    )

    return total

def roulette_selection(population, fitnesses):
    fitness_array = np.array(fitnesses, dtype=float)

    fitness_array[fitness_array <= 0] = 1e-10
    weights = 1.0 / fitness_array
    probabilities = weights / weights.sum()

    idx = np.random.choice(len(population), size=2, p=probabilities)

    return copy.deepcopy(population[idx[0]]), copy.deepcopy(population[idx[1]])


# def tournament_selection(population, fitnesses, k):
#     """
#     Seleção por torneio.
#     k = número de indivíduos competindo
#     """
#
#     # Sorteia k indivíduos únicos
#     selected_indices = random.sample(range(len(population)), k)
#
#     # Encontra o melhor (menor fitness = melhor rota)
#     best_index = selected_indices[0]
#     best_fitness = fitnesses[best_index]
#
#     for idx in selected_indices[1:]:
#         if fitnesses[idx] < best_fitness:
#             best_index = idx
#             best_fitness = fitnesses[idx]
#
#     return population[best_index]

def tournament_selection(population, fitnesses, k=3):
    def select_one():
        selected = random.sample(range(len(population)), k)
        best = min(selected, key=lambda i: fitnesses[i])
        return copy.deepcopy(population[best])

    return select_one(), select_one()

def rank_selection(population, fitnesses):
    individuals = list(zip(population, fitnesses))
    individuals.sort(key=lambda x: x[1])  # menor fitness = melhor

    sorted_population = [ind for ind, _ in individuals]

    n = len(sorted_population)
    weights = list(range(n, 0, -1))

    parents = random.choices(sorted_population, weights=weights, k=2)

    return copy.deepcopy(parents[0]), copy.deepcopy(parents[1])

def fitness_probability_selection(population, fitnesses):
    probability = 1 / np.array(fitnesses)
    parent1, parent2 = random.choices(population, weights=probability, k=2)
    return copy.deepcopy(parent1), copy.deepcopy(parent2)


def select_parents(
    population,
    fitnesses,
    method="tournament",
    tournament_k=3,
    elite_prob=0.7
):
    """
    method:
        roulette
        tournament
        rank
        fitness_probability
        mixed
    elite_prob:
        probabilidade de escolher torneio com modo misto
    """

    if method == "roulette":
        return roulette_selection(population, fitnesses)

    elif method == "tournament":
        return tournament_selection(population, fitnesses, k=tournament_k)

    elif method == "rank":
        return rank_selection(population, fitnesses)

    elif method == "fitness_probability":
        return fitness_probability_selection(population, fitnesses)

    else: # mixed
        if random.random() < elite_prob:
            return tournament_selection(population, fitnesses)
        else:
            method_random = random.choice(["roulette", "tournament", "rank"])
            return select_parents(population, fitnesses, method_random, tournament_k)


def order_crossover(parent1: List[Tuple[float, float]], parent2: List[Tuple[float, float]]) -> List[
    Tuple[float, float]]:
    """
    Perform order crossover (OX) between two parent sequences to create a child sequence.

    Parameters:
    - parent1 (List[Tuple[float, float]]): The first parent sequence.
    - parent2 (List[Tuple[float, float]]): The second parent sequence.

    Returns:
    List[Tuple[float, float]]: The child sequence resulting from the order crossover.
    """
    length = len(parent1)

    if length < 2:
        return parent1.copy()

    # Choose two random indices for the crossover
    start_index = random.randint(0, length - 1)
    end_index = random.randint(start_index + 1, length)

    # Initialize the child with a copy of the substring from parent1
    child = parent1[start_index:end_index]

    # Fill in the remaining positions with genes from parent2
    remaining_positions = [i for i in range(length) if i < start_index or i >= end_index]
    remaining_genes = [gene for gene in parent2 if gene not in child]

    for position, gene in zip(remaining_positions, remaining_genes):
        child.insert(position, gene)

    return child


def crossover_multi(parent1, parent2):
    # Crossover na Rota (Order Crossover - OX)
    child_rota = order_crossover(parent1["rota"], parent2["rota"])

    child_quebras = order_crossover(parent1["quebras"], parent2["quebras"])

    return {"rota": child_rota, "quebras": sorted(child_quebras)}


def crossover_kmeans(parent1, parent2):
    """
    Realiza o crossover em indivíduos estruturados como lista de listas (clusters).
    parent1 e parent2 são [ [rota_v1], [rota_v2], ..., [rota_vn] ]
    """
    child = []
    n_vehicles = len(parent1)

    for i in range(n_vehicles):
        child.append(order_crossover(parent1[i], parent2[i]))

    return child

# Crossover OX (Order Crossover) para estrutura de indivíduo (rota + quebras)
def crossover_ox(parent1, parent2):
    rota1 = parent1["rota"]
    rota2 = parent2["rota"]
    n = len(rota1)

    # Escolhe dois pontos de corte
    a, b = sorted(random.sample(range(n), 2))

    # Filho começa vazio
    child_rota = [None] * n

    # Copia segmento do pai 1
    child_rota[a:b] = rota1[a:b]

    # Preenche restante na ordem do pai 2
    p2_idx = 0
    for i in range(n):
        if child_rota[i] is None:
            while rota2[p2_idx] in child_rota:
                p2_idx += 1
            child_rota[i] = rota2[p2_idx]

    # Herdar delimitadores de um dos pais
    child_quebras = copy.deepcopy(random.choice([parent1["quebras"], parent2["quebras"]]))

    return {"rota": child_rota, "quebras": child_quebras}

def split_by_delimiters(individual):
    rota = individual["rota"]
    quebras = individual["quebras"]
    clusters = []
    start = 0
    for q in quebras:
        clusters.append(rota[start:q])
        start = q
    clusters.append(rota[start:])
    return clusters


def join_clusters(clusters):
    rota = []
    quebras = []
    for i, c in enumerate(clusters):
        rota.extend(c)
        if i < len(clusters) - 1:
            quebras.append(len(rota))
    return rota, quebras


# Crossover inspirado na ideia de "Cluster Inheritance" (CI)
def crossover_cluster(parent1, parent2):
    clusters1 = split_by_delimiters(parent1)
    clusters2 = split_by_delimiters(parent2)

    n = len(clusters1)

    # Seleciona veículos que virão do pai1
    selected = set(random.sample(range(n), k=n // 2))

    child_clusters = []
    used_ids = set()

    # 1️⃣ Herdar clusters do pai1
    for i in range(n):
        if i in selected:
            cluster = []
            for d in clusters1[i]:
                cluster.append(d)
                used_ids.add(d["id"])
            child_clusters.append(cluster)
        else:
            child_clusters.append([])

    # 2️⃣ Completar com entregas do pai2 mantendo ordem
    for i in range(n):
        if not child_clusters[i]:
            for d in clusters2[i]:
                if d["id"] not in used_ids:
                    child_clusters[i].append(d)
                    used_ids.add(d["id"])

    # 3️⃣ Entregas restantes (se houver)
    all_deliveries = parent1["rota"]
    for d in all_deliveries:
        if d["id"] not in used_ids:
            idx = random.randint(0, n - 1)
            child_clusters[idx].append(d)
            used_ids.add(d["id"])

    rota, quebras = join_clusters(child_clusters)
    return {"rota": rota, "quebras": quebras}

def route_distance(route, distance_matrix, origem):
    if not route:
        return 0

    dist = 0
    depo = (origem["lat"], origem["lon"])

    p1 = (route[0]["lat"], route[0]["lon"])
    dist += distance_matrix.get_distance(depo, p1)

    for i in range(len(route) - 1):
        a = (route[i]["lat"], route[i]["lon"])
        b = (route[i+1]["lat"], route[i+1]["lon"])
        dist += distance_matrix.get_distance(a, b)

    p_last = (route[-1]["lat"], route[-1]["lon"])
    dist += distance_matrix.get_distance(p_last, depo)

    return dist

# Crossover inspirado na ideia de "Best Route Inheritance" (BRI)
def crossover_bri(parent1, parent2, distance_matrix, origem_dict):
    clusters1 = split_by_delimiters(parent1)
    clusters2 = split_by_delimiters(parent2)
    n = len(clusters1)

    child_clusters = []
    used_ids = set()

    for i in range(n):
        r1 = clusters1[i]
        r2 = clusters2[i]

        d1 = route_distance(r1, distance_matrix, origem_dict)
        d2 = route_distance(r2, distance_matrix, origem_dict)

        best_route = r1 if d1 < d2 else r2

        cluster = []
        for d in best_route:
            if d["id"] not in used_ids:
                cluster.append(d)
                used_ids.add(d["id"])

        child_clusters.append(cluster)

    # Entregas faltantes
    for d in parent1["rota"]:
        if d["id"] not in used_ids:
            idx = random.randint(0, n - 1)
            child_clusters[idx].append(d)
            used_ids.add(d["id"])

    rota, quebras = join_clusters(child_clusters)
    return {"rota": rota, "quebras": quebras}

def crossover(parent1, parent2, method="ox", distance_matrix=None, origem_dict=None):
    if method == "ox":
        return crossover_ox(parent1, parent2)

    elif method == "cluster":
        return crossover_cluster(parent1, parent2)

    elif method == "bri":
        return crossover_bri(
            parent1,
            parent2,
            distance_matrix,
            origem_dict
        )

    else: # mixed
        choice = random.random()
        if choice < 0.4:
            return crossover_ox(parent1, parent2)
        elif choice < 0.75:
            return crossover_cluster(parent1, parent2)
        else:
            return crossover_bri(
                parent1,
                parent2,
                distance_matrix,
                origem_dict
            )

# Mutação de Inversão (Inversion Mutation) para estrutura de indivíduo (rota + quebras)
def mutation_inversion(individual, intensity=1):
    child = copy.deepcopy(individual)
    rota = child["rota"]
    n = len(rota)

    for _ in range(intensity):
        if n < 2:
            break
        i, j = sorted(random.sample(range(n), 2))
        rota[i:j] = reversed(rota[i:j])

    return child

# Mutação de Relocação (Relocation Mutation) para estrutura de indivíduo (rota + quebras)
def mutation_relocation(individual, intensity=1):
    child = copy.deepcopy(individual)
    rota = child["rota"]
    quebras = child["quebras"]

    def split(rota, quebras):
        clusters, start = [], 0
        for q in quebras:
            clusters.append(rota[start:q])
            start = q
        clusters.append(rota[start:])
        return clusters

    def join(clusters):
        r, q = [], []
        for i, c in enumerate(clusters):
            r.extend(c)
            if i < len(clusters) - 1:
                q.append(len(r))
        return r, q

    clusters = split(rota, quebras)

    for _ in range(intensity):
        non_empty = [i for i, c in enumerate(clusters) if c]
        if not non_empty:
            break

        v_from = random.choice(non_empty)
        idx = random.randrange(len(clusters[v_from]))
        delivery = clusters[v_from].pop(idx)

        v_to = random.randrange(len(clusters))
        pos = random.randrange(len(clusters[v_to]) + 1)
        clusters[v_to].insert(pos, delivery)

    rota, quebras = join(clusters)
    return {"rota": rota, "quebras": quebras}

# Mutação de Delimitadores (Delimiter Mutation) para estrutura de indivíduo (rota + quebras)
def mutation_delimiter(individual, intensity=1):
    child = copy.deepcopy(individual)
    n = len(child["rota"])
    k = len(child["quebras"])

    if k == 0 or n <= k:
        return child

    # intensidade controla quantas vezes redistribui
    for _ in range(intensity):
        child["quebras"] = sorted(random.sample(range(1, n), k))

    return child

def mutate(
    individual,
    method="hybrid",
    mutation_probability=0.2,
    mutation_intensity=1
):
    """
    mutation_probability → chance de mutar indivíduo
    mutation_intensity   → força da mutação
    """

    # Decide se vai mutar
    if random.random() > mutation_probability:
        return individual

    if method == "inversion":
        return mutation_inversion(individual, mutation_intensity)

    elif method == "relocation":
        return mutation_relocation(individual, mutation_intensity)

    elif method == "delimiter":
        return mutation_delimiter(individual, mutation_intensity)

    else: # hybrid
        r = random.random()

        if r < 0.4:
            return mutation_inversion(individual, mutation_intensity)

        elif r < 0.8:
            return mutation_relocation(individual, mutation_intensity)

        else:
            return mutation_delimiter(individual, mutation_intensity)


# # TODO: implement a mutation_intensity and invert pieces of code instead of just swamping two.
# def mutate(solution: List[Tuple[float, float]], mutation_probability: float) -> List[Tuple[float, float]]:
#     """
#     Mutate a solution by inverting a segment of the sequence with a given mutation probability.
#
#     Parameters:
#     - solution (List[int]): The solution sequence to be mutated.
#     - mutation_probability (float): The probability of mutation for each individual in the solution.
#
#     Returns:
#     List[int]: The mutated solution sequence.
#     """
#     mutated_solution = copy.deepcopy(solution)
#
#     # Check if mutation should occur
#     if random.random() < mutation_probability:
#
#         # Ensure there are at least two cities to perform a swap
#         if len(solution) < 2:
#             return solution
#
#         # Select a random index (excluding the last index) for swapping
#         index = random.randint(0, len(solution) - 2)
#
#         # Swap the cities at the selected index and the next index
#         mutated_solution[index], mutated_solution[index + 1] = solution[index + 1], solution[index]
#
#     return mutated_solution

def mutate_inversion(individual, mutation_prob):
    for route in individual:
        if len(route) > 2 and random.random() < mutation_prob:
            idx1, idx2 = sorted(random.sample(range(len(route)), 2))
            route[idx1:idx2] = reversed(route[idx1:idx2])
    return individual

def mutate_kmeans(individual, mutation_prob):
    mutated_individual = []
    for ind in individual:
        mutated_individual.append(mutate(ind, mutation_prob))
    return mutated_individual

def mutate_multi(individual, mutation_prob, n_deliveries):
    # Trabalhamos com cópias para evitar efeitos colaterais indesejados
    # 1. MUTAÇÃO NA ROTA (Inversão de Segmento - Muito mais poderosa que o Swap)
    if random.random() < mutation_prob:
        r = copy.deepcopy(individual["rota"])
        # Seleciona dois pontos quaisquer da rota de 60 cidades
        idx1, idx2 = sorted(random.sample(range(len(r)), 2))
        # Inverte o trecho entre os índices (muda a sequência logicamente)
        r[idx1:idx2] = reversed(r[idx1:idx2])

    # 2. MUTAÇÃO NAS QUEBRAS (Equilíbrio de Carga entre veículos)
    if random.random() < mutation_prob:
        q_idx = random.randint(0, len(individual["quebras"]) - 1)

        # Híbrido: 70% de ajuste fino (creep) e 30% de grande salto (jump)
        # O salto é o que vai tirar a sobrecarga do último veículo de uma vez só!
        if random.random() < mutation_prob:
            # Ajuste fino: move a fronteira levemente
            change = random.choice([-2, -1, 1, 2])
            new_val = individual["quebras"][q_idx] + change
        else:
            # Salto dinâmico: redefine o ponto de corte em qualquer lugar da rota
            new_val = random.randint(1, n_deliveries - 1)

        # Validação de integridade:
        # 1. Deve estar dentro do range das 60 cidades
        # 2. Não pode ser um valor que já existe (evita veículos vazios indesejados)
        if 1 <= new_val < n_deliveries and new_val not in individual["quebras"]:
            individual["quebras"][q_idx] = new_val
            # OBRIGATÓRIO: Ordenar para que o fatiamento (slicing) funcione no fitness
            individual["quebras"].sort()

    return individual


def sort_population(population: List[List[Tuple[float, float]]], fitness: List[float]) -> Tuple[
    List[List[Tuple[float, float]]], List[float]]:
    """
    Sort a population based on fitness values.

    Parameters:
    - population (List[List[Tuple[float, float]]]): The population of solutions, where each solution is represented as a list.
    - fitness (List[float]): The corresponding fitness values for each solution in the population.

    Returns:
    Tuple[List[List[Tuple[float, float]]], List[float]]: A tuple containing the sorted population and corresponding sorted fitness values.
    """
    # Combine lists into pairs
    combined_lists = list(zip(population, fitness))

    # Sort based on the values of the fitness list
    sorted_combined_lists = sorted(combined_lists, key=lambda x: x[1])

    # Separate the sorted pairs back into individual lists
    sorted_population, sorted_fitness = zip(*sorted_combined_lists)

    return sorted_population, sorted_fitness
