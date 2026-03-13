import math
from typing import List, Tuple, Optional, Literal

from geopy.distance import geodesic

from app.ga.distance_matrix import DistanceMatrix


def calculate_euclidean_distance(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """
    Calculate the Euclidean distance between two points.

    Parameters:
    - point1 (Tuple[float, float]): The coordinates of the first point.
    - point2 (Tuple[float, float]): The coordinates of the second point.

    Returns:
    float: The Euclidean distance between the two points.
    """
    return math.sqrt((point1[0] - point2[0]) ** 2 + (point1[1] - point2[1]) ** 2)


def calculate_distance(
    path: List[Tuple[float, float]],
    origin: Optional[Tuple[float, float]] = None,
    distance_matrix: Optional[DistanceMatrix] = None,
    coordinate_type: Literal["euclidean", "gps"] = "euclidean",
) -> float:
    """
    Calculate the total distance of a given path.
    If origin is provided, includes distance from origin to first stop and last stop back to origin.

    Parameters:
    - path (List[Tuple[float, float]]): A list of tuples representing the path.
    - origin (Tuple[float, float], optional): The origin point to start and end the route.
    - distance_matrix (DistanceMatrix, optional): Precomputed distance matrix. When provided, used for O(1) lookups.
    - coordinate_type (Literal['euclidean', 'gps']): Type of coordinates when distance_matrix is None.

    Returns:
    float: The total distance (pixels for euclidean, meters for gps).
    """
    distance = 0
    n = len(path)

    if distance_matrix is not None:
        if origin is not None:
            distance += distance_matrix.get_distance(origin, path[0])
            for i in range(n - 1):
                distance += distance_matrix.get_distance(path[i], path[i + 1])
            distance += distance_matrix.get_distance(path[n - 1], origin)
        else:
            for i in range(n):
                distance += distance_matrix.get_distance(path[i], path[(i + 1) % n])
        return distance

    if coordinate_type == "gps":
        distance_func = lambda p1, p2: geodesic(p1, p2).meters
    else:
        distance_func = calculate_euclidean_distance

    if origin is not None:
        distance += distance_func(origin, path[0])
        for i in range(n - 1):
            distance += distance_func(path[i], path[i + 1])
        distance += distance_func(path[n - 1], origin)
    else:
        for i in range(n):
            distance += distance_func(path[i], path[(i + 1) % n])

    return distance

