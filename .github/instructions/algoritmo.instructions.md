---
applyTo: "algoritmo/**"
---

# Algoritmo Genético — TSP (Travelling Salesman Problem)

## Stack

- Python puro com `random`, `math`, `copy`
- Pygame para visualização (`draw_functions.py`)
- Dados de coordenadas de São Paulo em `data/data.csv`

## Estrutura

- `genetic_algorithm.py` — funções do algoritmo genético
- `draw_functions.py` — funções de visualização com Pygame
- `tsp.py` — ponto de entrada que integra o GA com a visualização
- `data/data.csv` — coordenadas dos pontos de entrega

## Funções Principais (`genetic_algorithm.py`)

- `generate_random_population(cities_location, population_size)` — gera população inicial aleatória de rotas
- `calculate_distance(point1, point2)` — distância euclidiana entre dois pontos
- `calculate_fitness(path)` — fitness de uma rota (distância total do percurso)
- `order_crossover(parent1, parent2)` — crossover OX entre dois pais
- `mutate(solution, mutation_probability)` — mutação por swap de cidades adjacentes
- `sort_population(population)` — ordena população por fitness (menor distância primeiro)

## Conceitos

- Cada **indivíduo** é uma lista de tuplas `(latitude, longitude)` representando uma rota
- **Fitness** = distância total do percurso (menor é melhor)
- **Seleção** por fitness — indivíduos com menor distância têm mais chance de reproduzir
- **Crossover OX**: seleciona segmento do parent1 e preenche o restante com genes do parent2 na ordem
- **Mutação**: swap de duas cidades adjacentes com probabilidade configurável
- **Elitismo**: melhores indivíduos passam para a próxima geração sem alteração

## Convenções

- Type hints em todas as funções com `List[Tuple[float, float]]`
- Docstrings em inglês (código legado)
- Usar `copy.deepcopy` para evitar mutação indesejada de listas
