"""End-to-end test of the backend: scripted gaze -> calibration -> cursor coordinates."""
import os
import time

import cv2
import numpy as np
import pytest

from eyecursor.config import Settings
from eyecursor.controller import DummyController
from eyecursor.detector import EyeInfo, Observation
from eyecursor.engine import EyeCursorEngine

HERE = os.path.dirname(os.path.abspath(__file__))
import tempfile
IMG = os.path.join(tempfile.gettempdir(), "eyecursor_test_still.png")      # plain synthetic image used as a fake camera source
if not os.path.exists(IMG):
    cv2.imwrite(IMG, np.full((480, 640, 3), 120, np.uint8))


class FakeDetector:
    """Pretends to be the detector; the test decides where 'the eyes' look."""

    def __init__(self):
        self.gaze = (0.5, 0.5)

    def detect(self, frame):
        e = EyeInfo("L", (10, 10, 40, 30), (30, 25), self.gaze)
        return Observation(face=(0, 0, 100, 100), eyes=[e], gaze=self.gaze)

    def reset(self):
        pass


@pytest.fixture
def engine(tmp_path, monkeypatch):
    import eyecursor.calibration as cal_mod
    monkeypatch.setattr(cal_mod, "CALIBRATION_PATH", str(tmp_path / "cal.json"))
    s = Settings(camera_source=IMG, smoothing_alpha=1.0, mirror=True)
    det, dummy = FakeDetector(), DummyController(1920, 1080)
    eng = EyeCursorEngine(s, detector=det, controller_factory=lambda: dummy)
    eng.calibration = None
    eng.fake, eng.dummy = det, dummy
    ok, msg = eng.start()
    assert ok, msg
    yield eng
    eng.stop()


def calibrate(eng, fn):
    eng.calibration_begin()
    steps = [0.08 + 0.84 * i / 2 for i in range(3)]
    for fy in steps:
        for fx in steps:
            eng.fake.gaze = fn(fx, fy)
            eng.calibration_point_start(fx, fy)
            time.sleep(0.45)
            eng.calibration_point_end()
    return eng.calibration_finish()


def test_full_pipeline(engine):
    ok, msg = calibrate(engine, lambda fx, fy: (0.30 + 0.40 * fx, 0.35 + 0.20 * fy))
    assert ok, msg
    assert engine.calibration_valid
    time.sleep(0.2)                                       # status is refreshed once per frame
    assert engine.get_status().calibrated

    ok, msg = engine.set_control(True)
    assert ok, msg

    engine.fake.gaze = (0.50, 0.45)                       # looking at the middle
    time.sleep(0.3)
    x, y = engine.dummy.moves[-1]
    assert abs(x - 960) <= 2 and abs(y - 540) <= 2

    engine.fake.gaze = (0.30, 0.35)                       # top-left corner of the eye range
    time.sleep(0.3)
    assert engine.dummy.moves[-1] == (3, 3)               # clamped just inside the screen

    engine.fake.gaze = (2.0, 2.0)                         # far outside the calibrated range
    time.sleep(0.3)
    assert engine.dummy.moves[-1] == (1916, 1076)


def test_cursor_control_requires_calibration(engine):
    ok, msg = engine.set_control(True)
    assert not ok and "alibrate" in msg


def test_control_off_stops_moving(engine):
    calibrate(engine, lambda fx, fy: (0.30 + 0.40 * fx, 0.35 + 0.20 * fy))
    engine.set_control(True)
    time.sleep(0.2)
    engine.set_control(False)
    time.sleep(0.15)
    n = len(engine.dummy.moves)
    time.sleep(0.3)
    assert len(engine.dummy.moves) == n


def test_failed_calibration_with_motionless_eyes(engine):
    ok, msg = calibrate(engine, lambda fx, fy: (0.5, 0.5))
    assert not ok and "too small" in msg
    assert not engine.calibration_valid


def test_status_reports_detection(engine):
    time.sleep(0.3)
    st = engine.get_status()
    assert st.running and st.face and st.eyes == 1
    assert engine.get_frame() is not None


def test_bad_source_reports_error():
    eng = EyeCursorEngine(Settings(camera_source="/does/not/exist.mp4"), detector=FakeDetector())
    ok, msg = eng.start()
    assert not ok and "Unknown video source" in msg


def test_mirror_change_invalidates_calibration(engine):
    calibrate(engine, lambda fx, fy: (0.30 + 0.40 * fx, 0.35 + 0.20 * fy))
    assert engine.calibration_valid
    engine.set_mirror(False)
    assert not engine.calibration_valid


def test_steadiness_features_reduce_jitter(tmp_path, monkeypatch):
    """Noisy eye signal: median filter + exponential filter + dead zone must give a much steadier cursor."""
    import eyecursor.calibration as cal_mod
    from eyecursor.calibration import Calibration
    monkeypatch.setattr(cal_mod, "CALIBRATION_PATH", str(tmp_path / "c.json"))
    rng = np.random.default_rng(7)

    class Noisy(FakeDetector):
        def detect(self, frame):
            g = (0.5 + rng.normal(0, 0.012), 0.45 + rng.normal(0, 0.008))
            return Observation(face=(0, 0, 100, 100), eyes=[EyeInfo("L", (1, 1, 9, 9), (5, 5), g)], gaze=g)

    def run(**kw):
        dummy = DummyController(1920, 1080)
        eng = EyeCursorEngine(Settings(camera_source=IMG, **kw), detector=Noisy(), controller_factory=lambda: dummy)
        eng.calibration = Calibration(0.3, 0.7, 0.35, 0.55, mirror=True, created="2026-12-01 10:00:00")
        eng.start()
        eng.set_control(True)
        time.sleep(0.4)                                   # let the filters settle
        xs = []
        for _ in range(60):                               # watch where the cursor is for ~1.5 s
            c = eng.get_status().cursor
            if c is not None:
                xs.append(c[0])
            time.sleep(0.025)
        eng.stop()
        return np.std(xs), len(xs)

    raw_std, _ = run(smoothing_alpha=1.0, gaze_median_n=1, deadzone_px=0)
    steady_std, n = run(smoothing_alpha=0.2, gaze_median_n=5, deadzone_px=15)
    assert n > 10
    assert steady_std < 0.4 * raw_std
