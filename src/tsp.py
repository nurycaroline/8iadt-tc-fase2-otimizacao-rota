import time

import random
import itertools
import os
import sys
import pygame

from save_experiment_results import save_experiment_results
from src.distance_matrix import DistanceMatrix
from src.draw_functions import draw_routes, draw_fitness_chart, \
    draw_metrics_panel, draw_vehicle_table
from src.genetic_algorithm import get_csv_data, fitness, sort_population, tournament_selection, crossover_multi, \
    mutate_multi, get_sub_routes

# Define constant values
# pygame
WIDTH, HEIGHT = 1024, 800
NODE_RADIUS = 5
FPS = 30
PLOT_X_OFFSET = 450

# GA
#N_CITIES = 60
#POPULATION_SIZE = 180
N_GENERATIONS = 5000
MUTATION_PROBABILITY = 0.5

# Origin (Depot) - Convertido de DMS (Graus, Minutos, Segundos) para Decimal
# Original: 23°33'01.8"S 46°37'59.9"W
# Conversão: latitude = -(23 + 33/60 + 1.8/3600) = -23.55050°
#            longitude = -(46 + 37/60 + 59.9/3600) = -46.63331°
ORIGIN = (-23.55050, -46.63331)  # (latitude, longitude)

# Transformação para o formato que o algoritmo entende (Dicionário)
origem_dict = {
    'id': 0,
    'lat': ORIGIN[0],   # Pega o primeiro valor da tupla
    'lon': ORIGIN[1],  # Pega o segundo valor da tupla
    'remedio': 'DEPOSITO',
    'peso': 0,    # Peso zero para não afetar o limite do caminhão
    'volume': 0   # Volume zero
}

# Define colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)


# Initialize problem
# Using Random cities generation
# cities_locations = [(random.randint(NODE_RADIUS + PLOT_X_OFFSET, WIDTH - NODE_RADIUS), random.randint(NODE_RADIUS, HEIGHT - NODE_RADIUS))
#                     for _ in range(N_CITIES)]


# # Using Deault Problems: 10, 12 or 15
csv_path = os.path.join(os.path.dirname(__file__), 'data', 'remedios_entrega.csv')
csv_data_remedios = get_csv_data(csv_path)

deliveries = []
for i, row in enumerate(csv_data_remedios):
    deliveries.append({
        "id": i,
        "lat": float(row["latitude"]),
        "lon": float(row["longitude"]),
        "remedio": row["remedio"],
        "priority": int(row["prioridade"]),
        "peso": float(row["peso_kg_remedio"]),
        "volume": float(row["volume_m3_remedio"])
    })

#cities_locations = get_coordinates_from_csv(csv_data_remedios)
# 1. Cria a lista começando APENAS com a origem
cities_locations = [ORIGIN]

# 2. Adiciona as entregas depois (elas ocuparão os índices de 1 a 60)
for d in deliveries:
    cities_locations.append((d["lat"], d["lon"]))

N_CITIES = len(cities_locations)
POPULATION_SIZE = N_CITIES * 3  # Heuristic: population size proportional to number of cities


csv_path_veiculos = os.path.join(os.path.dirname(__file__), 'data', 'veiculos.csv')
data_veiculos = get_csv_data(csv_path_veiculos)

vehicles = []
for row in data_veiculos:
    vehicles.append({
        "id": row["veiculo_id"],
        "capacidade_kg": float(row["capacidade_kg_veiculo"]),
        "capacidade_vol": float(row["volume_m3_veiculo"]),
        "velocidade": float(row["velocidade_media"]),
        "custo": float(row["custo_veiculo"])
    })

# Precompute distance matrix once (avoids repeated geopy calls during evolution)
distance_matrix = DistanceMatrix(cities_locations, coordinate_type="gps")


# def generate_initial_population(deliveries, vehicles, population_size):
#     """
#     Gera população inicial distribuindo TODAS as entregas entre os veículos.
#
#     Cada indivíduo é uma lista com uma rota para CADA veículo:
#     [
#         [delivery1, delivery3, delivery5, ...],  # Rota do veículo 0
#         [delivery2, delivery4, ...],              # Rota do veículo 1
#         [],                                       # Rota do veículo 2 (vazio)
#         ...
#     ]
#
#     Garantias:
#     - Cada entrega aparece EXATAMENTE UMA VEZ no indivíduo
#     - NENHUMA entrega é repetida
#     - NENHUMA entrega fica de fora
#     - O tamanho de cada indivíduo é sempre igual ao número de veículos
#
#     Args:
#         deliveries: Lista de dicionários contendo dados das entregas
#         vehicles: Lista de dicionários contendo dados dos veículos
#         population_size: Tamanho da população
#
#     Returns:
#         Lista de indivíduos (populações)
#     """
#     population = []
#     n_vehicles = len(vehicles)
#
#     for _ in range(population_size):
#         # Embaralhar as entregas para criar diversidade
#         deliveries_shuffled = deliveries.copy()
#         random.shuffle(deliveries_shuffled)
#
#         # Atribuir entregas aos veículos distribuindo uniformemente
#         vehicle_assignments = [[] for _ in vehicles]
#
#         # Distribuir TODAS as entregas aos veículos de forma round-robin
#         for i, delivery in enumerate(deliveries_shuffled):
#             # Distribuir entregas aos veículos de forma round-robin
#             vehicle_idx = i % n_vehicles
#             vehicle_assignments[vehicle_idx].append(delivery)
#
#         # Manter todos os veículos (incluindo rotas vazias) respeitando a ordem
#         individual = vehicle_assignments
#         population.append(individual)
#
#     return population

def generate_initial_population_paper(deliveries, n_vehicles, pop_size):
    population = []
    for _ in range(pop_size):
        rota = random.sample(deliveries, len(deliveries))
        # Gera (n_veiculos - 1) pontos de corte aleatórios e ordenados
        quebras = sorted(random.sample(range(1, len(deliveries)), n_vehicles - 1))
        population.append({"rota": rota, "quebras": quebras})
    return population


def generate_initial_population_smart(deliveries, vehicles, pop_size):
    population = []
    n_vehicles = len(vehicles)

    for _ in range(pop_size):
        # 1. Diversidade na ordem das entregas (mantendo prioridade como base)
        # O random.random() garante que a ordem entre itens de mesma prioridade mude sempre
        rota_sorted = sorted(deliveries, key=lambda x: (x['priority'], random.random()), reverse=True)

        baldes = [[] for _ in range(n_vehicles)]
        peso_acumulado = [0] * n_vehicles
        vol_acumulado = [0] * n_vehicles

        # 2. Distribuição Round-Robin com Início Aleatório
        for entrega in rota_sorted:
            # Sorteia qual veículo será o primeiro a "tentar" pegar esta entrega
            start_v = random.randint(0, n_vehicles - 1)
            atribuida = False

            for i in range(n_vehicles):
                # Cicla entre os veículos a partir do start_v
                v_idx = (start_v + i) % n_vehicles

                v_cap_peso = vehicles[v_idx]['capacidade_kg']
                v_cap_vol = vehicles[v_idx]['capacidade_vol']

                if (peso_acumulado[v_idx] + entrega['peso'] <= v_cap_peso and
                        vol_acumulado[v_idx] + entrega['volume'] <= v_cap_vol):
                    baldes[v_idx].append(entrega)
                    peso_acumulado[v_idx] += entrega['peso']
                    vol_acumulado[v_idx] += entrega['volume']
                    atribuida = True
                    break

            # Caso a entrega não caiba em nenhum (devido às folgas),
            # força no veículo que tiver mais espaço sobrando proporcionalmente
            if not atribuida:
                v_idx = peso_acumulado.index(min(peso_acumulado))
                baldes[v_idx].append(entrega)
                peso_acumulado[v_idx] += entrega['peso']
                vol_acumulado[v_idx] += entrega['volume']

        # 3. Transformar Baldes em Rota Única + Quebras
        nova_rota_unificada = []
        quebras = []
        for i in range(n_vehicles):
            # NOVIDADE: Embaralha as entregas DENTRO do balde do veículo
            # Isso cria caminhos diferentes para o mesmo conjunto de cidades
            random.shuffle(baldes[i])

            nova_rota_unificada.extend(baldes[i])
            if i < n_vehicles - 1:
                quebras.append(len(nova_rota_unificada))

        # 4. Ajuste final das quebras
        quebras = sorted(list(set(quebras)))
        while len(quebras) < n_vehicles - 1:
            # Se um veículo ficou vazio, insere uma quebra aleatória para não travar o GA
            quebras.append(random.randint(1, len(nova_rota_unificada) - 1))
        quebras.sort()

        population.append({"rota": nova_rota_unificada, "quebras": quebras})

    return population

prioridades = [d['priority'] for d in deliveries]
pesos = [d['peso'] for d in deliveries]
volumes = [d['volume'] for d in deliveries]
capacidade_kg = float(data_veiculos[0]['capacidade_kg_veiculo'])
capacidade_vol = float(data_veiculos[0]['volume_m3_veiculo'])

n_deliveries = len(deliveries)
n_vehicles = len(vehicles)

# Normalize coordinates once for rendering
def normalize_coordinates(cities, width, height, padding):
    lats = [city[0] for city in cities]
    lons = [city[1] for city in cities]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)

    # Espaço útil dentro do painel
    available_w = width - 2 * padding
    available_h = height - 2 * padding

    # Fator de escala mantendo a proporção (aspect ratio)
    scale = min(available_w / (max_lon - min_lon), available_h / (max_lat - min_lat))

    normalized = []
    for lat, lon in cities:
        # Cálculo relativo ao canto (0,0) do painel
        x = int((lon - min_lon) * scale + padding)
        y = int((max_lat - lat) * scale + padding)
        normalized.append((x, y))
    return normalized

# Ajuste da Normalização para o tamanho do MAP_RECT
MAP_W = int(WIDTH * 0.70)
MAP_H = int(HEIGHT * 0.65)
cities_locations_normalized = normalize_coordinates(cities_locations, MAP_W, MAP_H, 40)


# Initialize Pygame
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("TSP Solver using Pygame")
clock = pygame.time.Clock()
generation_counter = itertools.count(start=1)  # Start the counter at 1


# Create Initial Population
# TODO:- use some heuristic like Nearest Neighbour our Convex Hull to initialize

start_execution_time = time.time()

# population = generate_random_population(cities_locations, POPULATION_SIZE)
#population = generate_nearest_neighbour_route(cities_locations, distance_matrix, POPULATION_SIZE)
# population = generate_convex_hull_population(cities_locations, distance_matrix, POPULATION_SIZE)
#population = generate_hybrid_population(cities_locations, distance_matrix, POPULATION_SIZE)

population = generate_initial_population_smart(deliveries, vehicles, POPULATION_SIZE)

best_fitness_values = []
best_solutions = []

def process_generation():
    global population, best_fitness_values, best_solutions, current_generation

    generation = next(generation_counter)

    population_fitness = [fitness(
        individual, distance_matrix, vehicles, deliveries, origem_dict) for individual in population]

    population, population_fitness = sort_population(
        population,  population_fitness)

    # best_fitness = fitness(population[0], distance_matrix, vehicles, deliveries, origem_dict)
    best_solution = population_fitness[0]

    best_fitness_values.append(best_solution)
    best_solutions.append(best_solution)

    print(f"Generation {generation}: Best fitness = {round(best_solution, 2)}")

    current_generation += 1

    new_population = [population[0]]  # Keep the best individual: ELITISM

    while len(new_population) < POPULATION_SIZE:

        # selection
        # simple selection based on first 10 best solutions
        # parent1, parent2 = random.choices(population[:10], k=2)

        # solution based on fitness probability
        # probability = 1 / np.array(population_fitness)
        # parent1, parent2 = random.choices(population, weights=probability, k=2)

        # solution based on roulette selection
        # parent1 = roulette_selection(population, population_fitness)
        # parent2 = roulette_selection(population, population_fitness)


        # solution based on tournament selection
        parent1 = tournament_selection(population, population_fitness, 3)
        parent2 = tournament_selection(population, population_fitness, 3)

        # solution based on rank selection
        # parent1, parent2 = rank_selection(population, population_fitness)

        # Crossover multi-rota
        child1 = crossover_multi(parent1, parent2)

        # Mutação multi-rota
        child1 = mutate_multi(child1, MUTATION_PROBABILITY, n_deliveries)

        new_population.append(child1)

    population = new_population


def build_routes_for_drawing(sub_routes, cities_normalized):
    routes_px = []
    for route in sub_routes:
        route_px = []
        for delivery in route:
            # Pegamos o ID da entrega para buscar na lista de pontos normalizados
            d_id = delivery["id"]
            # IMPORTANTE: Se o seu DEPÓSITO tem ID 0 e as cidades 1..60,
            # certifique-se que cities_normalized[0] é o depósito.
            pos = cities_normalized[d_id]
            route_px.append((int(pos[0]), int(pos[1])))
        routes_px.append(route_px)

    return routes_px  # Retorne a lista completa


def get_current_metrics(sub_routes, distance_matrix):
    metrics = []
    for v_idx, route in enumerate(sub_routes):
        dist_v = 0
        for i in range(len(route) - 1):
            dist_v += distance_matrix.get_distance(
                (route[i]['lat'], route[i]['lon']),
                (route[i + 1]['lat'], route[i + 1]['lon'])
            )

        entregas_reais = route[1:-1]
        metrics.append({
            "id": v_idx,
            "dist": dist_v,
            "weight": sum(d['peso'] for d in entregas_reais),
            "volume": sum(d['volume'] for d in entregas_reais),
            # REMOVIDO o [:3] para pegar a lista completa
            "priority": [d['priority'] for d in entregas_reais]
        })
    return metrics

def generate_vehicle_colors(n_vehicles):
    colors = []
    for i in range(n_vehicles):
        # Distribui o matiz uniformemente
        hue = int(360 * i / n_vehicles)
        color = pygame.Color(0)
        # Saturação 100% e Brilho 100% para cores claras e vibrantes
        color.hsva = (hue, 70, 80, 100)
        colors.append((color.r, color.g, color.b))
    return colors


def draw_scene(screen, data):
    screen_width, screen_height = screen.get_size()

    # Cores de Estrutura
    WINDOW_BG = (0, 0, 0)  # Fundo da janela: PRETO
    MAP_BG = (255, 255, 255)  # Fundo do MAPA: BRANCO
    PANEL_BG = (220, 220, 220)  # Outros painéis: CINZA ESCURO
    PANEL_BORDER = (180, 180, 180)
    TEXT_DARK = (40, 40, 40)  # Texto escuro para títulos nos painéis claros
    ACCENT = (0, 255, 180)  # Verde Neon (Destaque)
    TEXT_WHITE = (230, 230, 230)  # Branco (Dados na Tabela)

    VEHICLE_COLORS = generate_vehicle_colors(len(vehicles))

    screen.fill(WINDOW_BG)

    # Layout de Painéis
    map_rect = pygame.Rect(15, 15, int(screen_width * 0.70), int(screen_height * 0.60))
    chart_rect = pygame.Rect(map_rect.right + 15, 15, screen_width - map_rect.right - 30, int(screen_height * 0.35))
    metrics_rect = pygame.Rect(chart_rect.x, chart_rect.bottom + 15, chart_rect.width,
                               map_rect.height - chart_rect.height - 15)
    table_rect = pygame.Rect(15, map_rect.bottom + 15, screen_width - 30, screen_height - map_rect.bottom - 30)

    # 1. Desenha o painel de rotas com fundo BRANCO
    pygame.draw.rect(screen, MAP_BG, map_rect, border_radius=8)

    # 2. Desenha os outros painéis com fundo CINZA ESCURO
    for r in [chart_rect, metrics_rect, table_rect]:
        pygame.draw.rect(screen, PANEL_BG, r, border_radius=8)
        pygame.draw.rect(screen, PANEL_BORDER, r, 1, border_radius=8)

    # ===== PROCESSAMENTO E DESENHO =====
    best_ind = data["population"][0]
    sub_routes = get_sub_routes(best_ind, data["origem_dict"])

    # Mapa
    all_routes_px = [[data["cities_locations_normalized"][d['id']] for d in r] for r in sub_routes]
    draw_routes(screen, map_rect, all_routes_px, VEHICLE_COLORS)

    # Gráfico
    if data["best_fitness_values"]:
        draw_fitness_chart(screen, chart_rect, data["best_fitness_values"])

    # Métricas
    metrics = {
        "Geração": len(data["best_fitness_values"]),
        "Melhor Score": f"{data['best_fitness_values'][-1]:.4f}",
        "Frota Ativa": sum(1 for r in sub_routes if len(r) > 2)
    }
    draw_metrics_panel(screen, metrics_rect, metrics)

    # Tabela
    stats = get_current_metrics(sub_routes, data["distance_matrix"])
    draw_vehicle_table(screen, table_rect, stats, VEHICLE_COLORS)

    pygame.display.flip()


# Main game loop
running = True
paused = False
show_second_best = True
current_generation = 0
while running:
    should_redraw = False
    
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_q:
                running = False
            elif event.key == pygame.K_p:
                paused = not paused
                should_redraw = True
            elif event.key == pygame.K_s:
                show_second_best = not show_second_best
                should_redraw = True

    keys = pygame.key.get_pressed()

    advance_generation = (not paused) or keys[pygame.K_RIGHT]

    if advance_generation:
        process_generation()

    # Monta os dados sempre após possível atualização
    data = {
        "population": population,
        "best_fitness_values": best_fitness_values,
        "distance_matrix": distance_matrix,
        "vehicles": vehicles,
        "cities_locations_normalized": cities_locations_normalized,
        "cities_locations": cities_locations,
        "deliveries": deliveries,
        "origem_dict": origem_dict
    }

    # Pausa automática ao terminar gerações
    if current_generation == N_GENERATIONS:
        paused = True
        should_redraw = True

    # Decide se precisa renderizar
    needs_render = advance_generation or should_redraw

    if needs_render:
        draw_scene(screen, data)

    clock.tick(FPS)

execution_time = time.time() - start_execution_time

current_config = {
    "n_cities": N_CITIES,
    "pop_size": POPULATION_SIZE,
    "n_generations": N_GENERATIONS,
    "mutation_prob": MUTATION_PROBABILITY
}

# 1. Recupera o melhor indivíduo (Dicionário com 'rota' e 'quebras')
melhor_individuo = population[0]

# 2. Usa a função get_sub_routes para separar as rotas por veículo
# Isso garante que teremos os dados de cada trajeto individualmente
sub_rotas_objetos = get_sub_routes(melhor_individuo, origem_dict)

from geopy.distance import geodesic

routes_metadata = []
for i, rota in enumerate(sub_rotas_objetos):
    coords_trajeto = [(d['lat'], d['lon']) for d in rota]

    # Cálculo via Geopy
    dist_km = 0
    for j in range(len(coords_trajeto) - 1):
        dist_km += geodesic(coords_trajeto[j], coords_trajeto[j + 1]).kilometers

    # Formata para 2 casas decimais
    dist_km = round(dist_km, 2)

    # Log no console para conferência imediata
    if dist_km > 0:
        print(f"Veículo {i + 1}: {dist_km} km")

    routes_metadata.append({
        "route_id": i + 1,
        "points": coords_trajeto,
        "distance_km": dist_km,
        "stops": len([d for d in rota if d['remedio'] != 'DEPOSITO'])
    })

# 3. Salva os resultados com a estrutura correta para multi-rota
save_experiment_results(
    current_config,
    best_fitness_values,
    routes_metadata,
    execution_time,
    "test_plot"
)

print(f"\n[FINISH] Processo concluído em {execution_time:.2f}s")


# TODO: save the best individual in a file if it is better than the one saved.

# exit software
pygame.quit()
sys.exit()
