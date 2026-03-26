"""
Benchmark script for comparing NSGA-II and TPS route optimization algorithms.

Runs a grid of scenarios (city × fleet size × compute budget) N times each,
collecting metrics per run into a flat CSV for analysis in Jupyter.

Usage:
    PYTHONPATH=. python scripts/benchmark.py
    PYTHONPATH=. python scripts/benchmark.py --parallel
    PYTHONPATH=. python scripts/benchmark.py --runs 5 --parallel

Controls (while running):
    p + Enter  — pause after the current run finishes; same again to resume
"""

from __future__ import annotations

import argparse
import csv
import logging
import math
import os
import random
import sys
import threading
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime
from itertools import product
from typing import Sequence
from functools import lru_cache
from uuid import uuid4

from app.ga.tps_multi.tps_adaptative_penalty import AdaptivePenalty
from app.ga.tps_multi.tps_fitness_normalizer import FitnessNormalizer

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import calculate_distance, weighted_inversion_penalty
from app.ga.model.insumo_data import InsumoData
from app.ga.model.parada_result import ParadaResult
from app.ga.model.roteiro_result import RoteiroResult
from app.ga.model.veiculo_data import VeiculoData
from app.ga.model.solucao_result import SolucaoResult
from app.ga.nsga2.config import NSGA2Config
from app.ga.nsga2.sorting import fast_non_dominated_sort
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_engine import split_routes, tps_multi_generation
from app.services.optimization import (
    collect_nsga2_archetype_pairs,
    init_nsga2_population,
    init_tps_population,
)
from app.ga.nsga2 import nsga2_generation
from app.services.solution_metrics import (
    p1_solution_percentiles,
    route_cost_and_time,
    route_leg_cumulatives,
)

logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────

ORIGINS: dict[str, tuple[float, float]] = {
    "sao_paulo": (-23.5505, -46.6333),
    "florianopolis": (-27.6002, -48.5430),
}

CITIES = ["sao_paulo", "florianopolis"]
FLEET_SIZES = [3, 6, 10]
N_GENERATIONS = 1000
CHECKPOINT_INTERVAL = 100
POPULATION_SIZES = [150, 250, 400]

CAPACITY_HEADROOM = 0.05  # trim supplies to 95% of fleet capacity

CSV_COLUMNS = [
    "algorithm",
    "city",
    "n_stops",
    "n_vehicles",
    "population_size",
    "n_generations",
    "run_id",
    "wall_time_s",
    "fitness_distancia",
    "fitness_prioridade",
    "custo_total_reais",
    "tempo_viagem_max_min",
    "p1_ultima_entrega_min",
    "p1_p75_min",
    "p1_p90_min",
    "n_routes_used",
    "max_route_dist_m",
    "objetivo_destaque",
    "operator_profile",
    "mutation_probability",
    "two_opt_cadence",
    "two_opt_n_individuals",
    "hybrid_ox_prob",
    "hybrid_cluster_prob",
    "hybrid_bri_prob",
    "two_opt_enabled",
    "population_strategy",
    "selection_method",
    "crossover_method",
    "mutation_method",
]

# ── Perfil População e Operadores ──────────────────────────────────────────────────────────────
TPS_POPULATION_STRATEGIES = [
    "nearest",
    "random",
    "hull",
    "hybrid",
]

TPS_OPERATOR_PROFILES = [

    # ================= HÍBRIDOS (seus atuais) =================

    {
        "name": "hibrido_conservador",
        "selection_method": "hybrid",
        "crossover_method": "hybrid",
        "mutation_method": "hybrid",
        "mutation_probability": 0.1,
        "hybrid_ox_prob": 0.6,
        "hybrid_cluster_prob": 0.2,
        "hybrid_bri_prob": 0.2,
        "hybrid_mutation_swap": 0.4,
        "hybrid_mutation_inversion": 0.4,
        "hybrid_mutation_relocation": 0.1,
        "hybrid_mutation_delimiter": 0.1,
    },
    {
        "name": "hibrido_equilibrado",
        "selection_method": "hybrid",
        "crossover_method": "hybrid",
        "mutation_method": "hybrid",
        "mutation_probability": 0.3,
        "hybrid_ox_prob": 0.3,
        "hybrid_cluster_prob": 0.2,
        "hybrid_bri_prob": 0.5,
        "hybrid_mutation_swap": 0.1,
        "hybrid_mutation_inversion": 0.1,
        "hybrid_mutation_relocation": 0.4,
        "hybrid_mutation_delimiter": 0.4,
    },
    {
        "name": "hibrido_agressivo",
        "selection_method": "hybrid",
        "crossover_method": "hybrid",
        "mutation_method": "hybrid",
        "mutation_probability": 0.5,
        "hybrid_ox_prob": 0.1,
        "hybrid_cluster_prob": 0.2,
        "hybrid_bri_prob": 0.7,
        "hybrid_mutation_swap": 0.05,
        "hybrid_mutation_inversion": 0.05,
        "hybrid_mutation_relocation": 0.45,
        "hybrid_mutation_delimiter": 0.45,
    },

    # ================= MÉTODOS PUROS =================

    # Seleção por torneio + OX + Swap
    {
        "name": "puro_tournament_ox_swap",
        "selection_method": "tournament",
        "crossover_method": "ox",
        "mutation_method": "swap",
        "mutation_probability": 0.3,
    },

    # Seleção roleta + Cluster + Relocation
    {
        "name": "puro_roulette_cluster_relocation",
        "selection_method": "roulette",
        "crossover_method": "cluster",
        "mutation_method": "relocation",
        "mutation_probability": 0.3,
    },

    # Rank + BRKGA + Inversion
    {
        "name": "puro_rank_bri_inversion",
        "selection_method": "rank",
        "crossover_method": "bri",
        "mutation_method": "inversion",
        "mutation_probability": 0.3,
    },
]

NSGA_POPULATION_STRATEGIES = [
    "random",
    "kmeans_hull",
    "kmeans_nn",
    "hybrid",
]

NSGA_OPERATOR_PROFILES = [
    # --- SEM 2-OPT (baseline genético puro) ---
    {
        "name": "sem_2opt_leve",
        "mutation_probability": 0.1,
        "two_opt_enabled": False,
        "two_opt_cadence": None,
        "two_opt_n_individuals": None,
    },
    {
        "name": "sem_2opt_medio",
        "mutation_probability": 0.3,
        "two_opt_enabled": False,
        "two_opt_cadence": None,
        "two_opt_n_individuals": None,
    },
    {
        "name": "sem_2opt_agressivo",
        "mutation_probability": 0.5,
        "two_opt_enabled": False,
        "two_opt_cadence": None,
        "two_opt_n_individuals": None,
    },

    # --- COM 2-OPT ---
    {
        "name": "2opt_leve",
        "mutation_probability": 0.1,
        "two_opt_enabled": True,
        "two_opt_cadence": 5,
        "two_opt_n_individuals": 5,
    },
    {
        "name": "2opt_medio",
        "mutation_probability": 0.3,
        "two_opt_enabled": True,
        "two_opt_cadence": 2,
        "two_opt_n_individuals": 10,
    },
    {
        "name": "2opt_pesado",
        "mutation_probability": 0.5,
        "two_opt_enabled": True,
        "two_opt_cadence": 1,
        "two_opt_n_individuals": 20,
    },
]


# ── Data loading ──────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def load_all_insumos_raw() -> tuple:
    csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "insumos.csv")
    with open(csv_path, newline="", encoding="utf-8") as f:
        return tuple(csv.DictReader(f))


@lru_cache(maxsize=None)
def load_insumos(city: str) -> list[InsumoData]:
    rows = load_all_insumos_raw()
    city_l = city.lower()

    filtered = [r for r in rows if r["cidade"].strip().lower() == city_l]

    return [
        InsumoData(
            id=i + 1,
            latitude=float(r["latitude"]),
            longitude=float(r["longitude"]),
            prioridade=int(r["prioridade"]),
            volume_m3=float(r["volume_m3"] or 0),
            peso_gr=float(r["peso_gr"] or 0),
        )
        for i, r in enumerate(filtered)
    ]


@lru_cache(maxsize=1)
def load_all_vehicles_raw() -> tuple:
    csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "vehicles.csv")
    with open(csv_path, newline="", encoding="utf-8") as f:
        return tuple(csv.DictReader(f))


@lru_cache(maxsize=None)
def load_vehicles(n: int) -> list[VeiculoData]:
    rows = load_all_vehicles_raw()
    return [
        VeiculoData(
            id=int(r["id"]),
            capacidade_kg=float(r["capacidade_kg"]),
            volume_m3=float(r["volume_m3"]),
            custo_por_km=float(r.get("custo_por_km") or 1.0),
            velocidade_media_kmh=float(r.get("velocidade_media_kmh") or 60.0),
        )
        for r in rows[:n]
    ]


def trim_to_fleet_capacity(
        insumos: list[InsumoData],
        veiculos: list[VeiculoData],
) -> list[InsumoData]:
    """Drop random insumos until totals are <= 95% of fleet capacity (weight AND volume)."""
    fleet_kg = sum(v.capacidade_kg for v in veiculos)
    fleet_vol = sum(v.volume_m3 for v in veiculos)
    target_kg = fleet_kg * (1 - CAPACITY_HEADROOM)
    target_vol = fleet_vol * (1 - CAPACITY_HEADROOM)

    total_kg = sum((i.peso_gr or 0) / 1000.0 for i in insumos)
    total_vol = sum(i.volume_m3 or 0 for i in insumos)

    if total_kg <= target_kg and total_vol <= target_vol:
        return insumos

    trimmed = list(insumos)
    random.shuffle(trimmed)
    # Sort ascending so pop() removes the least urgent (highest priority number) first
    trimmed.sort(key=lambda i: i.prioridade)

    while trimmed and (total_kg > target_kg or total_vol > target_vol):
        removed = trimmed.pop()
        total_kg -= (removed.peso_gr or 0) / 1000.0
        total_vol -= removed.volume_m3 or 0

    dropped = len(insumos) - len(trimmed)
    if dropped:
        logger.info(
            "Dropped %d insumos to fit fleet capacity (%.1f kg / %.4f m³ target)",
            dropped, target_kg, target_vol,
        )
    return trimmed


# ── Metric extraction ─────────────────────────────────────────────────────────

def extract_metrics(
        solucao: SolucaoResult,
        insumo_map: dict[int, InsumoData],
        veiculo_map: dict[int, VeiculoData],
        origin: tuple[float, float],
        distance_matrix: DistanceMatrix,
) -> dict:
    """Compute post-hoc metrics from a SolucaoResult (no DB needed)."""
    total_cost = 0.0
    max_travel_min = 0.0
    p1_arrivals: list[float] = []
    n_routes_used = 0
    max_route_dist = 0.0

    for rr in solucao.roteiros:
        if not rr.paradas:
            continue
        n_routes_used += 1
        max_route_dist = max(max_route_dist, rr.distancia_total_m)

        v = veiculo_map.get(rr.veiculo_id)
        vel = v.velocidade_media_kmh if v else 60.0
        cost_km = v.custo_por_km if v else 1.0

        custo, tempo = route_cost_and_time(rr.distancia_total_m, cost_km, vel)
        total_cost += custo
        max_travel_min = max(max_travel_min, tempo)

        paradas_sorted = sorted(rr.paradas, key=lambda p: p.sequencia)
        ordered_coords = [
            (insumo_map[p.insumo_id].latitude, insumo_map[p.insumo_id].longitude)
            for p in paradas_sorted
        ]
        cumul = route_leg_cumulatives(origin, ordered_coords, distance_matrix, vel)
        for p in paradas_sorted:
            if insumo_map[p.insumo_id].prioridade == 1:
                _, tempo_c = cumul[p.sequencia - 1]
                p1_arrivals.append(tempo_c)

    p1_max, p1_75, p1_90 = p1_solution_percentiles(p1_arrivals)

    return {
        "custo_total_reais": round(total_cost, 2),
        "tempo_viagem_max_min": round(max_travel_min, 2),
        "p1_ultima_entrega_min": round(p1_max, 2) if p1_max is not None else None,
        "p1_p75_min": round(p1_75, 2) if p1_75 is not None else None,
        "p1_p90_min": round(p1_90, 2) if p1_90 is not None else None,
        "n_routes_used": n_routes_used,
        "max_route_dist_m": round(max_route_dist, 2),
    }


# ── Single-run function (must be picklable for ProcessPoolExecutor) ───────────

@dataclass
class RunSpec:
    algorithm: str
    city: str
    n_vehicles: int
    population_size: int
    run_id: str
    operator_profile: dict
    population_strategy: str
    # Pre-computed and trimmed; embedded so the spec is self-contained and picklable
    insumos: list[InsumoData]
    veiculos: list[VeiculoData]

_distance_matrix_cache = {}

def get_distance_matrix(city, insumos):
    key = (city, tuple((i.latitude, i.longitude) for i in insumos))
    if key not in _distance_matrix_cache:
        origin = ORIGINS[city]
        coords = [origin] + [(i.latitude, i.longitude) for i in insumos]
        _distance_matrix_cache[key] = DistanceMatrix(coords, coordinate_type="gps")
    return _distance_matrix_cache[key]

def _nsga2_solutions_from_population(
    population,
    *,
    origin: tuple[float, float],
    distance_matrix: DistanceMatrix,
    veiculos: list[VeiculoData],
    balance_metric,
) -> list[SolucaoResult]:
    fronts = fast_non_dominated_sort(population)
    front_0 = fronts[0] if fronts else []
    front_0.sort(key=lambda ind: ind.total_distance)

    seen: set[tuple] = set()
    unique = []
    for ind in front_0:
        key = tuple(g.id if hasattr(g, "id") else f"SEP{g.index}" for g in ind.chromosome)
        if key not in seen:
            seen.add(key)
            unique.append(ind)

    archetype_pairs = collect_nsga2_archetype_pairs(unique, balance_metric=balance_metric)
    results: list[SolucaoResult] = []

    veiculo_ids = [v.id for v in veiculos]

    for ranking, (individual, objetivo_destaque) in enumerate(archetype_pairs, start=1):
        routes = individual.decode_routes()
        roteiros: list[RoteiroResult] = []

        for vehicle_idx, route in enumerate(routes):
            vid = veiculo_ids[vehicle_idx] if vehicle_idx < len(veiculo_ids) else vehicle_idx

            if not route:
                roteiros.append(
                    RoteiroResult(
                        veiculo_id=vid,
                        distancia_total_m=0.0,
                        prioridade_penalty=0.0,
                        paradas=[],
                    )
                )
                continue

            route_coords = [s.coord for s in route]
            dist = calculate_distance(route_coords, origin, distance_matrix=distance_matrix)
            penalty = weighted_inversion_penalty([s.priority for s in route])

            paradas = [
                ParadaResult(insumo_id=stop.id, sequencia=order)
                for order, stop in enumerate(route, start=1)
            ]
            roteiros.append(
                RoteiroResult(
                    veiculo_id=vid,
                    distancia_total_m=round(dist, 2),
                    prioridade_penalty=round(penalty, 4),
                    paradas=paradas,
                )
            )

        results.append(
            SolucaoResult(
                fitness_distancia=round(individual.total_distance, 2),
                fitness_prioridade=individual.total_priority_penalty,
                ranking=ranking,
                objetivo_destaque=objetivo_destaque,
                roteiros=roteiros,
            )
        )

    return results


def _tps_solution_from_population(
    population,
    *,
    origin: tuple[float, float],
    distance_matrix: DistanceMatrix,
    veiculos: list[VeiculoData],
    best_metrics: dict,
) -> SolucaoResult:
    best_individual = population[0]
    routes = split_routes(best_individual)

    roteiros: list[RoteiroResult] = []
    total_distancia_operacao = 0.0
    for vehicle_idx, route in enumerate(routes):
        veiculo_obj = veiculos[vehicle_idx] if vehicle_idx < len(veiculos) else None
        vid = veiculo_obj.id if veiculo_obj else vehicle_idx

        if not route:
            roteiros.append(
                RoteiroResult(
                    veiculo_id=vid,
                    distancia_total_m=0.0,
                    prioridade_penalty=0.0,
                    paradas=[],
                )
            )
            continue

        path_coords = [(s.latitude, s.longitude) for s in route]
        dist_m = calculate_distance(
            path=path_coords,
            origin=origin,
            distance_matrix=distance_matrix,
        )
        total_distancia_operacao += dist_m

        priorities_list = [int(s.prioridade) for s in route]
        penalty = weighted_inversion_penalty(priorities_list)

        paradas = [
            ParadaResult(insumo_id=stop.id, sequencia=order)
            for order, stop in enumerate(route, start=1)
        ]
        roteiros.append(
            RoteiroResult(
                veiculo_id=vid,
                distancia_total_m=round(dist_m, 2),
                prioridade_penalty=round(penalty, 4),
                paradas=paradas,
            )
        )

    return SolucaoResult(
        fitness_distancia=round(total_distancia_operacao, 2),
        fitness_prioridade=round(best_metrics.get("prioridade_penalty", 0.0), 4),
        ranking=4,
        objetivo_destaque="tsp",
        roteiros=roteiros,
    )


def execute_run(spec: RunSpec) -> list[dict]:
    """Execute one algorithm run and return a list of result row dicts (checkpoint snapshots)."""
    random.seed(f"{os.getpid()}-{spec.run_id}")
    origin = ORIGINS[spec.city]
    insumos = spec.insumos
    veiculos = spec.veiculos
    n_stops = len(insumos)
    insumo_map = {i.id: i for i in insumos}
    veiculo_map = {v.id: v for v in veiculos}

    dm_metrics = get_distance_matrix(spec.city, insumos)
    profile = spec.operator_profile

    def _row_from_solution(sol: SolucaoResult, *, gen_completed: int, wall_s: float) -> dict:
        metrics = extract_metrics(sol, insumo_map, veiculo_map, origin, dm_metrics)
        return {
            "algorithm": spec.algorithm,
            "city": spec.city,
            "n_stops": n_stops,
            "n_vehicles": spec.n_vehicles,
            "population_size": spec.population_size,
            "n_generations": gen_completed,
            "run_id": spec.run_id,
            "wall_time_s": round(wall_s, 3),
            "fitness_distancia": sol.fitness_distancia,
            "fitness_prioridade": sol.fitness_prioridade,
            "objetivo_destaque": sol.objetivo_destaque,
            "population_strategy": spec.population_strategy,
            "operator_profile": profile["name"],
            "mutation_probability": profile.get("mutation_probability"),
            "two_opt_cadence": profile.get("two_opt_cadence"),
            "two_opt_n_individuals": profile.get("two_opt_n_individuals"),
            "hybrid_ox_prob": profile.get("hybrid_ox_prob"),
            "hybrid_cluster_prob": profile.get("hybrid_cluster_prob"),
            "hybrid_bri_prob": profile.get("hybrid_bri_prob"),
            "two_opt_enabled": profile.get("two_opt_enabled"),
            "selection_method": profile.get("selection_method"),
            "crossover_method": profile.get("crossover_method"),
            "mutation_method": profile.get("mutation_method"),
            **metrics,
        }

    rows: list[dict] = []

    t0 = time.perf_counter()

    if spec.algorithm == "nsga2":
        p = spec.operator_profile
        config = NSGA2Config(
            population_size=spec.population_size,
            n_generations=N_GENERATIONS,
            population_strategy=spec.population_strategy,
            mutation_probability=p["mutation_probability"],
            two_opt_enabled=p["two_opt_enabled"],
            two_opt_cadence=p["two_opt_cadence"] or 1,
            two_opt_n_individuals=p["two_opt_n_individuals"] or 0,
        )
        population, dm_nsga = init_nsga2_population(insumos, veiculos, origin, config)

        for gen in range(N_GENERATIONS):
            population = nsga2_generation(population, origin, dm_nsga, config, gen, veiculos)
            gen_completed = gen + 1
            if gen_completed % CHECKPOINT_INTERVAL == 0:
                wall_s = time.perf_counter() - t0
                solutions = _nsga2_solutions_from_population(
                    population,
                    origin=origin,
                    distance_matrix=dm_nsga,
                    veiculos=veiculos,
                    balance_metric=config.balance_metric,
                )
                for sol in solutions:
                    rows.append(_row_from_solution(sol, gen_completed=gen_completed, wall_s=wall_s))
    else:
        p = spec.operator_profile
        config = TPSConfig(
            population_size=spec.population_size,
            n_generations=N_GENERATIONS,
            population_strategy=spec.population_strategy,

            selection_method=p.get("selection_method", "hybrid"),
            crossover_method=p.get("crossover_method", "hybrid"),
            mutation_method=p.get("mutation_method", "hybrid"),

            mutation_probability=p.get("mutation_probability", 0.3),

            hybrid_ox_prob=p.get("hybrid_ox_prob", 0.3),
            hybrid_cluster_prob=p.get("hybrid_cluster_prob", 0.3),
            hybrid_bri_prob=p.get("hybrid_bri_prob", 0.4),

            hybrid_mutation_swap=p.get("hybrid_mutation_swap", 0.25),
            hybrid_mutation_inversion=p.get("hybrid_mutation_inversion", 0.25),
            hybrid_mutation_relocation=p.get("hybrid_mutation_relocation", 0.25),
            hybrid_mutation_delimiter=p.get("hybrid_mutation_delimiter", 0.25),
        )

        population, dm_tps = init_tps_population(insumos, veiculos, origin, config)
        normalizer = FitnessNormalizer()
        penalty = AdaptivePenalty()
        best_metrics: dict = {}

        for gen in range(N_GENERATIONS):
            population, best_metrics = tps_multi_generation(
                population,
                origin,
                dm_tps,
                gen,
                config,
                veiculos,
                normalizer,
                penalty,
            )
            gen_completed = gen + 1
            if gen_completed % CHECKPOINT_INTERVAL == 0:
                wall_s = time.perf_counter() - t0
                sol = _tps_solution_from_population(
                    population,
                    origin=origin,
                    distance_matrix=dm_tps,
                    veiculos=veiculos,
                    best_metrics=best_metrics,
                )
                rows.append(_row_from_solution(sol, gen_completed=gen_completed, wall_s=wall_s))

    return rows


# ── Pause / resume via keyboard ───────────────────────────────────────────────

class PauseController:
    """
    Simple pause/resume using a background thread that reads lines from stdin.

    Type 'p' + Enter to toggle pause. No raw-mode or signal manipulation —
    Ctrl+C works normally at all times.
    """

    def __init__(self) -> None:
        self._paused = threading.Event()  # set = currently paused
        self._thread = threading.Thread(target=self._listen, daemon=True)
        self._get_progress: threading.Callable[[], str] | None = None

    def start(self, get_progress: threading.Callable[[], str] | None = None) -> None:
        self._get_progress = get_progress
        if sys.stdin.isatty():
            self._thread.start()

    def stop(self) -> None:
        pass  # daemon thread exits with the process

    @property
    def pause_requested(self) -> bool:
        return self._paused.is_set()

    def block_until_resumed(self) -> None:
        """Call only after all in-flight work has been drained. Blocks until resumed."""
        print("\n⏸  Paused. Type 'p' + Enter to resume.", flush=True)
        while self._paused.wait(timeout=0.1):
            pass
        print("▶  Resumed.\n", flush=True)

    def _listen(self) -> None:
        while True:
            try:
                line = input()
            except EOFError:
                return
            if line.strip().lower() == "p":
                if self._paused.is_set():
                    self._paused.clear()
                else:
                    self._paused.set()
                    progress = f" ({self._get_progress()})" if self._get_progress else ""
                    print(f"\n⏸  Pause requested{progress} — will pause after in-flight runs finish…", flush=True)


# ── Thread-safe CSV writer ────────────────────────────────────────────────────

class IncrementalCSVWriter:
    """Append rows one at a time, flushing after each write."""

    def __init__(self, path: str, columns: list[str], buffer_size: int = 10):
        self._path = path
        self._columns = columns
        self._buffer_size = buffer_size
        self._buffer: list[dict] = []
        self._lock = threading.Lock()

        self._fp = open(path, "w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._fp, fieldnames=columns)
        self._writer.writeheader()

    def write_rows(self, rows: Sequence[dict]) -> None:
        if not rows:
            return
        with self._lock:
            self._buffer.extend(rows)
            if len(self._buffer) >= self._buffer_size:
                self._flush_locked()

    def _flush_locked(self) -> None:
        for row in self._buffer:
            self._writer.writerow(row)
        self._fp.flush()
        os.fsync(self._fp.fileno())  # garante escrita física
        self._buffer.clear()

    def close(self) -> None:
        with self._lock:
            if self._buffer:
                self._flush_locked()
            self._fp.close()


# ── Main ──────────────────────────────────────────────────────────────────────

@dataclass
class ScenarioData:
    """Pre-loaded, capacity-validated data for a (city, n_vehicles) pair."""
    city: str
    n_vehicles: int
    insumos: list[InsumoData]  # already trimmed
    veiculos: list[VeiculoData]
    n_stops_original: int
    n_stops_trimmed: int

    @property
    def was_trimmed(self) -> bool:
        return self.n_stops_trimmed < self.n_stops_original


def preload_scenario_data() -> dict[tuple[str, int], ScenarioData]:
    """Load and capacity-check all (city, n_vehicles) combinations upfront."""
    data: dict[tuple[str, int], ScenarioData] = {}
    for city, n_veh in product(CITIES, FLEET_SIZES):
        insumos_raw = load_insumos(city)
        veiculos = load_vehicles(n_veh)
        insumos_trimmed = trim_to_fleet_capacity(insumos_raw, veiculos)
        data[(city, n_veh)] = ScenarioData(
            city=city,
            n_vehicles=n_veh,
            insumos=insumos_trimmed,
            veiculos=veiculos,
            n_stops_original=len(insumos_raw),
            n_stops_trimmed=len(insumos_trimmed),
        )
    return data


def build_run_specs(n_runs: int, scenario_data: dict[tuple[str, int], ScenarioData]) -> list[RunSpec]:
    specs: list[RunSpec] = []

    for city, n_veh, pop in product(CITIES, FLEET_SIZES, POPULATION_SIZES):
        sd = scenario_data[(city, n_veh)]

        for _ in range(n_runs):
            run_id = uuid4().hex[:12]

            # ================= TPS =================
            for strat in TPS_POPULATION_STRATEGIES:
                for profile in TPS_OPERATOR_PROFILES:
                    specs.append(RunSpec(
                        algorithm="tps",
                        city=city,
                        n_vehicles=n_veh,
                        population_size=pop,
                        run_id=run_id,
                        operator_profile=profile,
                        population_strategy=strat,  # NOVO
                        insumos=sd.insumos,
                        veiculos=sd.veiculos,
                    ))

            # ================= NSGA-II =================
            for strat in NSGA_POPULATION_STRATEGIES:
                for profile in NSGA_OPERATOR_PROFILES:
                    specs.append(RunSpec(
                        algorithm="nsga2",
                        city=city,
                        n_vehicles=n_veh,
                        population_size=pop,
                        run_id=run_id,
                        operator_profile=profile,
                        population_strategy=strat,  # NOVO
                        insumos=sd.insumos,
                        veiculos=sd.veiculos,
                    ))

    return specs


def print_scenario_list(
        scenario_data: dict[tuple[str, int], ScenarioData],
        n_runs: int,
        total_specs: int,
) -> None:
    """Print capacity-validated scenario data before execution."""
    # Pre-build stops labels so we can size the column correctly
    stops_labels: dict[tuple[str, int], str] = {}
    for city, n_veh in product(CITIES, FLEET_SIZES):
        sd = scenario_data[(city, n_veh)]
        if sd.was_trimmed:
            stops_labels[(city, n_veh)] = f"{sd.n_stops_trimmed} (trimmed {sd.n_stops_original}→{sd.n_stops_trimmed})"
        else:
            stops_labels[(city, n_veh)] = str(sd.n_stops_trimmed)
    stops_col_w = max(len(v) for v in stops_labels.values())

    header = (
        f"  {'algorithm':<10} {'city':<14} {'n_vehicles':>10}  "
        f"{'n_stops':<{stops_col_w}}  {'pop':>6} {'gen':>6}  {'runs':>5}"
    )
    sep = "  " + "-" * (len(header) - 2)
    n_unique = len(CITIES) * len(FLEET_SIZES) * len(POPULATION_SIZES) * 2  # 2 algos
    print(f"\nScenarios to run ({n_unique} unique × {n_runs} runs each = {total_specs} total):")
    print(sep)
    print(header)
    print(sep)
    for city, n_veh, pop in product(CITIES, FLEET_SIZES, POPULATION_SIZES):
        label = stops_labels[(city, n_veh)]
        for algo in ("nsga2", "tps"):
            print(
                f"  {algo:<10} {city:<14} {n_veh:>10}  "
                f"{label:<{stops_col_w}}  {pop:>6} {N_GENERATIONS:>6}  {n_runs:>5}"
            )
    print(sep)
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark NSGA-II vs TPS")
    parser.add_argument("--runs", type=int, default=10, help="Repetitions per scenario (default: 10)")
    parser.add_argument("--parallel", action="store_true", help="Run scenarios in parallel (wall_time less reliable)")
    parser.add_argument("--verbose", action="store_true", help="Show per-generation logs from NSGA-II and TPS engines")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if not args.verbose:
        logging.getLogger("app.ga.nsga2.engine").setLevel(logging.WARNING)
        logging.getLogger("app.ga.tps_multi.tps_engine").setLevel(logging.WARNING)

    results_dir = os.path.join(os.path.dirname(__file__), "..", "results")
    os.makedirs(results_dir, exist_ok=True)

    mode = "parallel" if args.parallel else "sequential"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = os.path.join(results_dir, f"benchmark_{ts}_{mode}.csv")

    logger.info("Loading and validating scenario data…")
    scenario_data = preload_scenario_data()

    specs = build_run_specs(args.runs, scenario_data)
    total = len(specs)

    print_scenario_list(scenario_data, args.runs, total)
    logger.info("Starting benchmark: %d runs (%s), output → %s", total, mode, out_path)
    if sys.stdin.isatty():
        print("  Type 'p' + Enter at any time to pause after the current run finishes.\n")

    pauser = PauseController()
    writer = IncrementalCSVWriter(out_path, CSV_COLUMNS)
    done = 0

    try:
        if args.parallel:
            n_workers = math.ceil((os.cpu_count() or 1) * 0.5)
            logger.info("Using %d workers", n_workers)
            with ProcessPoolExecutor(max_workers=n_workers) as pool:
                remaining = list(specs)
                in_flight: dict = {}

                pauser.start(
                    get_progress=lambda: f"{done + len(in_flight)} done or running, {len(remaining)} queued, {total} total")

                def _collect_one() -> None:
                    """Wait for one future to finish, record it, remove from in_flight."""
                    for future in as_completed(list(in_flight)):
                        spec = in_flight.pop(future)
                        try:
                            rows = future.result()
                            writer.write_rows(rows)
                            done_ref[0] += 1
                            logger.info("[%d/%d] %s %s nv=%d pop=%d gens=%d run_id=%s → %d rows",
                                        done_ref[0], total, spec.algorithm, spec.city,
                                        spec.n_vehicles, spec.population_size,
                                        N_GENERATIONS, spec.run_id, len(rows))
                        except Exception:
                            done_ref[0] += 1
                            logger.exception("Run failed: %s", spec)
                        break  # one at a time

                done_ref = [0]  # mutable int accessible inside _collect_one

                # Fill initial window
                while remaining and len(in_flight) < n_workers:
                    spec = remaining.pop(0)
                    in_flight[pool.submit(execute_run, spec)] = spec

                while in_flight or remaining:
                    _collect_one()

                    if pauser.pause_requested:
                        # Drain all remaining in-flight work before blocking
                        while in_flight:
                            _collect_one()
                        pauser.block_until_resumed()

                    # Refill window after pause (or normally)
                    while remaining and len(in_flight) < n_workers:
                        spec = remaining.pop(0)
                        in_flight[pool.submit(execute_run, spec)] = spec

            done = done_ref[0]
        else:
            seq_remaining = list(specs)
            pauser.start(get_progress=lambda: f"{done} done, {len(seq_remaining)} remaining, {total} total")
            while seq_remaining:
                spec = seq_remaining.pop(0)
                try:
                    rows = execute_run(spec)
                    writer.write_rows(rows)
                    done += 1
                    logger.info("[%d/%d] %s %s nv=%d pop=%d gens=%d run_id=%s → %d rows",
                                done, total, spec.algorithm, spec.city,
                                spec.n_vehicles, spec.population_size,
                                N_GENERATIONS, spec.run_id, len(rows))
                except Exception:
                    done += 1
                    logger.exception("Run failed: %s", spec)
                if pauser.pause_requested:
                    pauser.block_until_resumed()
    finally:
        pauser.stop()
        writer.close()

    logger.info("Benchmark complete. Results: %s", out_path)


if __name__ == "__main__":
    main()
