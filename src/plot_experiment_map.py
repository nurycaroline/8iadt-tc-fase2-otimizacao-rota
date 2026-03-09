import json
import os

import folium
import matplotlib.pyplot as plt


def plot_experiment_map(experiment_id=None):
    """
    Gera um arquivo HTML interativo com as rotas sobrepostas a um mapa real (OpenStreetMap).
    """
    log_file = "experiments/execution_history.json"

    if not os.path.exists(log_file):
        print("[ERROR] Histórico não encontrado.")
        return

    with open(log_file, 'r', encoding='utf-8') as f:
        history = json.load(f)

    # Seleciona o experimento
    exp = next((e for e in history if e['experiment_id'] == experiment_id), history[-1])

    # 1. Criar o mapa centralizado no DEPÓSITO
    # Pegamos a primeira coordenada da primeira rota (que é o depósito)
    deposito_coords = exp['routes'][0]['points'][0]
    m = folium.Map(location=deposito_coords, zoom_start=13, tiles='OpenStreetMap')

    # Marcador do Depósito
    folium.Marker(
        deposito_coords,
        popup='DEPÓSITO',
        icon=folium.Icon(color='black', icon='home')
    ).add_to(m)

    # Cores para as rotas
    colors = ['blue', 'green', 'red', 'purple', 'orange', 'darkred', 'cadetblue', 'darkpurple']

    # 2. Desenhar as rotas no mapa
    for i, route in enumerate(exp['routes']):
        points = route['points']
        if not points or route['distance_km'] == 0: continue

        color = colors[i % len(colors)]

        # Desenha a linha da rota
        folium.PolyLine(
            points,
            color=color,
            weight=4,
            opacity=0.8,
            tooltip=f"Veículo {route['route_id']}: {route['distance_km']}km"
        ).add_to(m)

        # Adicionar marcadores numerados para cada entrega (opcional)
        for j, p in enumerate(points[1:-1]): # Pula o depósito no início e fim
             folium.CircleMarker(
                location=p,
                radius=5,
                color=color,
                fill=True,
                popup=f"Parada {j+1} - V{route['route_id']}"
            ).add_to(m)

    # 3. Salvar e abrir
    file_name = f"mapa_real_{exp['experiment_id']}.html"
    m.save(file_name)
    print(f"[SUCCESS] Mapa real gerado: {file_name}")

    # Abrir automaticamente no navegador (opcional)
    import webbrowser
    webbrowser.open('file://' + os.path.realpath(file_name))


if __name__ == "__main__":
    # Você pode passar um ID específico ou deixar vazio para ver o último
    plot_experiment_map()