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

# Configuração para rodar o Matplotlib sem interface gráfica
matplotlib.use("Agg")

# Ajuste de Path para o projeto
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ga.genetic_algorithm import get_csv_data
from app.ga.model.insumo_data import InsumoData
from app.ga.model.veiculo_data import VeiculoData
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_engine import tps_multi_generation, fitness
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
deliveries_csv = get_csv_data(csv_path)

ORIGIN_COORD = (-23.55050, -46.63331)
origem_dict = {'id': 0, 'latitude': ORIGIN_COORD[0], 'longitude': ORIGIN_COORD[1], 'prioridade': 0, 'volume_m3': 0, 'peso_gr': 0}

deliveries = [InsumoData(**origem_dict)]
id_gen = itertools.count(start=1)
for row in deliveries_csv:
    if row['cidade'].lower() != 'sao_paulo':
        continue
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
    min_lat, max_lat = min(lats), max(lats); min_lon, max_lon = min(lons), max(lons)
    avail_w, avail_h = width - x_offset - 2 * node_radius, height - 2 * node_radius
    scale = min(avail_w / (max_lon - min_lon or 1), avail_h / (max_lat - min_lat or 1))
    return {loc: (int((loc[1] - min_lon) * scale + x_offset + node_radius), int((max_lat - loc[0]) * scale + node_radius)) for loc in locations}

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
    if (size, bold) not in _font_cache: _font_cache[(size, bold)] = pygame.font.SysFont("Arial", size, bold=bold)
    return _font_cache[(size, bold)]


def draw_impact_bar(surface, x, y, w, h, metrics):
    """Desenha a barra visual de impacto das penalidades usando o dicionário de métricas."""
    total = metrics.get('total', 0)
    if total <= 1e-6: return y

    # Proporções baseadas no dicionário de métricas
    p_dist = (metrics.get('distancia_score', 0) / total)
    p_prio = (metrics.get('prioridade_penalty', 0) / total)
    p_cap = (metrics.get('capacidade_penalty', 0) / total)

    pygame.draw.rect(surface, (180, 180, 180), (x, y, w, h))

    cur_x = x
    if p_dist > 0:
        pygame.draw.rect(surface, BLUE, (cur_x, y, int(w * p_dist), h))
        cur_x += int(w * p_dist)
    if p_prio > 0:
        pygame.draw.rect(surface, (220, 50, 50), (cur_x, y, int(w * p_prio), h))
        cur_x += int(w * p_prio)
    if p_cap > 0:
        pygame.draw.rect(surface, (50, 200, 50), (cur_x, y, int(w * p_cap), h))

    legenda = f"D: {p_dist * 100:.0f}% | P: {p_prio * 100:.0f}% | C: {p_cap * 100:.0f}%"
    surface.blit(_font(10).render(legenda, True, BLACK), (x, y + h + 2))
    return y + h + 15


def draw_sidebar(surface, gen, metrics, mode, paused, gen_ms=0.0):
    """Renderiza as informações textuais na lateral esquerda."""
    pygame.draw.rect(surface, GREY_BG, (0, 0, SIDEBAR_W, HEIGHT))

    font_normal = _font(size=13)
    font_bold = _font(size=14, bold=True)
    font_small = _font(size=11)

    y = 10
    lh = 18

    def text(txt, f=font_normal, color=BLACK):
        nonlocal y
        surface.blit(f.render(txt, True, color), (15, y))
        y += lh

    text("TPS Multi-Vehicle Visualizer", _font(16, bold=True), BLUE)
    y += 5
    text(f"Generation: {gen}")
    text(f"Processing: {gen_ms:.1f} ms/gen")

    if metrics:
        y += 10
        text("DETAILED FITNESS PENALTIES:", font_bold, BLUE)

        # Busca dados do dicionário de métricas (não mais do indivíduo limpo)
        text(f"  Distance Score: {metrics.get('distancia_score', 0):.1f}")
        text(f"  Priority Penalty: {metrics.get('prioridade_penalty', 0):.1f}")

        cap_pen = metrics.get('capacidade_penalty', 0)
        cap_color = (200, 0, 0) if cap_pen > 0 else (0, 120, 0)
        text(f"  Capacity Penalty: {cap_pen:.1f}", font_normal, cap_color)

        text(f"  Idle Penalty: {metrics.get('ociosidade_penalty', 0):.1f}")
        text(f"  Balance Penalty: {metrics.get('balanceamento_penalty', 0):.1f}")

        y += 4
        text(f"  TOTAL SCORE: {metrics.get('total', 0):.2f}", font_bold, (200, 0, 0))

        y = draw_impact_bar(surface, 15, y + 5, SIDEBAR_W - 30, 12, metrics)

        y += 10
        text("VEHICLE LOGISTICS:", font_bold, BLACK)

        # Aqui usamos o raw_distance_km ou recalculamos para exibição
        # Se você salvou no metrics, use de lá. Se não, o loop abaixo calcula via matrix:
        dep_coord = (origem_dict['latitude'], origem_dict['longitude'])
        # Nota: 'population[0]' deve ser passado ou acessado para as rotas
        # Para este exemplo, assumimos que as rotas vêm do indivíduo 'best'

    y_controls = HEIGHT - 80
    y = y_controls
    text("CONTROLS:", font_bold)
    text("  P: Pause | S: Overlay | Q: Quit")
    state_color = (200, 0, 0) if paused else (0, 150, 0)
    text(f"STATUS: {'PAUSED' if paused else 'RUNNING'}", font_bold, state_color)

    return y_controls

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


def _render_fig_to_surface(fig):
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    raw_data = canvas.get_renderer().tostring_argb()
    size = canvas.get_width_height()
    surf = pygame.image.fromstring(raw_data, size, "ARGB")
    plt.close(fig)
    return surf


def draw_charts(surface, history, x_pos, y_pos, w, h):
    if not history or len(history) < 2: return
    plt.close('all')
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_facecolor('#F0F0F0')

    gens = list(range(len(history)))
    ax1.plot(gens, [p[0] for p in history], color='#0050DC', linewidth=2)
    ax1.set_ylabel("Score Dist", fontsize=8)
    ax2.plot(gens, [p[1] for p in history], color='#F54405', linewidth=2)
    ax2.set_ylabel("Pen. Prio", fontsize=8)

    plt.tight_layout()
    chart_surf = _render_fig_to_surface(fig)
    surface.blit(chart_surf, (x_pos, y_pos))

def draw_frame(surface, gen, population, metrics, mode, paused, history, gen_ms):
    surface.fill(WHITE)
    best = population[0] if population else None

    # Desenha sidebar passando as métricas separadas
    draw_sidebar(surface, gen, metrics, mode, paused, gen_ms)
    draw_charts(surface, history, 0, 580, SIDEBAR_W, 220)

    if best:
        routes = split_giant_tour(best)
        for i, r in enumerate(routes):
            color = VEHICLE_COLORS[i % len(VEHICLE_COLORS)]
            # draw_route usa a rota limpa
            pts = [coord_to_norm[(s.latitude, s.longitude)] for s in r]
            if pts:
                pygame.draw.line(surface, color, origin_norm, pts[0], 2)
                if len(pts) > 1: pygame.draw.lines(surface, color, False, pts, 2)
                pygame.draw.line(surface, color, pts[-1], origin_norm, 2)

    # Nós de entrega e depósito
    for norm, color in zip(delivery_norm, location_colors):
        pygame.draw.circle(surface, color, norm, NODE_RADIUS)
    pygame.draw.circle(surface, BLUE, origin_norm, NODE_RADIUS + 3)

    pygame.display.flip()

# ── Selection modes ──────────────────────────────────────────────────────────
MODE_SHORTEST = 0
MODE_PRIORITY = 1
MODE_BALANCED = 2
MODE_CUSTOM = 3
MODE_LABELS = {
    MODE_SHORTEST: "Shortest Distance",
    MODE_PRIORITY: "Lowest Priority Penalty",
    MODE_BALANCED: "Most Balanced",
    MODE_CUSTOM: "Custom (click)",
}

# ── Loop Principal ────────────────────────────────────────────────────────────
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("TPS Multi Visualizer")
clock = pygame.time.Clock()

print("Generating initial population...")
population = generate_initial_population_delimiter(deliveries[1:], vehicles, distance_matrix, CONFIG)

gen = 0
gen_ms = 0.0
mode = MODE_SHORTEST
paused = False      # ALTERADO: Inicia como False para rodar automaticamente
show_second = True
should_redraw = True
history_unified = []
best_metrics = {}

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT: running = False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
            paused = not paused

    step = (not paused) or pygame.key.get_pressed()[pygame.K_RIGHT]

    if step:
        t0 = time.perf_counter()

        # O Motor agora devolve a população LIMPA e o dicionário de MÉTRICAS do melhor
        population, best_metrics = tps_multi_generation(population, origin, distance_matrix, CONFIG, vehicles)

        gen_ms = (time.perf_counter() - t0) * 1000
        gen += 1

        if population and best_metrics:
            history_unified.append((
                best_metrics.get('distancia_score', 0),
                best_metrics.get('prioridade_penalty', 0)
            ))

    # Desenha o frame usando as variáveis separadas
    draw_frame(
        screen,
        gen,
        population,  # Rotas limpas
        best_metrics,  # Dados de fitness
        mode,
        paused,
        history_unified,
        gen_ms
    )

    clock.tick(FPS)

pygame.quit()