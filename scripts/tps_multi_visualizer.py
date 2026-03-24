"""
Pygame visualizer for the Multi-Vehicle Route Optimizer (Delimiters Version).
"""
import itertools
import os
import sys
import time
import pygame
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg

from app.ga.tps_multi.tps_adaptative_penalty import AdaptivePenalty
from app.ga.tps_multi.tps_fitness_normalizer import FitnessNormalizer

# Configuração para rodar o Matplotlib sem interface gráfica
matplotlib.use("Agg")

# Ajuste de Path para o projeto
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ga.genetic_algorithm import get_csv_data
from app.ga.model.insumo_data import InsumoData
from app.ga.model.veiculo_data import VeiculoData
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_engine import tps_multi_generation
from app.ga.tps_multi.tps_population import generate_initial_population_delimiter
from app.ga.distance_matrix import DistanceMatrix

# ── Display constants ────────────────────────────────────────────────────────
WIDTH, HEIGHT = 1280, 860
SIDEBAR_W = 480
NODE_RADIUS = 5
FPS = 30

WHITE, BLACK, BLUE, GREY_BG = (255, 255, 255), (0, 0, 0), (0, 80, 220), (245, 245, 245)
VEHICLE_COLORS = [(30, 130, 230), (220, 60, 30), (40, 180, 80), (180, 100, 220), (230, 160, 30), (0, 180, 180), (180, 60, 130), (100, 100, 100)]
PRIORITY_HIGH_COLOR, PRIORITY_LOW_COLOR = (245, 68, 5), (250, 211, 92)

BAR_H, BAR_SPACING, BAR_BOTTOM_PAD = 14, 18, 6

# ── Carregamento de Dados ─────────────────────────────────────────────────────
csv_path_veiculos = os.path.join(os.path.dirname(__file__), "..", 'data', 'vehicles.csv')
data_veiculos = get_csv_data(csv_path_veiculos)
vehicles = [VeiculoData(id=int(row['id']), capacidade_kg=int(row['capacidade_kg']), volume_m3=float(row['volume_m3'])) for row in data_veiculos]

N_VEHICLES = len(vehicles)
MAP_HEIGHT = HEIGHT - (BAR_SPACING * N_VEHICLES + BAR_BOTTOM_PAD)

CONFIG = TPSConfig()

csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "insumos.csv")
deliveries_csv = [d for d in get_csv_data(csv_path) if d['cidade'].lower() == 'sao_paulo']

ORIGIN_COORD = (-23.5505, -46.6333)

deliveries = []
id_gen = itertools.count(start=1)
for row in deliveries_csv:
    # if row['cidade'].lower() != 'sao_paulo':
    #     continue
    deliveries.append(InsumoData(id=next(id_gen), latitude=float(row['latitude']), longitude=float(row['longitude']),
                                 prioridade=int(row['prioridade']), volume_m3=float(row['volume_m3']), peso_gr=float(row['peso_gr'])))

all_locations = [(d.latitude, d.longitude) for d in deliveries]
origin = all_locations[0]
distance_matrix = DistanceMatrix(all_locations, coordinate_type="gps")

unique_prios = sorted(set(d.prioridade for d in deliveries[1:]))
priority_to_color = {}
for i, p in enumerate(unique_prios):
    t = i / (len(unique_prios) - 1) if len(unique_prios) > 1 else 0
    priority_to_color[p] = tuple(int(PRIORITY_HIGH_COLOR[c] + (PRIORITY_LOW_COLOR[c] - PRIORITY_HIGH_COLOR[c]) * t) for c in range(3))

location_colors = [priority_to_color.get(d.prioridade, (128, 128, 128)) for d in deliveries[1:]]

# ── Funções de Apoio ─────────────────────────────────────────────────────────

def normalize_coordinates(locations, width, height, x_offset, node_radius):
    lats = [loc[0] for loc in locations]; lons = [loc[1] for loc in locations]
    min_lat, max_lat, min_lon, max_lon = min(lats), max(lats), min(lons), max(lons)
    scale = min((width - x_offset - 40) / (max_lon - min_lon or 1), (height - 40) / (max_lat - min_lat or 1))
    return {loc: (int((loc[1] - min_lon) * scale + x_offset + 20), int((max_lat - loc[0]) * scale + 20)) for loc in locations}

coord_to_norm = normalize_coordinates(all_locations, WIDTH, MAP_HEIGHT, SIDEBAR_W, NODE_RADIUS)
origin_norm = coord_to_norm[all_locations[0]]
delivery_norm = [coord_to_norm[loc] for loc in all_locations[1:]]

def split_giant_tour(ind):
    # CORREÇÃO: Acessa apenas via chaves de dicionário []
    rota = ind.get('rota', [])
    quebras = ind.get('quebras', [])
    routes, start = [], 0
    for q in sorted(quebras):
        routes.append(rota[start:q]); start = q
    routes.append(rota[start:])
    return routes

_font_cache = {}
def _font(size=13, bold=False):
    key = (size, bold)
    if key not in _font_cache: _font_cache[key] = pygame.font.SysFont("Arial", size, bold=bold)
    return _font_cache[key]

def draw_impact_bar(surface, x, y, w, h, metrics):
    """Exibe o impacto proporcional das penalidades no fitness total[cite: 52]."""
    total = metrics.get('total', 1)
    # Proporções baseadas nos pesos definidos no motor TPS
    vals = [
        (metrics.get('distancia_score', 0), BLUE),
        (metrics.get('prioridade_penalty', 0), (220, 50, 50)),
        (metrics.get('capacidade_penalty', 0), (50, 200, 50)),
        (metrics.get('ociosidade_penalty', 0), (150, 150, 150)),
        (metrics.get('balanceamento_penalty', 0), (100, 100, 255))
    ]
    cur_x = x
    for val, color in vals:
        if val > 0:
            part_w = int((val / total) * w)
            pygame.draw.rect(surface, color, (cur_x, y, part_w, h))
            cur_x += part_w
    return y + h + 20


def draw_fleet_logistics(surface, x, y, population, vehicles):
    """Lista detalhes de cada veículo: distância, volume, peso e ordem de prioridade[cite: 56, 60]."""
    if not population: return y
    best = population[0]
    rota, quebras = best.get('rota', []), sorted(best.get('quebras', []))

    routes, start = [], 0
    for q in quebras:
        routes.append(rota[start:q]);
        start = q
    routes.append(rota[start:])

    surface.blit(_font(14, True).render("FROTA EM OPERAÇÃO:", True, BLACK), (x, y))
    y += 20

    for i, route in enumerate(routes):
        if i >= len(vehicles): break
        v = vehicles[i]
        color = VEHICLE_COLORS[i % len(VEHICLE_COLORS)]

        # Cálculos de carga e prioridades
        peso_total = sum(d.peso_gr for d in route) / 1000  # converter para kg
        vol_total = sum(d.volume_m3 for d in route)
        prios = " > ".join(str(d.prioridade) for d in route)

        txt = f"V{v.id}: {peso_total:.4f}kg | {vol_total:.4f}m³ | Prio: [{prios}]"
        pygame.draw.circle(surface, color, (x + 5, y + 8), 5)
        surface.blit(_font(12).render(txt, True, BLACK), (x + 15, y))
        y += 16
    return y


def draw_sidebar(surface, gen, metrics, population, vehicles, history, gen_ms):
    pygame.draw.rect(surface, GREY_BG, (0, 0, SIDEBAR_W, HEIGHT))
    y = 20

    # Telemetria [cite: 99]
    surface.blit(_font(18, True).render("TPS Multi-Vehicle Visualizer", True, BLUE), (20, y));
    y += 30
    surface.blit(_font(14).render(f"Geração: {gen} | Proc: {gen_ms:.1f} ms/gen", True, BLACK), (20, y));
    y += 25

    if metrics:
        surface.blit(_font(14, True).render("DETAILED SCORE (TELEMETRY):", True, BLUE), (20, y));
        y += 20
        fields = [
            (f"• Distância: {metrics.get('distancia_score', 0):.1f}", BLACK),
            (f"• Prioridade: {metrics.get('prioridade_penalty', 0):.1f}", (200, 50, 50)),
            (f"• Capacidade: {metrics.get('capacidade_penalty', 0):.1f}", (0, 150, 0)),
            (f"• Ociosidade: {metrics.get('ociosidade_penalty', 0):.1f}", (100, 100, 100)),
            (f"• Balanceamento: {metrics.get('balanceamento_penalty', 0):.1f}", (50, 50, 200))
        ]
        for txt, color in fields:
            surface.blit(_font(13).render(txt, True, color), (30, y));
            y += 18

        y += 10
        surface.blit(_font(16, True).render(f"TOTAL FITNESS: {metrics.get('total', 0):.2f}", True, (180, 0, 0)),
                     (20, y));
        y += 25
        y = draw_impact_bar(surface, 20, y, SIDEBAR_W - 40, 15, metrics)
        y = draw_fleet_logistics(surface, 20, y + 10, population, vehicles)

    # Gráficos na parte inferior esquerda
    draw_charts(surface, history, 10, HEIGHT - 280, SIDEBAR_W - 20, 260)

def draw_route(surface, route, color):
    if not route: return
    pts = [coord_to_norm[(s.latitude, s.longitude)] for s in route]
    pygame.draw.line(surface, color, origin_norm, pts[0], 3)
    if len(pts) > 1: pygame.draw.lines(surface, color, False, pts, 3)
    pygame.draw.line(surface, color, pts[-1], origin_norm, 3)

def draw_priority_bar(surface, route, x, y, box_w, bar_h):
    for i, s in enumerate(route):
        color = priority_to_color.get(s.prioridade, (128, 128, 128))
        pygame.draw.rect(surface, color, (int(x + i * box_w), y, max(1, int(box_w)), bar_h))


def draw_charts(surface, history, x, y, w, h):
    """Gráficos de convergência de fitness na parte inferior esquerda[cite: 99]."""
    if len(history) < 2: return
    plt.close('all')
    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_facecolor('#F5F5F5')

    gens = range(len(history))
    # Inclui todas as métricas no gráfico conforme solicitado
    ax.plot(gens, [h[0] for h in history], color='blue', label='Distância')
    ax.plot(gens, [h[1] for h in history], color='red', label='Prioridade')
    ax.plot(gens, [h[2] for h in history], color='green', label='Capacidade')
    ax.plot(gens, [h[3] for h in history], color='orange', label='Ociosidade')
    ax.plot(gens, [h[4] for h in history], color='yellow', label='Balanceamento')


    ax.set_title("Convergência de Fitness", fontsize=10)
    ax.legend(prop={'size': 6}, loc='upper right', ncol=2)

    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    surf = pygame.image.fromstring(canvas.get_renderer().tostring_argb(), canvas.get_width_height(), "ARGB")
    surface.blit(surf, (x, y))


def draw_frame(surface, gen, population, metrics, history, gen_ms):
    surface.fill(WHITE)
    draw_sidebar(surface, gen, metrics, population, vehicles, history, gen_ms)
    # draw_charts(surface, history, 10, 480, SIDEBAR_W - 20, 250)

    # Mapa Dinâmico: Rotas coloridas
    if population:
        best = population[0]
        rota, quebras = best.get('rota', []), sorted(best.get('quebras', []))
        routes, start = [], 0
        for q in quebras:
            routes.append(rota[start:q]);
            start = q
        routes.append(rota[start:])

        for i, r in enumerate(routes):
            color = VEHICLE_COLORS[i % len(VEHICLE_COLORS)]
            pts = [coord_to_norm[(s.latitude, s.longitude)] for s in r]
            if pts:
                pygame.draw.line(surface, color, coord_to_norm[(ORIGIN_COORD[0], ORIGIN_COORD[1])],
                                 pts[0], 2)
                if len(pts) > 1: pygame.draw.lines(surface, color, False, pts, 2)
                pygame.draw.line(surface, color, pts[-1],
                                 coord_to_norm[(ORIGIN_COORD[0], ORIGIN_COORD[1])], 2)

    # Desenhar Pontos
    for d in deliveries:
        pygame.draw.circle(surface, BLACK, coord_to_norm[(d.latitude, d.longitude)], 3)
    pygame.draw.circle(surface, BLUE, coord_to_norm[(ORIGIN_COORD[0], ORIGIN_COORD[1])], 6)

    pygame.display.flip()


# ── Loop Principal ────────────────────────────────────────────────────────────
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("TPS Multi-Vehicle Visualizer")
clock = pygame.time.Clock()

print("Generating initial population...")
population = generate_initial_population_delimiter(deliveries, vehicles, distance_matrix, CONFIG)

gen, history, running = 0, [], True

normalizer = FitnessNormalizer()
penalty = AdaptivePenalty()

while running:
    gen_ms = 0
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_p: pass  # Lógica de pausa se necessário

    # Evolução contínua (removido status running da UI conforme pedido)
    t0 = time.perf_counter()
    population, best_metrics = tps_multi_generation(population, ORIGIN_COORD, distance_matrix, gen, CONFIG, vehicles,
                      normalizer, penalty)
    gen_ms = (time.perf_counter() - t0) * 1000
    gen += 1

    # Histórico para os gráficos de convergência
    history.append((
        best_metrics.get('distancia_score', 0),
        best_metrics.get('prioridade_penalty', 0),
        best_metrics.get('capacidade_penalty', 0),
        best_metrics.get('ociosidade_penalty', 0),
        best_metrics.get('balanceamento_penalty', 0)
    ))
    if len(history) > 100: history.pop(0)
    # Desenha o frame usando as variáveis separadas
    draw_frame(screen, gen, population, best_metrics, history, gen_ms)

    clock.tick(FPS)

pygame.quit()