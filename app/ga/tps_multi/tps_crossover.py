import random
import copy

from app.ga.tps_multi.tps_config import TPSConfig


def split_by_delimiters(individual):
    """Separa a rota única em sub-rotas por veículo usando as quebras."""
    rota = individual["rota"]
    quebras = individual["quebras"]
    clusters = []
    start = 0
    for q in quebras:
        clusters.append(rota[start:q])
        start = q
    clusters.append(rota[start:])
    return clusters


def join_clusters(clusters):
    """Une sub-rotas em uma rota única e gera a lista de quebras."""
    rota = []
    quebras = []
    for i, c in enumerate(clusters):
        rota.extend(c)
        if i < len(clusters) - 1:
            quebras.append(len(rota))
    return rota, quebras


def route_distance(route, distance_matrix, origem):
    """
    Calcula a distância total de uma rota de um único veículo.
    Inclui: Depósito -> Primeira Entrega -> ... -> Última Entrega -> Depósito.
    """
    if not route:
        return 0

    dist = 0

    # Normalização da origem (aceita dicionário ou tupla/lista)
    if isinstance(origem, dict):
        depo = (origem['latitude'], origem['longitude'])
    else:
        depo = (origem[0], origem[1])

    # 1. Distância: Depósito até a primeira entrega
    p_first = (route[0].latitude, route[0].longitude)
    dist += distance_matrix.get_distance(depo, p_first)

    # 2. Distância entre as entregas da rota
    for i in range(len(route) - 1):
        a = (route[i].latitude, route[i].longitude)
        b = (route[i + 1].latitude, route[i + 1].longitude)
        dist += distance_matrix.get_distance(a, b)

    # 3. Distância: Última entrega de volta ao depósito
    p_last = (route[-1].latitude, route[-1].longitude)
    dist += distance_matrix.get_distance(p_last, depo)

    return dist


def crossover_ox(parent1, parent2):
    """
    Order Crossover (OX): Preserva a ordem relativa das entregas.
    Blindado contra IndexError.
    """
    r1, r2 = parent1["rota"], parent2["rota"]
    n = len(r1)

    # Se a rota for muito pequena, apenas retorna uma cópia
    if n < 2:
        return copy.deepcopy(parent1)

    # 1. Escolha dos pontos de corte
    a, b = sorted(random.sample(range(n), 2))

    # 2. Inicialização do filho
    child_rota = [None] * n

    # 3. Copia o segmento central do Pai 1
    child_rota[a:b] = r1[a:b]

    # 4. Criamos um set de IDs do segmento copiado para busca O(1)
    segment_ids = {d.id for d in child_rota[a:b] if d is not None}

    # 5. Preenchimento circular/restante vindo do Pai 2
    # p2_idx percorre o pai 2, c_idx percorre as posições vazias do filho
    p2_idx = 0
    for c_idx in range(n):
        if child_rota[c_idx] is None:
            # Enquanto o item do pai 2 já existir no filho, pula para o próximo
            # Adicionamos a trava 'p2_idx < n' por segurança extrema
            while p2_idx < n and r2[p2_idx].id in segment_ids:
                p2_idx += 1

            # Se ainda houver itens no pai 2, preenche
            if p2_idx < n:
                child_rota[c_idx] = r2[p2_idx]
                p2_idx += 1

    # 6. Fallback: Se sobrar algum None (casos raros de dados inconsistentes)
    if None in child_rota:
        used_ids = {d.id for d in child_rota if d is not None}
        missing = [d for d in r1 if d.id not in used_ids]
        for i in range(n):
            if child_rota[i] is None and missing:
                child_rota[i] = missing.pop(0)

    # Herança aleatória das quebras (delimitadores de veículos)
    child_quebras = copy.deepcopy(random.choice([parent1["quebras"], parent2["quebras"]]))

    return {"rota": child_rota, "quebras": child_quebras}


def crossover_cluster(parent1, parent2):
    """Cluster Inheritance (CI): Herda veículos inteiros de um dos pais."""
    c1 = split_by_delimiters(parent1)
    c2 = split_by_delimiters(parent2)

    # Garantimos que usamos o número de veículos correto (mínimo entre os dois para não estourar)
    n = min(len(c1), len(c2))

    selected_indices = set(random.sample(range(n), k=n // 2))
    child_clusters = [[] for _ in range(n)]
    used_ids = set()

    # Fase 1: Copiar clusters selecionados do pai 1
    for i in selected_indices:
        for d in c1[i]:
            child_clusters[i].append(d)
            used_ids.add(d.id)

    # Fase 2: Completar com o pai 2 respeitando os veículos
    # Agora com trava de segurança para o índice i
    for i in range(n):
        if not child_clusters[i]:
            # Verifica se o cluster existe no pai 2
            for d in c2[i]:
                if d.id not in used_ids:
                    child_clusters[i].append(d)
                    used_ids.add(d.id)

    # Fase 3: Limpeza (Entregas órfãs que ficaram de fora devido a duplicatas ou diferenças)
    all_d = parent1["rota"]
    for d in all_d:
        if d.id not in used_ids:
            # Insere no veículo que tiver menos paradas para balancear
            idx = min(range(n), key=lambda x: len(child_clusters[x]))
            child_clusters[idx].append(d)
            used_ids.add(d.id)

    rota, quebras = join_clusters(child_clusters)
    return {"rota": rota, "quebras": quebras}


def crossover_bri(parent1, parent2, distance_matrix, origem):
    """Best Route Inheritance (BRI): Herda a melhor rota de cada veículo."""
    c1 = split_by_delimiters(parent1)
    c2 = split_by_delimiters(parent2)

    n = min(len(c1), len(c2))

    child_clusters = [[] for _ in range(n)]
    used_ids = set()

    for i in range(n):
        r1 = c1[i]
        r2 = c2[i]

        # Medimos a distância de cada sub-rota para decidir a melhor
        d1 = route_distance(r1, distance_matrix, origem)
        d2 = route_distance(r2, distance_matrix, origem)

        best_route = r1 if d1 < d2 else r2

        # Adiciona apenas as entregas que ainda não foram usadas
        for d in best_route:
            if d.id not in used_ids:
                child_clusters[i].append(d)
                used_ids.add(d.id)

    # Preenchimento de entregas faltantes (limpeza)
    # Garante que o filho tenha EXATAMENTE as mesmas entregas do pai
    all_deliveries = parent1["rota"]
    for d in all_deliveries:
        if d.id not in used_ids:
            # Insere no veículo com menos paradas para manter o equilíbrio
            idx = min(range(n), key=lambda x: len(child_clusters[x]))
            child_clusters[idx].append(d)
            used_ids.add(d.id)

    rota, quebras = join_clusters(child_clusters)
    return {"rota": rota, "quebras": quebras}


def crossover(parent1, parent2, distance_matrix, origem, config: TPSConfig, child_idx: int = 0):
    """
    Ponto de entrada que decide o método baseado no TPSConfig.
    O hibridismo é determinístico baseado no índice do filho (child_idx).
    """
    method = config.crossover_method
    size = config.population_size

    if method == "hybrid":
        # Calculamos os limites das fatias baseados no tamanho da população
        limit_ox = int(size * config.hybrid_ox_prob)
        limit_cluster = limit_ox + int(size * config.hybrid_cluster_prob)

        # Distribuição por fatias fixas
        if child_idx < limit_ox:
            return crossover_ox(parent1, parent2)
        elif child_idx < limit_cluster:
            return crossover_cluster(parent1, parent2)
        else:
            return crossover_bri(parent1, parent2, distance_matrix, origem)

    # Casos de método único
    if method == "ox":
        return crossover_ox(parent1, parent2)
    elif method == "cluster":
        return crossover_cluster(parent1, parent2)
    elif method == "bri":
        return crossover_bri(parent1, parent2, distance_matrix, origem)

    return crossover_ox(parent1, parent2)  # Fallback