"""
Pygame visualizer for the NSGA-II multi-vehicle route optimizer.

Run from the project root:
    PYTHONPATH=. python scripts/nsga2_visualizer.py

Controls:
    P          - Pause / Resume
    RIGHT      - Step one generation (when paused)
    1          - Show individual with shortest distance
    2          - Show individual with smallest priority penalty
    3          - Show most balanced individual (see app.ga.nsga2.balance_metrics)
    S          - Toggle second-best overlay
    Q / ESC    - Quit
"""

import csv
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pygame
import matplotlib
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg

matplotlib.use("Agg")

from app.ga.distance_matrix import DistanceMatrix
from app.ga.individual import Stop
from app.ga.model.veiculo_data import VeiculoData
from app.ga.nsga2.balance_metrics import pick_most_balanced_individual
from app.ga.nsga2.config import NSGA2Config
from app.ga.nsga2.engine import evaluate, nsga2_generation
from app.ga.nsga2.individual import Individual
from app.ga.nsga2.population import generate_hybrid
from app.ga.nsga2.sorting import fast_non_dominated_sort

# ── Display constants ────────────────────────────────────────────────────────
WIDTH, HEIGHT = 1280, 860
SIDEBAR_W = 480
NODE_RADIUS = 5
FPS = 30

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BLUE = (0, 80, 220)
GREY_BG = (245, 245, 245)

VEHICLE_COLORS = [
    (30, 130, 230),
    (220, 60, 30),
    (40, 180, 80),
    (180, 100, 220),
    (230, 160, 30),
    (0, 180, 180),
    (180, 60, 130),
    (100, 100, 100),
]

PRIORITY_HIGH_COLOR = (245, 68, 5)
PRIORITY_LOW_COLOR = (250, 211, 92)

BAR_H = 14
BAR_SPACING = 18
BAR_BOTTOM_PAD = 6

# ── GA parameters ────────────────────────────────────────────────────────────
ORIGIN_CITY = "florianopolis"
ORIGIN_COORD = (-27.6002, -48.5430) # Florianópolis
# ORIGIN_COORD = None # None to use the first row of the CSV
N_VEHICLES = 6
BAR_AREA_H = BAR_SPACING * N_VEHICLES + BAR_BOTTOM_PAD
MAP_HEIGHT = HEIGHT - BAR_AREA_H
CONFIG = NSGA2Config(
    population_size=200,
    n_generations=999_999,
    mutation_probability=0.35,
    two_opt_enabled=False,
    two_opt_cadence=5,
    two_opt_n_individuals=5,
    population_strategy="hybrid",
)

# ── Load data ────────────────────────────────────────────────────────────────
csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "insumos.csv")
with open(csv_path, newline="") as f:
    rows = [r for r in csv.DictReader(f) if r.get("cidade", "").strip().lower() == ORIGIN_CITY]

origin = ORIGIN_COORD
all_locations = [(float(r["latitude"]), float(r["longitude"])) for r in rows]
if origin is not None:
    all_locations.insert(0, origin)
    delivery_locations = all_locations
else:
    origin = all_locations[0]
    delivery_locations = all_locations[1:]

priorities = [int(r["prioridade"]) for r in rows[1:]]

stops = [
    Stop(
        id=idx,
        coord=coord,
        priority=prio,
        peso_gr=float(rows[idx + 1].get("peso_gr") or 0),
        volume_m3=float(rows[idx + 1].get("volume_m3") or 0),
    )
    for idx, (coord, prio) in enumerate(zip(delivery_locations, priorities))
]

vehicles_csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "vehicles.csv")
with open(vehicles_csv_path, newline="") as f:
    veiculos: list[VeiculoData] = [
        VeiculoData(id=int(r["id"]), capacidade_kg=float(r["capacidade_kg"]), volume_m3=float(r["volume_m3"]))
        for r in csv.DictReader(f)
    ]
veiculos = veiculos[:N_VEHICLES]

distance_matrix = DistanceMatrix(all_locations, coordinate_type="gps")

# Priority color scale
unique_prios = sorted(set(priorities))
n_levels = len(unique_prios)
priority_to_color: dict[int, tuple[int, ...]] = {}
for i, p in enumerate(unique_prios):
    t = i / (n_levels - 1) if n_levels > 1 else 0
    priority_to_color[p] = tuple(
        int(PRIORITY_HIGH_COLOR[c] + (PRIORITY_LOW_COLOR[c] - PRIORITY_HIGH_COLOR[c]) * t)
        for c in range(3)
    )
location_colors = [priority_to_color[p] for p in priorities]


# ── Coordinate normalization ─────────────────────────────────────────────────
def normalize_coordinates(locations, width, height, x_offset, node_radius):
    if not locations:
        return []
    # Tuples are (latitude, longitude) from CSV.
    lats = [loc[0] for loc in locations]
    lons = [loc[1] for loc in locations]
    min_lon, max_lon = min(lons), max(lons)
    min_lat, max_lat = min(lats), max(lats)
    lon_span = max_lon - min_lon or 1
    lat_span = max_lat - min_lat or 1
    avail_w = width - x_offset - 2 * node_radius
    avail_h = height - 2 * node_radius
    # Uniform scale for both axes preserves the lon/lat degree ratio on screen.
    # Longest span (max(lon_span, lat_span)) is not stretched to fill the
    # viewport alone: min() caps scale so the bbox fits; extra space is padded.
    scale = min(avail_w / lon_span, avail_h / lat_span)
    used_w = lon_span * scale
    used_h = lat_span * scale
    pad_x = (avail_w - used_w) / 2
    pad_y = (avail_h - used_h) / 2
    base_x = x_offset + node_radius + pad_x
    base_y = node_radius + pad_y
    return [
        (
            int((lon - min_lon) * scale + base_x),
            int((max_lat - lat) * scale + base_y),
        )
        for lat, lon in locations
    ]


all_norm = normalize_coordinates(
    [origin] + delivery_locations, WIDTH, MAP_HEIGHT, SIDEBAR_W, NODE_RADIUS
)
origin_norm = all_norm[0]
delivery_norm = all_norm[1:]
coord_to_norm = dict(zip(delivery_locations, delivery_norm))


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


def pick_individual(front: list[Individual], mode: int) -> Individual | None:
    if not front:
        return None
    if mode == MODE_SHORTEST:
        return min(front, key=lambda ind: ind.total_distance)
    if mode == MODE_PRIORITY:
        return min(front, key=lambda ind: ind.total_priority_penalty)
    if mode == MODE_BALANCED or mode == MODE_CUSTOM:
        # Same rule as default ``objetivo_destaque`` / ``NSGA2Config.balance_metric``.
        # MODE_CUSTOM hits this path only when no click selection yet (see draw_frame).
        return pick_most_balanced_individual(front, metric="l2_normalized")
    return None


# ── Drawing helpers ──────────────────────────────────────────────────────────
def draw_route(surface, route_stops, color, width=2):
    if not route_stops:
        return
    pts = [coord_to_norm[s.coord] for s in route_stops]
    pygame.draw.line(surface, color, origin_norm, pts[0], width)
    for i in range(len(pts) - 1):
        pygame.draw.line(surface, color, pts[i], pts[i + 1], width)
    pygame.draw.line(surface, color, pts[-1], origin_norm, width)


def _render_fig_to_surface(fig):
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    raw = canvas.get_renderer().tostring_argb()
    size = canvas.get_width_height()
    surf = pygame.image.fromstring(raw, size, "ARGB")
    plt.close(fig)
    return surf


def draw_charts(surface, history, front_0, population, x_pos, y_pos, w, h, selected_ind=None):
    """Draw charts and return scatter hit-test info: (px_rect, xlim, ylim) or None."""
    has_history = len(history) >= 2
    has_pop = len(population) >= 1
    if not has_history and not has_pop:
        return None

    n_plots = (2 if has_history else 0) + (1 if has_pop else 0)
    fig, axes = plt.subplots(n_plots, 1, figsize=(w / 100, h / 100), dpi=100)
    if n_plots == 1:
        axes = [axes]

    idx = 0
    if has_history:
        gens = list(range(len(history)))
        axes[idx].plot(gens, [d for d, _ in history], linewidth=1)
        axes[idx].set_ylabel("Distance (km)")
        axes[idx].set_xlabel("Generation")
        idx += 1
        axes[idx].plot(gens, [p for _, p in history], linewidth=1, color="tab:orange")
        axes[idx].set_ylabel("Priority Penalty")
        axes[idx].set_xlabel("Generation")
        idx += 1

    scatter_info = None
    if has_pop:
        ax_s = axes[idx]
        front_set = set(id(ind) for ind in front_0)
        rest = [ind for ind in population if id(ind) not in front_set]
        if rest:
            ax_s.scatter(
                [ind.total_distance / 1000 for ind in rest],
                [ind.total_priority_penalty for ind in rest],
                s=8, alpha=0.35, color="#cccccc", edgecolors="none", zorder=1,
            )
        if front_0:
            ax_s.scatter(
                [ind.total_distance / 1000 for ind in front_0],
                [ind.total_priority_penalty for ind in front_0],
                s=12, alpha=0.7, edgecolors="none", zorder=2,
            )
        if selected_ind is not None:
            ax_s.scatter(
                [selected_ind.total_distance / 1000],
                [selected_ind.total_priority_penalty],
                s=60, marker="x", color="red", linewidths=2, zorder=5,
            )
        ax_s.set_xlabel("Distance (km)")
        ax_s.set_ylabel("Priority Penalty")
        ax_s.set_title("Pareto Front", fontsize=9)

    plt.tight_layout()

    if has_pop:
        fig.canvas.draw()
        bbox = ax_s.get_position()
        fig_w, fig_h = fig.get_size_inches() * fig.dpi
        px_left = int(bbox.x0 * fig_w)
        px_right = int(bbox.x1 * fig_w)
        px_top = int((1 - bbox.y1) * fig_h)
        px_bottom = int((1 - bbox.y0) * fig_h)
        scatter_info = (
            pygame.Rect(x_pos + px_left, y_pos + px_top, px_right - px_left, px_bottom - px_top),
            ax_s.get_xlim(),
            ax_s.get_ylim(),
        )

    surf = _render_fig_to_surface(fig)
    surface.blit(surf, (x_pos, y_pos))
    return scatter_info


_font_cache: dict[tuple[str, int, bool], pygame.font.Font] = {}


def _font(name="Arial", size=13, bold=False) -> pygame.font.Font:
    key = (name, size, bold)
    if key not in _font_cache:
        _font_cache[key] = pygame.font.SysFont(name, size, bold=bold)
    return _font_cache[key]


def draw_sidebar(surface, gen, front_size, selected, mode, paused, show_second, gen_ms=0.0):
    pygame.draw.rect(surface, GREY_BG, (0, 0, SIDEBAR_W, HEIGHT))
    font = _font(size=13)
    bold = _font(size=14, bold=True)
    y = 10
    lh = 18

    def text(txt, f=font, color=BLACK):
        nonlocal y
        surface.blit(f.render(txt, True, color), (10, y))
        y += lh

    text("NSGA-II Multi-Vehicle Visualizer", bold)
    y += 4
    text(f"Generation: {gen}")
    text(f"Pareto front size: {front_size}")
    text(f"Vehicles: {N_VEHICLES}  |  Stops: {len(stops)}")
    text(f"Gen time: {gen_ms:.0f} ms")
    y += 6
    text(f"Viewing: {MODE_LABELS[mode]}", bold, BLUE)
    if selected:
        text(f"  Distance: {selected.total_distance / 1000:.2f} km")
        text(f"  Priority penalty: {selected.total_priority_penalty:.1f}")
        routes = selected.decode_routes()
        for i, route in enumerate(routes):
            c = VEHICLE_COLORS[i % len(VEHICLE_COLORS)]
            v = veiculos[i] if i < len(veiculos) else None

            used_kg = sum(s.peso_gr for s in route) / 1000.0
            used_vol = sum(s.volume_m3 for s in route)

            base_label = f"  V{i + 1}: {len(route)} stops"

            # Render base label
            surface.blit(font.render(base_label, True, c), (10, y))
            x_cursor = 10 + font.size(base_label)[0] + 4

            if v is not None:
                kg_over = used_kg > v.capacidade_kg
                vol_over = used_vol > v.volume_m3

                kg_str = f"({used_kg:.2f}kg/{v.capacidade_kg:.0f}kg)"
                vol_str = f"({used_vol:.3f}m\u00b3/{v.volume_m3:.2f}m\u00b3)"

                kg_font = _font(size=13, bold=kg_over)
                vol_font = _font(size=13, bold=vol_over)
                kg_color = (200, 0, 0) if kg_over else BLACK
                vol_color = (200, 0, 0) if vol_over else BLACK

                surface.blit(kg_font.render(kg_str, True, kg_color), (x_cursor, y))
                x_cursor += kg_font.size(kg_str)[0] + 4
                surface.blit(vol_font.render(vol_str, True, vol_color), (x_cursor, y))

            y += lh
    y += 8
    text("Controls:", bold)
    text("  P  \u2014 Pause / Resume")
    text("  \u2192  \u2014 Step (when paused)")
    text("  1  \u2014 Shortest distance")
    text("  2  \u2014 Lowest priority penalty")
    text("  3  \u2014 Most balanced")
    text("  S  \u2014 Toggle second best")
    text("  Q  \u2014 Quit")
    y += 6
    state_color = (200, 0, 0) if paused else (0, 150, 0)
    text(f"State: {'PAUSED' if paused else 'RUNNING'}", color=state_color)
    text(f"Second best: {'ON' if show_second else 'OFF'}")

    return y + 8


def draw_priority_bar(surface, route_stops, x, y, box_w, bar_h):
    """Draw one priority bar where each stop gets a fixed-width box."""
    for i, s in enumerate(route_stops):
        rgb = priority_to_color.get(s.priority, (128, 128, 128))
        left = int(x + i * box_w)
        right = int(x + (i + 1) * box_w)
        pygame.draw.rect(surface, rgb, (left, y, right - left, bar_h))


def draw_frame(surface, gen, population, mode, paused, show_second, history, gen_ms=0.0, custom_individual=None):
    fronts = fast_non_dominated_sort(population)
    front_0 = fronts[0] if fronts else []

    if mode == MODE_CUSTOM and custom_individual is not None:
        best = custom_individual
    else:
        best = pick_individual(front_0, mode)

    surface.fill(WHITE)
    chart_y = draw_sidebar(surface, gen, len(front_0), best, mode, paused, show_second, gen_ms)
    scatter_info = draw_charts(surface, history, front_0, population, 0, chart_y, SIDEBAR_W, HEIGHT - chart_y, selected_ind=best)

    if best:
        routes = best.decode_routes()

        if show_second:
            others = [ind for ind in front_0 if ind is not best]
            if others:
                second = pick_individual(others, mode)
                if second:
                    for i, route in enumerate(second.decode_routes()):
                        c = tuple(min(200, v + 100) for v in VEHICLE_COLORS[i % len(VEHICLE_COLORS)])
                        draw_route(surface, route, c, width=1)

        for i, route in enumerate(routes):
            draw_route(surface, route, VEHICLE_COLORS[i % len(VEHICLE_COLORS)], width=3)

        bar_x = SIDEBAR_W + 10
        max_avail_w = WIDTH - bar_x - 40
        max_stops = max((len(r) for r in routes), default=1)
        box_w = max_avail_w / max_stops if max_stops else 1
        bar_y_start = MAP_HEIGHT
        small_font = _font(size=10)
        for i, route in enumerate(routes):
            y = bar_y_start + i * BAR_SPACING
            draw_priority_bar(surface, route, bar_x, y, box_w, BAR_H)
            lbl_x = int(bar_x + len(route) * box_w) + 4
            lbl = small_font.render(f"V{i + 1}", True, VEHICLE_COLORS[i % len(VEHICLE_COLORS)])
            surface.blit(lbl, (lbl_x, y))

    for norm, color in zip(delivery_norm, location_colors):
        pygame.draw.circle(surface, color, norm, NODE_RADIUS)
    pygame.draw.circle(surface, BLUE, origin_norm, NODE_RADIUS + 3)

    pygame.display.flip()
    return best, front_0, scatter_info


# ── Initialize ───────────────────────────────────────────────────────────────
pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("NSGA-II VRP Visualizer")
clock = pygame.time.Clock()

print("Generating initial population\u2026")
population = generate_hybrid(stops, N_VEHICLES, distance_matrix, CONFIG.population_size)
for ind in population:
    evaluate(ind, origin, distance_matrix, veiculos, CONFIG)
print("Done. Press P to start.")

gen = 0
gen_ms = 0.0
mode = MODE_SHORTEST
paused = True
show_second = True
should_redraw = True
custom_individual: Individual | None = None
last_front_0: list[Individual] = []
last_scatter_info = None
histories: dict[int, list[tuple[float, float]]] = {
    MODE_SHORTEST: [],
    MODE_PRIORITY: [],
    MODE_BALANCED: [],
}

# ── Main loop ────────────────────────────────────────────────────────────────
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_q, pygame.K_ESCAPE):
                running = False
            elif event.key == pygame.K_p:
                paused = not paused
                should_redraw = True
            elif event.key == pygame.K_s:
                show_second = not show_second
                should_redraw = True
            elif event.key == pygame.K_1:
                mode = MODE_SHORTEST
                custom_individual = None
                should_redraw = True
            elif event.key == pygame.K_2:
                mode = MODE_PRIORITY
                custom_individual = None
                should_redraw = True
            elif event.key == pygame.K_3:
                mode = MODE_BALANCED
                custom_individual = None
                should_redraw = True
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if last_scatter_info is not None and last_front_0:
                rect, xlim, ylim = last_scatter_info
                mx, my = event.pos
                if rect.collidepoint(mx, my):
                    frac_x = (mx - rect.x) / rect.width
                    frac_y = (my - rect.y) / rect.height
                    data_x = xlim[0] + frac_x * (xlim[1] - xlim[0])
                    data_y = ylim[1] - frac_y * (ylim[1] - ylim[0])
                    best_ind = min(
                        last_front_0,
                        key=lambda ind: (
                            ((ind.total_distance / 1000 - data_x) / ((xlim[1] - xlim[0]) or 1)) ** 2
                            + ((ind.total_priority_penalty - data_y) / ((ylim[1] - ylim[0]) or 1)) ** 2
                        ),
                    )
                    custom_individual = best_ind
                    mode = MODE_CUSTOM
                    paused = True
                    should_redraw = True

    keys = pygame.key.get_pressed()
    step = not paused or keys[pygame.K_RIGHT]

    if step:
        t0 = time.perf_counter()
        population = nsga2_generation(population, origin, distance_matrix, CONFIG, gen, veiculos)
        gen_ms = (time.perf_counter() - t0) * 1000
        gen += 1

        front_0 = fast_non_dominated_sort(population)[0] if population else []
        for m in (MODE_SHORTEST, MODE_PRIORITY, MODE_BALANCED):
            ind = pick_individual(front_0, m)
            if ind:
                histories[m].append((ind.total_distance / 1000, ind.total_priority_penalty))

        _, last_front_0, last_scatter_info = draw_frame(
            screen, gen, population, mode, paused, show_second, histories.get(mode, []), gen_ms, custom_individual
        )

    elif should_redraw:
        _, last_front_0, last_scatter_info = draw_frame(
            screen, gen, population, mode, paused, show_second, histories.get(mode, []), gen_ms, custom_individual
        )
        should_redraw = False

    clock.tick(FPS)

pygame.quit()
sys.exit()
