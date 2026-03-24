import pytest
from unittest.mock import MagicMock, patch
from app.ga.model.insumo_data import InsumoData
from app.ga.model.veiculo_data import VeiculoData
from app.ga.nsga2.config import NSGA2Config
from app.ga.nsga2.individual import Individual
from app.ga.individual import Stop
from app.services.optimization import _collect_nsga2_archetype_pairs, run_nsga2_optimization


@pytest.fixture
def mock_insumos():
    return [
        InsumoData(id=1, latitude=-23.55, longitude=-46.63, prioridade=1, peso_gr=100, volume_m3=0.1),
        InsumoData(id=2, latitude=-23.56, longitude=-46.64, prioridade=3, peso_gr=100, volume_m3=0.1)
    ]


def test_collect_nsga2_archetype_pairs_labelling():
    """Valida a lógica de rotulagem do Pareto Front."""
    ind_dist = MagicMock(spec=Individual);
    ind_dist.total_distance = 10;
    ind_dist.total_priority_penalty = 100
    ind_prio = MagicMock(spec=Individual);
    ind_prio.total_distance = 100;
    ind_prio.total_priority_penalty = 10
    ind_bal = MagicMock(spec=Individual);
    ind_bal.total_distance = 50;
    ind_bal.total_priority_penalty = 50

    unique = [ind_dist, ind_prio, ind_bal]
    tags = {lab for _, lab in _collect_nsga2_archetype_pairs(unique, balance_metric="sum_normalized")}

    assert tags == {"distancia", "prioridade", "equilibrada"}


@pytest.mark.asyncio
@patch("app.services.optimization.nsga2_generation")
@patch("app.services.optimization.fast_non_dominated_sort")
async def test_run_optimization_flow(mock_sort, mock_gen, mock_insumos):
    """Testa se o serviço orquestra a população inicial e as gerações."""

    # Pega a coordenada real do primeiro insumo do mock
    coord_real = (mock_insumos[0].latitude, mock_insumos[0].longitude)

    # Setup do mock do indivíduo
    mock_ind = MagicMock(spec=Individual)
    mock_ind.total_distance = 5000.0
    mock_ind.total_priority_penalty = 0.5
    mock_ind.chromosome = []

    # AJUSTE AQUI: Use a coord_real em vez de (0, 0)
    mock_ind.decode_routes.return_value = [[
        Stop(id=1, coord=coord_real, priority=1)
    ]]

    mock_gen.return_value = [mock_ind]
    mock_sort.return_value = [[mock_ind]]  # Rank 0

    veiculos = [VeiculoData(id=1, capacidade_kg=100, volume_m3=10)]

    # Agora a DistanceMatrix encontrará a coordenada no mapeamento interno
    results = run_nsga2_optimization(
        mock_insumos,
        veiculos,
        config=NSGA2Config(n_generations=1)
    )

    assert len(results) == 1
    assert results[0].fitness_distancia == 5000.0
    assert results[0].objetivo_destaque == "ambos"


def test_nsga2_config_has_no_top_n_results():
    assert "top_n_results" not in NSGA2Config().to_dict()


def test_collect_archetype_pairs_orders_labels():
    """distancia → prioridade → equilibrada when all three exist."""
    ind_dist = MagicMock(spec=Individual)
    ind_dist.total_distance = 10.0
    ind_dist.total_priority_penalty = 100.0
    ind_prio = MagicMock(spec=Individual)
    ind_prio.total_distance = 100.0
    ind_prio.total_priority_penalty = 10.0
    ind_bal = MagicMock(spec=Individual)
    ind_bal.total_distance = 55.0
    ind_bal.total_priority_penalty = 55.0
    unique = [ind_dist, ind_prio, ind_bal]
    pairs = _collect_nsga2_archetype_pairs(unique, balance_metric="sum_normalized")
    assert [p[1] for p in pairs] == ["distancia", "prioridade", "equilibrada"]


@pytest.mark.asyncio
@patch("app.services.optimization.nsga2_generation")
@patch("app.services.optimization.fast_non_dominated_sort")
async def test_priority_archetype_from_full_deduped_front(
    mock_sort, mock_gen, mock_insumos
):
    """Melhor prioridade global deve ser encontrada mesmo após muitas rotas únicas por distância."""
    coord_real = (mock_insumos[0].latitude, mock_insumos[0].longitude)
    stop_kw = dict(coord=coord_real, priority=1, peso_gr=100, volume_m3=0.1)

    def make_mock(sid: int, dist: float, prio: float) -> MagicMock:
        m = MagicMock(spec=Individual)
        m.total_distance = dist
        m.total_priority_penalty = prio
        m.chromosome = [Stop(id=sid, **stop_kw)]
        m.decode_routes.return_value = [[Stop(id=sid, **stop_kw)]]
        return m

    # Cinco cromossomos distintos; o melhor em prioridade é o último na ordenação por distância.
    mocks = [
        make_mock(1, 100.0, 50.0),
        make_mock(2, 110.0, 40.0),
        make_mock(3, 120.0, 30.0),
        make_mock(4, 130.0, 20.0),
        make_mock(5, 140.0, 1.0),
    ]
    mock_gen.return_value = mocks
    mock_sort.return_value = [mocks]

    veiculos = [VeiculoData(id=1, capacidade_kg=100, volume_m3=10)]
    results = run_nsga2_optimization(
        mock_insumos,
        veiculos,
        config=NSGA2Config(n_generations=1, balance_metric="sum_normalized"),
    )

    assert len(results) <= 3
    by_tag = {r.objetivo_destaque: r for r in results}
    assert by_tag["distancia"].fitness_distancia == 100.0
    assert by_tag["prioridade"].fitness_prioridade == 1.0


@pytest.mark.asyncio
@patch("app.services.optimization.nsga2_generation")
@patch("app.services.optimization.fast_non_dominated_sort")
async def test_two_unique_routes_no_equilibrada(mock_sort, mock_gen, mock_insumos):
    coord_real = (mock_insumos[0].latitude, mock_insumos[0].longitude)
    stop_kw = dict(coord=coord_real, priority=1, peso_gr=100, volume_m3=0.1)

    m0 = MagicMock(spec=Individual)
    m0.total_distance = 10.0
    m0.total_priority_penalty = 100.0
    m0.chromosome = [Stop(id=1, **stop_kw)]
    m0.decode_routes.return_value = [[Stop(id=1, **stop_kw)]]

    m1 = MagicMock(spec=Individual)
    m1.total_distance = 20.0
    m1.total_priority_penalty = 5.0
    m1.chromosome = [Stop(id=2, **stop_kw)]
    m1.decode_routes.return_value = [[Stop(id=2, **stop_kw)]]

    mock_gen.return_value = [m0, m1]
    mock_sort.return_value = [[m0, m1]]

    veiculos = [VeiculoData(id=1, capacidade_kg=100, volume_m3=10)]
    results = run_nsga2_optimization(
        mock_insumos,
        veiculos,
        config=NSGA2Config(n_generations=1, balance_metric="sum_normalized"),
    )

    assert len(results) == 2
    assert all(r.objetivo_destaque != "equilibrada" for r in results)


@pytest.mark.asyncio
@patch("app.services.optimization.nsga2_generation")
@patch("app.services.optimization.fast_non_dominated_sort")
async def test_ambos_plus_equilibrada_second_row(mock_sort, mock_gen, mock_insumos):
    coord_real = (mock_insumos[0].latitude, mock_insumos[0].longitude)
    stop_kw = dict(coord=coord_real, priority=1, peso_gr=100, volume_m3=0.1)

    def mk(sid: int, d: float, p: float):
        m = MagicMock(spec=Individual)
        m.total_distance = d
        m.total_priority_penalty = p
        m.chromosome = [Stop(id=sid, **stop_kw)]
        m.decode_routes.return_value = [[Stop(id=sid, **stop_kw)]]
        return m

    mocks = [mk(1, 10.0, 10.0), mk(2, 20.0, 20.0), mk(3, 30.0, 30.0)]
    mock_gen.return_value = mocks
    mock_sort.return_value = [mocks]

    veiculos = [VeiculoData(id=1, capacidade_kg=100, volume_m3=10)]
    results = run_nsga2_optimization(
        mock_insumos,
        veiculos,
        config=NSGA2Config(n_generations=1, balance_metric="sum_normalized"),
    )

    tags = {r.objetivo_destaque for r in results}
    assert tags == {"ambos", "equilibrada"}
    assert len(results) == 2