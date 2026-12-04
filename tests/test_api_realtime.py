"""WebSocket (status + JPEG preview), dead-man switch, hotkeys, static dashboard serving."""
import json
import time

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.main import create_app
from backend.services.hotkeys import HotkeyService
from conftest import TEST_TOKEN
from test_api_agent import calibrate, start_camera, status, wait_for


def ws_login(c, token=TEST_TOKEN, **kw):
    ws = c.websocket_connect("/ws", **kw)
    s = ws.__enter__()
    s.send_text(json.dumps({"type": "auth", "token": token}))
    return ws, s


def test_ws_rejects_missing_or_wrong_token(client):
    for payload in ({"type": "auth", "token": "wrong"}, {"type": "hello"}):
        with client.websocket_connect("/ws") as ws:
            ws.send_text(json.dumps(payload))
            with pytest.raises(WebSocketDisconnect) as e:
                ws.receive_text()
            assert e.value.code == 4401


def test_ws_rejects_foreign_origin(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"Origin": "https://evil.example"}) as ws:
            ws.send_text(json.dumps({"type": "auth", "token": TEST_TOKEN}))
            ws.receive_text()


def test_ws_streams_status_and_logs(client):
    with client.websocket_connect("/ws", headers={"Origin": "http://localhost:5173"}) as ws:
        ws.send_text(json.dumps({"type": "auth", "token": TEST_TOKEN}))
        assert json.loads(ws.receive_text())["type"] == "ready"
        kinds = set()
        for _ in range(6):
            kinds.add(json.loads(ws.receive_text())["type"])
        assert "status" in kinds
        start_camera(client)
        for _ in range(60):
            m = json.loads(ws.receive_text())
            if m["type"] == "status" and m["data"]["detection"]["tracking"]:
                break
        else:
            raise AssertionError("no tracking status over the websocket")
        assert m["data"]["camera"]["running"] is True


def test_ws_preview_is_only_sent_on_request(client):
    start_camera(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": TEST_TOKEN}))
        for _ in range(8):                                   # no binary frames without a request
            assert ws.receive().get("bytes") is None
        ws.send_text(json.dumps({"type": "preview", "enabled": True}))
        for _ in range(80):
            msg = ws.receive()
            if msg.get("bytes"):
                assert msg["bytes"][:2] == b"\xff\xd8"       # a real JPEG
                break
        else:
            raise AssertionError("no JPEG frame received")


def test_dead_man_switch_turns_control_off_when_last_dashboard_leaves(client):
    start_camera(client)
    calibrate(client)
    with client.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"type": "auth", "token": TEST_TOKEN}))
        ws.receive_text()
        assert client.post("/api/control/enable", json={"confirm": True}).json()["enabled"]
        assert status(client)["control"]["enabled"]
    wait_for(lambda: not status(client)["control"]["enabled"])
    wait_for(lambda: any("disconnected" in e["message"] for e in client.get("/api/logs").json()["logs"]))


def test_control_stays_on_while_another_dashboard_is_connected(client):
    start_camera(client)
    calibrate(client)
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        for w in (a, b):
            w.send_text(json.dumps({"type": "auth", "token": TEST_TOKEN}))
            w.receive_text()
        client.post("/api/control/enable", json={"confirm": True})
        a.close()
        time.sleep(0.4)
        assert status(client)["control"]["enabled"]
    wait_for(lambda: not status(client)["control"]["enabled"])


# ------------------------------------------------------------------ hotkeys
class FakeBackend:
    def __init__(self, cb):
        self.cb, self.started, self.stopped = cb, False, False

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True


def test_global_hotkey_triggers_emergency_stop_but_never_enables(stack, tmp_path):
    _, engine, dummy, det = stack
    holder = {}

    def factory(cb):
        holder["b"] = FakeBackend(cb)
        return holder["b"]
    app = create_app(engine=engine, token=TEST_TOKEN, static_dir=tmp_path / "x", settings_path=str(tmp_path / "s.json"),
                     sessions_path=str(tmp_path / "sess.json"), enable_hotkeys=True)
    app.state.agent.hotkeys = HotkeyService(app.state.agent.emergency_stop, backend_factory=factory)
    with TestClient(app, headers={"Authorization": f"Bearer {TEST_TOKEN}"}) as c:
        assert holder["b"].started
        hk = status(c)["agent"]["hotkeys"]
        assert hk["global_active"] is True and hk["presses"] == 0
        start_camera(c)
        calibrate(c)
        assert status(c)["control"]["enabled"] is False
        holder["b"].cb("F8")                                  # F8 with control OFF must not switch it on
        assert status(c)["control"]["enabled"] is False
        c.post("/api/control/enable", json={"confirm": True})
        assert status(c)["control"]["enabled"]
        holder["b"].cb("ESC")
        wait_for(lambda: not status(c)["control"]["enabled"])
        hk = status(c)["agent"]["hotkeys"]
        assert hk["presses"] == 2 and hk["last_key"] == "ESC"
    assert holder["b"].stopped
    engine.stop()


def test_hotkey_failure_is_reported_honestly():
    def broken(cb):
        raise ImportError("no pynput here")
    svc = HotkeyService(lambda k: None, backend_factory=broken)
    svc.start()
    st = svc.status()
    assert st["global_active"] is False and "no pynput here" in st["reason"]
    disabled = HotkeyService(lambda k: None, enabled=False)
    disabled.start()
    assert disabled.status()["global_active"] is False and "--no-hotkeys" in disabled.status()["reason"]


# ------------------------------------------------------------------ static dashboard
def test_agent_serves_the_built_dashboard(stack, tmp_path):
    _, engine, *_ = stack
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>EyeCursor</title>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("top secret")
    app = create_app(engine=engine, token=TEST_TOKEN, enable_hotkeys=False, static_dir=dist,
                     settings_path=str(tmp_path / "s.json"), sessions_path=str(tmp_path / "sess.json"))
    with TestClient(app) as c:
        r = c.get("/")
        assert r.status_code == 200 and "EyeCursor" in r.text and r.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
        assert c.get("/analytics").text.startswith("<!doctype html>")             # SPA fallback for client routes
        assert c.get("/assets/app.js").status_code == 200
        assert c.get("/api/nope").json()["error"]["code"] == "not_found"          # API 404s stay JSON
        assert c.get("/api/health").json()["app"] == "eyecursor-agent"
        for evil in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"):
            assert "top secret" not in c.get(evil).text
    engine.stop()
