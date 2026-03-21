import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# Load application environment variables
from dotenv import load_dotenv
load_dotenv()

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Overwrite the alembic.ini URL with the one from the environment
if os.environ.get("DATABASE_URL"):
    # SQLAlchemy requires postgresql:// instead of postgres:// (if applicable, though async uses postgresql+asyncpg)
    # Note: asyncpg driver must be specified for async engines, but Alembic can use synchronous driver
    db_url = os.environ.get("DATABASE_URL")
    if db_url.startswith("postgresql://"):
        # alembic typically uses a sync driver (psycopg2) if we don't configure async env.py 
        # but let's just stick to the URL and see if it works with the default postgresql dialect.
        # Actually our models use vector, and our db uses asyncpg. 
        # Lets just pass the URL.
        db_url = db_url.replace("postgresql://", "postgresql+psycopg2://") if "asyncpg" not in db_url else db_url
        
    config.set_main_option("sqlalchemy.url", db_url)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
from app.db.base import Base
import app.db.models  # Ensures models are imported so metadata is populated
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
