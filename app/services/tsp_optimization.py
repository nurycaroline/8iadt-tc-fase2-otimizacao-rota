from typing import Tuple

from app.ga.distance_matrix import DistanceMatrix
from app.ga.fitness import calculate_distance, weighted_inversion_penalty
from app.ga.model.insumo_data import InsumoData
from app.ga.model.parada_result import ParadaResult
from app.ga.model.roteiro_result import RoteiroResult
from app.ga.model.solucao_result import SolucaoResult
from app.ga.model.veiculo_data import VeiculoData
from app.ga.tps_multi.tps_config import TPSConfig
from app.ga.tps_multi.tps_engine import tps_multi_generation, split_routes
from app.ga.tps_multi.tps_population import generate_initial_population_delimiter

ORIGIN: Tuple[float, float] = (-23.5505, -46.6333)


def run_tsp_optimization(
    insumos: list[InsumoData],
    veiculos: list[VeiculoData],
    origin: Tuple[float, float] = ORIGIN,
    config: TPSConfig | None = None,
) -> list[SolucaoResult]:
    if config is None:
        config = TPSConfig()

    if not insumos:
        return []

    origem_dict = {
        "id": 0,
        "latitude": origin[0],
        "longitude": origin[1],
        "prioridade": 0,
        "volume_m3": 0,
        "peso_gr": 0,
    }
    insumos_com_origem = [InsumoData(**origem_dict)] + insumos

    all_locations = [(d.latitude, d.longitude) for d in insumos_com_origem]

    config.population_size = len(insumos_com_origem) * 3  # Heuristic: population size proportional to number of cities
    distance_matrix = DistanceMatrix(all_locations, coordinate_type="gps")

    population = generate_initial_population_delimiter(insumos, veiculos, distance_matrix, config)

    best_metrics = {}

    for _gen in range(config.n_generations):
        population, best_metrics = tps_multi_generation(
            population, origin, distance_matrix, config, veiculos
        )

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

        # Montagem das paradas para o retorno da API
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

    solucao = SolucaoResult(
        fitness_distancia=round(total_distancia_operacao, 2),
        fitness_prioridade=round(best_metrics.get('prioridade_penalty', 0.0), 4),
        ranking=4,
        objetivo_destaque="tsp",
        roteiros=roteiros,
    )

    return [solucao]
