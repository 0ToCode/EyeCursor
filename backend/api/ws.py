"""WebSocket: live status (JSON text frames), camera preview (binary JPEG frames) and log events.

Protocol
    client -> {"type": "auth", "token": "..."}                 first message, within 5 s
    server -> {"type": "ready", "version": "..."}              then, ~15x per second:
    server -> {"type": "status", "data": {...}}                full status snapshot
    server -> binary                                           a JPEG of the preview (only if requested)
    server -> {"type": "log", "entries": [...]}                new activity-log lines
    client -> {"type": "preview", "enabled": true}             start / stop the JPEG stream
When the last dashboard disconnects while cursor control is on, control is switched off (dead-man switch).
"""
from __future__ import annotations

import asyncio
import json
from typing import Dict

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .. import __version__
from ..services.agent import Agent

router = APIRouter()
TICK_S = 1 / 15
SEND_TIMEOUT_S = 1.5
AUTH_TIMEOUT_S = 5.0


class Hub:
    def __init__(self, agent: Agent):
        self.agent = agent
        self.clients: Dict[WebSocket, dict] = {}
        self._last_log = 0

    async def _send(self, ws: WebSocket, *, text: str = None, data: bytes = None) -> None:
        try:
            if text is not None:
                await asyncio.wait_for(ws.send_text(text), SEND_TIMEOUT_S)
            else:
                await asyncio.wait_for(ws.send_bytes(data), SEND_TIMEOUT_S)
        except Exception:
            self.clients.pop(ws, None)      # slow or dead client: drop it

    async def run(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            t0 = loop.time()
            try:
                if self.clients:
                    await self._tick(loop)
            except Exception:
                pass                         # a broken tick must never kill the broadcaster
            await asyncio.sleep(max(0.0, TICK_S - (loop.time() - t0)))

    async def _tick(self, loop) -> None:
        snap = self.agent.snapshot()
        text = json.dumps({"type": "status", "data": snap})
        jobs = [self._send(ws, text=text) for ws in list(self.clients)]
        entries = self.agent.logs_since(self._last_log)
        if entries:
            self._last_log = entries[-1]["id"]
            log_text = json.dumps({"type": "log", "entries": entries})
            jobs += [self._send(ws, text=log_text) for ws in list(self.clients)]
        if snap["camera"]["running"] and any(c.get("preview") for c in self.clients.values()):
            jpeg = await loop.run_in_executor(None, self.agent.jpeg_frame)
            if jpeg:
                jobs += [self._send(ws, data=jpeg) for ws, c in list(self.clients.items()) if c.get("preview")]
        if jobs:
            await asyncio.gather(*jobs)


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    agent: Agent = ws.app.state.agent
    hub: Hub = ws.app.state.hub
    # Browsers do not apply CORS to WebSockets, so the origin is checked here.
    if not agent.origins.is_allowed(ws.headers.get("origin")):
        await ws.close(code=4403)
        return
    key = ws.client.host if ws.client else "unknown"
    if agent.limiter.blocked(key):
        await ws.close(code=4429)
        return
    await ws.accept()
    try:
        first = json.loads(await asyncio.wait_for(ws.receive_text(), AUTH_TIMEOUT_S))
        token = first.get("token") if isinstance(first, dict) and first.get("type") == "auth" else None
    except Exception:
        token = None
    if not agent.auth.verify(token):
        agent.limiter.failure(key)
        await ws.close(code=4401)
        return
    agent.limiter.success(key)

    hub.clients[ws] = {"preview": False}
    try:
        await ws.send_text(json.dumps({"type": "ready", "version": __version__}))
        await ws.send_text(json.dumps({"type": "log", "entries": agent.logs_since(0)}))
        while True:
            msg = json.loads(await ws.receive_text())
            if isinstance(msg, dict) and msg.get("type") == "preview" and ws in hub.clients:
                hub.clients[ws]["preview"] = bool(msg.get("enabled"))
    except WebSocketDisconnect:
        pass
    except Exception:                    # malformed client message or a broken socket: just end the session
        pass
    finally:
        hub.clients.pop(ws, None)
        if not hub.clients and agent.engine.control_active:
            agent.engine.set_control(False)
            agent.log("All dashboards disconnected - cursor control switched off for safety.")
