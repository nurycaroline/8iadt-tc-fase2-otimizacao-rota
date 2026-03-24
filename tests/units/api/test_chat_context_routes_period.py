import os
import tempfile
import unittest
from datetime import datetime, date

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.services import chat as chat_routes
from app.db.base import Base
from app.db.enums import RoteirizacaoStatus, SolucaoAlgoritmo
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
                status=RoteirizacaoStatus.CONCLUIDA,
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
                status=RoteirizacaoStatus.CONCLUIDA,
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
                algoritmo=SolucaoAlgoritmo.NSGA2,
                fitness_distancia=100.0,
                fitness_prioridade=0.1,
                ranking=1,
                objetivo_destaque="distancia",
                custo_total_reais=0.07,
                p1_ultima_entrega_minutos=9.5,
                p1_percentil_75_minutos=9.5,
                p1_percentil_90_minutos=9.5,
            )
            session.add(sol_rank1)
            await session.flush()

            roteiro_v1 = Roteiro(
                solucao_id=sol_rank1.id,
                veiculo_id=1,
                distancia_total_m=10.5,
                prioridade_penalty=0.2,
                custo_total_reais=0.05,
                tempo_viagem_minutos=0.0105,
            )
            session.add(roteiro_v1)
            await session.flush()
            session.add_all(
                [
                    Parada(
                        roteiro_id=roteiro_v1.id,
                        insumo_id=1,
                        sequencia=1,
                        distancia_cumulativa_km=0.82,
                        tempo_cumulativo_minutos=9.5,
                    ),
                    Parada(
                        roteiro_id=roteiro_v1.id,
                        insumo_id=2,
                        sequencia=2,
                        distancia_cumulativa_km=1.64,
                        tempo_cumulativo_minutos=21.0,
                    ),
                ]
            )

            roteiro_v2 = Roteiro(
                solucao_id=sol_rank1.id,
                veiculo_id=2,
                distancia_total_m=5.0,
                prioridade_penalty=0.1,
                custo_total_reais=0.02,
                tempo_viagem_minutos=0.005,
            )
            session.add(roteiro_v2)
            await session.flush()
            session.add(
                Parada(
                    roteiro_id=roteiro_v2.id,
                    insumo_id=1,
                    sequencia=1,
                    distancia_cumulativa_km=0.51,
                    tempo_cumulativo_minutos=6.0,
                )
            )

            sol_rank2 = Solucao(
                roteirizacao_id=1,
                algoritmo=SolucaoAlgoritmo.NSGA2,
                fitness_distancia=110.0,
                fitness_prioridade=0.15,
                ranking=2,
                objetivo_destaque=None,
                custo_total_reais=0.06,
                p1_ultima_entrega_minutos=27.5,
                p1_percentil_75_minutos=27.5,
                p1_percentil_90_minutos=27.5,
            )
            session.add(sol_rank2)
            await session.flush()

            roteiro_v1_r2 = Roteiro(
                solucao_id=sol_rank2.id,
                veiculo_id=1,
                distancia_total_m=11.0,
                prioridade_penalty=0.3,
                custo_total_reais=0.06,
                tempo_viagem_minutos=0.011,
            )
            session.add(roteiro_v1_r2)
            await session.flush()
            session.add_all(
                [
                    Parada(
                        roteiro_id=roteiro_v1_r2.id,
                        insumo_id=2,
                        sequencia=1,
                        distancia_cumulativa_km=1.08,
                        tempo_cumulativo_minutos=14.0,
                    ),
                    Parada(
                        roteiro_id=roteiro_v1_r2.id,
                        insumo_id=1,
                        sequencia=2,
                        distancia_cumulativa_km=2.05,
                        tempo_cumulativo_minutos=27.5,
                    ),
                ]
            )

            # TSP solution for the same roteirização (ranking 4, like production) — must not replace NSGA-II rank 1 in chat.
            sol_tsp = Solucao(
                roteirizacao_id=1,
                algoritmo=SolucaoAlgoritmo.TSP,
                fitness_distancia=999.0,
                fitness_prioridade=9.9,
                ranking=4,
                objetivo_destaque="tsp",
                custo_total_reais=5.00,
                p1_ultima_entrega_minutos=None,
                p1_percentil_75_minutos=None,
                p1_percentil_90_minutos=None,
            )
            session.add(sol_tsp)
            await session.flush()
            roteiro_tsp = Roteiro(
                solucao_id=sol_tsp.id,
                veiculo_id=1,
                distancia_total_m=999.0,
                prioridade_penalty=9.0,
                custo_total_reais=5.00,
                tempo_viagem_minutos=0.999,
            )
            session.add(roteiro_tsp)
            await session.flush()
            session.add(
                Parada(
                    roteiro_id=roteiro_tsp.id,
                    insumo_id=2,
                    sequencia=1,
                    distancia_cumulativa_km=0.95,
                    tempo_cumulativo_minutos=12.4,
                )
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

    async def test_get_solucao_ranking_one_is_nsga2_when_tsp_also_exists(self) -> None:
        """Com NSGA-II rank 1 e TSP (outro ranking) na mesma roteirização, chat usa só NSGA-II rank 1."""
        async with self.Session() as session:
            sol = await chat_routes._get_solucao_ranking_one(session, 1)
        self.assertIsNotNone(sol)
        assert sol is not None
        self.assertEqual(sol.algoritmo, SolucaoAlgoritmo.NSGA2)
        self.assertEqual(sol.ranking, 1)
        self.assertEqual(sol.fitness_distancia, 100.0)

    async def test_batch_solucoes_ranking_one_returns_nsga2_when_tsp_also_on_base(self) -> None:
        async with self.Session() as session:
            by_riz = await chat_routes._batch_solucoes_ranking_one(session, [1])
        self.assertIn(1, by_riz)
        self.assertEqual(by_riz[1].algoritmo, SolucaoAlgoritmo.NSGA2)
        self.assertEqual(by_riz[1].ranking, 1)

    async def test_get_solucao_ranking_one_still_nsga2_when_tsp_has_ranking_one(self) -> None:
        """Se TSP também tiver ranking 1, a query ainda restringe a NSGA-II e não pega o TSP."""
        async with self.Session() as session:
            sol_tsp_r1 = Solucao(
                roteirizacao_id=1,
                algoritmo=SolucaoAlgoritmo.TSP,
                fitness_distancia=777.0,
                fitness_prioridade=7.0,
                ranking=1,
                objetivo_destaque="tsp",
                custo_total_reais=3.89,
                p1_ultima_entrega_minutos=None,
                p1_percentil_75_minutos=None,
                p1_percentil_90_minutos=None,
            )
            session.add(sol_tsp_r1)
            await session.flush()
            rot_tsp = Roteiro(
                solucao_id=sol_tsp_r1.id,
                veiculo_id=1,
                distancia_total_m=777.0,
                prioridade_penalty=7.0,
                custo_total_reais=3.89,
                tempo_viagem_minutos=0.777,
            )
            session.add(rot_tsp)
            await session.flush()
            session.add(
                Parada(
                    roteiro_id=rot_tsp.id,
                    insumo_id=2,
                    sequencia=1,
                    distancia_cumulativa_km=0.74,
                    tempo_cumulativo_minutos=9.65,
                )
            )
            await session.commit()

        async with self.Session() as session:
            sol = await chat_routes._get_solucao_ranking_one(session, 1)
        self.assertIsNotNone(sol)
        assert sol is not None
        self.assertEqual(sol.algoritmo, SolucaoAlgoritmo.NSGA2)
        self.assertEqual(sol.fitness_distancia, 100.0)

    async def test_filters_by_data_programada_not_created_at(self) -> None:
        """created_at dentro do intervalo não basta: a janela segue data_programada."""
        async with self.Session() as session:
            riz_mismatch = Roteirizacao(
                id=10,
                status="concluida",
                origem_lat=-23.5505,
                origem_lon=-46.6333,
                config_algoritmo={},
                veiculo_ids=[1],
                insumo_ids=[1],
                data_programada=date(2026, 3, 10),
                created_at=datetime(2026, 3, 18, 12, 0, 0),
            )
            session.add(riz_mismatch)
            await session.commit()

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
        ids = {r["entrega"]["id"] for r in ctx["rotas"]}
        self.assertNotIn(10, ids)

    async def test_null_data_programada_excluded_from_period(self) -> None:
        async with self.Session() as session:
            riz_null = Roteirizacao(
                id=11,
                status="concluida",
                origem_lat=-23.5505,
                origem_lon=-46.6333,
                config_algoritmo={},
                veiculo_ids=[1],
                insumo_ids=[1],
                data_programada=None,
                created_at=datetime(2026, 3, 18, 12, 0, 0),
            )
            session.add(riz_null)
            await session.commit()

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
        ids = {r["entrega"]["id"] for r in ctx["rotas"]}
        self.assertNotIn(11, ids)

    async def test_sugestao_proxima_data_quando_sem_rota_no_periodo(self) -> None:
        async with self.Session() as session:
            riz_future = Roteirizacao(
                id=12,
                status="concluida",
                origem_lat=-23.5505,
                origem_lon=-46.6333,
                config_algoritmo={},
                veiculo_ids=[1],
                insumo_ids=[1],
                data_programada=date(2026, 3, 25),
                created_at=datetime(2026, 3, 1, 0, 0, 0),
            )
            session.add(riz_future)
            await session.flush()
            sol_f = Solucao(
                roteirizacao_id=12,
                algoritmo=SolucaoAlgoritmo.NSGA2,
                fitness_distancia=50.0,
                fitness_prioridade=0.05,
                ranking=1,
                objetivo_destaque="distancia",
                custo_total_reais=0.50,
                p1_ultima_entrega_minutos=12.75,
                p1_percentil_75_minutos=12.75,
                p1_percentil_90_minutos=12.75,
            )
            session.add(sol_f)
            await session.flush()
            r_roteiro = Roteiro(
                solucao_id=sol_f.id,
                veiculo_id=1,
                distancia_total_m=100.0,
                prioridade_penalty=0.1,
                custo_total_reais=0.50,
                tempo_viagem_minutos=0.10,
            )
            session.add(r_roteiro)
            await session.flush()
            session.add(
                Parada(
                    roteiro_id=r_roteiro.id,
                    insumo_id=1,
                    sequencia=1,
                    distancia_cumulativa_km=0.15,
                    tempo_cumulativo_minutos=12.75,
                )
            )
            await session.commit()

        p = chat_routes._period_from_local_dates(
            start_local=date(2026, 3, 20),
            end_local=date(2026, 3, 20),
            label="Dia sem rota (test)",
        )
        async with self.Session() as session:
            ctx = await chat_routes._context_for_routes_in_period(
                db=session,
                period=p,
                entrega_limit=20,
                veiculo_ids=[1],
                filtro_explicito={"veiculo_ids": [1]},
            )
        self.assertEqual(len(ctx["rotas"]), 0)
        prox = ctx.get("proxima_rota_sugerida")
        self.assertIsNotNone(prox)
        self.assertEqual(prox["roteirizacao_id"], 12)
        self.assertEqual(prox["data_programada"], "2026-03-25")

    def test_parse_data_referencia(self) -> None:
        self.assertEqual(
            chat_routes._parse_data_referencia_str("2026-04-22"),
            date(2026, 4, 22),
        )
        self.assertEqual(
            chat_routes._parse_data_referencia_str("22/04/2026"),
            date(2026, 4, 22),
        )
        d = chat_routes._parse_data_referencia_str("22/04")
        self.assertIsNotNone(d)
        assert d is not None
        self.assertEqual(d.month, 4)
        self.assertEqual(d.day, 22)

    def test_followup_date_input(self) -> None:
        history = [
            {"role": "user", "content": "minha rota veiculo 1"},
            {
                "role": "assistant",
                "content": "Para qual data você quer ver a rota? Informe a data (DD/MM/AAAA).",
            },
        ]
        out = chat_routes._detect_followup_date_input("25/04/2026", history)
        self.assertIsNotNone(out)
        assert out is not None
        self.assertEqual(out.get("intent"), "rotas_minhas")
        self.assertEqual(out.get("veiculo_id"), 1)
        self.assertEqual(out.get("data_referencia"), "2026-04-25")


if __name__ == "__main__":
    unittest.main()
