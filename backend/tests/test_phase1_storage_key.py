"""R-44: a wrong SUPABASE_SERVICE_ROLE_KEY (e.g. the anon key) is reported, not left to fail silently."""
import base64
import json

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.storage_service import storage_service

client = TestClient(app)


def fake_jwt(**claims) -> str:
    """An unsigned token with the given claims (never a real key)."""
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return f"{enc({'alg': 'HS256', 'typ': 'JWT'})}.{enc(claims)}.signature"


def test_anon_key_in_the_service_role_slot_is_reported(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://abcdefgh.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", fake_jwt(role="anon", ref="abcdefgh"))
    problem = storage_service.supabase_key_problem()
    assert problem and "'anon'" in problem and "service_role" in problem
    assert client.get("/api/v1/health/details").json()["storage_key_problem"] == problem


def test_key_from_another_project_is_reported(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://abcdefgh.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", fake_jwt(role="service_role", ref="zzzzzzzz"))
    assert "zzzzzzzz" in storage_service.supabase_key_problem()


def test_correct_service_role_key_and_non_jwt_keys_pass(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://abcdefgh.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", fake_jwt(role="service_role", ref="abcdefgh"))
    assert storage_service.supabase_key_problem() is None
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "sb_secret_not_a_jwt")
    assert storage_service.supabase_key_problem() is None
    monkeypatch.setattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "")
    assert storage_service.supabase_key_problem() is None
