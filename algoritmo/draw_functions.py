# -*- coding: utf-8 -*-
"""
Created on Fri Dec 22 16:03:11 2023

@author: SérgioPolimante
"""
import pylab
import matplotlib.pyplot as plt
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
import matplotlib
import pygame
from typing import List, Tuple, Dict

matplotlib.use("Agg")

# Chart dimensions (figsize * dpi) for alignment with priority bar
CHART_WIDTH_PX = int(4.5 * 100)
CHART_HEIGHT_PX = int(6 * 100)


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


def draw_two_plots(
    screen: pygame.Surface,
    x: list,
    y1: list,
    y2: list,
    x_label: str = "Generation",
    y_label1: str = "Distance (km)",
    y_label2: str = "Priority fitness",
) -> None:
    """
    Draw two stacked subplots (same x) on the Pygame screen.
    """
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(4.5, 6), dpi=100)
    ax1.plot(x, y1)
    ax1.set_ylabel(y_label1)
    ax1.set_xlabel(x_label)
    ax2.plot(x, y2)
    ax2.set_ylabel(y_label2)
    ax2.set_xlabel(x_label)
    plt.tight_layout()

    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    raw_data = renderer.tostring_argb()
    size = canvas.get_width_height()
    surf = pygame.image.fromstring(raw_data, size, "ARGB")
    screen.blit(surf, (0, 0))
    plt.close(fig)


def draw_cities(screen: pygame.Surface, cities_locations: List[Tuple[int, int]], rgb_color: Tuple[int, int, int], node_radius: int) -> None:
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


def draw_cities_with_colors(
    screen: pygame.Surface,
    cities_locations: List[Tuple[int, int]],
    colors: List[Tuple[int, int, int]],
    node_radius: int,
) -> None:
    """
    Draws circles representing cities, each with its own color (e.g. by priority).

    Parameters:
    - screen: The Pygame surface on which to draw the cities.
    - cities_locations: List of (x, y) coordinates of cities.
    - colors: List of (R, G, B) per city, same length as cities_locations.
    - node_radius: Radius of the city circles.
    """
    for city_location, rgb_color in zip(cities_locations, colors):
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


def draw_shaded_paths(screen: pygame.Surface, path: List[Tuple[int, int]], start_color: Tuple[int, int, int], end_color: Tuple[int, int, int], width: int = 1):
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


def draw_paths_with_origin(screen: pygame.Surface, origin: Tuple[int, int], path: List[Tuple[int, int]], rgb_color: Tuple[int, int, int], width: int = 1) -> None:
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


def draw_shaded_paths_with_origin(screen: pygame.Surface, origin: Tuple[int, int], path: List[Tuple[int, int]], start_color: Tuple[int, int, int], end_color: Tuple[int, int, int], width: int = 1) -> None:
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


def draw_priority_bar(
    screen: pygame.Surface,
    path_cities: List[Tuple[float, float]],
    priority_map: Dict[Tuple[float, float], int],
    priority_to_color: Dict[int, Tuple[int, int, int]],
    x: int,
    y: int,
    width: int,
    bar_height: int,
) -> None:
    """
    Draw the best route's cities side by side on a horizontal bar (same width as charts),
    colored by priority. Origin is not in path_cities.
    """
    if not path_cities or width <= 0 or bar_height <= 0:
        return
    n = len(path_cities)
    for i, coord in enumerate(path_cities):
        priority = priority_map.get(coord)
        if priority is None:
            continue
        rgb = priority_to_color.get(priority, (128, 128, 128))
        left = int(x + (i * width) / n)
        right = int(x + ((i + 1) * width) / n)
        pygame.draw.rect(screen, rgb, (left, y, right - left, bar_height))

