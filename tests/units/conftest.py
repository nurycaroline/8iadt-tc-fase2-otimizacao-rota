import pytest
from unittest.mock import MagicMock

from httpx import ASGITransport, AsyncClient

from app.api.main import app


@pytest.fixture
def mock_insumos():
    insumos = []
    for i in range(10): # Fixado em 10 para os cálculos baterem
        ins = MagicMock()
        ins.id = i
        ins.latitude = -23.5
        ins.longitude = -46.6
        ins.prioridade = 1
        ins.peso_gr = 100
        ins.volume_m3 = 0.1
        insumos.append(ins)
    return insumos

@pytest.fixture
def mock_ind(mock_insumos):
    # Rota com 10 itens, quebra no index 2:
    # Cluster 0: [0, 1] (tamanho 2)
    # Cluster 1: [2, 3, 4, 5, 6, 7, 8, 9] (tamanho 8)
    return {"rota": mock_insumos, "quebras": [2]}

@pytest.fixture
def mock_dist_matrix():
    m = MagicMock()
    m.get_distance.return_value = 1.0
    return m


@pytest.fixture
def mock_vehicles():
    # Criando dois veículos para testar o particionamento e capacidade
    v1 = MagicMock()
    v1.id = 1
    v1.capacidade_kg = 50.0
    v1.volume_m3 = 10.0

    v2 = MagicMock()
    v2.id = 2
    v2.capacidade_kg = 50.0
    v2.volume_m3 = 10.0

    return [v1, v2]

@pytest.fixture
def anyio_backend():
    return "asyncio"

@pytest.fixture
async def client():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as c:
        yield c