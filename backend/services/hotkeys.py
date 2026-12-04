"""Optional *global* emergency-stop keys (F8 / ESC) that work even when the browser is not focused.

Needs the optional package ``pynput``.  The hot keys can only ever switch cursor control **off** - enabling
control always requires the explicit confirmation in the dashboard.  Only F8 and ESC presses are looked at;
no other key is stored or logged.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Dict, Optional


class _PynputBackend:
    def __init__(self, on_key: Callable[[str], None]):
        from pynput import keyboard  # raises ImportError / other errors when unavailable (e.g. no display)

        def handler(key):
            if key == keyboard.Key.f8:
                on_key("F8")
            elif key == keyboard.Key.esc:
                on_key("ESC")

        self._listener = keyboard.Listener(on_press=handler)
        self._listener.daemon = True

    def start(self) -> None:
        self._listener.start()

    def stop(self) -> None:
        self._listener.stop()


class HotkeyService:
    def __init__(self, on_stop: Callable[[str], None], enabled: bool = True,
                 backend_factory: Optional[Callable[[Callable[[str], None]], Any]] = None):
        self._on_stop = on_stop
        self._enabled = enabled
        self._factory = backend_factory or _PynputBackend
        self._backend: Any = None
        self.active = False
        self.reason: Optional[str] = "Not started."
        self.last_key: Optional[str] = None
        self.last_at: Optional[float] = None
        self.count = 0
        self._lock = threading.Lock()

    def start(self) -> None:
        if not self._enabled:
            self.reason = "Disabled with --no-hotkeys."
            return
        try:
            self._backend = self._factory(self._handle)
            self._backend.start()
            self.active, self.reason = True, None
        except Exception as exc:  # ImportError, no X display, missing permissions, ...
            self._backend, self.active = None, False
            self.reason = f"Global hotkeys unavailable ({type(exc).__name__}: {exc}). " \
                          "Install the optional 'pynput' package; the dashboard keys still work."

    def stop(self) -> None:
        backend, self._backend, self.active = self._backend, None, False
        if backend is not None:
            try:
                backend.stop()
            except Exception:
                pass

    def _handle(self, key: str) -> None:
        with self._lock:
            self.last_key, self.last_at, self.count = key, time.time(), self.count + 1
        try:
            self._on_stop(key)
        except Exception:
            pass

    def status(self) -> Dict[str, Any]:
        return {"global_active": self.active, "reason": self.reason, "keys": ["F8", "ESC"],
                "last_key": self.last_key, "last_at": self.last_at, "presses": self.count}
