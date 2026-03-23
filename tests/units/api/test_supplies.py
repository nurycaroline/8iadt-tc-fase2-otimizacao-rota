import pytest
from unittest.mock import AsyncMock, patch

@pytest.fixture
def insumo_completo():
    """Helper para criar um objeto que satisfaça o InsumoResponse."""
    return {
        "id": 1,
        "nome": "Insumo Teste",
        "cidade": "sao paulo",
        "latitude": -23.55,
        "longitude": -46.63,
        "remedio": "Dipirona",
        "prioridade": 1,
        "volume_m3": 0.1,
        "peso_gr": 100
    }

@pytest.mark.anyio
@patch("app.api.routes.supplies.insumo_repo")
async def test_list_insumos(mock_repo, client,insumo_completo):
    # Configuração do Mock
    mock_repo.get_insumos = AsyncMock(return_value=[insumo_completo])

    response = await client.get("/insumos/?cidade=Sao Paulo")

    assert response.status_code == 200
    assert len(response.json()) == 1
    mock_repo.get_insumos.assert_called_once()
    args, kwargs = mock_repo.get_insumos.call_args
    assert kwargs["cidade"] == "sao paulo"

@pytest.mark.anyio
@patch("app.api.routes.supplies.insumo_repo")
async def test_read_insumo_success(mock_repo, client, insumo_completo):
    mock_repo.get_insumo = AsyncMock(return_value=insumo_completo)

    response = await client.get("/insumos/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1

@pytest.mark.anyio
@patch("app.api.routes.supplies.insumo_repo")
async def test_read_insumo_not_found(mock_repo, client):
    mock_repo.get_insumo = AsyncMock(return_value=None)

    response = await client.get("/insumos/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Insumo não encontrado"

@pytest.mark.anyio
@patch("app.api.routes.supplies.insumo_repo")
async def test_create_insumo(mock_repo, client, insumo_completo):
    payload = {
        "nome": "Novo Insumo",
        "cidade": "Rio",
        "prioridade": 1,
        "latitude": -22.9,
        "longitude": -43.2,
        "remedio": "Dipirona",
        "volume_m3": 0.1,
        "peso_gr": 100
    }
    mock_repo.create_insumo = AsyncMock(return_value={"id": 1, **payload})

    response = await client.post("/insumos/", json=payload)

    assert response.status_code == 201
    assert response.json()["remedio"] == "Dipirona"

@pytest.mark.anyio
@patch("app.api.routes.supplies.insumo_repo")
async def test_update_insumo_success(mock_repo, client, insumo_completo):
    payload = {
        "nome": "Update",
        "cidade": "Rio",
        "latitude": -22.9,
        "longitude": -43.1,
        "remedio": "Aspirina",
        "prioridade": 1,
        "volume_m3": 0.2,
        "peso_gr": 200
    }
    mock_repo.update_insumo = AsyncMock(return_value={**insumo_completo, **payload})

    response = await client.put("/insumos/1", json=payload)

    assert response.status_code == 200
    assert response.json()["remedio"] == "Aspirina"

@pytest.mark.anyio
@patch("app.api.routes.supplies.insumo_repo")
async def test_delete_insumo_success(mock_repo, client):
    mock_repo.delete_insumo = AsyncMock(return_value=True)

    response = await client.delete("/insumos/1")

    assert response.status_code == 204

@pytest.mark.anyio
@patch("app.api.routes.supplies.insumo_repo")
async def test_delete_insumo_not_found(mock_repo, client):
    mock_repo.delete_insumo = AsyncMock(return_value=False)

    response = await client.delete("/insumos/999")

    assert response.status_code == 404