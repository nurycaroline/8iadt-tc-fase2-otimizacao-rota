import pytest
from unittest.mock import AsyncMock, patch

@pytest.fixture
def veiculo_completo():
    """Helper para criar um objeto que satisfaça o VeiculoResponse."""
    return {
        "id": 1,
        "placa": "ABC-1234",
        "capacidade_kg": 1000.0,
        "volume_m3": 10.0,
        "velocidade_media_kmh": 60,
        "custo_por_km": 2.5
    }

@pytest.mark.anyio
@patch("app.api.routes.vehicles.veiculo_repo")
async def test_list_veiculos(mock_repo, client, veiculo_completo):
    # Mock retorna uma lista de veículos
    mock_repo.get_veiculos = AsyncMock(return_value=[veiculo_completo])

    response = await client.get("/veiculos/")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["placa"] == "ABC-1234"

@pytest.mark.anyio
@patch("app.api.routes.vehicles.veiculo_repo")
async def test_read_veiculo_success(mock_repo, client, veiculo_completo):
    mock_repo.get_veiculo = AsyncMock(return_value=veiculo_completo)

    response = await client.get("/veiculos/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1

@pytest.mark.anyio
@patch("app.api.routes.vehicles.veiculo_repo")
async def test_read_veiculo_not_found(mock_repo, client):
    mock_repo.get_veiculo = AsyncMock(return_value=None)

    response = await client.get("/veiculos/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Veículo não encontrado"

@pytest.mark.anyio
@patch("app.api.routes.vehicles.veiculo_repo")
async def test_create_veiculo(mock_repo, client, veiculo_completo):
    payload = {
        "placa": "XYZ-9999",
        "capacidade_kg": 500.0,
        "volume_m3": 5.0,
        "velocidade_media_kmh": 50,
        "custo_por_km": 1.8
    }
    # O mock retorna o objeto criado com ID
    mock_repo.create_veiculo = AsyncMock(return_value={"id": 2, **payload})

    response = await client.post("/veiculos/", json=payload)

    assert response.status_code == 201
    assert response.json()["id"] == 2
    assert response.json()["placa"] == "XYZ-9999"

@pytest.mark.anyio
@patch("app.api.routes.vehicles.veiculo_repo")
async def test_update_veiculo_success(mock_repo, client, veiculo_completo):
    payload = {
        "placa": "UPD-1111",
        "capacidade_kg": 1500.0,
        "volume_m3": 15.0,
        "velocidade_media_kmh": 70,
        "custo_por_km": 3.0
    }
    mock_repo.update_veiculo = AsyncMock(return_value={"id": 1, **payload})

    response = await client.put("/veiculos/1", json=payload)

    assert response.status_code == 200
    assert response.json()["placa"] == "UPD-1111"

@pytest.mark.anyio
@patch("app.api.routes.vehicles.veiculo_repo")
async def test_delete_veiculo_success(mock_repo, client):
    mock_repo.delete_veiculo = AsyncMock(return_value=True)

    response = await client.delete("/veiculos/1")

    assert response.status_code == 204

@pytest.mark.anyio
@patch("app.api.routes.vehicles.veiculo_repo")
async def test_delete_veiculo_not_found(mock_repo, client):
    mock_repo.delete_veiculo = AsyncMock(return_value=False)

    response = await client.delete("/veiculos/999")

    assert response.status_code == 404