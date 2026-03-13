---
applyTo: "app/ga/**"
---

# Algoritmo Genético — TSP (Travelling Salesman Problem)

## Stack

- Python puro com `random`, `math`, `copy`
- Núcleo do algoritmo em `app/ga/`
- Visualização com Pygame via `scripts/pygame_visualizer.py`
- Dados de coordenadas dos pontos de entrega em `data/data.csv`

## Estrutura

- `app/ga/genetic_algorithm.py` — funções principais do algoritmo genético
- `app/ga/distance_matrix.py` — cálculo e cache da matriz de distâncias
- `app/ga/draw_functions.py` — funções de suporte à visualização (quando usadas)
- `data/data.csv` — coordenadas dos pontos de entrega
- `scripts/pygame_visualizer.py` — ponto de entrada para visualizar o GA em tempo real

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
