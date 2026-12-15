from alembic import context
from sqlalchemy import create_engine

from analyzer.config import Settings
from analyzer.db import Base

url = context.config.get_main_option("sqlalchemy.url") or Settings().database_url

if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported")

with create_engine(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
