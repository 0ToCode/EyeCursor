"""Unit tests of the maths used in the pipeline (no camera or display needed)."""
import math

import numpy as np
import pytest

from eyecursor.calibration import Calibration
from eyecursor.controller import DummyController
from eyecursor.mapper import ExponentialFilter, clamp


# ------------------------------------------------------------------ clamping / filter
def test_clamp():
    assert clamp(-5, 0, 100) == 0
    assert clamp(250, 0, 100) == 100
    assert clamp(42, 0, 100) == 42


def test_exponential_filter_formula():
    f = ExponentialFilter(0.5)
    assert f.update(100, 200) == (100, 200)          # first sample initialises the filter
    x, y = f.update(200, 400)                        # 0.5*200 + 0.5*100, 0.5*400 + 0.5*200
    assert (x, y) == (150, 300)


def test_exponential_filter_converges_and_smooths():
    f = ExponentialFilter(0.2)
    f.update(0, 0)
    values = [f.update(100, 100)[0] for _ in range(60)]
    assert all(b >= a for a, b in zip(values, values[1:]))   # monotonic approach
    assert values[-1] == pytest.approx(100, abs=0.1)
    assert values[0] == pytest.approx(20)                    # a * step


def test_filter_reduces_jitter():
    rng = np.random.default_rng(1)
    raw = 500 + rng.normal(0, 20, 400)
    f = ExponentialFilter(0.15)
    out = np.array([f.update(v, v)[0] for v in raw])
    assert out[50:].std() < 0.5 * raw[50:].std()


def test_filter_alpha_limits():
    f = ExponentialFilter(5)
    assert f.alpha == 1.0
    f.set_alpha(-1)
    assert f.alpha == 0.01


def test_controller_clamps_inside_screen():
    c = DummyController(1920, 1080, margin=3)
    assert c.move(-500, -20) == (3, 3)
    assert c.move(5000, 9000) == (1916, 1076)
    assert c.move(960.4, 540.6) == (960, 541)


# ------------------------------------------------------------------ calibration
def _points(fn, grid=3, inset=0.08, n=15, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    steps = [inset + (1 - 2 * inset) * i / (grid - 1) for i in range(grid)]
    pts = []
    for fy in steps:
        for fx in steps:
            gx, gy = fn(fx, fy)
            pts.append((fx, fy, [(gx + rng.normal(0, noise), gy + rng.normal(0, noise)) for _ in range(n)]))
    return pts


def test_calibration_recovers_linear_mapping():
    gaze = lambda fx, fy: (0.30 + 0.40 * fx, 0.35 + 0.20 * fy)
    cal, msg = Calibration.from_samples(_points(gaze))
    assert cal is not None, msg
    assert cal.x_min == pytest.approx(0.30, abs=1e-6) and cal.x_max == pytest.approx(0.70, abs=1e-6)
    assert cal.y_min == pytest.approx(0.35, abs=1e-6) and cal.y_max == pytest.approx(0.55, abs=1e-6)
    x, y = cal.map(0.50, 0.45, 1920, 1080)              # centre of the eye range -> centre of the screen
    assert (x, y) == (pytest.approx(960), pytest.approx(540))
    assert cal.fit_error < 1e-6


def test_calibration_formula_matches_report():
    cal = Calibration(x_min=200, x_max=400, y_min=100, y_max=200)   # example of report section 5.7
    assert cal.map(300, 150, 1920, 1080) == (960, 540)


def test_calibration_with_noise_is_close():
    gaze = lambda fx, fy: (0.30 + 0.40 * fx, 0.35 + 0.20 * fy)
    cal, _ = Calibration.from_samples(_points(gaze, noise=0.01, n=40, seed=3))
    x, y = cal.map(0.30 + 0.40 * 0.25, 0.35 + 0.20 * 0.75, 1000, 1000)
    assert abs(x - 250) < 40 and abs(y - 750) < 70


def test_calibration_rejects_small_eye_range():
    cal, msg = Calibration.from_samples(_points(lambda fx, fy: (0.5, 0.5)))
    assert cal is None and "too small" in msg


def test_calibration_rejects_missing_samples():
    pts = _points(lambda fx, fy: (0.3 + 0.4 * fx, 0.35 + 0.2 * fy))
    pts[4] = (pts[4][0], pts[4][1], [])
    cal, msg = Calibration.from_samples(pts)
    assert cal is None and "Not enough eye data" in msg


def test_calibration_save_load(tmp_path):
    cal = Calibration(0.3, 0.7, 0.35, 0.55, mirror=True, created="2026-12-01 10:00:00", points=9, fit_error=0.01)
    f = tmp_path / "cal.json"
    cal.save(str(f))
    assert Calibration.load(str(f)) == cal
    assert Calibration.load(str(tmp_path / "missing.json")) is None


# ------------------------------------------------------------------ manual-mouse override
class _FakePG:
    FailSafeException = RuntimeError

    def __init__(self):
        self.pos = (0, 0)

    def position(self):
        return self.pos


def _real_controller_with_fake_pg():
    from eyecursor.controller import CursorController
    import collections
    c = object.__new__(CursorController)
    c.pg, c.margin, c._last, c._events = _FakePG(), 3, (500, 500), collections.deque()
    return c


def test_external_mouse_motion_detected_only_when_repeated():
    c = _real_controller_with_fake_pg()
    c.pg.pos = (500, 500)
    assert not c.external_motion()           # cursor where we left it
    c.pg.pos = (100, 100)
    assert not c.external_motion()           # one glitch is ignored
    assert not c.external_motion()           # two events
    assert c.external_motion()               # three within one second -> somebody is using a mouse
    c.reset()
    assert not c.external_motion()
