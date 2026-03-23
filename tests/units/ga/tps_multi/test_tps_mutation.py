import random
import pytest

from app.ga.tps_multi.tps_mutation import (
    mutation_swap,
    mutation_inversion,
    mutation_relocation,
    mutation_delimiter,
    mutate
)


@pytest.fixture
def sample_individual():
    return {
        "rota": [1, 2, 3, 4, 5],
        "quebras": [2]
    }


def test_mutation_swap_preserves_elements(sample_individual):
    child = mutation_swap(sample_individual, intensity=3)
    assert sorted(child["rota"]) == sorted(sample_individual["rota"])
    assert child["quebras"] == sample_individual["quebras"]


def test_mutation_inversion_preserves_elements(sample_individual):
    child = mutation_inversion(sample_individual, intensity=2)
    assert sorted(child["rota"]) == sorted(sample_individual["rota"])


def test_mutation_relocation_preserves_elements(sample_individual):
    child = mutation_relocation(sample_individual, intensity=2)
    assert sorted(child["rota"]) == sorted(sample_individual["rota"])
    assert isinstance(child["quebras"], list)


def test_mutation_delimiter_changes_breaks(sample_individual):
    child = mutation_delimiter(sample_individual, intensity=2)
    assert len(child["quebras"]) == len(sample_individual["quebras"])


def test_mutate_respects_probability(sample_individual, monkeypatch):
    class DummyConfig:
        mutation_probability = 0.0
        population_size = 10
        hybrid_mutation_swap = 0.25
        hybrid_mutation_inversion = 0.25
        hybrid_mutation_relocation = 0.25

    cfg = DummyConfig()
    mutated = mutate(sample_individual, cfg, child_idx=0)
    assert mutated == sample_individual