"""Usage statistics: every number must come from real engine status, nothing is simulated."""
import json

import pytest

from backend.services.sessions import MIN_SESSION_S, SessionTracker


def feed(t: SessionTracker, start, seconds, *, running=True, tracking=True, control=False, clicks=0, step=0.2):
    n = int(round(seconds / step))
    for i in range(n + 1):
        t.on_status(running=running, tracking=tracking, control=control, clicks_total=clicks, now=start + i * step)
    return start + n * step


def test_empty_tracker_has_no_data():
    a = SessionTracker().analytics()
    assert a["summary"]["total_sessions"] == 0 and a["sessions"] == [] and a["activity"] is None and a["daily"] == []
    assert a["summary"]["avg_duration_s"] is None and a["summary"]["tracking_ratio"] is None


def test_session_lifecycle_duration_clicks_and_tracking(tmp_path):
    t = SessionTracker(str(tmp_path / "s.json"))
    end = feed(t, 1000.0, 10, tracking=True, clicks=0)
    end = feed(t, end + 0.2, 10, tracking=False, control=True, clicks=3)
    t.on_status(running=False, tracking=False, control=False, clicks_total=3, now=end + 0.2)
    a = t.analytics()
    s = a["summary"]
    assert s["total_sessions"] == 1 and s["completed_sessions"] == 1 and s["active_session"] is False
    assert s["total_clicks"] == 3 and 19 <= s["total_duration_s"] <= 21
    assert s["tracking_ratio"] == pytest.approx(0.5, abs=0.06)
    assert s["control_s"] == pytest.approx(10, abs=1.0)
    assert a["sessions"][0]["clicks"] == 3 and a["sessions"][0]["active"] is False


def test_clicks_are_counted_per_session_not_lifetime():
    t = SessionTracker()
    end = feed(t, 0.0, 3, clicks=10)                       # engine already had 10 clicks before this session
    end = feed(t, end, 3, clicks=14)
    t.on_status(running=False, tracking=False, control=False, clicks_total=14, now=end + 0.2)
    end2 = feed(t, 100.0, 3, clicks=14)
    feed(t, end2, 3, clicks=16)
    t.on_status(running=False, tracking=False, control=False, clicks_total=16, now=200.0)
    a = t.analytics()
    assert [s["clicks"] for s in a["sessions"]] == [2, 4] and a["summary"]["total_clicks"] == 6


def test_active_session_is_reported_and_average_uses_completed_only():
    t = SessionTracker()
    end = feed(t, 0.0, 10)
    t.on_status(running=False, tracking=False, control=False, clicks_total=0, now=end + 0.2)
    feed(t, 50.0, 4)
    a = t.analytics()
    assert a["summary"]["total_sessions"] == 2 and a["summary"]["completed_sessions"] == 1
    assert a["summary"]["active_session"] and a["sessions"][0]["active"] is True
    assert a["summary"]["avg_duration_s"] == pytest.approx(10, abs=0.5)
    assert t.current()["duration_s"] == pytest.approx(4, abs=0.5)


def test_sessions_shorter_than_the_minimum_are_dropped():
    t = SessionTracker()
    feed(t, 0.0, MIN_SESSION_S / 2)
    t.on_status(running=False, tracking=False, control=False, clicks_total=0, now=5.0)
    assert t.analytics()["summary"]["total_sessions"] == 0


def test_timeline_buckets_reflect_real_tracking():
    t = SessionTracker(bucket_s=30)
    end = feed(t, 0.0, 29.8, tracking=True)                 # first bucket: tracked all the time
    end = feed(t, end + 0.2, 29.8, tracking=False)          # second bucket: never tracked
    t.on_status(running=False, tracking=False, control=False, clicks_total=0, now=end + 1)
    pts = t.analytics()["activity"]["points"]
    assert [p["t"] for p in pts] == [0, 30] and pts[0]["tracked_pct"] > 95 and pts[1]["tracked_pct"] < 5


def test_stalled_monitor_does_not_inflate_duration():
    t = SessionTracker()
    t.on_status(running=True, tracking=True, control=False, clicks_total=0, now=0.0)
    t.on_status(running=True, tracking=True, control=False, clicks_total=0, now=600.0)   # the loop stalled for 10 min
    t.on_status(running=False, tracking=False, control=False, clicks_total=0, now=600.2)
    assert t.analytics()["summary"]["total_duration_s"] <= 1.5


def test_history_persists_and_unfinished_sessions_are_recovered(tmp_path):
    path = str(tmp_path / "s.json")
    t = SessionTracker(path)
    end = feed(t, 1000.0, 40, clicks=2)
    t.on_status(running=False, tracking=False, control=False, clicks_total=2, now=end + 0.2)
    feed(t, 2000.0, 40)                                     # agent "crashes" while this one is running
    t._save_locked()
    t2 = SessionTracker(path)
    a = t2.analytics()
    assert a["summary"]["total_sessions"] == 2 and a["summary"]["active_session"] is False
    interrupted = [s for s in a["sessions"] if s["interrupted"]]
    assert len(interrupted) == 1 and interrupted[0]["duration_s"] > 30


def test_corrupt_history_file_is_set_aside_not_fatal(tmp_path):
    p = tmp_path / "s.json"
    p.write_text("{not json")
    t = SessionTracker(str(p))
    assert t.analytics()["summary"]["total_sessions"] == 0
    assert (tmp_path / "s.json.corrupt").exists()


def test_clear_keeps_the_running_session():
    t = SessionTracker()
    end = feed(t, 0.0, 5)
    t.on_status(running=False, tracking=False, control=False, clicks_total=0, now=end + 0.2)
    feed(t, 50.0, 5)
    assert t.clear() == 1
    a = t.analytics()
    assert a["summary"]["total_sessions"] == 1 and a["summary"]["active_session"]


def test_daily_aggregate_and_activity_selection():
    t = SessionTracker()
    end = feed(t, 0.0, 6)
    t.on_status(running=False, tracking=False, control=False, clicks_total=0, now=end + 0.2)
    first_id = t.analytics()["sessions"][0]["id"]
    feed(t, 100.0, 6)
    a = t.analytics(session_id=first_id)
    assert a["activity"]["session_id"] == first_id
    assert len(a["daily"]) == 1 and a["daily"][0]["minutes"] > 0.1
    json.dumps(a)                                           # must be JSON serialisable
