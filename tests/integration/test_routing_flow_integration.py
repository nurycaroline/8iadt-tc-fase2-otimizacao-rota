import pytest
from datetime import date

pytestmark = pytest.mark.asyncio


async def test_full_routing_flow(client):
    # Criar veículo
    v = await client.post("/veiculos/", json={
        "placa": "ROUTE1",
        "capacidade_kg": 1000,
        "volume_m3": 10,
        "velocidade_media_kmh": 60,
        "custo_por_km": 2.5
    })
    assert v.status_code == 201, v.json()
    vid = v.json()["id"]

    # Criar insumo
    i = await client.post("/insumos/", json={
        "remedio": "Dipirona",
        "latitude": -23.5,
        "longitude": -46.6,
        "prioridade": 1,
        "peso_gr": 1000,
        "volume_m3": 0.2
    })
    iid = i.json()["id"]

    # Rodar roteirização
    payload = {
        "veiculo_ids": [vid],
        "insumo_ids": [iid],
        "data_programada": str(date.today()),
        "cidade_origem": "sao_paulo",
        "forcar_substituicao": True
    }

    opt = await client.post("/roteirizacoes/otimizar", json=payload)
    assert opt.status_code == 202

    rid = opt.json()["id"]

    # Buscar roteirização
    get_resp = await client.get(f"/roteirizacoes/{rid}")
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "pendente"

    # TODO: como validar que está executando?

    # Listar roteirizações
    list_resp = await client.get("/roteirizacoes/")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # Deletar
    delete = await client.delete(f"/roteirizacoes/{rid}")
    assert delete.status_code == 204


async def test_roteirizacao_per_city_per_day(client):
    """Mesma data, cidades diferentes: duas roteirizações; mesma cidade/data: 409."""
    v = await client.post(
        "/veiculos/",
        json={
            "placa": "ROUTE2",
            "capacidade_kg": 1000,
            "volume_m3": 10,
            "velocidade_media_kmh": 60,
            "custo_por_km": 2.5,
        },
    )
    assert v.status_code == 201, v.json()
    vid = v.json()["id"]

    i = await client.post(
        "/insumos/",
        json={
            "remedio": "Paracetamol",
            "latitude": -23.5,
            "longitude": -46.6,
            "prioridade": 1,
            "peso_gr": 500,
            "volume_m3": 0.1,
        },
    )
    assert i.status_code == 201, i.json()
    iid = i.json()["id"]

    d = str(date.today())
    base = {
        "veiculo_ids": [vid],
        "insumo_ids": [iid],
        "data_programada": d,
        "forcar_substituicao": False,
    }

    r1 = await client.post(
        "/roteirizacoes/otimizar",
        json={**base, "cidade_origem": "sao_paulo"},
    )
    assert r1.status_code == 202, r1.json()
    assert r1.json()["cidade_origem"] == "sao_paulo"

    r2 = await client.post(
        "/roteirizacoes/otimizar",
        json={**base, "cidade_origem": "curitiba"},
    )
    assert r2.status_code == 202, r2.json()
    assert r2.json()["cidade_origem"] == "curitiba"
    assert r1.json()["id"] != r2.json()["id"]

    dup = await client.post(
        "/roteirizacoes/otimizar",
        json={**base, "cidade_origem": "sao_paulo"},
    )
    assert dup.status_code == 409

    for rid in (r1.json()["id"], r2.json()["id"]):
        assert (await client.delete(f"/roteirizacoes/{rid}")).status_code == 204