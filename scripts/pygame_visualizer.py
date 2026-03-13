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

from app.ga.deliveries import get_deliveries_from_csv
from app.ga.genetic_algorithm import (
    calculate_distance,
    calculate_fitness,
    calculate_priority_fitness,
    generate_random_population,
    get_coordinates_from_csv,
    get_positional_fitness_limits,
    mutate,
    order_crossover,
    sort_population,
)
from app.ga.distance_matrix import DistanceMatrix
from app.ga.draw_functions import (
    CHART_HEIGHT_PX,
    CHART_WIDTH_PX,
    draw_cities,
    draw_cities_with_colors,
    draw_controls_info,
    draw_paths_with_origin,
    draw_plot,
    draw_priority_bar,
    draw_shaded_paths_with_origin,
    draw_two_plots,
)

# pygame
WIDTH, HEIGHT = 1024, 800
NODE_RADIUS = 5
FPS = 30
PLOT_X_OFFSET = 450

# GA
N_CITIES = 15
POPULATION_SIZE = 180
N_GENERATIONS = None
MUTATION_PROBABILITY = 0.5
PRIORITY_WEIGHT = 0.7
DISTANCE_WEIGHT = 0.3

# Define colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
# Priority colors: high priority (low number) -> low priority (high number)
PRIORITY_HIGH_COLOR = (245, 68, 5)
PRIORITY_LOW_COLOR = (250, 211, 92)

# Initialize problem
# Using Random cities generation
# cities_locations = [(random.randint(NODE_RADIUS + PLOT_X_OFFSET, WIDTH - NODE_RADIUS), random.randint(NODE_RADIUS, HEIGHT - NODE_RADIUS))
#                     for _ in range(N_CITIES)]

csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "data.csv")
deliveries = get_deliveries_from_csv(csv_path)

# Separate origin (priority = -1), coordinates, and priorities
origin_city = deliveries[0][:2]
cities_locations = [d[:2] for d in deliveries[1:]]
priorities = [d[2] for d in deliveries[1:]]

# Pre-calculate priority fitness bounds (once, used for all generations)
min_priority_fitness, max_priority_fitness = get_positional_fitness_limits(priorities)

# Priority lookup per coordinate (for path order -> priority list)
priority_map = {coord: priority for coord, priority in zip(cities_locations, priorities)}

# Priority -> color scale: RED (higher priority, lower number) to YELLOW (lower priority, higher number)
unique_priority_levels = sorted(set(priorities))
n_levels = len(unique_priority_levels)
priority_to_color = {}
for i, p in enumerate(unique_priority_levels):
    t = i / (n_levels - 1) if n_levels > 1 else 0
    priority_to_color[p] = (
        int(PRIORITY_HIGH_COLOR[0] + (PRIORITY_LOW_COLOR[0] - PRIORITY_HIGH_COLOR[0]) * t),
        int(PRIORITY_HIGH_COLOR[1] + (PRIORITY_LOW_COLOR[1] - PRIORITY_HIGH_COLOR[1]) * t),
        int(PRIORITY_HIGH_COLOR[2] + (PRIORITY_LOW_COLOR[2] - PRIORITY_HIGH_COLOR[2]) * t),
    )
city_colors = [priority_to_color[p] for p in priorities]

# Precompute distance matrix once (avoids repeated geopy calls during evolution)
all_cities = [origin_city] + cities_locations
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
best_distance_values = []  # best route distance in meters per generation
best_priority_fitness_values = []  # best priority fitness (0-1) per generation

def process_generation():
    global population, best_fitness_values, best_distance_values, best_priority_fitness_values

    generation = next(generation_counter)

    # Calculate raw distances once for all individuals
    distances = [
        calculate_distance(individual, origin_city, distance_matrix=distance_matrix)
        for individual in population
    ]
    min_dist, max_dist = min(distances), max(distances)

    # Combined fitness using pre-calculated distances
    population_fitness = [
        calculate_fitness(
            distance=dist,
            path_priorities=[priority_map[coord] for coord in individual],
            distance_weight=DISTANCE_WEIGHT,
            priority_weight=PRIORITY_WEIGHT,
            min_distance=min_dist,
            max_distance=max_dist,
            min_priority_fitness=min_priority_fitness,
            max_priority_fitness=max_priority_fitness,
        )
        for dist, individual in zip(distances, population)
    ]

    population, population_fitness = sort_population(
        population, population_fitness)

    best_fitness = population_fitness[0]
    best_individual = population[0]

    best_fitness_values.append(best_fitness)
    best_distance_values.append(
        calculate_distance(best_individual, origin_city, distance_matrix=distance_matrix)
    )
    best_priority_fitness_values.append(
        calculate_priority_fitness(
            [priority_map[coord] for coord in best_individual],
            min_priority_fitness,
            max_priority_fitness,
        )
    )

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

    best_distance_km = [d / 1000 for d in best_distance_values]
    generations = list(range(len(best_distance_km)))
    draw_two_plots(
        screen,
        generations,
        best_distance_km,
        best_priority_fitness_values,
        x_label="Generation",
        y_label1="Distance (km)",
        y_label2="Priority fitness",
    )

    best_solution = population[0]
    draw_priority_bar(
        screen,
        best_solution,
        priority_map,
        priority_to_color,
        x=0,
        y=CHART_HEIGHT_PX,
        width=CHART_WIDTH_PX,
        bar_height=24,
    )

    draw_controls_info(screen, paused, show_second_best, y_position=CHART_HEIGHT_PX + 32)

    # Map solutions to normalized coordinates for drawing
    best_solution_normalized = [cities_locations_normalized[cities_locations.index(city)] for city in best_solution]
    second_solution_normalized = [cities_locations_normalized[cities_locations.index(city)] for city in population[1]]

    # Draw paths including origin connections
    if show_second_best:
        draw_paths_with_origin(screen, origin_city_normalized, second_solution_normalized, rgb_color=(128, 128, 128), width=1)
    # Draw best solution afterwards so it's fully visible
    draw_shaded_paths_with_origin(screen, origin_city_normalized, best_solution_normalized, start_color=(94, 255, 0), end_color=(66, 135, 245), width=3)
    
    # Draw cities by priority (RED = highest, YELLOW = lowest); origin in BLUE
    draw_cities_with_colors(screen, cities_locations_normalized, city_colors, NODE_RADIUS)
    pygame.draw.circle(screen, BLUE, origin_city_normalized, NODE_RADIUS + 2)  # Origin slightly larger

    pygame.display.flip()


# Main game loop
running = True
paused = False
show_second_best = True
should_redraw = True
while running:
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
    should_redraw = False


# TODO: save the best individual in a file if it is better than the one saved.

# exit software
pygame.quit()
sys.exit()
