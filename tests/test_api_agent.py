"""Camera, calibration, cursor control, emergency stop, settings and logs - through the HTTP API."""
import json
import time

import pytest

from backend.services.calibration_runner import calibration_targets
from eyecursor.config import Settings


def wait_for(fn, timeout=6.0, interval=0.05):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(interval)
    raise AssertionError("timed out")


def status(c):
    return c.get("/api/status").json()


def start_camera(c):
    r = c.post("/api/camera/start")
    assert r.status_code == 200, r.text
    wait_for(lambda: status(c)["detection"]["tracking"])


def calibrate(c):
    assert c.post("/api/calibration/start").status_code == 200
    wait_for(lambda: status(c)["calibration"]["run"]["state"] != "running", timeout=10)
    return status(c)["calibration"]["run"]


# ------------------------------------------------------------------ status / camera
def test_status_shape_when_idle(client):
    s = status(client)
    assert s["camera"]["running"] is False and s["camera"]["error"] is None
    assert s["detection"]["face"] is False and s["detection"]["gaze"] is None
    assert s["control"]["enabled"] is False and s["control"]["available"] is False
    assert s["calibration"]["calibrated"] is False and s["calibration"]["run"]["state"] == "idle"
    assert s["clicks"] == {"session": 0, "total": 0} and s["session"] is None
    assert set(s["settings"]) == {"camera_source", "mirror", "smoothing_alpha", "deadzone_px", "click_mode",
                                  "dwell_time_s", "show_overlay"}


def test_camera_start_stop_reports_real_detection(client):
    start_camera(client)
    s = status(client)
    assert s["camera"]["running"] and s["detection"]["face"] and s["detection"]["eyes"] == 1
    assert s["detection"]["eye"]["left"]["pupil"] is True and s["detection"]["eye"]["right"] is None
    assert s["detection"]["gaze"] is not None
    wait_for(lambda: status(client)["session"] is not None)                # the tracker samples 5x per second
    r = client.post("/api/camera/stop").json()
    assert r["stopped"] is True
    s = status(client)
    assert not s["camera"]["running"] and not s["detection"]["face"] and s["detection"]["eye"] == {"left": None, "right": None}


def test_eye_sides_follow_the_mirror_setting(client):
    start_camera(client)
    assert status(client)["detection"]["eye"]["left"] is not None            # mirror on: image-left = user's left eye
    client.patch("/api/settings", json={"mirror": False})
    wait_for(lambda: status(client)["detection"]["eye"]["right"] is not None)


def test_starting_twice_is_harmless(client):
    start_camera(client)
    r = client.post("/api/camera/start")
    assert r.status_code == 200 and r.json()["started"] is False


def test_camera_error_is_reported_cleanly(client):
    """Uses the REAL FrameSource with a source that does not exist (what a missing webcam looks like)."""
    assert client.patch("/api/settings", json={"camera_source": "0"}).status_code == 200
    client.engine.settings.camera_source = "/definitely/not/here.mp4"     # bypass validation on purpose
    r = client.post("/api/camera/start")
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "camera_unavailable" and "Unknown video source" in err["message"]
    assert status(client)["camera"]["error"] == err["message"] and not status(client)["camera"]["running"]
    client.engine.settings.camera_source = "/tmp/eyecursor_api_test_still.png"
    assert client.post("/api/camera/start").status_code == 200
    assert status(client)["camera"]["error"] is None                      # cleared by a successful start


def test_camera_loss_is_detected_and_session_closed(client):
    start_camera(client)
    time.sleep(1.3)                                                        # sessions shorter than 1 s are not recorded
    client.engine._stop.set()                                              # simulate the worker thread ending
    wait_for(lambda: status(client)["camera"]["error"])
    s = status(client)
    assert "stopped delivering frames" in s["camera"]["error"] and not s["camera"]["running"]
    wait_for(lambda: client.get("/api/analytics").json()["summary"]["total_sessions"] == 1)


def test_scan_cameras_blocked_while_running_and_works_when_stopped(client):
    start_camera(client)
    r = client.post("/api/cameras/scan")
    assert r.status_code == 409 and r.json()["error"]["code"] == "camera_busy"
    client.post("/api/camera/stop")
    r = client.post("/api/cameras/scan")
    assert r.status_code == 200 and isinstance(r.json()["cameras"], list) and r.json()["scanned_at"]


# ------------------------------------------------------------------ calibration
def test_calibration_targets_match_the_original_gui_formula():
    t = calibration_targets(Settings())
    assert len(t) == 9 and t[4] == (0.5, 0.5)
    assert t[0] == pytest.approx((0.08, 0.08)) and t[8] == pytest.approx((0.92, 0.92))
    assert len({round(x, 4) for x, _ in t}) == 3 and len({round(y, 4) for _, y in t}) == 3


def test_calibration_needs_the_camera(client):
    r = client.post("/api/calibration/start")
    assert r.status_code == 409 and r.json()["error"]["code"] == "camera_not_running"


def test_full_calibration_through_the_api(client):
    start_camera(client)
    snap = client.post("/api/calibration/start").json()
    assert snap["state"] == "running" and snap["total"] == 9 and len(snap["targets"]) == 9
    seen = set()
    end = time.time() + 10
    while time.time() < end:
        run = status(client)["calibration"]["run"]
        seen.add((run["phase"]))
        if run["state"] != "running":
            break
        assert 0 <= run["phase_progress"] <= 1 and 0 <= run["overall_progress"] <= 1
        time.sleep(0.03)
    assert {"settle", "collect"} <= seen
    run = status(client)["calibration"]["run"]
    assert run["state"] == "complete", run["message"]
    assert run["overall_progress"] == 1.0 and all(run["done"])
    cal = status(client)["calibration"]
    assert cal["calibrated"] and cal["points"] == 9 and cal["fit_error"] is not None
    assert (client.engine.calibration is not None) and client.engine.calibration_valid


def test_calibration_second_start_is_refused_while_running(client):
    start_camera(client)
    client.post("/api/calibration/start")
    r = client.post("/api/calibration/start")
    assert r.status_code == 409 and r.json()["error"]["code"] == "calibration_running"
    client.post("/api/calibration/cancel")


def test_calibration_can_be_cancelled(client):
    start_camera(client)
    client.post("/api/calibration/start")
    time.sleep(0.2)
    snap = client.post("/api/calibration/cancel").json()
    assert snap["state"] == "cancelled"
    assert client.engine._calib is None and not client.engine.calibration_valid
    assert not status(client)["control"]["enabled"]


def test_calibration_failure_is_reported(client):
    client.det.motionless = True                                          # user does not move the eyes
    start_camera(client)
    run = calibrate(client)
    assert run["state"] == "failed" and "too small" in run["message"]
    assert not status(client)["calibration"]["calibrated"]


def test_stopping_the_camera_cancels_a_running_calibration(client):
    start_camera(client)
    client.post("/api/calibration/start")
    client.post("/api/camera/stop")
    assert status(client)["calibration"]["run"]["state"] in ("cancelled", "failed")
    assert client.engine._calib is None


def test_retry_after_failure_works(client):
    client.det.motionless = True
    start_camera(client)
    assert calibrate(client)["state"] == "failed"
    client.det.motionless = False
    assert calibrate(client)["state"] == "complete"


# ------------------------------------------------------------------ cursor control + emergency stop
def test_control_requires_confirmation_camera_and_calibration(client):
    r = client.post("/api/control/enable", json={})
    assert r.status_code == 400 and r.json()["error"]["code"] == "confirmation_required"
    r = client.post("/api/control/enable", json={"confirm": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "camera_not_running"
    start_camera(client)
    r = client.post("/api/control/enable", json={"confirm": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_calibrated"
    assert not client.dummy.moves and not status(client)["control"]["enabled"]


def test_control_is_never_on_by_default(client):
    start_camera(client)
    calibrate(client)
    time.sleep(0.3)
    assert status(client)["control"]["enabled"] is False and not client.dummy.moves


def test_enable_move_and_emergency_stop(client):
    start_camera(client)
    assert calibrate(client)["state"] == "complete"
    assert status(client)["control"]["available"] is True
    assert client.post("/api/control/enable", json={"confirm": True}).json()["enabled"] is True
    client.det.gaze = (0.50, 0.45)
    wait_for(lambda: client.dummy.moves)
    x, y = client.dummy.moves[-1]
    assert abs(x - 960) <= 3 and abs(y - 540) <= 3
    s = status(client)
    assert s["control"]["enabled"] and s["control"]["cursor"] == [x, y]
    assert s["detection"]["direction"] == "center" and s["detection"]["gaze_screen"] is not None

    r = client.post("/api/control/emergency-stop").json()
    assert r == {"enabled": False, "was_enabled": True, "source": "dashboard"}
    time.sleep(0.15)
    n = len(client.dummy.moves)
    time.sleep(0.3)
    assert len(client.dummy.moves) == n and not status(client)["control"]["enabled"]
    assert any("EMERGENCY STOP" in e["message"] for e in client.get("/api/logs").json()["logs"])


def test_gaze_direction_labels(client):
    start_camera(client)
    calibrate(client)
    for gaze, label in (((0.30, 0.45), "left"), ((0.70, 0.45), "right"), ((0.5, 0.35), "up"),
                        ((0.5, 0.55), "down"), ((0.30, 0.35), "up-left"), ((0.70, 0.55), "down-right")):
        client.det.gaze = gaze
        wait_for(lambda: status(client)["detection"]["direction"] == label)


def test_emergency_stop_is_safe_when_nothing_is_running(client):
    r = client.post("/api/control/emergency-stop")
    assert r.status_code == 200 and r.json()["was_enabled"] is False


def test_disable_control_endpoint(client):
    start_camera(client)
    calibrate(client)
    client.post("/api/control/enable", json={"confirm": True})
    assert client.post("/api/control/disable").json()["enabled"] is False
    assert not status(client)["control"]["enabled"]


def test_cannot_enable_control_during_calibration(client):
    start_camera(client)
    calibrate(client)
    client.post("/api/calibration/start")
    r = client.post("/api/control/enable", json={"confirm": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "calibration_running"
    client.post("/api/calibration/cancel")


def test_view_only_agent_never_moves_the_mouse(stack, tmp_path):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    from conftest import TEST_TOKEN
    _, engine, dummy, det = stack
    app = create_app(engine=engine, token=TEST_TOKEN, view_only=True, enable_hotkeys=False,
                     static_dir=tmp_path / "x", settings_path=str(tmp_path / "s.json"),
                     sessions_path=str(tmp_path / "sess.json"))
    with TestClient(app, headers={"Authorization": f"Bearer {TEST_TOKEN}"}) as c:
        start_camera(c)
        assert calibrate(c)["state"] == "complete"
        assert status(c)["control"]["available"] is False and status(c)["control"]["view_only"] is True
        r = c.post("/api/control/enable", json={"confirm": True})
        assert r.status_code == 403 and r.json()["error"]["code"] == "control_disabled"
        time.sleep(0.2)
        assert not dummy.moves
    engine.stop()


def test_mouse_unavailable_is_reported_not_crashed(stack, tmp_path):
    """A machine without a display / without permission: the controller factory raises."""
    from fastapi.testclient import TestClient
    from backend.main import create_app
    from conftest import TEST_TOKEN
    _, engine, dummy, det = stack

    def broken():
        raise RuntimeError("no display available")
    engine._controller_factory = broken
    app = create_app(engine=engine, token=TEST_TOKEN, enable_hotkeys=False, static_dir=tmp_path / "x",
                     settings_path=str(tmp_path / "s.json"), sessions_path=str(tmp_path / "sess.json"))
    with TestClient(app, headers={"Authorization": f"Bearer {TEST_TOKEN}"}) as c:
        start_camera(c)
        calibrate(c)
        r = c.post("/api/control/enable", json={"confirm": True})
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "mouse_unavailable" and "no display available" in r.json()["error"]["message"]
        assert status(c)["control"]["enabled"] is False
    engine.stop()


# ------------------------------------------------------------------ settings
def test_settings_roundtrip_and_persistence(client, tmp_path):
    r = client.patch("/api/settings", json={"smoothing_alpha": 0.4, "deadzone_px": 25, "click_mode": "dwell",
                                            "dwell_time_s": 2.0, "show_overlay": False})
    assert r.status_code == 200 and r.json()["warnings"] == []
    s = client.get("/api/settings").json()["settings"]
    assert s["smoothing_alpha"] == 0.4 and s["deadzone_px"] == 25 and s["click_mode"] == "dwell"
    e = client.engine
    assert e.filter.alpha == 0.4 and e.settings.deadzone_px == 25 and e.dwell.dwell_s == 2.0 and e.settings.click_mode == "dwell"
    saved = json.loads((tmp_path / "settings.json").read_text())
    assert saved["smoothing_alpha"] == 0.4 and saved["click_mode"] == "dwell" and saved["show_overlay"] is False


@pytest.mark.parametrize("body", [{"smoothing_alpha": 5}, {"smoothing_alpha": 0.0}, {"deadzone_px": -1},
                                  {"deadzone_px": 500}, {"click_mode": "wink"}, {"dwell_time_s": 0.1},
                                  {"mirror": "maybe"}, {"frame_width": 100}, {"unknown": 1}])
def test_invalid_settings_are_rejected(client, body):
    before = client.get("/api/settings").json()
    r = client.patch("/api/settings", json=body)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"
    assert client.get("/api/settings").json() == before


def test_camera_source_rules(client, tmp_path):
    r = client.patch("/api/settings", json={"camera_source": "/no/such/file.mp4"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_source"
    assert client.patch("/api/settings", json={"camera_source": "1"}).status_code == 200
    assert client.patch("/api/settings", json={"camera_source": "/tmp/eyecursor_api_test_still.png"}).status_code == 200
    start_camera(client)
    r = client.patch("/api/settings", json={"camera_source": "1"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "camera_busy"


def test_mirror_change_invalidates_calibration_and_stops_control(client):
    start_camera(client)
    calibrate(client)
    client.post("/api/control/enable", json={"confirm": True})
    r = client.patch("/api/settings", json={"mirror": False}).json()
    assert any("calibrate again" in w for w in r["warnings"]) and any("switched off" in w for w in r["warnings"])
    time.sleep(0.2)
    s = status(client)
    assert not s["calibration"]["calibrated"] and not s["control"]["enabled"]


def test_logs_endpoint_returns_engine_messages(client):
    start_camera(client)
    time.sleep(0.4)
    logs = client.get("/api/logs").json()["logs"]
    assert any("opened" in e["message"] or "still image" in e["message"].lower() for e in logs)
    last = logs[-1]["id"]
    assert client.get(f"/api/logs?since={last}").json()["logs"] == []


def test_unknown_route_and_method_use_the_error_format(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = client.put("/api/settings", json={})
    assert r.status_code == 405
