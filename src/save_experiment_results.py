import json
import os
from datetime import datetime


def save_experiment_results(config, fitness_history, routes_metadata, execution_time, experiment_id=None):
    """
    Salva os dados de execução incluindo coordenadas e métricas de cada trajeto.

    :param routes_metadata: Lista de dicionários. Exemplo esperado:
           [
             {
               "route_id": 1,
               "points": [[-23.5, -46.6], [-23.6, -46.7]], # Coordenadas (lat, lon) ou (x, y)
               "distance_km": 42.5,
               "load_percentage": 85.0,
               "stops": 12
             },
             ...
           ]
    """
    log_directory = "experiments"
    log_file = os.path.join(log_directory, "execution_history.json")

    if not os.path.exists(log_directory):
        os.makedirs(log_directory)

    if isinstance(routes_metadata, list) and len(routes_metadata) > 0:
        if isinstance(routes_metadata[0], (int, str)):
            # Se for apenas uma lista de índices, transforma em formato compatível
            routes_metadata = [{"route_id": 1, "points": routes_metadata, "distance_km": min(fitness_history)}]
    elif isinstance(routes_metadata, (int, str)):
        routes_metadata = [{"route_id": 1, "points": [routes_metadata], "distance_km": min(fitness_history)}]

    experiment_data = {
        "experiment_id": experiment_id or datetime.now().strftime("%Y%m%d_%H%M%S"),
        "timestamp": datetime.now().isoformat(),
        "execution_time_seconds": round(execution_time, 2),
        "parameters": config,
        "summary": {
            "final_fitness": min(fitness_history) if fitness_history else None,
            "generations": len(fitness_history),
            "total_routes": len(routes_metadata),
            # O .get() agora não vai falhar pois garantimos que r é um dicionário
            "total_distance": sum(r.get("distance_km", 0) for r in routes_metadata)
        },
        "fitness_evolution": fitness_history,
        "routes": routes_metadata
    }

    history = []
    if os.path.exists(log_file):
        with open(log_file, 'r', encoding='utf-8') as f:
            try:
                history = json.load(f)
            except json.JSONDecodeError:
                history = []

    history.append(experiment_data)
    with open(log_file, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=4, ensure_ascii=False)

    print(f"\n[SUCCESS] Dados de multi-rota salvos: {experiment_data['experiment_id']}")