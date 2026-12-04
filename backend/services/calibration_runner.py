"""Drives the existing nine-point calibration of ``EyeCursorEngine`` from a background thread.

The Tkinter GUI ran this sequence from its full-screen window.  For the web dashboard the *agent* owns the
timing (so it can never drift between browser and engine) and publishes its progress; the browser only draws
the current target.  The engine calls and the timings (``calib_settle_s`` / ``calib_collect_s``) are exactly the
ones the original GUI used:

    calibration_begin -> for every target: settle, calibration_point_start, collect, calibration_point_end
    -> calibration_finish (computes and saves the mapping)
"""
from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from eyecursor.config import Settings


def calibration_targets(settings: Settings) -> List[Tuple[float, float]]:
    """Target positions as fractions of the screen - identical to the formula in ``eyecursor/gui.py``."""
    n = max(2, settings.calib_grid)
    ins = settings.calib_inset
    steps = [ins + (1 - 2 * ins) * i / (n - 1) for i in range(n)]
    return [(fx, fy) for fy in steps for fx in steps]


class CalibrationError(Exception):
    pass


class CalibrationRunner:
    IDLE, RUNNING, COMPLETE, FAILED, CANCELLED = "idle", "running", "complete", "failed", "cancelled"

    def __init__(self, engine, settings: Settings):
        self.engine, self.settings = engine, settings
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._state = self.IDLE
        self._message = ""
        self._targets: List[Tuple[float, float]] = []
        self._index = -1
        self._phase = "idle"
        self._phase_start = 0.0
        self._phase_len = 1.0
        self._done: List[bool] = []
        self._started_at: Optional[float] = None

    # ------------------------------------------------------------------ control
    @property
    def running(self) -> bool:
        return self._state == self.RUNNING

    def start(self) -> None:
        with self._lock:
            if self._state == self.RUNNING:
                raise CalibrationError("Calibration is already running.")
            if not self.engine.running:
                raise CalibrationError("Start the camera first.")
            self._targets = calibration_targets(self.settings)
            self._done = [False] * len(self._targets)
            self._index, self._phase, self._message = 0, "settle", ""
            self._state = self.RUNNING
            self._cancel.clear()
            self._started_at = time.monotonic()
            self._phase_start, self._phase_len = time.monotonic(), self.settings.calib_settle_s
            self._thread = threading.Thread(target=self._run, name="EyeCursorCalibration", daemon=True)
        self.engine.set_control(False)
        self._thread.start()

    def cancel(self) -> bool:
        """Cancel a running calibration.  Returns True when there was one."""
        with self._lock:
            if self._state != self.RUNNING:
                return False
        self._cancel.set()
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(timeout=3)
        return True

    # ------------------------------------------------------------------ worker
    def _wait(self, seconds: float) -> bool:
        """Sleep that ends early on cancel / camera loss.  Returns False when the run must stop."""
        end = time.monotonic() + seconds
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return True
            if self._cancel.wait(min(0.05, left)):
                return False
            if not self.engine.running:
                return False

    def _set_phase(self, index: int, phase: str, length: float) -> None:
        with self._lock:
            self._index, self._phase = index, phase
            self._phase_start, self._phase_len = time.monotonic(), max(length, 1e-6)

    def _finish(self, state: str, message: str) -> None:
        with self._lock:
            self._state, self._message, self._phase = state, message, state

    def _run(self) -> None:
        s = self.settings
        eng = self.engine
        eng.calibration_begin()
        try:
            for i, (fx, fy) in enumerate(self._targets):
                self._set_phase(i, "settle", s.calib_settle_s)
                if not self._wait(s.calib_settle_s):
                    return self._abort()
                eng.calibration_point_start(fx, fy)
                self._set_phase(i, "collect", s.calib_collect_s)
                if not self._wait(s.calib_collect_s):
                    return self._abort()
                eng.calibration_point_end()
                with self._lock:
                    self._done[i] = True
            ok, msg = eng.calibration_finish()
            self._finish(self.COMPLETE if ok else self.FAILED, msg)
        except Exception as exc:  # never leave the engine stuck in calibration mode
            eng.calibration_cancel()
            self._finish(self.FAILED, f"Calibration error: {type(exc).__name__}: {exc}")

    def _abort(self) -> None:
        self.engine.calibration_cancel()
        if self._cancel.is_set():
            self._finish(self.CANCELLED, "Calibration cancelled.")
        else:
            self._finish(self.FAILED, "The camera stopped during calibration.")

    # ------------------------------------------------------------------ reporting
    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            total = len(self._targets)
            elapsed = time.monotonic() - self._phase_start
            progress = 0.0
            if self._state == self.RUNNING:
                progress = max(0.0, min(1.0, elapsed / self._phase_len))
            done = sum(self._done)
            overall = (done + (progress if self._phase == "collect" else 0.0)) / total if total else 0.0
            if self._state in (self.COMPLETE,):
                overall = 1.0
            return {
                "state": self._state,
                "message": self._message,
                "phase": self._phase,
                "index": self._index if self._state == self.RUNNING else None,
                "total": total,
                "phase_progress": round(progress, 3),
                "overall_progress": round(overall, 3),
                "targets": [[round(x, 4), round(y, 4)] for x, y in self._targets],
                "done": list(self._done),
                "settle_s": self.settings.calib_settle_s,
                "collect_s": self.settings.calib_collect_s,
            }
