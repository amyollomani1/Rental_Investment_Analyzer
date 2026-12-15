import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

SERVER = os.environ.get("TEST_SERVER_URL", "postgresql+psycopg://analyzer:analyzer@localhost:5433")
TEST_DB = "analyzer_test"  # dropped and recreated on every run


@pytest.fixture(scope="session")
def engine():
    admin = create_engine(f"{SERVER}/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {TEST_DB}"))
    admin.dispose()

    config = Config(Path(__file__).parents[1] / "alembic.ini")
    config.set_main_option("sqlalchemy.url", f"{SERVER}/{TEST_DB}")
    command.upgrade(config, "head")
    command.check(config)  # fails if the models and migrations disagree

    engine = create_engine(f"{SERVER}/{TEST_DB}")
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    with Session(engine) as session:
        yield session
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE properties"))
