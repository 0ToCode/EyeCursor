"""TEST HARNESS - NOT FOR REAL USE.

Starts the agent with a SIMULATED detector (a cooperative "user" whose gaze follows the calibration dots), a
plain grey still image instead of a webcam and a DummyController that never touches the real mouse.  It exists so
that the dashboard UI can be exercised end to end on a machine without a webcam.  Nothing it shows is real eye
tracking.

    python tests/harness/simulated_agent.py [--port 8765] [--token <32+ chars>]
"""
import argparse
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2          # noqa: E402
import numpy as np  # noqa: E402
import uvicorn      # noqa: E402

import eyecursor.calibration as cal_mod                      # noqa: E402
from backend.main import DEFAULT_STATIC, create_app          # noqa: E402
from conftest import SimulatedDetector                       # noqa: E402
from eyecursor.config import Settings                        # noqa: E402
from eyecursor.controller import DummyController             # noqa: E402
from eyecursor.engine import EyeCursorEngine                 # noqa: E402


def build(port: int, token: str, workdir: str):
    still = os.path.join(workdir, "still.png")
    img = np.full((480, 640, 3), 40, np.uint8)
    cv2.putText(img, "SIMULATED CAMERA (test harness)", (60, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (200, 200, 200), 2)
    cv2.imwrite(still, img)
    cal_mod.CALIBRATION_PATH = os.path.join(workdir, "calibration.json")
    settings = Settings(camera_source=still, smoothing_alpha=0.5, calib_settle_s=0.4, calib_collect_s=0.5, calib_min_samples=4)
    det, dummy = SimulatedDetector(), DummyController(1920, 1080)
    engine = EyeCursorEngine(settings, detector=det, controller_factory=lambda: dummy)
    engine.calibration = None
    det.engine = engine
    app = create_app(engine=engine, token=token, enable_hotkeys=False, static_dir=DEFAULT_STATIC, port=port,
                     settings_path=os.path.join(workdir, "settings.json"), sessions_path=os.path.join(workdir, "sessions.json"))
    return app, engine, dummy, det


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--token", default="simulated-harness-token-0123456789")
    a = ap.parse_args()
    app, *_ = build(a.port, a.token, tempfile.mkdtemp(prefix="eyecursor_harness_"))
    print(f"SIMULATED agent on http://127.0.0.1:{a.port}/#token={a.token}")
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")
