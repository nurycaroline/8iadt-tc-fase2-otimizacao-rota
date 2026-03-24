import pytest
from unittest.mock import patch
from app.db.enums import SolucaoAlgoritmo
from app.db.models import Veiculo, Roteirizacao, Solucao, Roteiro, Parada
from datetime import date, datetime


@pytest.mark.asyncio
async def test_chat_fluxo_minha_rota_sem_api_key(client, db_session):
    """
    Testa se o chat identifica uma pergunta de rota, consulta o banco
    e retorna o Markdown formatado sem chamar o serviço de LLM externo.
    """

    veiculo = Veiculo(
        id=1,
        placa="BRA-2E24",
        capacidade_kg=1000.0,
        volume_m3=10.0,
        velocidade_media_kmh=60.0,
        custo_por_km=1.5
    )
    db_session.add(veiculo)
    await db_session.flush()

    roteirizacao = Roteirizacao(
        id=100,
        status="concluida",
        origem_lat=-23.55,
        origem_lon=-46.63,
        data_programada=date.today(),
        config_algoritmo={},
        veiculo_ids=[1],
        insumo_ids=[1, 2, 3],
        created_at=datetime.utcnow()
    )
    db_session.add(roteirizacao)
    await db_session.flush()

    solucao = Solucao(
        roteirizacao_id=100,
        ranking=1,
        fitness_distancia=5000,
        fitness_prioridade=0,
        objetivo_destaque="distancia",
        algoritmo=SolucaoAlgoritmo.NSGA2,
        custo_total_reais=0.0,
    )
    db_session.add(solucao)
    await db_session.flush()

    roteiro = Roteiro(
        solucao_id=solucao.id,
        veiculo_id=1,
        distancia_total_m=5000.0,
        prioridade_penalty=0.0,
        custo_total_reais=0.0,
        tempo_viagem_minutos=0.0,
    )
    db_session.add(roteiro)
    await db_session.flush()

    parada = Parada(
        roteiro_id=roteiro.id,
        insumo_id=1,
        sequencia=1,
        distancia_cumulativa_km=0.0,
        tempo_cumulativo_minutos=0.0,
    )
    db_session.add(parada)

    await db_session.commit()

    with patch("app.llm.LLMService.generate_llm_response") as mock_llm:
        mock_llm.return_value = "Aqui estão as informações da sua rota para hoje."
        response = await client.post("/chat", json={
            "message": "Qual a minha rota de hoje para o veículo 1?",
            "history": []
        })

    assert response.status_code == 200
    data = response.json()

    assert "BRA-2E24" in data["reply"]
    assert "ID 1" in data["reply"]
    assert "### Veículo" in data["reply"]

    assert data["map_payload"] is not None
    assert data["map_payload"]["layers"][0]["entrega_id"] == 100