import app.core.env  # noqa: F401 — load .env before app.* imports (session, LLM, etc.)

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.logging import setup_logging

setup_logging()
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.db.session import engine, async_session
from app.db.base import Base
from app.db.seed import seed_insumos, seed_veiculos
from app.api.routes.supplies import router as supplies_router 
from app.api.routes.chat import router as chat_router
from app.api.routes.deliveries import router as deliveries_router
from app.api.routes.vehicles import router as vehicles_router

# Importar todos os modelos para que Base.metadata conheça as tabelas
import app.db.models  # noqa: F401


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Migração simples: adicionar coluna status em entregas se não existir
        result = await conn.execute(text("PRAGMA table_info(entregas)"))
        columns = [row[1] for row in result]
        if "status" not in columns:
            await conn.execute(text("ALTER TABLE entregas ADD COLUMN status TEXT NOT NULL DEFAULT 'ag. inicio'"))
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
