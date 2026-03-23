import pytest

pytestmark = pytest.mark.asyncio

async def test_create_and_list_vehicles(client):
    payload = {
        "placa": "ABC1234",
        "capacidade_kg": 1000,
        "volume_m3": 12,
        "velocidade_media_kmh": 60,
        "custo_por_km": 2.5
    }

    create = await client.post("/veiculos/", json=payload)
    assert create.status_code == 201
    data = create.json()
    assert data["placa"] == payload["placa"]

    list_resp = await client.get("/veiculos/")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1


async def test_get_vehicle_by_id(client):
    payload = {
        "placa": "XYZ9999",
        "capacidade_kg": 800,
        "volume_m3": 10,
        "velocidade_media_kmh": 60,
        "custo_por_km": 2.5
    }
    create = await client.post("/veiculos/", json=payload)
    vid = create.json()["id"]

    get_resp = await client.get(f"/veiculos/{vid}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == vid


async def test_delete_vehicle(client):
    payload = {
        "placa": "DEL1234",
        "capacidade_kg": 500,
        "volume_m3": 5,
        "velocidade_media_kmh": 60,
        "custo_por_km": 2.5
    }
    create = await client.post("/veiculos/", json=payload)
    vid = create.json()["id"]

    delete = await client.delete(f"/veiculos/{vid}")
    assert delete.status_code == 204

    get_resp = await client.get(f"/veiculos/{vid}")
    assert get_resp.status_code == 404