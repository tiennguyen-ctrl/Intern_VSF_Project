from pathlib import Path

import asyncpg

SCHEMA = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")


async def create_pool(database_url: str) -> asyncpg.Pool:
    pool = await asyncpg.create_pool(database_url)
    async with pool.acquire() as connection:
        await connection.execute(SCHEMA)
    return pool
