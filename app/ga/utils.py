from typing import Union


Number = Union[int, float]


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

