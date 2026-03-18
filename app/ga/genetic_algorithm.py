import csv
import random
from typing import Dict, List, Tuple

from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import (
    calculate_distance,
    calculate_fitness,
    calculate_normalized_priority_fitness,
)
from app.ga.operators.crossover import order_crossover
from app.ga.operators.mutation import mutate
from app.ga.operators.selection import select_parents, select_random_top_parents
from app.ga.population import generate_random_population

default_problems = {
    5: [(733, 251), (706, 87), (546, 97), (562, 49), (576, 253)],
    10:[(470, 169), (602, 202), (754, 239), (476, 233), (468, 301), (522, 29), (597, 171), (487, 325), (746, 232), (558, 136)],
    12:[(728, 67), (560, 160), (602, 312), (712, 148), (535, 340), (720, 354), (568, 300), (629, 260), (539, 46), (634, 343), (491, 135), (768, 161)],
    15:[(512, 317), (741, 72), (552, 50), (772, 346), (637, 12), (589, 131), (732, 165), (605, 15), (730, 38), (576, 216), (589, 381), (711, 387), (563, 228), (494, 22), (787, 288)]
}

def get_coordinates_from_csv(csv_path: str) -> List[Tuple[float, float]]:
    """
    Read coordinates from a CSV file and return them as a list of tuples.
    
    Parameters:
    - csv_path (str): Path to the CSV file containing latitude and longitude columns.
    
    Returns:
    List[Tuple[float, float]]: A list of coordinate tuples (latitude, longitude).
    """
    coordinates = []
    with open(csv_path, 'r') as file:
        csv_reader = csv.DictReader(file)
        for row in csv_reader:
            lat = float(row['latitude'])
            lon = float(row['longitude'])
            coordinates.append((lat, lon))
    return coordinates

def process_generation(
    population: List[List[Tuple[float, float]]],
    origin_location: Tuple[float, float],
    distance_matrix: DistanceMatrix,
    priority_map: Dict[Tuple[float, float], int],
    min_priority_fitness: float,
    max_priority_fitness: float,
    distance_weight: float,
    priority_weight: float,
    mutation_probability: float,
    population_size: int,
    best_fitness_values: List[float],
    best_distance_values: List[float],
    best_priority_fitness_values: List[float],
) -> Tuple[
    List[List[Tuple[float, float]]],
    List[float],
    List[float],
    List[float],
]:
    """
    Run one GA generation step and update population and tracking metrics.

    This is a pure function with respect to inputs/outputs: it does not
    depend on module-level globals and returns updated population and metric
    histories instead of mutating global state.
    """
    # Calculate raw distances once for all individuals
    distances = [
        calculate_distance(individual, origin_location, distance_matrix=distance_matrix)
        for individual in population
    ]
    min_dist, max_dist = min(distances), max(distances)

    # Combined fitness using pre-calculated distances
    population_fitness = [
        calculate_fitness(
            distance=dist,
            path_priorities=[priority_map[coord] for coord in individual],
            distance_weight=distance_weight,
            priority_weight=priority_weight,
            min_distance=min_dist,
            max_distance=max_dist,
            min_priority_fitness=min_priority_fitness,
            max_priority_fitness=max_priority_fitness,
        )
        for dist, individual in zip(distances, population)
    ]

    population, population_fitness = sort_population(population, population_fitness)

    best_fitness = population_fitness[0]
    best_individual = population[0]

    best_fitness_values = [*best_fitness_values, best_fitness]
    best_distance_values = [
        *best_distance_values,
        calculate_distance(best_individual, origin_location, distance_matrix=distance_matrix),
    ]
    best_priority_fitness_values = [
        *best_priority_fitness_values,
        calculate_normalized_priority_fitness(
            [priority_map[coord] for coord in best_individual],
            min_priority_fitness,
            max_priority_fitness,
        ),
    ]

    generation = len(best_fitness_values)
    print(f"Generation {generation}: Best fitness = {round(best_fitness, 2)}")

    new_population: List[List[Tuple[float, float]]] = [population[0]]  # Keep the best individual: ELITISM

    while len(new_population) < population_size:
        parent1, parent2 = select_parents(population, population_fitness, "mixed")

        child1 = order_crossover(parent1, parent2)
        child1 = mutate(child1, mutation_probability)

        new_population.append(child1)

    return new_population, best_fitness_values, best_distance_values, best_priority_fitness_values


### demonstration: crossover test code
# Example usage:
# parent1 = [(1, 1), (2, 2), (3, 3), (4,4), (5,5), (6, 6)]
# parent2 = [(6, 6), (5, 5), (4, 4), (3, 3),  (2, 2), (1, 1)]

# # parent1 = [1, 2, 3, 4, 5, 6]
# # parent2 = [6, 5, 4, 3, 2, 1]


# child = order_crossover(parent1, parent2)
# print("Parent 1:", [0, 1, 2, 3, 4, 5, 6, 7, 8])
# print("Parent 1:", parent1)
# print("Parent 2:", parent2)
# print("Child   :", child)


# # Example usage:
# population = generate_random_population(5, 10)

# print(calculate_fitness(population[0]))


# population = [(random.randint(0, 100), random.randint(0, 100))
#           for _ in range(3)]



### Demonstration: mutation test code    
# # Example usage:
# original_solution = [(1, 1), (2, 2), (3, 3), (4, 4)]
# mutation_probability = 1

# mutated_solution = mutate(original_solution, mutation_probability)
# print("Original Solution:", original_solution)
# print("Mutated Solution:", mutated_solution)


def sort_population(population: List[List[Tuple[float, float]]], fitness: List[float]) -> Tuple[List[List[Tuple[float, float]]], List[float]]:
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


if __name__ == '__main__':
    manual_execution_warning = """
    ** WARNING **

    This entrypoint is not maintained and no longer reflects fitness priorities,
    selection methods and operators implemented for the medical supplies delivery platform.

    Change the code manually for custom experiments.
    """
    print(manual_execution_warning)

    N_CITIES = 10
    
    POPULATION_SIZE = 100
    N_GENERATIONS = 100
    MUTATION_PROBABILITY = 0.3
    cities_locations = [(random.randint(0, 100), random.randint(0, 100))
              for _ in range(N_CITIES)]
    
    # CREATE INITIAL POPULATION
    population = generate_random_population(cities_locations, POPULATION_SIZE)

    # Lists to store best fitness and generation for plotting
    best_fitness_values = []
    best_solutions = []
    
    for generation in range(N_GENERATIONS):
  
        
        population_fitness = [calculate_distance(individual) for individual in population]    
        
        population, population_fitness = sort_population(population,  population_fitness)
        
        best_fitness = calculate_distance(population[0])
        best_solution = population[0]
           
        best_fitness_values.append(best_fitness)
        best_solutions.append(best_solution)    

        print(f"Generation {generation}: Best fitness = {best_fitness}")

        new_population = [population[0]]  # Keep the best individual: ELITISM
        
        while len(new_population) < POPULATION_SIZE:
            
            # SELECTION
            parent1, parent2 = select_random_top_parents(population)  # Select parents from the top individuals
            
            # CROSSOVER
            child1 = order_crossover(parent1, parent2)
            
            ## MUTATION
            child1 = mutate(child1, MUTATION_PROBABILITY)
            
            new_population.append(child1)
            
    
        print('generation: ', generation)
        population = new_population

    print(manual_execution_warning)
