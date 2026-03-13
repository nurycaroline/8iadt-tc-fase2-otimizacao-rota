from pydantic import BaseModel


class VeiculoBase(BaseModel):
    placa: str
    capacidade_kg: float
    volume_m3: float
    velocidade_media_kmh: float
    custo_por_km: float


class VeiculoCreate(VeiculoBase):
    pass


class VeiculoResponse(VeiculoBase):
    id: int

    model_config = {"from_attributes": True}
