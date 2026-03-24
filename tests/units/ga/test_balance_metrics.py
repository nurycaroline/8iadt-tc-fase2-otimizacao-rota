"""Tests for Pareto-front balance scores (sum vs L2)."""

import pytest
from unittest.mock import MagicMock

from app.ga.nsga2.balance_metrics import (
    l2_normalized_balance_score,
    pick_most_balanced_individual,
    sum_normalized_balance_score,
)
from app.ga.nsga2.individual import Individual


def test_sum_matches_visualizer_formula():
    dists = [10.0, 100.0, 50.0]
    prios = [100.0, 10.0, 50.0]
    # index 0: (0) + (90/90) = 1
    assert sum_normalized_balance_score(dists, prios, 0) == pytest.approx(1.0)
    # index 2: (40/90) + (40/90)
    assert sum_normalized_balance_score(dists, prios, 2) == pytest.approx(80.0 / 90.0)


def test_l2_differs_from_sum_in_general():
    dists = [0.0, 1.0, 0.5]
    prios = [1.0, 0.0, 0.5]
    assert l2_normalized_balance_score(dists, prios, 2) != sum_normalized_balance_score(
        dists, prios, 2
    )


def test_pick_most_balanced_metric_kwarg():
    ind_a = MagicMock(spec=Individual)
    ind_a.total_distance = 10.0
    ind_a.total_priority_penalty = 100.0
    ind_b = MagicMock(spec=Individual)
    ind_b.total_distance = 100.0
    ind_b.total_priority_penalty = 10.0
    ind_c = MagicMock(spec=Individual)
    ind_c.total_distance = 50.0
    ind_c.total_priority_penalty = 50.0
    front = [ind_a, ind_b, ind_c]
    assert pick_most_balanced_individual(front, metric="sum_normalized") is ind_c
    assert pick_most_balanced_individual(front, metric="l2_normalized") is ind_c
