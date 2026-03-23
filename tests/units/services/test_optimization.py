import pytest
from unittest.mock import MagicMock, patch
from app.ga.model.insumo_data import InsumoData
from app.ga.model.veiculo_data import VeiculoData
from app.ga.nsga2.config import NSGA2Config
from app.ga.nsga2.individual import Individual
from app.ga.individual import Stop
from app.services.optimization import _assign_objetivo_destaque, run_nsga2_optimization


@pytest.fixture
def mock_insumos():
    return [
        InsumoData(id=1, latitude=-23.55, longitude=-46.63, prioridade=1, peso_gr=100, volume_m3=0.1),
        InsumoData(id=2, latitude=-23.56, longitude=-46.64, prioridade=3, peso_gr=100, volume_m3=0.1)
    ]


def test_assign_objetivo_destaque_logic():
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
    labels = _assign_objetivo_destaque(unique)

    assert "distancia" in labels
    assert "prioridade" in labels
    assert "equilibrada" in labels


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