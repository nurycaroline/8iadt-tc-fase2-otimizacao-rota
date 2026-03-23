"""
Seed the database with initial delivery point data from data/data.csv.

Usage:
    python scripts/seed_data.py
"""
import asyncio

from app.db.session import engine, async_session
from app.db.base import Base
from app.db.seed import seed_insumos
from app.db.seed import seed_veiculos


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_session() as db:
        await seed_insumos(db)
        await seed_veiculos(db)
    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(main())
