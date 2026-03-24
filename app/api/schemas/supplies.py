from pydantic import BaseModel


class InsumoBase(BaseModel):
    latitude: float
    longitude: float
    remedio: str
    prioridade: int
    volume_m3: float
    peso_gr: float
    cidade: str | None = None
    endereco: str | None = None

class InsumoCreate(InsumoBase):
    pass


class InsumoResponse(InsumoBase):
    id: int

    model_config = {"from_attributes": True}
