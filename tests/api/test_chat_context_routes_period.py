import os
import tempfile
import unittest
from datetime import datetime, date
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import chat as chat_routes
from app.db.base import Base
from app.db.models import Entrega, Insumo, Rota, Veiculo


class TestChatContextRoutesPeriod(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp_db = tempfile.NamedTemporaryFile(prefix="optimizer_test_", suffix=".db", delete=False)
        self._tmp_db_path = self._tmp_db.name
        self._tmp_db.close()

        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp_db_path}", echo=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        self.Session = sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        # Seed minimal necessário para o contexto de "rotas em período".
        async with self.Session() as session:
            v1 = Veiculo(
                id=1,
                placa="ABC-1234",
                capacidade_kg=1000,
                volume_m3=10,
                velocidade_media_kmh=60,
                custo_por_km=5.0,
            )
            v2 = Veiculo(
                id=2,
                placa="DEF-5678",
                capacidade_kg=1000,
                volume_m3=10,
                velocidade_media_kmh=60,
                custo_por_km=5.0,
            )
            session.add_all([v1, v2])

            i1 = Insumo(id=1, latitude=-23.55, longitude=-46.63, remedio="Paracetamol", dias_para_entrega=5, prioridade=1)
            i2 = Insumo(id=2, latitude=-23.56, longitude=-46.64, remedio="Ibuprofeno", dias_para_entrega=5, prioridade=2)
            session.add_all([i1, i2])

            # Entrega dentro do período (18/03 local => 2026-03-18 03:00 UTC naive).
            e1 = Entrega(
                id=1,
                veiculo_ids=[1, 2],
                insumo_ids=[1, 2],
                status="ag. inicio",
                created_at=datetime(2026, 3, 18, 4, 0, 0),  # dentro do range
            )
            # Entrega fora do período.
            e2 = Entrega(
                id=2,
                veiculo_ids=[1],
                insumo_ids=[1],
                status="ag. inicio",
                created_at=datetime(2026, 3, 16, 4, 0, 0),
            )
            session.add_all([e1, e2])
            await session.commit()

            # Rotas: para o mesmo (entrega_id=1, veiculo_id=1), ranking 1 e 2.
            # Esperado: o contexto deve retornar apenas a ranking 1 para o veículo filtrado.
            r1 = Rota(
                id=1,
                entrega_id=1,
                veiculo_id=1,
                ranking=1,
                insumo_ids_ordenados=[1, 2],
                coordenadas=[[-46.63, -23.55], [-46.64, -23.56], [-46.63, -23.55]],
                distancia_total_km=10.5,
                prioridade_fitness=0.2,
                fitness=0.1,
            )
            r2 = Rota(
                id=2,
                entrega_id=1,
                veiculo_id=1,
                ranking=2,
                insumo_ids_ordenados=[2, 1],
                coordenadas=[[-46.64, -23.56], [-46.63, -23.55], [-46.64, -23.56]],
                distancia_total_km=11.0,
                prioridade_fitness=0.3,
                fitness=0.2,
            )
            # Rota do outro veículo (vai existir no período, mas o filtro do teste é veiculo_id=1).
            r3 = Rota(
                id=3,
                entrega_id=1,
                veiculo_id=2,
                ranking=1,
                insumo_ids_ordenados=[1],
                coordenadas=[[-46.63, -23.55], [-46.63, -23.55]],
                distancia_total_km=5.0,
                prioridade_fitness=0.1,
                fitness=0.05,
            )
            session.add_all([r1, r2, r3])
            await session.commit()

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        try:
            os.unlink(self._tmp_db_path)
        except OSError:
            pass

    async def test_context_filters_by_vehicle_and_period(self) -> None:
        tz = ZoneInfo("America/Sao_Paulo")
        # Período "hoje" local = 18/03/2026.
        p = chat_routes._period_from_local_dates(
            start_local=date(2026, 3, 18),
            end_local=date(2026, 3, 18),
            label="Hoje (test)",
        )

        async with self.Session() as session:
            ctx = await chat_routes._context_for_routes_in_period(
                db=session,
                period=p,
                entrega_limit=20,
                veiculo_ids=[1],
                filtro_explicito={"veiculo_ids": [1]},
            )

        self.assertEqual(ctx["tipo_resposta"], "rotas_periodo")
        # Somente entrega e1 dentro do período.
        self.assertEqual(len(ctx["rotas"]), 1)
        self.assertEqual(ctx["rotas"][0]["entrega"]["id"], 1)

        rotas_top = ctx["rotas"][0]["rotas_top"]
        self.assertEqual(len(rotas_top), 1)
        self.assertEqual(rotas_top[0]["veiculo_id"], 1)
        self.assertEqual(rotas_top[0]["ranking"], 1)  # top ranking

        paradas = rotas_top[0]["paradas"]
        self.assertEqual(len(paradas), 2)
        self.assertEqual(paradas[0]["insumo_id"], 1)
        self.assertEqual(paradas[1]["insumo_id"], 2)


if __name__ == "__main__":
    unittest.main()

