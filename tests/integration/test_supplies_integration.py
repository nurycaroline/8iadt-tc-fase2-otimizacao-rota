import pytest

pytestmark = pytest.mark.asyncio


async def test_create_and_list_supplies(client):
    payload = {
        "remedio": "Paracetamol",
        "latitude": -23.55,
        "longitude": -46.63,
        "prioridade": 2,
        "peso_gr": 2000,
        "volume_m3": 0.5
    }

    create = await client.post("/insumos/", json=payload)
    print(create.json())
    assert create.status_code == 201
    iid = create.json()["id"]

    list_resp = await client.get("/insumos/")
    assert list_resp.status_code == 200
    assert any(i["remedio"] == "Paracetamol" for i in list_resp.json())


async def test_update_supply(client):
    payload = {
        "remedio": "Metformina",
        "latitude": -23.6,
        "longitude": -46.6,
        "prioridade": 1,
        "peso_gr": 1500,
        "volume_m3": 0.3
    }

    create = await client.post("/insumos/", json=payload)
    iid = create.json()["id"]

    payload["prioridade"] = 3
    update = await client.put(f"/insumos/{iid}", json=payload)
    assert update.status_code == 200
    assert update.json()["prioridade"] == 3


async def test_delete_supply(client):
    payload = {
        "remedio": "Sinvastatina",
        "latitude": -23.5,
        "longitude": -46.5,
        "prioridade": 1,
        "peso_gr": 500,
        "volume_m3": 0.1
    }

    create = await client.post("/insumos/", json=payload)
    iid = create.json()["id"]

    delete = await client.delete(f"/insumos/{iid}")
    assert delete.status_code == 204