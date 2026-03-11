from pydantic import BaseModel


class InsumoBase(BaseModel):
    latitude: float
    longitude: float
    remedio: str
    dias_para_entrega: int
    prioridade: int


class InsumoCreate(InsumoBase):
    pass


class InsumoResponse(InsumoBase):
    id: int

    model_config = {"from_attributes": True}
