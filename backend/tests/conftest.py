"""Integration tests use a real, temporary PostgreSQL server."""
import pytest

from app import config, db


@pytest.fixture(scope="session")
def postgres(tmp_path_factory):
    import pixeltable_pgserver
    server = pixeltable_pgserver.get_server(tmp_path_factory.mktemp("pg"))
    yield server.get_uri()
    if db.get_pool.cache_info().currsize:
        db.get_pool().close()
    db.get_pool.cache_clear()
    server.cleanup()


@pytest.fixture
def settings(postgres, monkeypatch):
    test = config.Settings(_env_file=None, database_url=postgres, admin_token="test-token", gemini_api_key="",
                           groq_api_key="", youtube_api_key="", ai_seconds_between_calls=0)
    monkeypatch.setattr(db, "get_settings", lambda: test)
    db.init_schema()
    with db.get_pool().connection() as conn:
        conn.execute("TRUNCATE runs, signals, question_groups, ai_answers, content_drafts CASCADE")
    return test
