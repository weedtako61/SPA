"""Tests for SQLite connection invariants and serialized writer transactions."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.database import create_database_engine, immediate_session


@pytest.mark.asyncio
async def test_sqlite_pragmas_are_applied_on_each_connection(tmp_path: Path) -> None:
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'pragmas.sqlite3'}"
    engine = create_database_engine(database_url)
    try:
        async with engine.connect() as connection:
            journal_mode = (await connection.exec_driver_sql("PRAGMA journal_mode")).scalar_one()
            foreign_keys = (await connection.exec_driver_sql("PRAGMA foreign_keys")).scalar_one()
            busy_timeout = (await connection.exec_driver_sql("PRAGMA busy_timeout")).scalar_one()
            synchronous = (await connection.exec_driver_sql("PRAGMA synchronous")).scalar_one()

        assert str(journal_mode).lower() == "wal"
        assert foreign_keys == 1
        assert busy_timeout == 5000
        assert synchronous == 1
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_begin_immediate_serializes_concurrent_writers(tmp_path: Path) -> None:
    database_url = f"sqlite+aiosqlite:///{tmp_path / 'writers.sqlite3'}"
    engine = create_database_engine(database_url)
    factory = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        async with engine.begin() as connection:
            await connection.exec_driver_sql(
                "CREATE TABLE writer_probe (value INTEGER NOT NULL)"
            )

        active_writers = 0
        maximum_concurrent_writers = 0

        async def write_value(value: int) -> None:
            nonlocal active_writers, maximum_concurrent_writers
            async with immediate_session(factory) as session:
                active_writers += 1
                maximum_concurrent_writers = max(
                    maximum_concurrent_writers, active_writers
                )
                await session.execute(
                    text("INSERT INTO writer_probe (value) VALUES (:value)"),
                    {"value": value},
                )
                await asyncio.sleep(0.04)
                active_writers -= 1

        await asyncio.gather(*(write_value(number) for number in range(8)))

        async with factory() as session:
            count = await session.scalar(text("SELECT COUNT(*) FROM writer_probe"))

        assert count == 8
        assert maximum_concurrent_writers == 1
    finally:
        await engine.dispose()
