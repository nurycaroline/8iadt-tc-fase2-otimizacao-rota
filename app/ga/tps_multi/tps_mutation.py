import random
import copy


# Mutação de Inversão (Inversion Mutation) para estrutura de indivíduo (rota + quebras)
# Inverte a ordem de um segmento da rota; eficaz para desacruzas linhas no mapa.
def mutation_inversion(individual, intensity=1):
    child = copy.deepcopy(individual)
    rota = child["rota"]
    n = len(rota)

    for _ in range(intensity):
        if n < 2:
            break
        i, j = sorted(random.sample(range(n), 2))
        rota[i:j] = list(reversed(rota[i:j]))

    return child


# Mutação de Relocação (Relocation Mutation) para estrutura de indivíduo (rota + quebras)
# Move uma entrega de um veículo para outro; ajusta o equilíbrio de carga entre rotas.
def mutation_relocation(individual, intensity=1):
    child = copy.deepcopy(individual)
    rota = child["rota"]
    quebras = child["quebras"]

    def split(rota, quebras):
        clusters, start = [], 0
        # Garante que as quebras estejam ordenadas e únicas
        for q in sorted(list(set(quebras))):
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
# Redistribui os pontos de corte da frota; rebalanceia o volume total de trabalho globalmente.
def mutation_delimiter(individual, intensity=1):
    child = copy.deepcopy(individual)
    n = len(child["rota"])
    k = len(child["quebras"])

    if k == 0 or n <= k:
        return child

    # intensidade controla quantas vezes redistribui
    for _ in range(intensity):
        # range(1, n) evita quebras na posição 0 ou n (rotas vazias)
        child["quebras"] = sorted(random.sample(range(1, n), k))

    return child


# Mutação de Troca (Swap Mutation) para estrutura de indivíduo (rota + quebras)
# Alterna a posição de duas entregas aleatórias; realiza ajustes finos de sequência na rota.
def mutation_swap(individual, intensity=1):
    child = copy.deepcopy(individual)
    rota = child["rota"]
    n = len(rota)

    for _ in range(intensity):
        if n < 2:
            break
        idx1, idx2 = random.sample(range(n), 2)
        rota[idx1], rota[idx2] = rota[idx2], rota[idx1]

    return child


# Função Mestre de Mutação com Hibridismo Determinístico
# Gerencia a diversidade genética aplicando diferentes técnicas conforme a fatia da população.
def mutate(individual, config, child_idx: int = 0):
    """Aplica mutação baseada nas fatias do TPSConfig usando o child_idx."""
    if random.random() > config.mutation_probability:
        return individual

    size = config.population_size

    # Definição das fatias baseadas nas probabilidades do config
    limit_swap = int(size * config.hybrid_mutation_swap)
    limit_inv = limit_swap + int(size * config.hybrid_mutation_inversion)
    limit_reloc = limit_inv + int(size * config.hybrid_mutation_relocation)

    # Escolha determinística da técnica
    if child_idx < limit_swap:
        return mutation_swap(individual)
    elif child_idx < limit_inv:
        return mutation_inversion(individual)
    elif child_idx < limit_reloc:
        return mutation_relocation(individual)
    else:
        return mutation_delimiter(individual)