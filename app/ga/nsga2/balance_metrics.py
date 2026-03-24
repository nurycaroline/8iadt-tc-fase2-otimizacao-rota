"""
Scores for picking a "most balanced" solution among a finite set of points
(distance, priority penalty), after min–max normalizing using the min/max **of that set**.

Two definitions exist so you can compare behaviour in experiments:

**Sum (default, recommended for UI parity)** — *Approach A*

  For each candidate index ``i``, compute::

      (d[i] - d_min) / d_span + (p[i] - p_min) / p_span

  where ``d_span = d_max - d_min`` (or 1 if degenerate), same for ``p_span``.
  This is the **L1-style** total distance to the ideal corner ``(0, 0)`` in
  normalized space. Minimizing it matches the NSGA-II pygame visualizer's
  "most balanced" mode.

**Euclidean L2 (optional)** — *Approach B*

  Normalize ``d`` and ``p`` to ``[0, 1]`` with the same min/max as above, then::

      sqrt(nd**2 + np**2)

  i.e. straight-line distance from ``(0, 0)`` in the unit square. This was the
  original rule in NSGA-II ``objetivo_destaque`` labelling before aligning with the visualizer.
  It can pick a different point than the sum rule when the front is skewed.
"""

from __future__ import annotations

from typing import Literal

from app.ga.nsga2.individual import Individual

BalanceMetric = Literal["sum_normalized", "l2_normalized"]


def sum_normalized_balance_score(
    dists: list[float], prios: list[float], index: int
) -> float:
    """Approach A: sum of min–max normalized distance and priority penalty."""
    d_min, d_max = min(dists), max(dists)
    p_min, p_max = min(prios), max(prios)
    d_span = d_max - d_min or 1.0
    p_span = p_max - p_min or 1.0
    return (dists[index] - d_min) / d_span + (prios[index] - p_min) / p_span


def l2_normalized_balance_score(
    dists: list[float], prios: list[float], index: int
) -> float:
    """Approach B: Euclidean length of the normalized (distance, penalty) vector."""
    d_min, d_max = min(dists), max(dists)
    p_min, p_max = min(prios), max(prios)
    if d_max == d_min:
        nd = 0.0
    else:
        nd = (dists[index] - d_min) / (d_max - d_min)
    if p_max == p_min:
        np_ = 0.0
    else:
        np_ = (prios[index] - p_min) / (p_max - p_min)
    return (nd * nd + np_ * np_) ** 0.5


def pick_most_balanced_individual(
    front: list[Individual],
    *,
    metric: BalanceMetric = "sum_normalized",
) -> Individual | None:
    """
    Argmin over ``front`` using the chosen balance score; tie-break on list index.

    Use ``metric="sum_normalized"`` for the same behaviour as the NSGA-II
    visualizer's balanced mode. Use ``"l2_normalized"`` to reproduce the older
    ``objetivo_destaque`` labelling experiment.
    """
    if not front:
        return None
    dists = [ind.total_distance for ind in front]
    prios = [ind.total_priority_penalty for ind in front]
    scorer = (
        sum_normalized_balance_score
        if metric == "sum_normalized"
        else l2_normalized_balance_score
    )
    idx = min(range(len(front)), key=lambda i: (scorer(dists, prios, i), i))
    return front[idx]
