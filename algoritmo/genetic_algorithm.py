

import random
import math
import copy 
import csv
from typing import List, Tuple, Literal, Optional
from geopy.distance import geodesic

from distance_matrix import DistanceMatrix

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

def generate_random_population(cities_location: List[Tuple[float, float]], population_size: int) -> List[List[Tuple[float, float]]]:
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


def calculate_euclidean_distance(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """
    Calculate the Euclidean distance between two points.

    Parameters:
    - point1 (Tuple[float, float]): The coordinates of the first point.
    - point2 (Tuple[float, float]): The coordinates of the second point.

    Returns:
    float: The Euclidean distance between the two points.
    """
    return math.sqrt((point1[0] - point2[0]) ** 2 + (point1[1] - point2[1]) ** 2)


def normalize_or_clamp(value: float, min_value: float, max_value: float) -> float:
    """Normalize value from range [min_value, max_value] to [0, 1], capping value to [min_value, max_value]."""
    if min_value >= max_value:
        return 0.0  # no range, treat as best (lowest) for distance
    capped = max(min_value, min(max_value, value))
    return (capped - min_value) / (max_value - min_value)


def _positional_fitness(seq: List[int]) -> float:
    """Raw positional score: higher when high-priority (low value) items appear earlier."""
    n = len(seq)
    return sum((n - i) / v for i, v in enumerate(seq))


def get_positional_fitness_limits(priorities: List[int]) -> Tuple[float, float]:
    """Returns (min_fitness, max_fitness) for the given priority list (best=sorted, worst=reverse)."""
    best_scenario = sorted(priorities)
    worst_scenario = sorted(priorities, reverse=True)
    max_fitness = _positional_fitness(best_scenario)
    min_fitness = _positional_fitness(worst_scenario)
    return min_fitness, max_fitness


def calculate_distance(
    path: List[Tuple[float, float]],
    origin: Optional[Tuple[float, float]] = None,
    distance_matrix: Optional[DistanceMatrix] = None,
    coordinate_type: Literal["euclidean", "gps"] = "euclidean",
) -> float:
    """
    Calculate the total distance of a given path.
    If origin is provided, includes distance from origin to first stop and last stop back to origin.

    Parameters:
    - path (List[Tuple[float, float]]): A list of tuples representing the path.
    - origin (Tuple[float, float], optional): The origin point to start and end the route.
    - distance_matrix (DistanceMatrix, optional): Precomputed distance matrix. When provided, used for O(1) lookups.
    - coordinate_type (Literal['euclidean', 'gps']): Type of coordinates when distance_matrix is None.

    Returns:
    float: The total distance (pixels for euclidean, meters for gps).
    """
    distance = 0
    n = len(path)

    if distance_matrix is not None:
        if origin is not None:
            distance += distance_matrix.get_distance(origin, path[0])
            for i in range(n - 1):
                distance += distance_matrix.get_distance(path[i], path[i + 1])
            distance += distance_matrix.get_distance(path[n - 1], origin)
        else:
            for i in range(n):
                distance += distance_matrix.get_distance(path[i], path[(i + 1) % n])
        return distance

    if coordinate_type == "gps":
        distance_func = lambda p1, p2: geodesic(p1, p2).meters
    else:
        distance_func = calculate_euclidean_distance

    if origin is not None:
        distance += distance_func(origin, path[0])
        for i in range(n - 1):
            distance += distance_func(path[i], path[i + 1])
        distance += distance_func(path[n - 1], origin)
    else:
        for i in range(n):
            distance += distance_func(path[i], path[(i + 1) % n])

    return distance


def calculate_priority_fitness(
    path_priorities: List[int],
    min_priority_fitness: float,
    max_priority_fitness: float,
) -> float:
    """
    Normalized priority fitness for a path's priority order. Higher is better (ideal = 1).

    Parameters:
    - path_priorities: Priority values in route order (1=highest urgency).
    - min_priority_fitness, max_priority_fitness: Pre-calculated bounds from get_positional_fitness_limits.

    Returns:
    float: Normalized score in [0, 1].
    """
    score = _positional_fitness(path_priorities)
    return normalize_or_clamp(score, min_priority_fitness, max_priority_fitness)


def calculate_fitness(
    distance: float,
    path_priorities: List[int],
    distance_weight: float,
    priority_weight: float,
    min_distance: float,
    max_distance: float,
    min_priority_fitness: float,
    max_priority_fitness: float,
) -> float:
    """
    Combined fitness (lower is better): weighted sum of normalized distance and inverted priority score.
    """
    norm_distance = normalize_or_clamp(distance, min_distance, max_distance)
    priority_score = calculate_priority_fitness(
        path_priorities, min_priority_fitness, max_priority_fitness
    )
    return distance_weight * norm_distance + priority_weight * (1 - priority_score)


def order_crossover(parent1: List[Tuple[float, float]], parent2: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    """
    Perform order crossover (OX) between two parent sequences to create a child sequence.

    Parameters:
    - parent1 (List[Tuple[float, float]]): The first parent sequence.
    - parent2 (List[Tuple[float, float]]): The second parent sequence.

    Returns:
    List[Tuple[float, float]]: The child sequence resulting from the order crossover.
    """
    length = len(parent1)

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



# TODO: implement a mutation_intensity and invert pieces of code instead of just swamping two. 
def mutate(solution:  List[Tuple[float, float]], mutation_probability: float) ->  List[Tuple[float, float]]:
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
            parent1, parent2 = random.choices(population[:10], k=2)  # Select parents from the top 10 individuals
            
            # CROSSOVER
            child1 = order_crossover(parent1, parent2)
            
            ## MUTATION
            child1 = mutate(child1, MUTATION_PROBABILITY)
            
            new_population.append(child1)
            
    
        print('generation: ', generation)
        population = new_population
    


