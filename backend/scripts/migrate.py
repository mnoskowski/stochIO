import asyncio
from pathlib import Path

import asyncpg

from app.core.config import settings

migrations_dir = Path(__file__).resolve().parent.parent / "migrations"


async def run_migrations():
    conn = await asyncpg.connect(settings.DATABASE_URL)

    for migration in sorted(migrations_dir.glob("*.sql")):
        print(f"Running {migration.name}")
        sql = migration.read_text()
        await conn.execute(sql)

    await conn.close()
    print("Done")


asyncio.run(run_migrations())
