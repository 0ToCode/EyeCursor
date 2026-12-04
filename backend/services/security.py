"""Pairing token, origin allow-list and brute-force protection for the local agent.

Threat model: the agent can read the webcam and move the physical mouse, so a random web page the user
happens to visit must never be able to talk to it.  Three independent layers protect it:

1. it only listens on the loopback interface (enforced in ``backend.main``),
2. browsers must come from an explicitly allowed *origin* (CORS + a server side check, also for WebSockets),
3. every call needs the secret *pairing token* that is printed in the terminal of the local computer.
"""
from __future__ import annotations

import hmac
import os
import secrets
import time
from collections import deque
from pathlib import Path
from typing import Deque, Dict, Iterable, Optional, Set

DEFAULT_PORT = 8765

# The Vite dev server and `vite preview` - always allowed so that local development works out of the box.
LOCAL_DEV_ORIGINS = (
    "http://localhost:5173", "http://127.0.0.1:5173",
    "http://localhost:4173", "http://127.0.0.1:4173",
)


def home_dir() -> Path:
    """Directory for per-user agent files (the pairing token).  Override with ``EYECURSOR_HOME``."""
    env = os.environ.get("EYECURSOR_HOME")
    return Path(env) if env else Path.home() / ".eyecursor"


def load_or_create_token(directory: Optional[Path] = None, rotate: bool = False) -> str:
    """Return the persistent pairing token, creating it (file mode 600) on first use."""
    directory = Path(directory) if directory else home_dir()
    path = directory / "agent_token"
    if not rotate:
        try:
            existing = path.read_text(encoding="utf-8").strip()
            if len(existing) >= 24:
                return existing
        except OSError:
            pass
    token = secrets.token_urlsafe(24)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(token)
        try:
            os.chmod(str(path), 0o600)
        except OSError:
            pass
    except OSError:
        pass  # token still valid for this run, the user simply has to pair again next time
    return token


def normalize_origin(origin: str) -> str:
    return origin.strip().rstrip("/").lower()


class OriginPolicy:
    """Allow-list of web origins that may talk to the agent.  Requests without an ``Origin`` header
    (curl, scripts, same-origin GET) are not browser cross-site requests and are decided by the token alone."""

    def __init__(self, origins: Iterable[str] = ()):
        self.allowed: Set[str] = set()
        for o in origins:
            self.add(o)

    def add(self, origin: str) -> None:
        o = normalize_origin(origin)
        if not o:
            return
        if o == "*" or "*" in o:
            raise ValueError("Wildcard origins are not allowed - list the exact dashboard origin instead.")
        if not (o.startswith("https://") or o.startswith("http://localhost") or o.startswith("http://127.0.0.1")):
            raise ValueError(f"Origin {origin!r} must use https:// (plain http is only accepted for localhost).")
        self.allowed.add(o)

    def is_allowed(self, origin: Optional[str]) -> bool:
        if origin is None:
            return True
        return normalize_origin(origin) in self.allowed


class TokenAuth:
    def __init__(self, token: str):
        if not token or len(token) < 16:
            raise ValueError("The pairing token must be at least 16 characters long.")
        self._token = token

    @property
    def token(self) -> str:
        return self._token

    def verify(self, candidate: Optional[str]) -> bool:
        if not candidate:
            return False
        return hmac.compare_digest(candidate.encode("utf-8"), self._token.encode("utf-8"))


class AuthLimiter:
    """Blocks a client for ``window_s`` seconds after ``max_failures`` wrong tokens (brute-force guard)."""

    def __init__(self, max_failures: int = 10, window_s: float = 60.0, clock=time.monotonic):
        self.max_failures, self.window_s, self._clock = max_failures, window_s, clock
        self._fails: Dict[str, Deque[float]] = {}

    def _prune(self, key: str) -> Deque[float]:
        q = self._fails.setdefault(key, deque())
        now = self._clock()
        while q and now - q[0] > self.window_s:
            q.popleft()
        return q

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.max_failures

    def failure(self, key: str) -> None:
        self._prune(key).append(self._clock())

    def success(self, key: str) -> None:
        self._fails.pop(key, None)
