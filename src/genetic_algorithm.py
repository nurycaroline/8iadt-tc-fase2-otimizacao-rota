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


def fitness(individual, distance_matrix, vehicles, deliveries, origem_dict):
    sub_routes = get_sub_routes(individual, origem_dict)
    total_score = 0
    contagem_entregas = []

    media_ideal = len(deliveries) / len(vehicles)

    for v_idx, route in enumerate(sub_routes):
        if len(route) <= 2:
            total_score += 15000  # Penalidade de ociosidade (ajustada)
            contagem_entregas.append(0)
            continue

        v_info = vehicles[v_idx]
        dist_veiculo = 0
        prio_penalty = 0

        entregas_reais = route[1:-1]
        n_entregas = len(entregas_reais)
        contagem_entregas.append(n_entregas)

        # 1. PRIORIDADE (Peso Posicional Quadrático)
        # Se Prio 4 estiver na posição 10, a multa é 4 * 100 * 50 = 20.000
        for i, entrega in enumerate(entregas_reais):
            posicao = i + 1
            prio_penalty += (entrega['priority'] ** 2) * (posicao ** 2) * 50

        # 2. CAPACIDADE (O Segredo: Penalidade Quadrática)
        peso_veiculo = sum(d['peso'] for d in route)
        vol_veiculo = sum(d['volume'] for d in route)
        cap_penalty = 0

        if peso_veiculo > v_info['capacidade_kg']:
            # Eleva ao quadrado para que grandes sobrecargas sejam fatais
            excesso = peso_veiculo - v_info['capacidade_kg']
            cap_penalty += (excesso ** 2) * 500

        if vol_veiculo > v_info['capacidade_vol']:
            excesso_vol = vol_veiculo - v_info['capacidade_vol']
            cap_penalty += (excesso_vol ** 2) * 5000

        # 3. DISTÂNCIA
        for i in range(len(route) - 1):
            p1 = (route[i]['lat'], route[i]['lon'])
            p2 = (route[i + 1]['lat'], route[i + 1]['lon'])
            dist_veiculo += distance_matrix.get_distance(p1, p2)

        total_score += dist_veiculo + prio_penalty + cap_penalty

    # 4. BALANCEAMENTO RIGOROSO (Evita o vício do último veículo)
    for c in contagem_entregas:
        # Penaliza o desvio da média de forma agressiva
        total_score += (abs(c - media_ideal) ** 2) * 1000

    return total_score

def roulette_selection(population, fitnesses):
    """
    Seleção por roleta (fitness proporcional).
    Quanto menor a distância, maior a chance.
    """

    fitness_array = np.array(fitnesses, dtype=float)

    # Evita divisão por zero
    fitness_array[fitness_array == 0] = 1e-10

    # Inverte porque menor distância = melhor
    weights = 1.0 / fitness_array

    # Normaliza probabilidades
    probabilities = weights / weights.sum()

    # Escolhe um indivíduo
    index = np.random.choice(len(population), p=probabilities)

    return population[index]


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
    selected = random.sample(range(len(population)), k)
    best = min(selected, key=lambda i: fitnesses[i])
    return copy.deepcopy(population[best])


def rank_selection(
        population: List[List[Tuple[float, float]]],
        fitness_values: List[float]
) -> Tuple[List[Tuple[float, float]], List[Tuple[float, float]]]:
    """
    Seleção por Ranking.

    Em vez de usar diretamente o fitness, os indivíduos são ranqueados.
    O melhor recebe maior probabilidade de seleção.
    Isso evita problemas quando os valores de fitness são muito próximos.
    """

    # Junta população + fitness
    individuals = list(zip(population, fitness_values))

    # Ordena por fitness (menor é melhor no TSP)
    individuals.sort(key=lambda x: x[1])

    # Separa apenas a população ordenada
    sorted_population = [ind for ind, fit in individuals]

    # Gera pesos baseados na posição no ranking
    # Melhor recebe peso maior
    n = len(sorted_population)
    weights = list(range(n, 0, -1))  # Ex: [n, n-1, ..., 1]

    # Seleciona dois pais proporcionalmente ao ranking
    parent1, parent2 = random.choices(sorted_population, weights=weights, k=2)

    return parent1, parent2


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

# TODO: implement a mutation_intensity and invert pieces of code instead of just swamping two.
def mutate(solution: List[Tuple[float, float]], mutation_probability: float) -> List[Tuple[float, float]]:
    """
    Mutate a solution by inverting a segment of the sequence with a given mutation probability.

    Parameters:
    - solution (List[int]): The solution sequence to be mutated.
    - mutation_probability (float): The probability of mutation for each individual in the solution.

    Returns:
    List[int]: The mutated solution sequence.
    """
    mutated_solution = copy.deepcopy(solution)

    # Check if mutation should occur    
    if random.random() < mutation_probability:

        # Ensure there are at least two cities to perform a swap
        if len(solution) < 2:
            return solution

        # Select a random index (excluding the last index) for swapping
        index = random.randint(0, len(solution) - 2)

        # Swap the cities at the selected index and the next index
        mutated_solution[index], mutated_solution[index + 1] = solution[index + 1], solution[index]

    return mutated_solution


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
