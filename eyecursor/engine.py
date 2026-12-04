"""The backend engine: runs the complete pipeline in a worker thread (report sections 4.2, 5.11).

capture frame -> detect face/eyes -> gaze ratio -> calibration mapping -> exponential filter ->
clamping -> PyAutoGUI cursor movement

The user interface only talks to this class (start/stop, calibration, enable control, status, frames).
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

import cv2
import numpy as np

from .calibration import Calibration
from .camera import FrameSource
from .clicks import BlinkClicker, DwellClicker
from .config import Settings
from .controller import CursorController, DummyController
from .detector import FaceEyeDetector, Observation
from .mapper import ExponentialFilter


@dataclass
class Status:
    running: bool = False
    face: bool = False
    eyes: int = 0
    gaze: Optional[Tuple[float, float]] = None
    cursor: Optional[Tuple[int, int]] = None
    fps: float = 0.0
    control: bool = False
    calibrated: bool = False
    calibration_info: str = "Not calibrated"
    calibrating: bool = False
    click_mode: str = "off"
    dwell_progress: float = 0.0
    blink_closed_s: float = 0.0
    clicks: int = 0


class EyeCursorEngine:
    def __init__(self, settings: Optional[Settings] = None, detector=None,
                 controller_factory: Optional[Callable[[], object]] = None):
        self.settings = settings or Settings()
        self.detector = detector or FaceEyeDetector(self.settings.eye_box_alpha)
        self._controller_factory = controller_factory or (lambda: CursorController(self.settings.edge_margin_px))
        self.controller = None
        self.filter = ExponentialFilter(self.settings.smoothing_alpha)
        self.calibration: Optional[Calibration] = Calibration.load()

        self._lock = threading.RLock()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._source: Optional[FrameSource] = None
        self._control = False
        self._calib: Optional[dict] = None
        self._frame: Optional[np.ndarray] = None
        self._status = Status()
        self._logs = deque(maxlen=300)
        self._fps = 0.0
        self._cursor: Optional[Tuple[int, int]] = None
        self.dwell = DwellClicker(self.settings.dwell_time_s, self.settings.dwell_radius_px)
        self.blink = BlinkClicker(self.settings.blink_min_s, self.settings.blink_max_s)
        self._history = deque(maxlen=90)      # recent cursor positions (time, x, y)
        self._gaze_hist = deque(maxlen=max(1, self.settings.gaze_median_n))
        self._clicks = 0
        self._last_click = 0.0
        self._obs: Optional[Observation] = None   # last detector result (read-only, used by the web dashboard)

    # ================================================================== logging
    def log(self, message: str) -> None:
        self._logs.append((time.strftime("%H:%M:%S"), message))

    def drain_logs(self) -> List[Tuple[str, str]]:
        out = []
        while self._logs:
            out.append(self._logs.popleft())
        return out

    # ================================================================== lifecycle
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> Tuple[bool, str]:
        if self.running:
            return True, "Already running."
        src = FrameSource(self.settings.camera_source, self.settings.frame_width, self.settings.frame_height)
        ok, msg = src.open()
        self.log(msg)
        if not ok:
            return False, msg
        self._source = src
        self.detector.reset()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="EyeCursorEngine", daemon=True)
        self._thread.start()
        return True, msg

    def stop(self) -> None:
        self.set_control(False)
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
        self._thread = None
        if self._source is not None:
            self._source.release()
            self._source = None
        with self._lock:
            self._calib = None
            self._frame = None
            self._obs = None
            self._status = self._make_status(running=False)
        self.log("Camera stopped.")

    # ================================================================== settings
    def set_alpha(self, alpha: float) -> None:
        self.settings.smoothing_alpha = float(alpha)
        self.filter.set_alpha(alpha)

    def set_click_mode(self, mode: str) -> None:
        mode = mode if mode in ("off", "dwell", "blink") else "off"
        self.settings.click_mode = mode
        self.dwell.reset()
        self.blink.reset()
        self.log({"off": "Clicking off.", "dwell": "Dwell click ON: keep your gaze still to click.",
                  "blink": "Blink click ON: close both eyes for about half a second to click."}[mode])

    def set_deadzone(self, pixels: float) -> None:
        self.settings.deadzone_px = int(pixels)

    def set_dwell_time(self, seconds: float) -> None:
        self.settings.dwell_time_s = float(seconds)
        self.dwell.dwell_s = float(seconds)

    def set_mirror(self, mirror: bool) -> None:
        self.settings.mirror = bool(mirror)
        self.detector.reset()
        if self.calibration is not None and self.calibration.mirror != mirror:
            self.set_control(False)
            self.log("Mirror setting changed - please calibrate again.")

    # ================================================================== cursor control
    @property
    def control_active(self) -> bool:
        """Live cursor-control flag (``get_status().control`` can lag one camera frame behind)."""
        return self._control

    @property
    def calibration_valid(self) -> bool:
        return self.calibration is not None and self.calibration.mirror == self.settings.mirror

    def set_control(self, enabled: bool) -> Tuple[bool, str]:
        with self._lock:
            if not enabled:
                if self._control:
                    self.log("Cursor control OFF.")
                self._control = False
                return True, "Cursor control off."
            if not self.running:
                return False, "Start the camera first."
            if not self.calibration_valid:
                return False, "Calibrate first."
            if self._calib is not None:
                return False, "Calibration is running."
            if self.controller is None:
                try:
                    self.controller = self._controller_factory()
                except Exception as exc:  # no display, missing permissions, ...
                    msg = f"Cannot control the mouse: {exc}"
                    self.log(msg)
                    return False, msg
            self.controller.reset()
            self.filter.reset()
            self.dwell.reset()
            self.blink.reset()
            self._history.clear()
            self._gaze_hist = deque(maxlen=max(1, self.settings.gaze_median_n))
            self._control = True
            self.log("Cursor control ON.")
            return True, "Cursor control on."

    # ================================================================== calibration API
    def calibration_begin(self) -> None:
        with self._lock:
            self._control = False
            self._calib = {"points": [], "current": None}
        self.log("Calibration started.")

    def calibration_point_start(self, fx: float, fy: float) -> None:
        with self._lock:
            if self._calib is not None:
                self._calib["current"] = (fx, fy, [])

    def calibration_point_end(self) -> None:
        with self._lock:
            if self._calib is not None and self._calib["current"] is not None:
                self._calib["points"].append(self._calib["current"])
                self._calib["current"] = None

    def calibration_finish(self) -> Tuple[bool, str]:
        with self._lock:
            data, self._calib = self._calib, None
        if data is None:
            return False, "Calibration was not running."
        cal, msg = Calibration.from_samples(data["points"], mirror=self.settings.mirror,
                                            min_samples=self.settings.calib_min_samples)
        if cal is None:
            self.log("Calibration failed: " + msg)
            return False, msg
        self.calibration = cal
        try:
            cal.save()
        except OSError:
            pass
        self.log(msg)
        return True, msg

    def calibration_cancel(self) -> None:
        with self._lock:
            self._calib = None
        self.log("Calibration cancelled.")

    # ================================================================== outputs for the UI
    def get_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            return None if self._frame is None else self._frame.copy()

    def get_status(self) -> Status:
        with self._lock:
            return self._status

    def get_observation(self) -> Optional[Observation]:
        """Last face / eye / pupil observation of the worker thread (None while the camera is off)."""
        with self._lock:
            return self._obs

    def _make_status(self, running=None, obs: Optional[Observation] = None) -> Status:
        cal = self.calibration
        valid = self.calibration_valid
        if cal is None:
            info = "Not calibrated"
        elif not valid:
            info = "Recalibrate (mirror changed)"
        else:
            info = f"Calibrated {cal.created[11:16]} - error {cal.fit_error * 100:.1f}%"
        return Status(running=self.running if running is None else running,
                      face=bool(obs and obs.face), eyes=len(obs.eyes) if obs else 0,
                      gaze=obs.gaze if obs else None, cursor=self._cursor, fps=self._fps,
                      control=self._control, calibrated=valid, calibration_info=info,
                      calibrating=self._calib is not None, click_mode=self.settings.click_mode,
                      dwell_progress=self.dwell.progress, blink_closed_s=self.blink.closed_for, clicks=self._clicks)

    # ================================================================== worker thread
    def _run(self) -> None:
        src = self._source
        last = time.perf_counter()
        failures = 0
        while not self._stop.is_set():
            frame = src.read()
            if frame is None:
                failures += 1
                if failures > 30:
                    self.log("Camera stopped delivering frames.")
                    break
                time.sleep(0.03)
                continue
            failures = 0
            if self.settings.mirror:
                frame = cv2.flip(frame, 1)

            obs = self.detector.detect(frame)
            self._cursor = None
            with self._lock:
                calib = self._calib
                control = self._control
                if calib is not None and calib["current"] is not None and obs.gaze is not None:
                    calib["current"][2].append(obs.gaze)

            now = time.perf_counter()
            if control and self.calibration_valid:
                if obs.gaze is not None:
                    self._guard(lambda c, g=obs.gaze, t=now: self._move_impl(c, g, t))
                if self.settings.click_mode == "blink" and self._control:
                    start = self.blink.update(obs.face is not None, len(obs.eyes) > 0, now)
                    if start is not None:
                        self._guard(lambda c, t=start: self._blink_click(c, t))
            elif self.dwell.progress or self.blink.closed_for:
                self.dwell.reset()
                self.blink.reset()

            dt = max(now - last, 1e-6)
            last = now
            self._fps = 0.9 * self._fps + 0.1 * (1.0 / dt) if self._fps else 1.0 / dt

            shown = self._draw(frame, obs) if self.settings.show_overlay else frame
            with self._lock:
                self._frame = shown
                self._obs = obs
                self._status = self._make_status(running=True, obs=obs)

            if not src.live:                      # pace video files / still images to ~30 fps
                time.sleep(max(0.0, 1 / 30.0 - (time.perf_counter() - now)))
        with self._lock:
            self._control = False

    def _guard(self, action) -> None:
        """Run a mouse action; stop cursor control on any problem instead of crashing the loop."""
        ctrl = self.controller
        try:
            action(ctrl)
        except ctrl.failsafe_exception:
            self.set_control(False)
            self.log("Fail-safe: cursor reached a screen corner - control stopped.")
        except Exception as exc:
            self.set_control(False)
            self.log(f"Cursor control error: {type(exc).__name__}: {exc}")

    def _move_impl(self, ctrl, gaze: Tuple[float, float], now: float) -> None:
        if ctrl.external_motion():
            self.set_control(False)
            self.log("Mouse moved by hand - cursor control paused.")
            return
        width, height = ctrl.screen_size()
        self._gaze_hist.append(gaze)                                     # median of the last N measurements
        gx = float(np.median([g[0] for g in self._gaze_hist]))
        gy = float(np.median([g[1] for g in self._gaze_hist]))
        xs, ys = self.calibration.map(gx, gy, width, height)             # eye -> screen coordinates
        fx, fy = self.filter.update(xs, ys)                              # exponential filter
        prev = self._history[-1][1:] if self._history else None
        if prev is not None and math.hypot(fx - prev[0], fy - prev[1]) < self.settings.deadzone_px:
            self._cursor = prev                                          # dead zone: ignore tiny movements
        else:
            self._cursor = ctrl.move(fx, fy)                             # clamp + PyAutoGUI
        self._history.append((now, self._cursor[0], self._cursor[1]))
        if self.settings.click_mode == "dwell" and self.dwell.update(self._cursor[0], self._cursor[1], now):
            self._click(ctrl, now, "dwell")

    def _blink_click(self, ctrl, closed_at: float) -> None:
        """Click where the cursor was just before the eyes closed (closing the eyelids disturbs the gaze)."""
        target = None
        for t, x, y in self._history:
            if t <= closed_at - 0.25:
                target = (x, y)
        if target is None and self._history:
            target = self._history[0][1:]
        if target is None:
            return
        if self._click(ctrl, time.perf_counter(), "blink", move_to=target):
            self.filter.reset()

    def _click(self, ctrl, now: float, kind: str, move_to=None) -> bool:
        if now - self._last_click < self.settings.click_cooldown_s:
            return False
        if move_to is not None:
            self._cursor = ctrl.move(*move_to)
        ctrl.click()
        self._last_click = now
        self._clicks += 1
        self.log(f"Click ({kind}) at {self._cursor[0]}, {self._cursor[1]}" if self._cursor else f"Click ({kind})")
        return True

    # ------------------------------------------------------------------ drawing
    def _draw(self, frame: np.ndarray, obs: Observation) -> np.ndarray:
        img = frame.copy()
        if obs.face is None:
            cv2.putText(img, "No face detected", (14, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
            return img
        x, y, w, h = obs.face
        cv2.rectangle(img, (x, y), (x + w, y + h), (255, 200, 0), 2)
        for e in obs.eyes:
            ex, ey, ew, eh = e.box
            cv2.rectangle(img, (ex, ey), (ex + ew, ey + eh), (0, 220, 0), 2)
            if e.pupil is not None:
                px, py = int(e.pupil[0]), int(e.pupil[1])
                cv2.drawMarker(img, (px, py), (0, 0, 255), cv2.MARKER_CROSS, 12, 2)
        if obs.gaze is not None:
            cv2.putText(img, f"gaze {obs.gaze[0]:.3f}, {obs.gaze[1]:.3f}", (14, 28),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        else:
            cv2.putText(img, "Eyes not found", (14, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 140, 255), 2, cv2.LINE_AA)
        return img
