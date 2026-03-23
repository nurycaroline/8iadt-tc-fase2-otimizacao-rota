import csv
from typing import List, Tuple, Union


Number = Union[int, float]


def get_deliveries_from_csv(csv_path: str) -> List[Tuple[float, float, int]]:
    """
    Read coordinates and priorities from a CSV file and return them as a list of tuples.

    Parameters:
    - csv_path (str): Path to the CSV file containing latitude, longitude, priority and city columns.

    Returns:
    List[Tuple[float, float, int, str]]: A list of coordinate tuples (latitude, longitude, priority, city).
    """
    deliveries = []
    with open(csv_path, 'r') as file:
        csv_reader = csv.DictReader(file)
        for row in csv_reader:
            lat = float(row['latitude'])
            lon = float(row['longitude'])
            priority = int(row['prioridade'])
            city = row.get('cidade', '').strip().lower() or None
            deliveries.append((lat, lon, priority, city))
    return deliveries


def normalize_or_clamp(value: Number, min_value: Number, max_value: Number) -> float:
    """
    Normalize value from range [min_value, max_value] to [0, 1], capping value to [min_value, max_value].

    When min_value >= max_value there is no meaningful range; in that case the
    function returns 0.0 and the caller should interpret that as "best" for
    distance-like metrics where lower is better.
    """
    if min_value >= max_value:
        # No range, treat as best (lowest) for distance-like metrics.
        return 0.0

    capped = max(min_value, min(max_value, value))
    return (float(capped) - float(min_value)) / (float(max_value) - float(min_value))

