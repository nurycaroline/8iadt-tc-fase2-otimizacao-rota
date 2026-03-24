"""Cálculo de métricas de rota e de solução sem efeitos colaterais (sem banco nem rede).

O consumidor típico é a persistência após NSGA-II/TSP: cumulativos por parada, custo/tempo do
roteiro, indicadores agregados para prioridade 1 e texto para a UI.
"""

from __future__ import annotations

import math

from app.ga.distance_matrix import DistanceMatrix


def route_leg_cumulatives(
    origin: tuple[float, float],
    ordered_coords: list[tuple[float, float]],
    distance_matrix: DistanceMatrix,
    velocidade_kmh: float,
) -> list[tuple[float, float]]:
    """Cumulativos ao longo da sequência origem → 1ª parada → … → última parada.

    Para cada coordenada em ``ordered_coords`` (nessa ordem), soma as distâncias dos trechos usando
    a matriz (valores em **metros**), converte o total acumulado para **km** e deriva o tempo em
    **minutos** com velocidade constante ``velocidade_kmh``.

    Retorna uma lista do **mesmo tamanho** que ``ordered_coords``: cada item é
    ``(distancia_cumulativa_km, tempo_cumulativo_minutos)`` até aquela parada. Se ``ordered_coords``
    for vazia, retorna lista vazia. ``velocidade_kmh ≤ 0`` levanta ``ValueError``.
    """
    if velocidade_kmh <= 0:
        raise ValueError("velocidade_kmh must be positive")

    out: list[tuple[float, float]] = []
    prev = origin
    cumulative_m = 0.0

    for coord in ordered_coords:
        cumulative_m += distance_matrix.get_distance(prev, coord)
        cumulative_km = cumulative_m / 1000.0
        tempo_min = cumulative_km / velocidade_kmh * 60.0
        out.append((cumulative_km, tempo_min))
        prev = coord

    return out


def route_cost_and_time(
    distancia_total_m: float,
    custo_por_km: float,
    velocidade_kmh: float,
) -> tuple[float, float]:
    """Estima custo e duração do roteiro fechado a partir da distância total já conhecida.

    Entrada ``distancia_total_m`` em metros. Custo: km × ``custo_por_km``, arredondado a **duas**
    casas decimais (R$). Tempo: km ÷ ``velocidade_kmh`` × 60 (minutos), sem arredondar no custo
    além do passo acima. Distância zero dá ``(0.0, 0.0)``. ``velocidade_kmh ≤ 0`` levanta ``ValueError``.
    """
    if velocidade_kmh <= 0:
        raise ValueError("velocidade_kmh must be positive")

    custo_total_reais = round((distancia_total_m / 1000.0) * custo_por_km, 2)
    tempo_viagem_minutos = (distancia_total_m / 1000.0) / velocidade_kmh * 60.0
    return custo_total_reais, tempo_viagem_minutos


def p1_solution_percentiles(
    arrival_minutes: list[float],
) -> tuple[float | None, float | None, float | None]:
    """Indicadores de chegada das entregas **prioridade 1** numa solução (minutos de viagem, não horário).

    ``arrival_minutes``: um float por parada P1 — tempo **cumulativo** desde a origem **daquele**
    veículo até chegar naquela parada (igual a ``tempo_cumulativo_minutos`` no roteiro). Vários
    veículos geram vários valores; a ordem da lista é irrelevante.

    Ordena internamente; retorna ``(máximo, P75, P90)`` com percentis por ``ceil(p×n)−1``. Lista
    vazia → ``(None, None, None)``.
    """
    if not arrival_minutes:
        return (None, None, None)

    sorted_list = sorted(arrival_minutes)
    n = len(sorted_list)

    def _pct(p: float) -> float:
        idx = math.ceil(p * n) - 1
        return float(sorted_list[idx])

    p75 = _pct(0.75)
    p90 = _pct(0.90)
    ultima = float(sorted_list[-1])
    return (ultima, p75, p90)


def fmt_minutos(minutos: float | None) -> str:
    """Formata duração em minutos para exibição human-readable.

    Usa a parte inteira de ``minutos`` (trunca em direção a zero). Saída ``H:MM`` com minutos em
    dois dígitos (ex.: 90 → 1:30). Se ``minutos`` for ``None``, retorna o em-dash ``"—"``.
    """
    if minutos is None:
        return "—"

    total = int(minutos)
    h, m = divmod(total, 60)
    return f"{h}:{m:02d}"
