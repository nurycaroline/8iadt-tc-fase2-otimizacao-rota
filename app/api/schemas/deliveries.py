from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.db.enums import RoteirizacaoStatus, SolucaoAlgoritmo


class RoteirizacaoCreate(BaseModel):
    veiculo_ids: list[int] = Field(min_length=1)
    insumo_ids: list[int] = Field(min_length=1)
    data_programada: date
    cidade_origem: Literal["sao_paulo", "florianopolis", "blumenau", "curitiba"]
    forcar_substituicao: bool = False


class ParadaResponse(BaseModel):
    insumo_id: int
    sequencia: int
    distancia_cumulativa_km: float | None = None
    tempo_cumulativo_minutos: float | None = None

    model_config = {"from_attributes": True}


class RoteiroResponse(BaseModel):
    veiculo_id: int
    distancia_total_m: float = Field(
        description="Distância total do roteiro em metros."
    )
    prioridade_penalty: float
    custo_total_reais: float | None = None
    tempo_viagem_minutos: float | None = None
    paradas: list[ParadaResponse] = []

    model_config = {"from_attributes": True}


class SolucaoResponse(BaseModel):
    algoritmo: SolucaoAlgoritmo
    fitness_distancia: float = Field(
        description="Fitness de distância em metros."
    )
    fitness_prioridade: float
    ranking: int
    objetivo_destaque: str | None
    custo_total_reais: float | None = None
    p1_ultima_entrega_minutos: float | None = None
    p1_percentil_75_minutos: float | None = None
    p1_percentil_90_minutos: float | None = None
    roteiros: list[RoteiroResponse] = []

    model_config = {"from_attributes": True}


class RoteirizacaoSummaryResponse(BaseModel):
    id: int
    status: RoteirizacaoStatus
    origem_lat: float
    origem_lon: float
    veiculo_ids: list[int]
    insumo_ids: list[int]
    error_message: str | None = None
    data_programada: date | None
    cidade_origem: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RoteirizacaoResponse(BaseModel):
    id: int
    status: RoteirizacaoStatus
    origem_lat: float
    origem_lon: float
    config_algoritmo: dict
    veiculo_ids: list[int]
    insumo_ids: list[int]
    error_message: str | None = None
    data_programada: date | None
    cidade_origem: str | None = None
    created_at: datetime
    solucoes: list[SolucaoResponse] = []

    model_config = {"from_attributes": True}
