"""``Agent`` - the single object the HTTP / WebSocket layer talks to.

It only *wraps* the existing ``EyeCursorEngine`` (no eye-tracking logic lives here) and adds what a networked
dashboard needs: validated settings changes, a backend driven calibration run, usage statistics, an activity
log and the safety rules around cursor control.
"""
from __future__ import annotations

import os
import platform
import sys
import threading
import time
from collections import deque
from typing import Any, Deque, Dict, List, Optional

import cv2

from eyecursor.camera import FrameSource
from eyecursor.config import Settings
from eyecursor.mapper import clamp

from .. import __version__
from .calibration_runner import CalibrationError, CalibrationRunner
from .hotkeys import HotkeyService
from .security import AuthLimiter, OriginPolicy, TokenAuth
from .sessions import SessionTracker


class AgentError(Exception):
    """An error that is reported to API clients as ``{"error": {"code", "message"}}``."""

    def __init__(self, code: str, message: str, status: int = 409):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _control_error_code(message: str) -> str:
    if message.startswith("Start the camera"):
        return "camera_not_running"
    if message.startswith("Calibrate"):
        return "not_calibrated"
    if message.startswith("Calibration is running"):
        return "calibration_running"
    if message.startswith("Cannot control the mouse"):
        return "mouse_unavailable"
    return "control_failed"


class Agent:
    def __init__(self, engine, settings: Settings, *, token: str, origins: OriginPolicy,
                 view_only: bool = False, hotkeys: Optional[HotkeyService] = None,
                 settings_path: Optional[str] = None, sessions_path: Optional[str] = None):
        self.engine = engine
        self.settings = settings
        self.settings_path = settings_path
        self.view_only = view_only
        self.auth = TokenAuth(token)
        self.origins = origins
        self.limiter = AuthLimiter()
        self.tracker = SessionTracker(sessions_path)
        self.calibration = CalibrationRunner(engine, settings)
        self.hotkeys = hotkeys or HotkeyService(self.emergency_stop, enabled=False)
        self.started = time.time()
        self.camera_error: Optional[str] = None
        self._camera_expected = False
        self._cam_lock = threading.Lock()
        self._logs: Deque[Dict[str, Any]] = deque(maxlen=200)
        self._log_id = 0
        self._cameras: List[Dict[str, str]] = []
        self._scanned_at: Optional[float] = None

    # ================================================================== logging
    def log(self, message: str) -> None:
        self.engine.log(message)

    def pump_logs(self) -> None:
        for ts, msg in self.engine.drain_logs():
            self._log_id += 1
            self._logs.append({"id": self._log_id, "time": ts, "message": msg})

    def logs_since(self, last_id: int = 0) -> List[Dict[str, Any]]:
        return [e for e in list(self._logs) if e["id"] > last_id]

    # ================================================================== monitor (called ~5x per second)
    def tick(self) -> None:
        self.pump_logs()
        eng = self.engine
        if self._camera_expected and not eng.running:
            # the worker thread ended on its own: the camera stopped delivering frames
            self._camera_expected = False
            self.camera_error = "The camera stopped delivering frames."
            self.calibration.cancel()
            try:
                eng.stop()
            except Exception as exc:
                self.log(f"Error while releasing the camera: {exc}")
        st = eng.get_status()
        self.tracker.on_status(running=st.running, tracking=bool(st.running and st.face and st.eyes > 0 and st.gaze),
                               control=st.control, clicks_total=st.clicks)

    # ================================================================== camera
    def start_camera(self) -> Dict[str, Any]:
        with self._cam_lock:
            if self.engine.running:
                return {"started": False, "message": "The camera is already running."}
            self.camera_error = None
            ok, msg = self.engine.start()
            if not ok:
                self.camera_error = msg
                raise AgentError("camera_unavailable", msg, 409)
            self._camera_expected = True
            return {"started": True, "message": msg}

    def stop_camera(self) -> Dict[str, Any]:
        with self._cam_lock:
            self.calibration.cancel()
            self._camera_expected = False
            was = self.engine.running
            self.engine.stop()
            return {"stopped": was, "message": "Camera stopped." if was else "The camera was not running."}

    def scan_cameras(self, max_index: int = 5) -> List[Dict[str, str]]:
        """Probe camera indices 0..max_index.  Not allowed while the camera is in use (probing would disturb it)."""
        with self._cam_lock:
            if self.engine.running:
                raise AgentError("camera_busy", "Stop the camera before scanning for other cameras.", 409)
            found = []
            for i in range(max_index + 1):
                src = FrameSource(str(i), 320, 240)
                try:
                    ok, _ = src.open()
                finally:
                    src.release()
                if ok:
                    found.append({"id": str(i), "label": f"Camera {i}"})
            self._cameras, self._scanned_at = found, time.time()
            return found

    def cameras(self) -> Dict[str, Any]:
        return {"cameras": self._cameras, "scanned_at": self._scanned_at, "current": self.settings.camera_source,
                "can_scan": not self.engine.running}

    # ================================================================== calibration
    def start_calibration(self) -> Dict[str, Any]:
        try:
            self.calibration.start()
        except CalibrationError as exc:
            msg = str(exc)
            code = "calibration_running" if "already" in msg else "camera_not_running"
            raise AgentError(code, msg, 409)
        return self.calibration.snapshot()

    def cancel_calibration(self) -> Dict[str, Any]:
        self.calibration.cancel()
        return self.calibration.snapshot()

    # ================================================================== cursor control & safety
    def enable_control(self, confirm: bool) -> Dict[str, Any]:
        if self.view_only:
            raise AgentError("control_disabled", "This agent was started in view-only mode (--view-only): "
                                                 "mouse control is disabled.", 403)
        if not confirm:
            raise AgentError("confirmation_required", "Enabling cursor control needs explicit confirmation.", 400)
        ok, msg = self.engine.set_control(True)
        if not ok:
            raise AgentError(_control_error_code(msg), msg, 409)
        return {"enabled": True, "message": msg}

    def disable_control(self) -> Dict[str, Any]:
        self.engine.set_control(False)
        return {"enabled": False, "message": "Cursor control off."}

    def emergency_stop(self, source: str = "dashboard") -> Dict[str, Any]:
        was_on = self.engine.control_active
        self.engine.set_control(False)
        cancelled = self.calibration.cancel()
        if was_on or cancelled:
            self.log(f"EMERGENCY STOP ({source}) - cursor control switched off.")
        return {"enabled": False, "was_enabled": was_on, "source": source}

    # ================================================================== settings
    def settings_dict(self) -> Dict[str, Any]:
        s = self.settings
        return {
            "camera_source": s.camera_source, "mirror": s.mirror, "smoothing_alpha": s.smoothing_alpha,
            "deadzone_px": s.deadzone_px, "click_mode": s.click_mode, "dwell_time_s": s.dwell_time_s,
            "show_overlay": s.show_overlay,
        }

    def update_settings(self, changes: Dict[str, Any]) -> Dict[str, Any]:
        eng, warnings = self.engine, []
        if "camera_source" in changes:
            src = str(changes["camera_source"]).strip() or "0"
            if eng.running and src != self.settings.camera_source:
                raise AgentError("camera_busy", "Stop the camera before changing the camera source.", 409)
            if not src.isdigit() and not os.path.isfile(src):
                raise AgentError("invalid_source", f"Unknown video source {src!r}: use a camera number such as 0, "
                                                   "or the path of an existing video / image file.", 422)
            self.settings.camera_source = src
        if "smoothing_alpha" in changes:
            eng.set_alpha(changes["smoothing_alpha"])
        if "deadzone_px" in changes:
            eng.set_deadzone(changes["deadzone_px"])
        if "dwell_time_s" in changes:
            eng.set_dwell_time(changes["dwell_time_s"])
        if "click_mode" in changes:
            eng.set_click_mode(changes["click_mode"])
        if "show_overlay" in changes:
            self.settings.show_overlay = bool(changes["show_overlay"])
        if "mirror" in changes and bool(changes["mirror"]) != self.settings.mirror:
            was_on = self.engine.control_active
            eng.set_mirror(changes["mirror"])
            if eng.calibration is not None:
                warnings.append("Mirroring changed - please calibrate again before enabling cursor control.")
            if was_on:
                warnings.append("Cursor control was switched off.")
        if self.settings_path:
            self.settings.save(self.settings_path)
        return {"settings": self.settings_dict(), "warnings": warnings}

    # ================================================================== status snapshot
    def _direction(self, gaze) -> Dict[str, Any]:
        """Gaze direction on the screen - only meaningful with a valid calibration."""
        eng = self.engine
        if gaze is None or not eng.calibration_valid:
            return {"screen": None, "direction": None}
        nx, ny = eng.calibration.normalised(*gaze)
        dx, dy = nx - 0.5, ny - 0.5
        horiz = "left" if dx < -0.15 else "right" if dx > 0.15 else ""
        vert = "up" if dy < -0.15 else "down" if dy > 0.15 else ""
        label = "-".join(p for p in (vert, horiz) if p) or "center"
        return {"screen": [round(clamp(nx, 0, 1), 3), round(clamp(ny, 0, 1), 3)], "direction": label}

    def _eyes(self, obs) -> Dict[str, Any]:
        out: Dict[str, Any] = {"left": None, "right": None}
        if obs is None:
            return out
        for e in obs.eyes:
            # The frame is mirrored by default: the image's left half then shows the user's LEFT eye.
            user_side = ("left" if e.side == "L" else "right") if self.settings.mirror else \
                        ("right" if e.side == "L" else "left")
            out[user_side] = {
                "pupil": e.pupil is not None,
                "ratio": [round(e.ratio[0], 3), round(e.ratio[1], 3)] if e.ratio else None,
            }
        return out

    def snapshot(self) -> Dict[str, Any]:
        eng = self.engine
        st = eng.get_status()
        obs = eng.get_observation() if st.running else None
        cal = eng.calibration
        d = self._direction(st.gaze)
        run = self.calibration.snapshot()
        cur = self.tracker.current()
        control_possible = (not self.view_only) and st.running and st.calibrated and not st.calibrating
        return {
            "agent": {
                "version": __version__, "uptime_s": round(time.time() - self.started, 1), "view_only": self.view_only,
                "platform": f"{platform.system()} {platform.release()}", "python": sys.version.split()[0],
                "hotkeys": self.hotkeys.status(),
            },
            "camera": {"running": st.running, "source": self.settings.camera_source, "fps": round(st.fps, 1),
                       "error": self.camera_error},
            "detection": {
                "face": st.face, "eyes": st.eyes, "eye": self._eyes(obs),
                "gaze": [round(st.gaze[0], 4), round(st.gaze[1], 4)] if st.gaze else None,
                "gaze_screen": d["screen"], "direction": d["direction"],
                "tracking": bool(st.running and st.face and st.eyes > 0 and st.gaze),
            },
            "calibration": {
                "calibrated": st.calibrated, "info": st.calibration_info,
                "created": cal.created if cal else None, "points": cal.points if cal else None,
                "fit_error": round(cal.fit_error, 4) if cal else None,
                "mirror_matches": eng.calibration_valid if cal else None, "run": run,
            },
            "control": {
                "enabled": eng.control_active, "available": control_possible, "view_only": self.view_only,
                "cursor": list(st.cursor) if st.cursor else None, "click_mode": st.click_mode,
                "dwell_progress": round(st.dwell_progress, 3), "blink_closed_s": round(st.blink_closed_s, 2),
            },
            "clicks": {"session": cur["clicks"] if cur else 0, "total": self.tracker.total_clicks()},
            "session": cur,
            "settings": self.settings_dict(),
        }

    def jpeg_frame(self, quality: int = 70) -> Optional[bytes]:
        frame = self.engine.get_frame()
        if frame is None:
            return None
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
        return buf.tobytes() if ok else None

    # ================================================================== lifecycle
    def shutdown(self) -> None:
        """Called when the agent exits: mouse control off, camera released, statistics saved."""
        try:
            self.calibration.cancel()
            self.engine.set_control(False)
            self.engine.stop()
        finally:
            self.tracker.close()
            self.hotkeys.stop()
