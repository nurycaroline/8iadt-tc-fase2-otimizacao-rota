# -*- coding: utf-8 -*-
"""
Created on Fri Dec 22 16:03:11 2023

@author: SérgioPolimante
"""
import numpy as np
import pylab
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
import matplotlib
import pygame
from typing import List, Tuple

from src.genetic_algorithm import get_sub_routes

matplotlib.use("Agg")


def draw_plot(screen: pygame.Surface, x: list, y: list, x_label: str = 'Generation', y_label: str = 'Fitness') -> None:
    """
    Draw a plot on a Pygame screen using Matplotlib.

    Parameters:
    - screen (pygame.Surface): The Pygame surface to draw the plot on.
    - x (list): The x-axis values.
    - y (list): The y-axis values.
    - x_label (str): Label for the x-axis (default is 'Generation').
    - y_label (str): Label for the y-axis (default is 'Fitness').
    """
    fig, ax = plt.subplots(figsize=(4, 4), dpi=100)
    ax.plot(x, y)
    ax.set_ylabel(y_label)
    ax.set_xlabel(x_label)
    plt.tight_layout()

    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    raw_data = renderer.tostring_argb()

    size = canvas.get_width_height()
    surf = pygame.image.fromstring(raw_data, size, "ARGB")
    screen.blit(surf, (0, 0))


def draw_cities(screen: pygame.Surface, cities_locations: List[Tuple[int, int]], rgb_color: Tuple[int, int, int],
                node_radius: int) -> None:
    """
    Draws circles representing cities on the given Pygame screen.

    Parameters:
    - screen (pygame.Surface): The Pygame surface on which to draw the cities.
    - cities_locations (List[Tuple[int, int]]): List of (x, y) coordinates representing the locations of cities.
    - rgb_color (Tuple[int, int, int]): Tuple of three integers (R, G, B) representing the color of the city circles.
    - node_radius (int): The radius of the city circles.

    Returns:
    None
    """
    for city_location in cities_locations:
        pygame.draw.circle(screen, rgb_color, city_location, node_radius)


def draw_paths(screen: pygame.Surface, path: List[Tuple[int, int]], rgb_color: Tuple[int, int, int], width: int = 1):
    """
    Draw a path on a Pygame screen.

    Parameters:
    - screen (pygame.Surface): The Pygame surface to draw the path on.
    - path (List[Tuple[int, int]]): List of tuples representing the coordinates of the path.
    - rgb_color (Tuple[int, int, int]): RGB values for the color of the path.
    - width (int): Width of the path lines (default is 1).
    """
    pygame.draw.lines(screen, rgb_color, True, path, width=width)


def draw_shaded_paths(screen: pygame.Surface, path: List[Tuple[int, int]], start_color: Tuple[int, int, int],
                      end_color: Tuple[int, int, int], width: int = 1):
    """
    Draw a path on a Pygame screen with color interpolation between segments.

    Parameters:
    - screen (pygame.Surface): The Pygame surface to draw the path on.
    - path (List[Tuple[int, int]]): List of tuples representing the coordinates of the path.
    - start_color (Tuple[int, int, int]): RGB values for the starting color.
    - end_color (Tuple[int, int, int]): RGB values for the ending color.
    - width (int): Width of the path lines (default is 1).
    """
    if len(path) < 2:
        return

    num_segments = len(path)

    for i in range(num_segments):
        t = i / (num_segments - 1) if num_segments > 1 else 0

        interpolated_color = (
            int(start_color[0] + (end_color[0] - start_color[0]) * t),
            int(start_color[1] + (end_color[1] - start_color[1]) * t),
            int(start_color[2] + (end_color[2] - start_color[2]) * t)
        )

        start_point = path[i]
        end_point = path[(i + 1) % num_segments]

        pygame.draw.line(screen, interpolated_color, start_point, end_point, width)


def draw_text(screen: pygame.Surface, text: str, color: pygame.Color) -> None:
    """
    Draw text on a Pygame screen.

    Parameters:
    - screen (pygame.Surface): The Pygame surface to draw the text on.
    - text (str): The text to be displayed.
    - color (pygame.Color): The color of the text.
    """
    pygame.font.init()  # You have to call this at the start

    font_size = 15
    my_font = pygame.font.SysFont('Arial', font_size)
    text_surface = my_font.render(text, False, color)

    cities_locations = []  # Assuming you have this list defined somewhere
    text_position = (np.average(np.array(cities_locations)[:, 0]), HEIGHT - 1.5 * font_size)

    screen.blit(text_surface, text_position)


def draw_controls_info(screen: pygame.Surface, paused: bool, show_second_best: bool, y_position: int = 410) -> None:
    """
    Draw controls information and rendering state below the plot.

    Parameters:
    - screen (pygame.Surface): The Pygame surface to draw on.
    - paused (bool): Whether the simulation is currently paused.
    - show_second_best (bool): Whether the second best solution is shown.
    - y_position (int): Y-coordinate position to start drawing (default is 410).
    """
    pygame.font.init()
    font_size = 12
    my_font = pygame.font.SysFont('Arial', font_size)
    line_height = 16

    x_start = 10
    y_current = y_position

    controls = [
        "Controls:",
        "  Q - Quit",
        "  P - Pause/Resume",
        "  S - Toggle Second Best",
        "  → - Skip Ahead (when paused)",
        "",
        f"State: {'PAUSED' if paused else 'Running'}",
        f"Second Best: {'Visible' if show_second_best else 'Hidden'}"
    ]

    for line in controls:
        color = (0, 0, 0)
        if "State:" in line:
            color = (200, 0, 0) if paused else (0, 150, 0)
        text_surface = my_font.render(line, True, color)
        screen.blit(text_surface, (x_start, y_current))
        y_current += line_height


def draw_paths_with_origin(screen: pygame.Surface, origin: Tuple[int, int], path: List[Tuple[int, int]],
                           rgb_color: Tuple[int, int, int], width: int = 1) -> None:
    """
    Draw path including connections from origin to first stop and last stop back to origin.

    Parameters:
    - screen (pygame.Surface): The Pygame surface to draw on.
    - origin (Tuple[int, int]): The origin point coordinates.
    - path (List[Tuple[int, int]]): List of coordinates representing the path.
    - rgb_color (Tuple[int, int, int]): RGB values for the color of the path.
    - width (int): Width of the path lines (default is 1).
    """
    if len(path) == 0:
        return

    pygame.draw.line(screen, rgb_color, origin, path[0], width)

    if len(path) > 1:
        pygame.draw.lines(screen, rgb_color, False, path, width=width)

    pygame.draw.line(screen, rgb_color, path[-1], origin, width)


def draw_shaded_paths_with_origin(screen: pygame.Surface, origin: Tuple[int, int], path: List[Tuple[int, int]],
                                  start_color: Tuple[int, int, int], end_color: Tuple[int, int, int],
                                  width: int = 1) -> None:
    """
    Draw path with color gradient including connections to origin.

    Parameters:
    - screen (pygame.Surface): The Pygame surface to draw on.
    - origin (Tuple[int, int]): The origin point coordinates.
    - path (List[Tuple[int, int]]): List of coordinates representing the path.
    - start_color (Tuple[int, int, int]): RGB values for the starting color.
    - end_color (Tuple[int, int, int]): RGB values for the ending color.
    - width (int): Width of the path lines (default is 1).
    """
    if len(path) == 0:
        return

    num_segments = len(path) + 1

    t = 0
    interpolated_color = start_color
    pygame.draw.line(screen, interpolated_color, origin, path[0], width)

    for i in range(len(path) - 1):
        t = (i + 1) / num_segments
        interpolated_color = (
            int(start_color[0] + (end_color[0] - start_color[0]) * t),
            int(start_color[1] + (end_color[1] - start_color[1]) * t),
            int(start_color[2] + (end_color[2] - start_color[2]) * t)
        )
        pygame.draw.line(screen, interpolated_color, path[i], path[i + 1], width)

    t = 1.0
    interpolated_color = end_color
    pygame.draw.line(screen, interpolated_color, path[-1], origin, width)


def draw_routes(screen, rect, all_routes_px, VEHICLE_COLORS):
    surface = screen.subsurface(rect)

    # 1. Desenha as linhas das rotas (Cores claras e vibrantes)
    for i, route in enumerate(all_routes_px):
        if len(route) < 2: continue
        color = VEHICLE_COLORS[i % len(VEHICLE_COLORS)]
        # Aumentamos a espessura para 3 para destacar a cor clara
        pygame.draw.lines(surface, color, False, route, 2)

    # 2. Desenha os pontos das entregas (Cinza suave para não brigar com as cores)
    for route in all_routes_px:
        for pt in route:
            pygame.draw.circle(surface, (140, 140, 140), pt, 3)

    # 3. Depósito (Azul central vibrante)
    if all_routes_px and all_routes_px[0]:
        depot_pt = all_routes_px[0][0]
        pygame.draw.circle(surface, (0, 0, 255), depot_pt, 8)
        pygame.draw.circle(surface, (255, 255, 255), depot_pt, 2)


def draw_metrics_panel(screen, rect, metrics):
    surface = screen.subsurface(rect)
    font_title = pygame.font.SysFont("consolas", 16, bold=True)
    font_val = pygame.font.SysFont("consolas", 14)

    y = 20
    surface.blit(font_title.render("MÉTRICAS AG", True, (0, 0, 0)), (15, y))

    y += 40
    for label, val in metrics.items():
        # Label em branco/cinza claro, Valor em verde neon
        surface.blit(font_val.render(f"{label}:", True, (40, 40, 40)), (15, y))
        surface.blit(font_val.render(str(val), True, (0, 0, 255)), (150, y))
        y += 25


def draw_vehicle_table(screen, rect, vehicle_data, VEHICLE_COLORS):
    surface = screen.subsurface(rect)
    font = pygame.font.SysFont("consolas", 12, bold=True)

    TEXT_DARK = (0, 40, 40)  # Cinza escuro para os dados

    headers = ["VEÍCULO", "DISTÂNCIA (KM)", "PESO (KG)", "VOL (M³)", "PRIORIDADES"]
    col_x = [20, 110, 250, 360, 460]

    for i, h in enumerate(headers):
        surface.blit(font.render(h, True, (0, 0, 0)), (col_x[i], 10))

    y = 38
    for i, v in enumerate(vehicle_data):
        color = VEHICLE_COLORS[i % len(VEHICLE_COLORS)]
        dist_km = v['dist'] / 1000

        # Prioridades formatadas
        prios = ",".join(map(str, v['priority']))
        if len(prios) > 45: prios = prios[:42] + "..."

        # ID Colorido (Forte)
        surface.blit(font.render(f"V{v['id']:02d}", True, color), (col_x[0], y))
        # Dados em Escuro para contraste com painel claro
        surface.blit(font.render(f"{dist_km:>8.2f} km", True, TEXT_DARK), (col_x[1], y))
        surface.blit(font.render(f"{v['weight']:>7.2f} kg", True, TEXT_DARK), (col_x[2], y))
        surface.blit(font.render(f"{v['volume']:>8.4f} m³", True, TEXT_DARK), (col_x[3], y))
        surface.blit(font.render(prios, True, (80, 80, 80)), (col_x[4], y))
        y += 17


import numpy as np
import pygame


def draw_fitness_chart(screen, rect, history):
    if len(history) < 2:
        return

    surface = screen.subsurface(rect)
    font_scale = pygame.font.SysFont("consolas", 10)

    # Cores
    CHART_LINE = (30, 80, 150)  # Azul mais vivo
    AXIS_COLOR = (120, 120, 120)
    GRID_COLOR = (220, 220, 220)
    TEXT_COLOR = (50, 50, 50)

    pad_left = 65
    pad_bottom = 30
    pad_top = 20
    pad_right = 20

    draw_w = rect.width - pad_left - pad_right
    draw_h = rect.height - pad_top - pad_bottom

    # Cálculo Logarítmico
    data_log = [np.log10(h) for h in history]
    max_l, min_l = max(data_log), min(data_log)
    rng_l = max_l - min_l if max_l != min_l else 1

    # 1. Gerar Pontos da Linha Azul
    points = []
    for i, val in enumerate(data_log):
        x = pad_left + (i / (len(history) - 1)) * draw_w
        y = (rect.height - pad_bottom) - ((val - min_l) / rng_l) * draw_h
        points.append((int(x), int(y)))

    # 2. Desenhar a Grade e Escala do Eixo Y (Valores de Fitness)
    num_steps_y = 5  # Quantos números você quer no eixo Y
    for i in range(num_steps_y + 1):
        # Posição visual
        frac = i / num_steps_y
        y_pos = (rect.height - pad_bottom) - (frac * draw_h)

        # Valor real (convertendo de log para linear)
        val_log = min_l + (frac * rng_l)
        val_real = 10 ** val_log

        # Desenhar linha da grade (opcional)
        pygame.draw.line(surface, GRID_COLOR, (pad_left, y_pos), (rect.width - pad_right, y_pos), 1)

        # Renderizar texto
        txt = font_scale.render(f"{val_real:,.0f}".replace(",", "."), True, TEXT_COLOR)
        surface.blit(txt, (5, y_pos - 5))

    # 3. Desenhar Escala do Eixo X (Gerações)
    num_steps_x = 4
    for i in range(num_steps_x + 1):
        frac = i / num_steps_x
        x_pos = pad_left + (frac * draw_w)

        gen_val = int(1 + frac * (len(history) - 1))
        txt = font_scale.render(f"Gen {gen_val}", True, TEXT_COLOR)
        surface.blit(txt, (x_pos - txt.get_width() // 2, rect.height - pad_bottom + 5))

    # 4. Desenhar Eixos Principais
    pygame.draw.line(surface, AXIS_COLOR, (pad_left, pad_top), (pad_left, rect.height - pad_bottom), 2)
    pygame.draw.line(surface, AXIS_COLOR, (pad_left, rect.height - pad_bottom),
                     (rect.width - pad_right, rect.height - pad_bottom), 2)

    # 5. Desenhar Linha do Gráfico (Azul)
    if len(points) >= 2:
        pygame.draw.lines(surface, CHART_LINE, False, points, 2)
