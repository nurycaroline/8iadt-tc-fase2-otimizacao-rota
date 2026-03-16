from datetime import datetime

from pydantic import BaseModel, Field


class EntregaBase(BaseModel):
    veiculo_ids: list[int]
    insumo_ids: list[int]


class EntregaCreate(EntregaBase):
    veiculo_ids: list[int] = Field(min_length=1)
    insumo_ids: list[int] = Field(min_length=1)


class RotaResponse(BaseModel):
    id: int
    entrega_id: int
    veiculo_id: int
    ranking: int
    insumo_ids_ordenados: list[int]
    coordenadas: list[list[float]]
    distancia_total_km: float
    prioridade_fitness: float
    fitness: float

    model_config = {"from_attributes": True}


class EntregaResponse(EntregaBase):
    id: int
    status: str
    created_at: datetime
    rotas: list[RotaResponse] = []

    model_config = {"from_attributes": True}


class OtimizacaoResponse(BaseModel):
    entrega: EntregaResponse
    rotas: list[RotaResponse]
