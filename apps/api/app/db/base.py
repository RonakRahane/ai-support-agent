from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text as sa_text


class Base(DeclarativeBase):
    pass


# Lazy initialization — engine created on first use, not at import time
_engine = None
_async_session = None


def _get_engine():
    global _engine
    if _engine is None:
        from app.config import get_settings
        import re
        import ssl as ssl_module

        settings = get_settings()
        db_url = settings.DATABASE_URL

        # Ensure we use asyncpg driver
        if db_url.startswith("postgresql://"):
            db_url = db_url.replace("postgresql://", "postgresql+asyncpg://", 1)

        # Check if SSL is needed (before stripping params)
        needs_ssl = "sslmode=require" in db_url

        # Strip params that asyncpg doesn't support (sslmode, channel_binding)
        db_url = re.sub(r'[?&]sslmode=[^&]*', '', db_url)
        db_url = re.sub(r'[?&]channel_binding=[^&]*', '', db_url)
        # Clean up dangling ? or & at the end
        db_url = db_url.rstrip('?&')

        # Build connect_args for SSL (asyncpg way)
        connect_args = {}
        if needs_ssl:
            ssl_ctx = ssl_module.create_default_context()
            ssl_ctx.check_hostname = False
            ssl_ctx.verify_mode = ssl_module.CERT_NONE
            connect_args["ssl"] = ssl_ctx

        _engine = create_async_engine(
            db_url,
            echo=settings.APP_ENV == "development",
            pool_size=5,
            max_overflow=10,
            pool_pre_ping=True,
            pool_recycle=300,
            connect_args={
                **connect_args,
                "timeout": 60,   # 60s timeout for Neon cold starts
            },
        )
    return _engine


def _get_session_factory():
    global _async_session
    if _async_session is None:
        _async_session = async_sessionmaker(
            _get_engine(), class_=AsyncSession, expire_on_commit=False
        )
    return _async_session


async def get_db() -> AsyncSession:
    """FastAPI dependency: yields a DB session."""
    session_factory = _get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db():
    """Create all tables on startup. Retries for Neon cold starts."""
    import asyncio

    engine = _get_engine()
    max_retries = 3

    for attempt in range(1, max_retries + 1):
        try:
            print(f"🔌 Connecting to database (attempt {attempt}/{max_retries})...")
            async with engine.begin() as conn:
                await conn.execute(sa_text("CREATE EXTENSION IF NOT EXISTS vector"))

                # Create tables if they don't exist.
                # This is non-destructive so data is preserved across restarts.
                await conn.run_sync(Base.metadata.create_all)

            print("✅ Database initialized (tables ensured, pgvector enabled)")
            return  # Success
        except Exception as e:
            print(f"⚠️  DB connection failed (attempt {attempt}): {e}")
            if attempt < max_retries:
                print(f"   Retrying in 5 seconds...")
                await asyncio.sleep(5)
            else:
                print(f"❌ Failed to connect after {max_retries} attempts. Starting server anyway.")
                print(f"   The app will retry connections on first request.")
