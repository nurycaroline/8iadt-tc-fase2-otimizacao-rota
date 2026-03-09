import math
import numpy as np
from typing import List, Tuple, Literal, Optional
from geopy.distance import geodesic


def _euclidean_distance(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
    return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)


class DistanceMatrix:
    """
    Precomputed distance matrix for a set of cities. Supports GPS (geodesic) and
    Euclidean distance. All pairwise distances are computed once at initialization.
    Optionally includes an origin point.
    """

    def __init__(
        self,
        cities: List[Tuple[float, float]],
        coordinate_type: Literal["euclidean", "gps"] = "gps"
    ):
        self.cities = list(cities)
        self.coordinate_type = coordinate_type
        self._city_to_index = {city: i for i, city in enumerate(self.cities)}
        n = len(self.cities)
        self._matrix = np.zeros((n, n))

        for i in range(n):
            for j in range(i + 1, n):
                if coordinate_type == "gps":
                    d = geodesic(self.cities[i], self.cities[j]).meters
                else:
                    d = _euclidean_distance(self.cities[i], self.cities[j])
                self._matrix[i, j] = d
                self._matrix[j, i] = d

    def get_distance(self, city1: Tuple[float, float], city2: Tuple[float, float]) -> float:
        """Return the distance between two cities (O(1) lookup)."""
        i = self._city_to_index[city1]
        j = self._city_to_index[city2]
        return float(self._matrix[i, j])