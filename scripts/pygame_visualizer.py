"""
Pygame visualizer for the TSP genetic algorithm.

Run from the project root:
    python scripts/pygame_visualizer.py
"""
import itertools
import os
import random
import sys

import numpy as np
import pygame
from pygame.locals import *

from app.ga.genetic_algorithm import (
    calculate_fitness,
    generate_random_population,
    get_coordinates_from_csv,
    mutate,
    order_crossover,
    sort_population,
)
from app.ga.distance_matrix import DistanceMatrix
from app.ga.draw_functions import (
    draw_cities,
    draw_controls_info,
    draw_paths_with_origin,
    draw_plot,
    draw_shaded_paths_with_origin,
)

# pygame
WIDTH, HEIGHT = 1024, 800
NODE_RADIUS = 5
FPS = 30
PLOT_X_OFFSET = 450

# GA
N_CITIES = 15
POPULATION_SIZE = 100
N_GENERATIONS = None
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

csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "data.csv")
all_cities = get_coordinates_from_csv(csv_path)

# Extract ORIGIN point (first city) and remove it from the list
origin_city = all_cities[0]
cities_locations = all_cities[1:]

# Precompute distance matrix once (avoids repeated geopy calls during evolution)
distance_matrix = DistanceMatrix(all_cities, coordinate_type="gps")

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

# Normalize both origin and regular cities
all_cities_normalized = normalize_coordinates(
    [origin_city] + cities_locations, WIDTH, HEIGHT, PLOT_X_OFFSET, NODE_RADIUS
)
origin_city_normalized = all_cities_normalized[0]
cities_locations_normalized = all_cities_normalized[1:]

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
population = generate_random_population(cities_locations, POPULATION_SIZE)
best_fitness_values = []
# Commented during development to save memory.. TODO: keep only the last N best solutions to use in production
# best_solutions = []

def process_generation():
    global population, best_fitness_values, best_solutions

    generation = next(generation_counter)

    population_fitness = [calculate_fitness(
        individual, origin_city, distance_matrix=distance_matrix) for individual in population]

    population, population_fitness = sort_population(
        population,  population_fitness)

    best_fitness = population_fitness[0]
    # best_solution = population[0]

    best_fitness_values.append(best_fitness)
    # best_solutions.append(best_solution)

    print(f"Generation {generation}: Best fitness = {round(best_fitness, 2)}")

    new_population = [population[0]]  # Keep the best individual: ELITISM

    while len(new_population) < POPULATION_SIZE:

        # selection
        # simple selection based on first 10 best solutions
        # parent1, parent2 = random.choices(population[:10], k=2)

        # solution based on fitness probability
        probability = 1 / np.array(population_fitness)
        parent1, parent2 = random.choices(population, weights=probability, k=2)

        child1 = order_crossover(parent1, parent2)
        # child1 = order_crossover(parent1, parent1)

        child1 = mutate(child1, MUTATION_PROBABILITY)

        new_population.append(child1)

    population = new_population


def draw_frame(show_second_best=True, paused=False):
    screen.fill(WHITE)

    distance_km = [d / 1000 for d in best_fitness_values]
    draw_plot(screen, list(range(len(best_fitness_values))),
              distance_km, y_label="Fitness - Distance (km)")
    
    draw_controls_info(screen, paused, show_second_best)

    # Map solutions to normalized coordinates for drawing
    best_solution = population[0]
    best_solution_normalized = [cities_locations_normalized[cities_locations.index(city)] for city in best_solution]
    second_solution_normalized = [cities_locations_normalized[cities_locations.index(city)] for city in population[1]]

    # Draw paths including origin connections
    if show_second_best:
        draw_paths_with_origin(screen, origin_city_normalized, second_solution_normalized, rgb_color=(128, 128, 128), width=1)
    # Draw best solution afterwards so it's fully visible
    draw_shaded_paths_with_origin(screen, origin_city_normalized, best_solution_normalized, start_color=(94, 255, 0), end_color=(66, 135, 245), width=3)
    
    # Draw cities (regular cities in RED, origin in BLUE)
    draw_cities(screen, cities_locations_normalized, RED, NODE_RADIUS)
    pygame.draw.circle(screen, BLUE, origin_city_normalized, NODE_RADIUS + 2)  # Origin slightly larger

    pygame.display.flip()


# Main game loop
running = True
paused = False
show_second_best = True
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
    
    if not paused or keys[pygame.K_RIGHT]:
        process_generation()
        draw_frame(show_second_best, paused)
    elif should_redraw:
        draw_frame(show_second_best, paused)

    clock.tick(FPS)


# TODO: save the best individual in a file if it is better than the one saved.

# exit software
pygame.quit()
sys.exit()
