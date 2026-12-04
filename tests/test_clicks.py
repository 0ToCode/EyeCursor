"""Tests of the optional click actions (dwell and long blink)."""
import os
import time

import cv2

import numpy as np
import pytest

from eyecursor.calibration import Calibration
from eyecursor.clicks import BlinkClicker, DwellClicker
from eyecursor.config import Settings
from eyecursor.controller import DummyController
from eyecursor.detector import EyeInfo, Observation
from eyecursor.engine import EyeCursorEngine

HERE = os.path.dirname(os.path.abspath(__file__))
import tempfile
IMG = os.path.join(tempfile.gettempdir(), "eyecursor_test_still.png")      # plain synthetic image used as a fake camera source
if not os.path.exists(IMG):
    cv2.imwrite(IMG, np.full((480, 640, 3), 120, np.uint8))


# ------------------------------------------------------------------ dwell logic
def test_dwell_clicks_once_after_time():
    d = DwellClicker(dwell_s=1.0, radius_px=50)
    assert not d.update(500, 500, 0.0)
    assert not d.update(505, 498, 0.5)
    assert d.progress == pytest.approx(0.5, abs=0.05)
    assert d.update(503, 502, 1.0)                 # fires
    assert not d.update(500, 500, 1.5)             # only once while the gaze stays
    assert not d.update(500, 500, 5.0)


def test_dwell_restarts_when_cursor_moves_away():
    d = DwellClicker(dwell_s=1.0, radius_px=50)
    d.update(100, 100, 0.0)
    d.update(400, 400, 0.9)                        # moved away -> timer restarts
    assert not d.update(402, 401, 1.5)
    assert d.update(402, 401, 1.95)
    d.update(900, 900, 2.0)                        # leaves the circle -> may click again
    assert d.update(900, 900, 3.1)


# ------------------------------------------------------------------ blink logic
def test_blink_deliberate_closure_clicks():
    b = BlinkClicker(0.2, 1.2)
    assert b.update(True, True, 0.0) is None
    assert b.update(True, False, 0.1) is None      # eyes lost
    assert b.update(True, False, 0.4) is None
    assert b.update(True, True, 0.6) == pytest.approx(0.1)   # eyes back after 0.5 s -> click, returns closing time


def test_blink_too_short_or_too_long_is_ignored():
    b = BlinkClicker(0.2, 1.2)
    b.update(True, False, 0.0)
    assert b.update(True, True, 0.1) is None       # quick natural blink
    b.update(True, False, 1.0)
    assert b.update(True, True, 3.0) is None       # eyes closed far too long (e.g. looked away)


def test_blink_ignored_when_face_is_lost():
    b = BlinkClicker(0.2, 1.2)
    b.update(True, False, 0.0)
    b.update(False, False, 0.4)                    # face gone -> not a blink
    assert b.update(True, True, 0.6) is None


# ------------------------------------------------------------------ engine integration
class FakeDetector:
    def __init__(self):
        self.gaze = (0.5, 0.45)
        self.eyes_open = True

    def detect(self, frame):
        if not self.eyes_open:
            return Observation(face=(0, 0, 100, 100), eyes=[], gaze=None)
        e = EyeInfo("L", (10, 10, 40, 30), (30, 25), self.gaze)
        return Observation(face=(0, 0, 100, 100), eyes=[e], gaze=self.gaze)

    def reset(self):
        pass


@pytest.fixture
def engine(tmp_path, monkeypatch):
    import eyecursor.calibration as cal_mod
    monkeypatch.setattr(cal_mod, "CALIBRATION_PATH", str(tmp_path / "cal.json"))
    s = Settings(camera_source=IMG, smoothing_alpha=1.0, dwell_time_s=0.5, click_cooldown_s=0.3)
    det, dummy = FakeDetector(), DummyController(1920, 1080)
    eng = EyeCursorEngine(s, detector=det, controller_factory=lambda: dummy)
    eng.calibration = Calibration(0.3, 0.7, 0.35, 0.55, mirror=True, created="2026-12-01 10:00:00")
    eng.fake, eng.dummy = det, dummy
    assert eng.start()[0]
    yield eng
    eng.stop()


def test_no_clicks_when_mode_off(engine):
    engine.set_control(True)
    time.sleep(1.0)
    assert engine.dummy.clicks == []


def test_dwell_click_in_engine(engine):
    engine.set_click_mode("dwell")
    engine.set_control(True)
    time.sleep(1.2)                                   # steady gaze for longer than the dwell time
    assert len(engine.dummy.clicks) == 1              # exactly one click, not a stream of clicks
    x, y = engine.dummy.clicks[0]
    assert abs(x - 960) <= 3 and abs(y - 540) <= 3
    assert engine.get_status().clicks == 1


def test_blink_click_in_engine_clicks_where_user_looked(engine):
    engine.set_click_mode("blink")
    engine.set_control(True)
    time.sleep(0.5)                                   # cursor is at the screen centre
    engine.fake.eyes_open = False                     # deliberate closure of ~0.6 s ...
    time.sleep(0.6)
    engine.fake.eyes_open = True                      # ... then the eyes reappear
    time.sleep(0.4)
    assert len(engine.dummy.clicks) == 1
    x, y = engine.dummy.clicks[0]
    assert abs(x - 960) <= 3 and abs(y - 540) <= 3


def test_quick_blink_does_not_click(engine):
    engine.set_click_mode("blink")
    engine.set_control(True)
    time.sleep(0.3)
    engine.fake.eyes_open = False
    time.sleep(0.08)
    engine.fake.eyes_open = True
    time.sleep(0.4)
    assert engine.dummy.clicks == []


def test_invalid_click_mode_falls_back_to_off(engine):
    engine.set_click_mode("nonsense")
    assert engine.settings.click_mode == "off"
