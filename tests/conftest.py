import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------------------------------------------
# Shared fixtures for the API tests.  NOTHING here touches a real camera or the real mouse:
# the detector is simulated and the cursor controller is a DummyController that only records moves.
# ---------------------------------------------------------------------------------------------------------------
import tempfile

import pytest

TEST_TOKEN = "t" * 32
STILL_IMAGE = os.path.join(tempfile.gettempdir(), "eyecursor_api_test_still.png")


def _ensure_still_image():
    if not os.path.exists(STILL_IMAGE):
        import cv2
        import numpy as np
        cv2.imwrite(STILL_IMAGE, np.full((240, 320, 3), 110, np.uint8))


class SimulatedDetector:
    """Pretends to find a face with one eye.  While a calibration target is shown the simulated gaze follows
    it (like a cooperative user); otherwise the test decides where the 'eyes' look."""

    def __init__(self):
        self.gaze = (0.5, 0.45)
        self.engine = None
        self.motionless = False
        self.face = True

    def detect(self, frame):
        from eyecursor.detector import EyeInfo, Observation
        if not self.face:
            return Observation()
        g = self.gaze
        calib = getattr(self.engine, "_calib", None) if self.engine is not None else None
        if calib is not None and calib.get("current") is not None and not self.motionless:
            fx, fy = calib["current"][0], calib["current"][1]
            g = (0.30 + 0.40 * fx, 0.35 + 0.20 * fy)
        elif calib is not None and self.motionless:
            g = (0.5, 0.5)
        eye = EyeInfo("L", (10, 10, 40, 30), (30, 25), g)
        return Observation(face=(0, 0, 100, 100), eyes=[eye], gaze=g)

    def reset(self):
        pass


@pytest.fixture
def stack(tmp_path, monkeypatch):
    """(app, engine, dummy_controller, detector) wired together with temp files."""
    import eyecursor.calibration as cal_mod
    from backend.main import create_app
    from eyecursor.config import Settings
    from eyecursor.controller import DummyController
    from eyecursor.engine import EyeCursorEngine

    _ensure_still_image()
    monkeypatch.setattr(cal_mod, "CALIBRATION_PATH", str(tmp_path / "calibration.json"))
    settings = Settings(camera_source=STILL_IMAGE, smoothing_alpha=1.0, mirror=True, calib_settle_s=0.05,
                        calib_collect_s=0.25, calib_min_samples=3)
    det, dummy = SimulatedDetector(), DummyController(1920, 1080)
    engine = EyeCursorEngine(settings, detector=det, controller_factory=lambda: dummy)
    engine.calibration = None
    det.engine = engine
    app = create_app(engine=engine, token=TEST_TOKEN, enable_hotkeys=False, static_dir=tmp_path / "no-dist",
                     settings_path=str(tmp_path / "settings.json"), sessions_path=str(tmp_path / "sessions.json"))
    return app, engine, dummy, det


@pytest.fixture
def client(stack):
    from fastapi.testclient import TestClient
    app, engine, dummy, det = stack
    with TestClient(app, headers={"Authorization": f"Bearer {TEST_TOKEN}"}) as c:
        c.engine, c.dummy, c.det, c.app_ = engine, dummy, det, app
        yield c
    engine.stop()
