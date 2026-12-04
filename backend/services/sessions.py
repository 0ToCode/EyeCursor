"""Real usage statistics: one *session* is the time between "camera started" and "camera stopped".

Nothing here is simulated.  The tracker is fed with the genuine engine status a few times per second and
stores durations, clicks and how long the eyes were actually tracked.  Data is kept in a local JSON file.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

BUCKET_S = 30            # resolution of the activity timeline
MAX_BUCKETS = 480        # 4 hours of timeline per session; totals keep counting afterwards
MAX_SESSIONS = 500
SAVE_EVERY_S = 30.0
MIN_SESSION_S = 1.0


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


class SessionTracker:
    def __init__(self, path: Optional[str] = None, clock=time.time, bucket_s: int = BUCKET_S):
        self.path = path
        self._clock = clock
        self.bucket_s = bucket_s
        self._lock = threading.RLock()
        self._sessions: List[Dict[str, Any]] = []
        self._active: Optional[Dict[str, Any]] = None
        self._base_clicks = 0
        self._last_tick = 0.0
        self._last_clicks = 0
        self._last_save = 0.0
        self._load()

    # ------------------------------------------------------------------ persistence
    def _load(self) -> None:
        if not self.path:
            return
        try:
            with open(self.path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            sessions = data["sessions"]
            if not isinstance(sessions, list):
                raise ValueError("bad format")
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError, TypeError):
            try:                                   # keep the unreadable file for inspection, start clean
                os.replace(self.path, self.path + ".corrupt")
            except OSError:
                pass
            return
        for s in sessions:
            if not isinstance(s, dict) or "id" not in s or "started_ts" not in s:
                continue
            if s.get("ended_ts") is None:          # the agent was killed while a session was running
                s["ended_ts"] = s.get("last_update", s["started_ts"])
                s["ended_at"] = _iso(s["ended_ts"])
                s["interrupted"] = True
            self._sessions.append(s)

    def _save_locked(self) -> None:
        if not self.path:
            return
        sessions = list(self._sessions)
        if self._active is not None:
            sessions.append(self._active)
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "sessions": sessions[-MAX_SESSIONS:]}, fh)
            os.replace(tmp, self.path)
        except OSError:
            pass

    # ------------------------------------------------------------------ feeding
    def on_status(self, *, running: bool, tracking: bool, control: bool, clicks_total: int,
                  now: Optional[float] = None) -> None:
        """Called a few times per second with the current engine state."""
        now = self._clock() if now is None else now
        with self._lock:
            if running and self._active is None:
                self._begin(now, clicks_total)
            elif not running and self._active is not None:
                self._end(now, clicks_total)
                return
            a = self._active
            if a is None:
                return
            dt = min(max(now - self._last_tick, 0.0), 1.0)
            self._last_tick = now
            a["running_s"] += dt
            if tracking:
                a["tracking_s"] += dt
            if control:
                a["control_s"] += dt
            new_clicks = max(0, clicks_total - self._last_clicks)
            self._last_clicks = clicks_total
            a["clicks"] = max(0, clicks_total - self._base_clicks)
            self._bucket(a, now, dt, tracking, new_clicks)
            a["last_update"] = now
            if now - self._last_save >= SAVE_EVERY_S:
                self._last_save = now
                self._save_locked()

    def _bucket(self, a, now, dt, tracking, new_clicks) -> None:
        idx = int((now - a["started_ts"]) // self.bucket_s)
        tl = a["timeline"]
        if not tl or tl[-1]["i"] != idx:
            if len(tl) >= MAX_BUCKETS:
                return
            tl.append({"i": idx, "tracked": 0.0, "total": 0.0, "clicks": 0})
        b = tl[-1]
        b["total"] += dt
        if tracking:
            b["tracked"] += dt
        b["clicks"] += new_clicks

    def _begin(self, now: float, clicks_total: int) -> None:
        self._base_clicks = self._last_clicks = clicks_total
        self._last_tick = self._last_save = now
        self._active = {
            "id": uuid.uuid4().hex[:10], "started_ts": now, "started_at": _iso(now), "ended_ts": None,
            "ended_at": None, "running_s": 0.0, "tracking_s": 0.0, "control_s": 0.0, "clicks": 0,
            "last_update": now, "interrupted": False, "timeline": [],
        }

    def _end(self, now: float, clicks_total: int) -> None:
        a = self._active
        self._active = None
        a["clicks"] = max(0, clicks_total - self._base_clicks)
        a["ended_ts"], a["ended_at"] = now, _iso(now)
        a["last_update"] = now
        if a["running_s"] >= MIN_SESSION_S:
            self._sessions.append(a)
            del self._sessions[:-MAX_SESSIONS]
        self._save_locked()

    def close(self) -> None:
        """Finish the running session (agent shutting down)."""
        with self._lock:
            if self._active is not None:
                self._end(self._clock(), self._last_clicks)

    def clear(self) -> int:
        """Delete the stored history (a session that is running right now is kept)."""
        with self._lock:
            n = len(self._sessions)
            self._sessions.clear()
            self._save_locked()
            return n

    # ------------------------------------------------------------------ reading
    @staticmethod
    def _summary(s: Dict[str, Any], active: bool) -> Dict[str, Any]:
        run = s["running_s"]
        return {
            "id": s["id"], "started_at": s["started_at"], "ended_at": s["ended_at"], "active": active,
            "duration_s": round(run, 1), "clicks": s["clicks"], "control_s": round(s["control_s"], 1),
            "tracking_ratio": round(s["tracking_s"] / run, 3) if run > 0 else None,
            "interrupted": bool(s.get("interrupted")),
        }

    def current(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            return None if self._active is None else self._summary(self._active, True)

    def total_clicks(self) -> int:
        with self._lock:
            return sum(s["clicks"] for s in self._sessions) + (self._active["clicks"] if self._active else 0)

    def analytics(self, session_id: Optional[str] = None, limit: int = 100) -> Dict[str, Any]:
        with self._lock:
            everything = list(self._sessions) + ([self._active] if self._active else [])
            done = [s for s in everything if s is not self._active]
            total_run = sum(s["running_s"] for s in everything)
            total_track = sum(s["tracking_s"] for s in everything)
            summary = {
                "total_sessions": len(everything),
                "completed_sessions": len(done),
                "total_clicks": sum(s["clicks"] for s in everything),
                "total_duration_s": round(total_run, 1),
                "avg_duration_s": round(sum(s["running_s"] for s in done) / len(done), 1) if done else None,
                "tracking_ratio": round(total_track / total_run, 3) if total_run > 0 else None,
                "control_s": round(sum(s["control_s"] for s in everything), 1),
                "active_session": self._active is not None,
            }
            newest_first = list(reversed(everything))
            sessions = [self._summary(s, s is self._active) for s in newest_first[:limit]]

            chosen = None
            if session_id:
                chosen = next((s for s in everything if s["id"] == session_id), None)
            if chosen is None and newest_first:
                chosen = newest_first[0]
            activity = None
            if chosen is not None:
                activity = {
                    "session_id": chosen["id"], "bucket_s": self.bucket_s,
                    "points": [{"t": b["i"] * self.bucket_s,
                                "tracked_pct": round(100.0 * b["tracked"] / b["total"], 1) if b["total"] > 0 else 0.0,
                                "clicks": b["clicks"]} for b in chosen["timeline"]],
                }
            days: Dict[str, Dict[str, float]] = {}
            for s in everything:
                d = s["started_at"][:10]
                row = days.setdefault(d, {"minutes": 0.0, "clicks": 0})
                row["minutes"] += s["running_s"] / 60.0
                row["clicks"] += s["clicks"]
            daily = [{"date": d, "minutes": round(v["minutes"], 1), "clicks": int(v["clicks"])}
                     for d, v in sorted(days.items())][-14:]
            return {"summary": summary, "sessions": sessions, "activity": activity, "daily": daily}
