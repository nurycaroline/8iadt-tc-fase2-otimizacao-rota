import datetime
import time

import pygame
from pygame.locals import *
import random
import itertools
import os
from genetic_algorithm import mutate, order_crossover, generate_random_population, calculate_fitness, sort_population, \
    get_coordinates_from_csv, generate_nearest_neighbour_route, generate_convex_hull_population, \
    generate_hybrid_population, roulette_selection, tournament_selection, rank_selection
from draw_functions import draw_paths, draw_plot, draw_cities, draw_shaded_paths, draw_controls_info
import sys
import numpy as np
import pygame

from save_experiment_results import save_experiment_results
from src.distance_matrix import DistanceMatrix

# Define constant values
# pygame
WIDTH, HEIGHT = 1024, 800
NODE_RADIUS = 5
FPS = 30
PLOT_X_OFFSET = 450

# GA
N_CITIES = 60
POPULATION_SIZE = 180
N_GENERATIONS = 5000
MUTATION_PROBABILITY = 0.5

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
csv_path = os.path.join(os.path.dirname(__file__), 'data', 'data.csv')
cities_locations = get_coordinates_from_csv(csv_path)

# Precompute distance matrix once (avoids repeated geopy calls during evolution)
distance_matrix = DistanceMatrix(cities_locations, coordinate_type="gps")

# Normalize coordinates once for rendering
def normalize_coordinates(cities, width, height, x_offset, node_radius):
    """
    Normalize coordinates from lat/lon space to pixel space for rendering.
    Returns normalized coordinates while preserving original coordinates for calculations.
    """
    if not cities:
        return []
    
    # Extract x (longitude) and y (latitude) values
    lons = [city[0] for city in cities]
    lats = [city[1] for city in cities]
    
    # Find min/max for normalization
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    
    # Calculate scaling factors with padding
    lon_range = max_lon - min_lon if max_lon != min_lon else 1
    lat_range = max_lat - min_lat if max_lat != min_lat else 1
    
    # Available space (with margins for node radius)
    available_width = width - x_offset - 2 * node_radius
    available_height = height - 2 * node_radius
    
    # Scale to fit available space
    scale_x = available_width / lon_range
    scale_y = available_height / lat_range
    
    # Use uniform scaling to maintain aspect ratio
    scale = min(scale_x, scale_y)
    
    # Normalize coordinates to pixel space
    normalized = []
    for lon, lat in cities:
        x = int((lon - min_lon) * scale + x_offset + node_radius)
        # Invert y-axis (screen coordinates go top-down)
        y = int((max_lat - lat) * scale + node_radius)
        normalized.append((x, y))
    
    return normalized

cities_locations_normalized = normalize_coordinates(
    cities_locations, WIDTH, HEIGHT, PLOT_X_OFFSET, NODE_RADIUS
)


# Using att48 benchmark
# WIDTH, HEIGHT = 1500, 800
# att_cities_locations = np.array(att_48_cities_locations)
# max_x = max(point[0] for point in att_cities_locations)
# max_y = max(point[1] for point in att_cities_locations)
# scale_x = (WIDTH - PLOT_X_OFFSET - NODE_RADIUS) / max_x
# scale_y = HEIGHT / max_y
# cities_locations = [(int(point[0] * scale_x + PLOT_X_OFFSET),
#                      int(point[1] * scale_y)) for point in att_cities_locations]
# target_solution = [cities_locations[i-1] for i in att_48_cities_order]
# fitness_target_solution = calculate_fitness(target_solution)
# print(f"Best Solution: {fitness_target_solution}")
# ----- Using att48 benchmark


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
population = generate_convex_hull_population(cities_locations, distance_matrix, POPULATION_SIZE)
#population = generate_hybrid_population(cities_locations, distance_matrix, POPULATION_SIZE)

best_fitness_values = []
best_solutions = []

def process_generation():
    global population, best_fitness_values, best_solutions, current_generation

    generation = next(generation_counter)

    population_fitness = [calculate_fitness(
        individual) for individual in population]

    population, population_fitness = sort_population(
        population,  population_fitness)

    best_fitness = calculate_fitness(population[0])
    best_solution = population[0]

    best_fitness_values.append(best_fitness)
    best_solutions.append(best_solution)

    print(f"Generation {generation}: Best fitness = {round(best_fitness, 2)}")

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
        # parent1 = tournament_selection(population, population_fitness, 5)
        # parent2 = tournament_selection(population, population_fitness, 5)

        # solution based on rank selection
        parent1, parent2 = rank_selection(population, population_fitness)

        # child1 = order_crossover(parent1, parent2)
        child1 = order_crossover(parent1, parent2)

        child1 = mutate(child1, MUTATION_PROBABILITY)

        new_population.append(child1)

    population = new_population


def draw_frame(show_second_best=True, paused=False):
    screen.fill(WHITE)

    draw_plot(screen, list(range(len(best_fitness_values))),
              best_fitness_values, y_label="Fitness - Distance (pxls)")
    
    draw_controls_info(screen, paused, show_second_best)

    # Map solutions to normalized coordinates for drawing
    best_solution = population[0]
    best_solution_normalized = [cities_locations_normalized[cities_locations.index(city)] for city in best_solution]
    second_solution_normalized = [cities_locations_normalized[cities_locations.index(city)] for city in population[1]]

    draw_cities(screen, cities_locations_normalized, RED, NODE_RADIUS)
    draw_shaded_paths(screen, best_solution_normalized, start_color=(94, 255, 0), end_color=(240, 247, 195), width=3)
    if show_second_best:
        draw_paths(screen, second_solution_normalized, rgb_color=(128, 128, 128), width=1)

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

    if current_generation == N_GENERATIONS:
        paused = True
        should_redraw = True
    
    if not paused or keys[pygame.K_RIGHT]:
        process_generation()
        draw_frame(show_second_best, paused)
    elif should_redraw:
        draw_frame(show_second_best, paused)

    clock.tick(FPS)

execution_time = time.time() - start_execution_time

current_config = {
    "n_cities": N_CITIES,
    "pop_size": POPULATION_SIZE,
    "mutation_prob": MUTATION_PROBABILITY
}

# Chamando o método para salvar os resultados desta execução
save_experiment_results(current_config, best_fitness_values, population[0], execution_time, "tournament_selection_5k")


# TODO: save the best individual in a file if it is better than the one saved.

# exit software
pygame.quit()
sys.exit()
