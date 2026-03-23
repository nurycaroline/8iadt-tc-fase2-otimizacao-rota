

from app.ga.tps_multi.tps_population import (
    nearest_neighbor,
    convex_hull,
    build_route,
    generate_initial_population_delimiter
)

class MockPoint:
    def __init__(self, lat, lon, prioridade=1, peso_gr=1000, volume_m3=1):
        self.latitude = lat
        self.longitude = lon
        self.prioridade = prioridade
        self.peso_gr = peso_gr
        self.volume_m3 = volume_m3


class MockVehicle:
    def __init__(self, capacidade_kg=100, volume_m3=100):
        self.capacidade_kg = capacidade_kg
        self.volume_m3 = volume_m3


class MockDistanceMatrix:
    def get_distance(self, a, b):
        return ((a[0]-b[0])**2 + (a[1]-b[1])**2) ** 0.5


class DummyConfig:
    population_size = 6
    population_strategy = "random"
    hybrid_population_nearest = 0.3
    hybrid_population_hull = 0.3



def generate_points(n=6):
    coords = [
        (0, 0),
        (1, 3),
        (2, 1),
        (3, 4),
        (4, 0),
        (2, -2),
    ]
    return [MockPoint(lat, lon) for lat, lon in coords[:n]]


def test_nearest_neighbor_returns_all_points():
    pts = generate_points(5)
    route = nearest_neighbor(pts, MockDistanceMatrix())
    assert len(route) == len(pts)
    assert set(route) == set(pts)


def test_convex_hull_basic():
    pts = generate_points(6)
    hull = convex_hull(pts)

    assert len(hull) >= 3
    assert set(hull).issubset(set(pts))


def test_build_route_random():
    pts = generate_points(5)
    route = build_route(pts, MockDistanceMatrix(), "random")
    assert len(route) == len(pts)


def test_build_route_nearest():
    pts = generate_points(5)
    route = build_route(pts, MockDistanceMatrix(), "nearest")
    assert len(route) == len(pts)


def test_generate_initial_population():
    deliveries = generate_points(10)
    vehicles = [MockVehicle(), MockVehicle()]
    pop = generate_initial_population_delimiter(
        deliveries,
        vehicles,
        MockDistanceMatrix(),
        DummyConfig()
    )
    assert len(pop) == DummyConfig.population_size
    for ind in pop:
        assert "rota" in ind
        assert "quebras" in ind