"""P0-06 (production config) and P0-07 (tokens only in the Authorization header). ADR-0003."""
import logging
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.config import Settings, settings
import app.api.v1.auth as auth_module

client = TestClient(app)

SECRET_LINK = "https://example.supabase.co/auth/v1/verify?token=SECRET-CONFIRMATION-123&type=signup"


@pytest.fixture
def clean_env(monkeypatch):
    for var in ("APP_ENV", "ENVIRONMENT", "DEBUG"):
        monkeypatch.delenv(var, raising=False)
    return monkeypatch


# acceptance 1
def test_environment_alias_means_production(clean_env):
    clean_env.setenv("ENVIRONMENT", "production")
    s = Settings(_env_file=None)
    assert s.APP_ENV == "production"
    assert s.DEBUG is False


# acceptance 2
def test_debug_is_forced_off_in_production(clean_env):
    clean_env.setenv("APP_ENV", "Production")
    clean_env.setenv("DEBUG", "true")
    s = Settings(_env_file=None)
    assert s.APP_ENV == "production"
    assert s.DEBUG is False


def test_debug_defaults_off_and_no_hardcoded_supabase_url(clean_env):
    clean_env.delenv("SUPABASE_URL", raising=False)
    s = Settings(_env_file=None)
    assert s.DEBUG is False
    assert s.SUPABASE_URL == ""


def _fake_httpx():
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"action_link": SECRET_LINK, "user": {"id": "user-123"}}
    http_client = MagicMock()
    http_client.post.return_value = resp
    fake = MagicMock()
    fake.Client.return_value.__enter__.return_value = http_client
    return fake


def _register():
    return client.post("/api/v1/auth/register", json={
        "email": "new.advocate@example.in", "password": "Password123!", "fullName": "Adv. New",
    })


# acceptance 3 + 4
@pytest.mark.parametrize("env, expect_link", [("production", False), ("staging", False), ("development", True)])
def test_registration_link_only_in_development_and_never_logged(caplog, env, expect_link):
    caplog.set_level(logging.DEBUG)
    with patch.object(auth_module, "httpx", _fake_httpx()), \
            patch.object(settings, "APP_ENV", env), \
            patch.object(settings, "SUPABASE_URL", "https://example.supabase.co"), \
            patch.object(settings, "SUPABASE_SERVICE_ROLE_KEY", "service-key"):
        res = _register()
    assert res.status_code == 201, res.text
    assert (res.json()["confirmationLink"] == SECRET_LINK) is expect_link
    assert "SECRET-CONFIRMATION-123" not in caplog.text


# P0-07 acceptance 1 (the header case is covered by test_qa_suite.test_sec_03)
@pytest.mark.unauthenticated
def test_query_string_token_is_not_accepted():
    res = client.get("/api/v1/cases?token=anything")
    assert res.status_code == 401
