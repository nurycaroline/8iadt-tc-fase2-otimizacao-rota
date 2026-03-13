from datetime import datetime

from pydantic import BaseModel, Field


class EntregaBase(BaseModel):
    veiculo_ids: list[int]
    insumo_ids: list[int]


class EntregaCreate(EntregaBase):
    veiculo_ids: list[int] = Field(min_length=1)
    insumo_ids: list[int] = Field(min_length=1)


class EntregaResponse(EntregaBase):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}
