"""Cursor control through PyAutoGUI (report section 5.10) with boundary clamping (section 5.9)."""
from __future__ import annotations

import math
import time
from collections import deque
from typing import Optional, Tuple

from .mapper import clamp


class CursorController:
    """Moves the real mouse cursor.  PyAutoGUI is imported lazily so that the rest of the program
    (and the unit tests) work on machines without a display."""

    def __init__(self, margin: int = 3):
        import pyautogui  # noqa: WPS433  (lazy import on purpose)

        self.pg = pyautogui
        self.failsafe_exception = pyautogui.FailSafeException
        pyautogui.FAILSAFE = True      # emergency stop: physically move the mouse into a screen corner
        pyautogui.PAUSE = 0            # no artificial delay after each call (real-time loop)
        self.margin = margin
        self._last: Optional[Tuple[int, int]] = None
        self._events = deque()          # times at which the cursor was found away from where we put it

    def screen_size(self) -> Tuple[int, int]:
        size = self.pg.size()
        return int(size[0]), int(size[1])

    def move(self, x: float, y: float) -> Tuple[int, int]:
        width, height = self.screen_size()
        m = self.margin
        cx = int(round(clamp(x, m, width - 1 - m)))
        cy = int(round(clamp(y, m, height - 1 - m)))
        self.pg.moveTo(cx, cy, _pause=False)
        self._last = (cx, cy)
        return cx, cy

    def click(self) -> None:
        """Left mouse click at the current cursor position."""
        self.pg.click(_pause=False)

    def external_motion(self) -> bool:
        """True when somebody else (a physical mouse) keeps moving the cursor away from where we put it:
        at least 3 such events within one second.  A single glitch is ignored."""
        if self._last is None:
            return False
        pos = self.pg.position()
        now = time.monotonic()
        if math.hypot(pos[0] - self._last[0], pos[1] - self._last[1]) > 80:
            self._events.append(now)
        while self._events and now - self._events[0] > 1.0:
            self._events.popleft()
        return len(self._events) >= 3

    def reset(self) -> None:
        self._last = None
        self._events.clear()


class DummyController:
    """Does not touch the real mouse - used by tests and when no display is available."""

    class _FailSafe(Exception):
        pass

    failsafe_exception = _FailSafe

    def __init__(self, width: int = 1920, height: int = 1080, margin: int = 3):
        self.width, self.height, self.margin = width, height, margin
        self.moves = []
        self.clicks = []

    def screen_size(self) -> Tuple[int, int]:
        return self.width, self.height

    def move(self, x: float, y: float) -> Tuple[int, int]:
        cx = int(round(clamp(x, self.margin, self.width - 1 - self.margin)))
        cy = int(round(clamp(y, self.margin, self.height - 1 - self.margin)))
        self.moves.append((cx, cy))
        return cx, cy

    def click(self) -> None:
        self.clicks.append(self.moves[-1] if self.moves else None)

    def external_motion(self) -> bool:
        return False

    def reset(self) -> None:
        self.moves.clear()
        self.clicks.clear()
