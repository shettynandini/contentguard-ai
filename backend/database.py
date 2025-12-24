import os
from typing import AsyncGenerator, Optional

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

# Base for ORM models
Base = declarative_base()

_engine: Optional[AsyncEngine] = None
_session_maker: Optional[async_sessionmaker[AsyncSession]] = None


def _get_database_url() -> str:
    # Prefer env var; fallback to local SQLite for easy dev
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    return "postgresql+asyncpg://postgres:postgres@localhost:5432/contentguard"


async def init_db() -> None:
    global _engine, _session_maker
    if _engine is not None:
        return
    database_url = _get_database_url()
    try:
        # Try primary database URL
        _engine = create_async_engine(database_url, echo=False, future=True)
        _session_maker = async_sessionmaker(bind=_engine, expire_on_commit=False, class_=AsyncSession)
        # Import models to register metadata, then create tables
        import models  # noqa: F401
        async with _engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    except Exception as e:
        # Fallback to SQLite if primary DB is unavailable/misconfigured
        print(f"⚠️ Primary DB unavailable ({e}); falling back to local SQLite.")
        _engine = create_async_engine("sqlite+aiosqlite:///./contentguard.db", echo=False, future=True)
        _session_maker = async_sessionmaker(bind=_engine, expire_on_commit=False, class_=AsyncSession)
        import models  # noqa: F401
        async with _engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)


async def close_db() -> None:
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    if _session_maker is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    async with _session_maker() as session:
        yield session


# Backwards-compatible dependency alias expected by routers
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_session():
        yield session

