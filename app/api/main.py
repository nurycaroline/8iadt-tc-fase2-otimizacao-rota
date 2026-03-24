import asyncio
import app.core.env  # noqa: F401 — load .env before app.* imports (session, LLM, etc.)

from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.core.logging import install_asyncio_exception_handler, setup_logging

setup_logging()
from fastapi.middleware.cors import CORSMiddleware
from app.db.session import engine, async_session
from app.db.base import Base
from app.db.seed import seed_insumos, seed_veiculos
from app.api.routes.supplies import router as supplies_router 
from app.api.routes.chat import router as chat_router
from app.api.routes.deliveries import router as deliveries_router
from app.api.routes.vehicles import router as vehicles_router

# Importar todos os modelos para que Base.metadata conheça as tabelas
import app.db.models  # noqa: F401


async def _migrate_roteirizacoes_data_programada(conn) -> None:
    """Adiciona coluna data_programada à tabela roteirizacoes se não existir."""
    if conn.dialect.name != "sqlite":
        return

    result = await conn.execute(text("PRAGMA table_info(roteirizacoes)"))
    columns = {row[1] for row in result.fetchall()}
    if "data_programada" not in columns:
        await conn.execute(
            text("ALTER TABLE roteirizacoes ADD COLUMN data_programada DATE")
        )


async def _migrate_roteirizacoes_error_message(conn) -> None:
    """Adiciona coluna error_message à tabela roteirizacoes se não existir."""
    if conn.dialect.name != "sqlite":
        return

    result = await conn.execute(text("PRAGMA table_info(roteirizacoes)"))
    columns = {row[1] for row in result.fetchall()}
    if "error_message" not in columns:
        await conn.execute(
            text("ALTER TABLE roteirizacoes ADD COLUMN error_message VARCHAR")
        )


async def _migrate_roteirizacoes_cidade_origem(conn) -> None:
    """Adiciona coluna cidade_origem à tabela roteirizacoes se não existir."""
    if conn.dialect.name != "sqlite":
        return

    result = await conn.execute(text("PRAGMA table_info(roteirizacoes)"))
    columns = {row[1] for row in result.fetchall()}
    if "cidade_origem" not in columns:
        await conn.execute(
            text("ALTER TABLE roteirizacoes ADD COLUMN cidade_origem VARCHAR")
        )


async def _migrate_roteiros_distance_column(conn) -> None:
    """Garante compatibilidade entre coluna legada em km e coluna atual em metros."""
    if conn.dialect.name != "sqlite":
        return

    result = await conn.execute(text("PRAGMA table_info(roteiros)"))
    columns = {row[1] for row in result.fetchall()}
    if "distancia_total_m" in columns:
        return
    if "distancia_total_km" in columns:
        await conn.execute(
            text("ALTER TABLE roteiros RENAME COLUMN distancia_total_km TO distancia_total_m")
        )


async def _migrate_solucoes_algoritmo_column(conn) -> None:
    """Adiciona coluna algoritmo à tabela solucoes se não existir."""
    if conn.dialect.name != "sqlite":
        return

    result = await conn.execute(text("PRAGMA table_info(solucoes)"))
    columns = {row[1] for row in result.fetchall()}
    if "algoritmo" not in columns:
        await conn.execute(
            text(
                "ALTER TABLE solucoes ADD COLUMN algoritmo VARCHAR NOT NULL DEFAULT 'nsga2'"
            )
        )


async def _migrate_insumos_city_column(conn) -> None:
    """Adiciona coluna cidade à tabela insumos se não existir."""
    if conn.dialect.name != "sqlite":
        return

    result = await conn.execute(text("PRAGMA table_info(insumos)"))
    columns = {row[1] for row in result.fetchall()}
    if "cidade" not in columns:
        await conn.execute(
            text("ALTER TABLE insumos ADD COLUMN cidade VARCHAR")
        )


async def _migrate_insumos_endereco_column(conn) -> None:
    """Adiciona coluna endereco à tabela insumos se não existir."""
    if conn.dialect.name != "sqlite":
        return

    result = await conn.execute(text("PRAGMA table_info(insumos)"))
    columns = {row[1] for row in result.fetchall()}
    if "endereco" not in columns:
        await conn.execute(
            text("ALTER TABLE insumos ADD COLUMN endereco VARCHAR")
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    install_asyncio_exception_handler(asyncio.get_running_loop())
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _migrate_roteiros_distance_column(conn)
        await _migrate_roteirizacoes_data_programada(conn)
        await _migrate_insumos_city_column(conn)
        await _migrate_insumos_endereco_column(conn)
        await _migrate_roteirizacoes_error_message(conn)
        await _migrate_roteirizacoes_cidade_origem(conn)
        await _migrate_solucoes_algoritmo_column(conn)
    async with async_session() as db:
        await seed_insumos(db)
        await seed_veiculos(db)
    yield


# FIXME: melhorar título e descrição
app = FastAPI(
    title="API de Insumos - Otimização de Rota",
    description="CRUD de insumos para distribuição de medicamentos em São Paulo",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(supplies_router)
app.include_router(chat_router)
app.include_router(vehicles_router)
app.include_router(deliveries_router)
