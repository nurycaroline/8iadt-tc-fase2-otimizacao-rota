import os
import tempfile
import unittest
from datetime import datetime, date

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import chat as chat_routes
from app.db.base import Base
from app.db.models import Insumo, Parada, Roteiro, Roteirizacao, Solucao, Veiculo


class TestChatContextRoutesPeriod(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self._tmp_db = tempfile.NamedTemporaryFile(prefix="optimizer_test_", suffix=".db", delete=False)
        self._tmp_db_path = self._tmp_db.name
        self._tmp_db.close()

        self.engine = create_async_engine(f"sqlite+aiosqlite:///{self._tmp_db_path}", echo=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        self.Session = sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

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

            i1 = Insumo(id=1, latitude=-23.55, longitude=-46.63, remedio="Paracetamol", prioridade=1)
            i2 = Insumo(id=2, latitude=-23.56, longitude=-46.64, remedio="Ibuprofeno", prioridade=2)
            session.add_all([i1, i2])

            riz1 = Roteirizacao(
                id=1,
                status="concluida",
                origem_lat=-23.5505,
                origem_lon=-46.6333,
                config_algoritmo={},
                veiculo_ids=[1, 2],
                insumo_ids=[1, 2],
                data_programada=date(2026, 3, 18),
                created_at=datetime(2026, 3, 18, 4, 0, 0),
            )
            riz2 = Roteirizacao(
                id=2,
                status="concluida",
                origem_lat=-23.5505,
                origem_lon=-46.6333,
                config_algoritmo={},
                veiculo_ids=[1],
                insumo_ids=[1],
                data_programada=date(2026, 3, 16),
                created_at=datetime(2026, 3, 16, 4, 0, 0),
            )
            session.add_all([riz1, riz2])
            await session.commit()

            sol_rank1 = Solucao(
                roteirizacao_id=1,
                fitness_distancia=100.0,
                fitness_prioridade=0.1,
                ranking=1,
                objetivo_destaque="distancia",
            )
            session.add(sol_rank1)
            await session.flush()

            roteiro_v1 = Roteiro(
                solucao_id=sol_rank1.id,
                veiculo_id=1,
                distancia_total_m=10.5,
                prioridade_penalty=0.2,
            )
            session.add(roteiro_v1)
            await session.flush()
            session.add_all(
                [
                    Parada(roteiro_id=roteiro_v1.id, insumo_id=1, sequencia=1),
                    Parada(roteiro_id=roteiro_v1.id, insumo_id=2, sequencia=2),
                ]
            )

            roteiro_v2 = Roteiro(
                solucao_id=sol_rank1.id,
                veiculo_id=2,
                distancia_total_m=5.0,
                prioridade_penalty=0.1,
            )
            session.add(roteiro_v2)
            await session.flush()
            session.add(Parada(roteiro_id=roteiro_v2.id, insumo_id=1, sequencia=1))

            sol_rank2 = Solucao(
                roteirizacao_id=1,
                fitness_distancia=110.0,
                fitness_prioridade=0.15,
                ranking=2,
                objetivo_destaque=None,
            )
            session.add(sol_rank2)
            await session.flush()

            roteiro_v1_r2 = Roteiro(
                solucao_id=sol_rank2.id,
                veiculo_id=1,
                distancia_total_m=11.0,
                prioridade_penalty=0.3,
            )
            session.add(roteiro_v1_r2)
            await session.flush()
            session.add_all(
                [
                    Parada(roteiro_id=roteiro_v1_r2.id, insumo_id=2, sequencia=1),
                    Parada(roteiro_id=roteiro_v1_r2.id, insumo_id=1, sequencia=2),
                ]
            )

            await session.commit()

    async def asyncTearDown(self) -> None:
        await self.engine.dispose()
        try:
            os.unlink(self._tmp_db_path)
        except OSError:
            pass

    async def test_context_filters_by_vehicle_and_period(self) -> None:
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
        self.assertEqual(len(ctx["rotas"]), 1)
        self.assertEqual(ctx["rotas"][0]["entrega"]["id"], 1)

        rotas_top = ctx["rotas"][0]["rotas_top"]
        self.assertEqual(len(rotas_top), 1)
        self.assertEqual(rotas_top[0]["veiculo_id"], 1)
        self.assertEqual(rotas_top[0]["ranking"], 1)

        paradas = rotas_top[0]["paradas"]
        self.assertEqual(len(paradas), 2)
        self.assertEqual(paradas[0]["insumo_id"], 1)
        self.assertEqual(paradas[1]["insumo_id"], 2)


if __name__ == "__main__":
    unittest.main()
