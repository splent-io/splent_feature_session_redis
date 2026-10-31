"""
Unit tests for splent_feature_session_redis.

inject_config runs against a bare Flask app with the configuration
splent_feature_redis would have left in it, and once after that feature has
configured the app as the loader does, so a key that the two spell
differently fails here. The Redis
client is a mock standing in for redis.from_url, so nothing ever connects;
where a URL is checked as the client reads it, redis-py parses it without
connecting.
"""

import tomllib
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from flask import Flask

from splent_io.splent_feature_session_redis import config

SESSION_URL = "redis://:s3cret@splent_feature_redis:6379/0"
TASKS_URL = "redis://:s3cret@splent_feature_redis:6379/1"


def _resolve_redis(app):
    """What the framework does right after splent_feature_redis's
    inject_config: its declared REDIS_* settings, typed, in app.config."""
    from splent_framework.params import runtime
    from splent_framework.params.schema import read_pyproject

    import splent_io.splent_feature_redis as redis_feature

    pyproject = Path(redis_feature.__file__).resolve().parents[3] / "pyproject.toml"
    if not pyproject.is_file():
        pytest.skip("this splent_feature_redis ships no pyproject.toml")
    registry = runtime.ParamRegistry()
    registry.add(
        read_pyproject("splent_feature_redis", tomllib.loads(pyproject.read_text()))
    )
    app.extensions[runtime.PARAMS_KEY] = registry
    runtime.resolve_feature(app, "splent_io.splent_feature_redis")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.setenv("SPLENT_APP", "uvlhub_splent")


@pytest.fixture
def from_url():
    client = MagicMock(name="redis_client")
    with patch.object(config.redis, "from_url", return_value=client) as builder:
        yield builder


def _app(**settings) -> Flask:
    app = Flask(__name__)
    app.config.update(settings)
    return app


def test_sessions_go_to_the_sessions_database(from_url):
    app = _app(
        REDIS_URL="redis://:s3cret@splent_feature_redis:6379",
        REDIS_SESSION_URL=SESSION_URL,
        REDIS_TASKS_URL=TASKS_URL,
    )

    config.inject_config(app)

    from_url.assert_called_once_with(SESSION_URL)
    assert app.config["SESSION_REDIS"] is from_url.return_value
    assert app.config["SESSION_TYPE"] == "redis"


def test_the_session_client_carries_the_password_and_the_database():
    app = _app(REDIS_SESSION_URL=SESSION_URL)

    config.inject_config(app)

    connection = app.config["SESSION_REDIS"].connection_pool.connection_kwargs
    assert connection["password"] == "s3cret"
    assert connection["db"] == 0
    assert connection["host"] == "splent_feature_redis"


def test_sessions_land_where_the_redis_feature_puts_them(monkeypatch):
    """Both features name REDIS_SESSION_URL, and the fallback to REDIS_URL
    hides a misspelling on either side: sessions would go quietly back to
    database 0. So the sessions go to 3 here, through splent_feature_redis's
    own configuration, as the loader runs it."""
    redis_config = pytest.importorskip("splent_io.splent_feature_redis.config")
    for key in ("REDIS_TASKS_DB", "REDIS_CACHE_DB"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("REDIS_URL", "redis://splent_feature_redis:6379")
    monkeypatch.setenv("REDIS_PASSWORD", "s3cret")
    monkeypatch.setenv("REDIS_SESSION_DB", "3")
    app = Flask(__name__)
    redis_config.inject_config(app)
    if hasattr(redis_config, "derive_urls"):
        # A splent_feature_redis that declares its settings: the framework
        # resolves them, then its init_feature builds the URLs.
        _resolve_redis(app)
        redis_config.derive_urls(app)
    if "REDIS_TASKS_URL" not in app.config:
        pytest.skip("this splent_feature_redis predates a database per use")

    config.inject_config(app)

    connection = app.config["SESSION_REDIS"].connection_pool.connection_kwargs
    assert connection["db"] == 3
    assert connection["password"] == "s3cret"
    assert connection["host"] == "splent_feature_redis"


def test_a_redis_feature_without_split_databases_still_works(from_url):
    """splent_feature_redis 1.5 provides REDIS_URL only."""
    app = _app(REDIS_URL="redis://splent_feature_redis:6379")

    config.inject_config(app)

    from_url.assert_called_once_with("redis://splent_feature_redis:6379")


def test_without_the_redis_feature_it_says_so(from_url):
    """A guessed default would only move the failure to the first request."""
    with pytest.raises(RuntimeError) as raised:
        config.inject_config(_app())

    assert "splent_feature_redis" in str(raised.value)
    from_url.assert_not_called()


def test_the_environment_is_not_read_for_the_url(monkeypatch, from_url):
    """The URL comes from splent_feature_redis, password and database
    included. A REDIS_URL in the environment has neither."""
    monkeypatch.setenv("REDIS_URL", "redis://somewhere-else:6379")

    config.inject_config(_app(REDIS_SESSION_URL=SESSION_URL))

    from_url.assert_called_once_with(SESSION_URL)


def test_sessions_are_kept_apart_per_product(from_url):
    app = _app(REDIS_SESSION_URL=SESSION_URL)

    config.inject_config(app)

    assert app.config["SESSION_KEY_PREFIX"] == "uvlhub_splent:"
    assert app.config["SESSION_COOKIE_NAME"] == "uvlhub_splent_session"
    assert app.config["SESSION_PERMANENT"] is False


def test_the_product_falls_back_to_the_app_package(monkeypatch, from_url):
    monkeypatch.delenv("SPLENT_APP")
    app = Flask("egc_wiki.app")
    app.config["REDIS_SESSION_URL"] = SESSION_URL

    config.inject_config(app)

    assert app.config["SESSION_KEY_PREFIX"] == "egc_wiki:"


def test_session_url_prefers_the_sessions_database():
    assert (
        config.session_url(
            {"REDIS_URL": "redis://h:6379", "REDIS_SESSION_URL": "redis://h:6379/0"}
        )
        == "redis://h:6379/0"
    )
