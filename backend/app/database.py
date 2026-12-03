"""Async SQLAlchemy engine, SQLite pragmas, and safe write transactions."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio.engine import AsyncEngine

from app.config import settings


def create_database_engine(database_url: str) -> AsyncEngine:
    """Build an aiosqlite engine with explicit transaction control and safe pragmas."""

    engine = create_async_engine(
        database_url,
        echo=False,
        pool_pre_ping=True,
        poolclass=NullPool,
        connect_args={"timeout": 5},
    )

    @event.listens_for(engine.sync_engine, "connect")
    def configure_sqlite(dbapi_connection: Any, connection_record: Any) -> None:
        del connection_record
        # Disable sqlite3 implicit transactions; SQLAlchemy's begin event owns them.
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA synchronous=NORMAL")
        finally:
            cursor.close()

    @event.listens_for(engine.sync_engine, "begin")
    def begin_sqlite_transaction(connection: Any) -> None:
        mode = connection.get_execution_options().get("sqlite_begin_mode", "DEFERRED")
        if mode not in {"DEFERRED", "IMMEDIATE", "EXCLUSIVE"}:
            raise ValueError("Unsupported SQLite transaction mode")
        statements = {
            "DEFERRED": "BEGIN DEFERRED",
            "IMMEDIATE": "BEGIN IMMEDIATE",
            "EXCLUSIVE": "BEGIN EXCLUSIVE",
        }
        connection.exec_driver_sql(statements[mode])

    return engine


engine = create_database_engine(settings.database_url)
SessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a regular async session."""

    async with SessionFactory() as session:
        yield session


@asynccontextmanager
async def immediate_session(
    factory: async_sessionmaker[AsyncSession] = SessionFactory,
) -> AsyncIterator[AsyncSession]:
    """Open a serialized SQLite writer transaction using BEGIN IMMEDIATE.

    The write lock is acquired before application code reads data that it may update.
    This primitive is intended for booking creation and other contention-sensitive writes.
    """

    async with factory() as session:
        await session.connection(execution_options={"sqlite_begin_mode": "IMMEDIATE"})
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise


async def dispose_database() -> None:
    """Dispose the process-wide engine during application shutdown."""

    await engine.dispose()
