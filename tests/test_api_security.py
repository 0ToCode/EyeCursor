"""Authentication, origin policy, brute-force limiter and safe start-up of the agent."""
import os
import stat

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app, main
from backend.services.security import AuthLimiter, OriginPolicy, TokenAuth, load_or_create_token
from conftest import TEST_TOKEN


def test_health_is_public_and_leaks_nothing_private(client):
    r = TestClient(client.app_).get("/api/health")          # no Authorization header
    assert r.status_code == 200
    body = r.json()
    assert body["app"] == "eyecursor-agent" and body["auth"] == "bearer"
    assert "token" not in str(body).lower().replace('"auth": "bearer"', "")


@pytest.mark.parametrize("path", ["/api/status", "/api/settings", "/api/analytics", "/api/logs", "/api/cameras",
                                  "/api/calibration"])
def test_get_endpoints_need_a_token(client, path):
    anon = TestClient(client.app_)
    r = anon.get(path)
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"
    assert anon.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get(path).status_code == 200


@pytest.mark.parametrize("path", ["/api/camera/start", "/api/camera/stop", "/api/calibration/start",
                                  "/api/control/enable", "/api/control/disable", "/api/control/emergency-stop",
                                  "/api/cameras/scan"])
def test_post_endpoints_need_a_token(client, path):
    r = TestClient(client.app_).post(path, json={"confirm": True})
    assert r.status_code == 401
    assert not client.dummy.moves                           # and nothing happened


def test_foreign_origin_is_rejected_even_with_the_right_token(client):
    r = client.get("/api/status", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_origin"
    r = client.post("/api/control/enable", json={"confirm": True}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_allowed_origin_gets_cors_headers(client):
    r = client.get("/api/status", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_preflight_supports_private_network_access(client):
    r = client.options("/api/status", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization", "Access-Control-Request-Private-Network": "true"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert r.headers.get("access-control-allow-private-network") == "true"


def test_preflight_from_unknown_origin_is_not_approved(client):
    r = client.options("/api/status", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET",
                                               "Access-Control-Request-Private-Network": "true"})
    # rejected (400) and without Access-Control-Allow-Origin, so the browser refuses the real request
    assert r.status_code == 400 and "access-control-allow-origin" not in r.headers


def test_extra_origin_can_be_allowed(stack, tmp_path):
    app, engine, *_ = stack
    app2 = create_app(engine=engine, token=TEST_TOKEN, extra_origins=["https://eyecursor.vercel.app/"],
                      enable_hotkeys=False, static_dir=tmp_path / "x", settings_path=str(tmp_path / "s.json"),
                      sessions_path=str(tmp_path / "sess.json"))
    with TestClient(app2, headers={"Authorization": f"Bearer {TEST_TOKEN}"}) as c:
        r = c.get("/api/status", headers={"Origin": "https://eyecursor.vercel.app"})
        assert r.status_code == 200
        assert r.headers["access-control-allow-origin"] == "https://eyecursor.vercel.app"


def test_wrong_tokens_are_rate_limited(client):
    anon = TestClient(client.app_)
    codes = [anon.get("/api/status", headers={"Authorization": "Bearer nope"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[-1] == 429
    # even the right token is refused while the client is blocked
    assert client.get("/api/status").status_code == 429


def test_api_has_no_public_docs_or_openapi(client):
    anon = TestClient(client.app_)
    for p in ("/docs", "/redoc", "/openapi.json"):
        assert anon.get(p).status_code == 404


def test_responses_are_not_cacheable_and_nosniff(client):
    r = client.get("/api/status")
    assert r.headers["cache-control"] == "no-store" and r.headers["x-content-type-options"] == "nosniff"


# ------------------------------------------------------------------ unit tests
def test_origin_policy_rules():
    p = OriginPolicy(["https://a.vercel.app/", "http://localhost:5173"])
    assert p.is_allowed(None) and p.is_allowed("https://A.vercel.app") and not p.is_allowed("https://b.vercel.app")
    with pytest.raises(ValueError):
        p.add("*")
    with pytest.raises(ValueError):
        p.add("https://*.vercel.app")
    with pytest.raises(ValueError):
        p.add("http://example.com")                         # plain http is only accepted for localhost


def test_token_auth_requires_strong_token():
    with pytest.raises(ValueError):
        TokenAuth("short")
    a = TokenAuth("x" * 24)
    assert a.verify("x" * 24) and not a.verify("x" * 23) and not a.verify("") and not a.verify(None)


def test_token_is_created_once_and_private(tmp_path):
    t1 = load_or_create_token(tmp_path)
    assert len(t1) >= 24 and load_or_create_token(tmp_path) == t1
    assert load_or_create_token(tmp_path, rotate=True) != t1
    if os.name == "posix":
        mode = stat.S_IMODE(os.stat(tmp_path / "agent_token").st_mode)
        assert mode == 0o600


def test_auth_limiter_window():
    now = [0.0]
    lim = AuthLimiter(max_failures=3, window_s=10, clock=lambda: now[0])
    for _ in range(3):
        lim.failure("c")
    assert lim.blocked("c") and not lim.blocked("other")
    now[0] = 11
    assert not lim.blocked("c")


def test_cli_refuses_non_loopback_bind(capsys):
    assert main(["--host", "0.0.0.0"]) == 2
    assert "Refusing to listen" in capsys.readouterr().out
