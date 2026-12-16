"""Local Docker setup: .env.local.example, docker-compose.local.yml, dev settings."""

import importlib
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parent.parent


def read_env_file(path):
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


@pytest.fixture(scope="module")
def local_env():
    return read_env_file(ROOT / ".env.local.example")


def test_local_env_uses_dev_settings_and_local_storage(local_env):
    assert local_env["DJANGO_SETTINGS_MODULE"] == "config.settings.dev"
    assert local_env["USE_R2"] == "False"
    assert local_env["TAILWIND_USE_CDN"] == "False"
    files = local_env["COMPOSE_FILE"].split(local_env["COMPOSE_PATH_SEPARATOR"])
    assert files == ["docker-compose.yml", "docker-compose.local.yml"]
    assert all((ROOT / f).is_file() for f in files)


def test_local_env_hosts_are_consistent(local_env):
    allowed = local_env["ALLOWED_HOSTS"].split(",")
    for key in ("SITE_A_HOSTNAME", "SITE_B_HOSTNAME", "ADMIN_HOST"):
        assert local_env[key] in allowed
        assert local_env[key].endswith(".localhost")


def test_local_env_origins_use_the_published_web_port(local_env):
    port = int(local_env["LOCAL_WEB_PORT"])
    origins = local_env["CSRF_TRUSTED_ORIGINS"].split(",") + [local_env["WAGTAILADMIN_BASE_URL"]]
    for origin in origins:
        parts = urlsplit(origin)
        assert parts.scheme == "http" and parts.port == port, origin
    assert urlsplit(local_env["WAGTAILADMIN_BASE_URL"]).hostname == local_env["ADMIN_HOST"]


def test_local_env_database_url_matches_postgres_password(local_env):
    url = urlsplit(local_env["DATABASE_URL"])
    assert url.hostname == "db" and url.port == 5432
    assert url.username == local_env["POSTGRES_USER"]
    assert url.password == local_env["POSTGRES_PASSWORD"]
    assert url.path.lstrip("/") == local_env["POSTGRES_DB"]


def test_local_compose_binds_ports_to_loopback_only():
    text = (ROOT / "docker-compose.local.yml").read_text(encoding="utf-8")
    ports = re.findall(r'^\s*-\s*"([^"]+:\d+)"\s*$', text, re.MULTILINE)
    assert ports == ["127.0.0.1:${LOCAL_WEB_PORT:-8580}:8000", "127.0.0.1:${LOCAL_DB_PORT:-15432}:5432"]


def test_production_compose_publishes_no_ports():
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert not re.search(r"^\s*ports:", text, re.MULTILINE)


def test_dev_admin_base_url_comes_from_env(monkeypatch):
    monkeypatch.setenv("WAGTAILADMIN_BASE_URL", "http://domaina.localhost:8580")
    dev = importlib.reload(importlib.import_module("config.settings.dev"))
    assert dev.WAGTAILADMIN_BASE_URL == "http://domaina.localhost:8580"

    monkeypatch.delenv("WAGTAILADMIN_BASE_URL")
    dev = importlib.reload(dev)
    assert dev.WAGTAILADMIN_BASE_URL == "http://localhost:8000"
