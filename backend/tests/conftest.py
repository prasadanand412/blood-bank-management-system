import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.database.session import get_db
from main import app


SQL_DIRECTORY = Path(__file__).resolve().parents[2] / "database"
SQL_FILES = ("schema.sql", "triggers.sql", "procedures.sql", "views.sql", "seed.sql")


@pytest.fixture(scope="session")
def database_url():
    value = os.environ.get("BLOODBANK_TEST_DATABASE_URL")
    if not value:
        pytest.fail("Set BLOODBANK_TEST_DATABASE_URL to a disposable PostgreSQL database.")
    url = make_url(value)
    if url.get_backend_name() != "postgresql":
        pytest.fail("The integration suite requires PostgreSQL.")
    return url.set(drivername="postgresql+psycopg2")


@pytest.fixture
def database(database_url):
    # Each case gets a clean schema, even when endpoints commit or use separate sessions.
    schema = f"bloodbank_test_{uuid4().hex}"
    control = create_engine(database_url)
    engine = create_engine(database_url, connect_args={"options": f"-c search_path={schema}"})
    try:
        with control.begin() as connection:
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        try:
            with engine.begin() as connection:
                for filename in SQL_FILES:
                    connection.exec_driver_sql(
                        (SQL_DIRECTORY / filename).read_text(encoding="utf-8"),
                        execution_options={"no_parameters": True},
                    )
            yield engine
        finally:
            engine.dispose()
            with control.begin() as connection:
                connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
    finally:
        control.dispose()


@pytest.fixture
def client(database):
    sessions = sessionmaker(bind=database, autoflush=False)

    def get_test_db():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = get_test_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
