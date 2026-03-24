import math

import pytest

from app.ga.distance_matrix import DistanceMatrix
from app.services.solution_metrics import (
    fmt_minutos,
    p1_solution_percentiles,
    route_cost_and_time,
    route_leg_cumulatives,
)


def _dm_euclidean(origin: tuple[float, float], ordered: list[tuple[float, float]]) -> DistanceMatrix:
    cities = [origin] + ordered
    return DistanceMatrix(cities, coordinate_type="euclidean")


def test_route_leg_cumulatives_single_stop():
    origin = (0.0, 0.0)
    a = (1000.0, 0.0)
    dm = _dm_euclidean(origin, [a])
    out = route_leg_cumulatives(origin, [a], dm, 60.0)
    assert len(out) == 1
    km, minutes = out[0]
    assert km == pytest.approx(1.0)
    assert minutes == pytest.approx(1.0)


def test_route_leg_cumulatives_multiple_stops():
    origin = (0.0, 0.0)
    ordered = [(1000.0, 0.0), (1000.0, 1000.0)]
    dm = _dm_euclidean(origin, ordered)
    out = route_leg_cumulatives(origin, ordered, dm, 60.0)
    assert len(out) == 2
    assert out[0][0] == pytest.approx(1.0)
    assert out[1][0] == pytest.approx(2.0)
    assert out[1][1] == pytest.approx(2.0)


def test_route_leg_cumulatives_zero_speed_raises():
    dm = _dm_euclidean((0.0, 0.0), [(1.0, 0.0)])
    with pytest.raises(ValueError):
        route_leg_cumulatives((0.0, 0.0), [(1.0, 0.0)], dm, 0.0)
    with pytest.raises(ValueError):
        route_leg_cumulatives((0.0, 0.0), [(1.0, 0.0)], dm, -1.0)


def test_route_cost_and_time_zero_distance():
    c, t = route_cost_and_time(0.0, 2.5, 50.0)
    assert c == 0.0
    assert t == 0.0


def test_route_cost_and_time_positive_rounding():
    c, t = route_cost_and_time(1500.0, 2.0, 60.0)
    assert c == 3.0
    assert t == pytest.approx(1.5)


def test_route_cost_and_time_rounds_cents():
    c, _ = route_cost_and_time(333.0, 1.11, 60.0)
    assert c == round((333.0 / 1000.0) * 1.11, 2)


def test_p1_percentiles_empty():
    assert p1_solution_percentiles([]) == (None, None, None)


def test_p1_percentiles_n1():
    u, p75, p90 = p1_solution_percentiles([42.0])
    assert u == 42.0
    assert p75 == 42.0
    assert p90 == 42.0


def test_p1_percentiles_even_n():
    data = [40.0, 10.0, 30.0, 20.0]
    u, p75, p90 = p1_solution_percentiles(data)
    assert u == 40.0
    sorted_d = sorted(data)
    n = len(sorted_d)
    i75 = math.ceil(0.75 * n) - 1
    i90 = math.ceil(0.90 * n) - 1
    assert p75 == sorted_d[i75]
    assert p90 == sorted_d[i90]


def test_p1_percentiles_odd_n():
    data = [5.0, 1.0, 3.0, 4.0, 2.0]
    u, _, _ = p1_solution_percentiles(data)
    assert u == max(data)


def test_fmt_minutos_none():
    assert fmt_minutos(None) == "—"


def test_fmt_minutos_zero_and_samples():
    assert fmt_minutos(0) == "0:00"
    assert fmt_minutos(90) == "1:30"
    assert fmt_minutos(9) == "0:09"
    assert fmt_minutos(90.9) == "1:30"
