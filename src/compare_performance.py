import json
import os
import matplotlib.pyplot as plt
from geopy.distance import geodesic  # Importação do Geopy


def calculate_real_distance(route_points):
    """
    Usa Geopy para calcular a distância total real de uma rota (lat, lon).
    """
    total_dist = 0.0
    for i in range(len(route_points) - 1):
        # Geopy espera (latitude, longitude)
        p1 = route_points[i]
        p2 = route_points[i + 1]
        total_dist += geodesic(p1, p2).kilometers
    return total_dist


def compare_performance():
    """
    Carrega o histórico e plota a comparação, usando Geopy para
    exibir a distância real em quilômetros no gráfico.
    """
    log_file = "experiments/execution_history.json"

    if not os.path.exists(log_file):
        print("[ERROR] Histórico não encontrado.")
        return

    with open(log_file, 'r', encoding='utf-8') as f:
        history = json.load(f)

    plt.figure(figsize=(12, 8))  # Aumentamos um pouco a altura para caber a legenda abaixo

    for experiment in history[-10:]:
        routes = experiment.get('routes', [])

        # Filtra apenas veículos com distância > 0
        active_routes = [r for r in routes if r.get('distance_km', 0) > 0]

        # Organiza a string da frota com quebras de linha a cada 4 veículos
        dist_parts = [f"V{r['route_id']}: {r['distance_km']:.1f}km" for r in active_routes]
        frota_linhas = []
        for i in range(0, len(dist_parts), 4):
            frota_linhas.append(" | ".join(dist_parts[i:i + 4]))

        frota_str = "\n".join(frota_linhas)

        label = (f"ID: {experiment['experiment_id']}\n"
                 f"Total: {experiment['summary']['total_distance']:.2f} km\n"
                 f"Frota:\n{frota_str}")

        # Plota a evolução (usando os dados de fitness_evolution do JSON)
        plt.plot(experiment['fitness_evolution'], label=label, linewidth=2)

    # --- ADICIONANDO OS NOMES DOS EIXOS ---
    plt.title("Comparação de Performance: Evolução do Algoritmo Genético", fontsize=14, pad=20)
    plt.xlabel("Geração", fontsize=12)
    plt.ylabel("Fitness (Log10 Custo)", fontsize=12)

    # --- AJUSTE DA LEGENDA ---
    # ncol=1 mantém a legenda em uma coluna, bbox_to_anchor joga para baixo do gráfico
    plt.legend(loc='upper left', bbox_to_anchor=(1.02, 1),
               fontsize='small', title="Detalhes do Experimento", frameon=True)

    plt.grid(True, linestyle='--', alpha=0.6)

    # tight_layout garante que os nomes dos eixos e a legenda não sejam cortados
    plt.tight_layout()

    print("[INFO] Exibindo gráfico com eixos nomeados e legenda lateral...")
    plt.show()


if __name__ == "__main__":
    compare_performance()