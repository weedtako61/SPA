"""Shared migrated SQLite database fixtures; tests never call metadata.create_all."""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator, Iterator
import sys
from pathlib import Path

import pytest
from httpx import AsyncClient
from alembic import command
from alembic.config import Config
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{BACKEND_ROOT / 'aquaspa-test.db'}"
os.environ["SECRET_KEY"] = "test-secret-key-with-enough-entropy-for-tests-123456"

from app.database import SessionFactory, engine
from app.models import Base
from app.services.seed import seed_reference_data


@pytest.fixture(scope="session", autouse=True)
def migrate_schema() -> Iterator[None]:
    database_file = BACKEND_ROOT / "aquaspa-test.db"
    for suffix in ("", "-wal", "-shm"):
        Path(f"{database_file}{suffix}").unlink(missing_ok=True)
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    command.upgrade(config, "head")
    yield
    asyncio.run(engine.dispose())
    for suffix in ("", "-wal", "-shm"):
        Path(f"{database_file}{suffix}").unlink(missing_ok=True)


@pytest.fixture(autouse=True)
async def reset_database(migrate_schema: None) -> None:
    async with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            await connection.execute(delete(table))
    await seed_reference_data()


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    async with SessionFactory() as session:
        yield session


@pytest.fixture
async def api_client() -> AsyncIterator[AsyncClient]:
    from httpx import ASGITransport

    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        yield client
