from pydantic import BaseModel


class InsumoBase(BaseModel):
    latitude: float
    longitude: float
    remedio: str
    prioridade: int


class InsumoCreate(InsumoBase):
    pass


class InsumoResponse(InsumoBase):
    id: int

    model_config = {"from_attributes": True}
