"""Database tests use a real, temporary PostgreSQL server, never a mock."""
import os
from urllib.parse import urlsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.config import Settings
from app.database import Database
from app.database.migrate import migrate

SECRET = "test-secret-0123456789"


def make_settings(**values) -> Settings:
    defaults = dict(database_url="postgresql://unused", pipeline_secret=SECRET, gemini_api_key="", groq_api_key="",
                    youtube_api_key="", ai_seconds_between_calls=0)
    return Settings(_env_file=None, **{**defaults, **values})


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    """Uses TEST_SERVER_URL if given. Tests create and drop their own database and touch nothing else."""
    if url := os.environ.get("TEST_SERVER_URL"):
        yield url
        return
    import pixeltable_pgserver
    instance = pixeltable_pgserver.get_server(tmp_path_factory.mktemp("pg"))
    yield instance.get_uri()
    instance.cleanup()


def with_database(server: str, name: str) -> str:
    """Changes only the database name. On Linux the address ends with a socket path, which also contains slashes."""
    return urlsplit(server)._replace(path="/" + name).geturl()


@pytest.fixture(scope="session")
def database_url(server):
    name = f"test_{uuid4().hex}"
    with psycopg.connect(server, autocommit=True) as conn:
        conn.execute(f"CREATE DATABASE {name}")
    yield with_database(server, name)
    with psycopg.connect(server, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture(scope="session")
def shared_db(database_url):
    db = Database(database_url)
    migrate(db)
    yield db
    db.close()


@pytest.fixture
def db(shared_db):
    with shared_db.transaction() as conn:
        conn.execute("TRUNCATE signals, question_groups, pipeline_runs CASCADE")
    return shared_db


@pytest.fixture
def settings(database_url):
    return make_settings(database_url=database_url)


@pytest.fixture
def client(db, settings):
    with TestClient(create_app(settings, db)) as client:
        yield client
