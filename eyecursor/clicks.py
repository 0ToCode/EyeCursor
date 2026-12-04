"""Optional click actions: dwell click and long-blink click.

The system moves the cursor with the eyes only.  To click, two simple and deliberate gestures are offered:

* **Dwell:**  keep the cursor (the gaze) still inside a small circle for ``dwell_s`` seconds -> one click.
              To click again the cursor has to leave the circle first.
* **Blink:**  close both eyes on purpose for a short moment (about 0.4 - 1.2 s).  Normal, quick blinks are ignored.
              A closed eye is recognised because the eye detector no longer finds the eyes while the face is visible.
"""
from __future__ import annotations

import math
from typing import Optional


class DwellClicker:
    def __init__(self, dwell_s: float = 1.2, radius_px: float = 60):
        self.dwell_s = dwell_s
        self.radius = radius_px
        self.reset()

    def reset(self) -> None:
        self._anchor = None
        self._t0 = 0.0
        self._fired = False
        self.progress = 0.0

    def update(self, x: float, y: float, now: float) -> bool:
        """Feed the current cursor position.  Returns True exactly once when the dwell time has elapsed."""
        if self._anchor is None or math.hypot(x - self._anchor[0], y - self._anchor[1]) > self.radius:
            self._anchor, self._t0, self._fired, self.progress = (x, y), now, False, 0.0
            return False
        if self._fired:
            self.progress = 1.0
            return False
        self.progress = min(1.0, (now - self._t0) / self.dwell_s)
        if now - self._t0 >= self.dwell_s:
            self._fired = True
            self.progress = 1.0
            return True
        return False


class BlinkClicker:
    def __init__(self, min_s: float = 0.2, max_s: float = 1.2):
        self.min_s, self.max_s = min_s, max_s
        self.reset()

    def reset(self) -> None:
        self._closed_at: Optional[float] = None
        self.closed_for = 0.0

    def update(self, face_present: bool, eyes_present: bool, now: float) -> Optional[float]:
        """Returns the time at which the eyes closed when a deliberate blink has just ended, otherwise None."""
        if face_present and not eyes_present:
            if self._closed_at is None:
                self._closed_at = now
            self.closed_for = now - self._closed_at
            return None
        start, self._closed_at, self.closed_for = self._closed_at, None, 0.0
        if start is not None and face_present and eyes_present and self.min_s <= now - start <= self.max_s:
            return start
        return None
