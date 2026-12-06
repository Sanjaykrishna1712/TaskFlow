from logging.config import fileConfig
import os
from dotenv import load_dotenv

from alembic import context
from sqlalchemy import create_engine, pool

from app.db import Base
from app.models import Task  # noqa: F401

config = context.config
load_dotenv()
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def database_url():
    return config.attributes.get("database_url") or os.environ.get("TODO_MIGRATION_DATABASE_URL") or os.environ.get("TODO_DATABASE_URL") or config.get_main_option("sqlalchemy.url")


def run_migrations_offline():
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True, dialect_opts={"paramstyle": "named"}, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = create_engine(database_url(), poolclass=pool.NullPool, connect_args={"connect_timeout": 5})
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
