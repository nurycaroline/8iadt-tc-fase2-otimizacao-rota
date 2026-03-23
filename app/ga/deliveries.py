import csv
from typing import List, Tuple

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