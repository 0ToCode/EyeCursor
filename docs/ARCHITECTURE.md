# Architecture

```
Browser (React dashboard)
   |  REST  /api/*   +   WebSocket /ws      Authorization: Bearer <pairing token>
   v
FastAPI agent (backend/)           127.0.0.1:8765, allow-listed origins only
   |  Agent facade (services/agent.py), CalibrationRunner, SessionTracker, HotkeyService
   v
EyeCursorEngine (eyecursor/engine.py)  ->  detector / calibration / mapper / clicks
   v
OpenCV camera      PyAutoGUI controller (real mouse)
```

The agent only calls methods that already exist in the engine. Three small read-only additions were made to
`engine.py`: `get_observation()`, the `control_active` property, and a stored last observation.
Algorithms are untouched.

## REST API

All routes except `/api/health` require the Bearer token. Errors use `{"error": {"code", "message"}}`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Public liveness and version |
| GET | `/api/status` | Full status snapshot |
| GET | `/api/logs` | Recent engine log lines |
| POST | `/api/camera/start`, `/api/camera/stop` | Camera lifecycle |
| GET / POST | `/api/cameras`, `/api/cameras/scan` | List and scan cameras (scan blocked while running) |
| GET | `/api/calibration` | Calibration state and progress |
| POST | `/api/calibration/start`, `/cancel` | Run or cancel nine-point calibration |
| POST | `/api/control/enable` | Needs `{"confirm": true}` |
| POST | `/api/control/disable`, `/emergency-stop` | Always allowed |
| GET / PATCH | `/api/settings` | Supported settings only (unknown fields rejected) |
| GET / DELETE | `/api/analytics` | Recorded sessions / clear them |

## WebSocket `/ws`

1. Client sends `{"type":"auth","token":"..."}` within 5 s (close codes 4401 bad token, 4403 bad origin, 4429 rate limited).
2. Server sends `ready`, then `status` snapshots at about 15 Hz, `log` events, and binary JPEG preview frames.
3. Client may send `{"type":"preview","enabled":true|false}`.
4. When the last client disconnects, cursor control is switched off (dead-man switch).

## Security model

Loopback bind; exact-origin allow-list (CORS and a server-side check, also for WebSockets); persistent token
(`~/.eyecursor/agent_token`, mode 600) with rate limiting; explicit `confirm` to enable control; `--view-only`;
dead-man switch; global F8 / ESC that can only turn control off; no OpenAPI docs; `no-store` and `nosniff` headers;
Private Network Access preflight support.

## Calibration

`CalibrationRunner` drives the existing engine calls (`calibration_begin`, `calibration_point_start`,
`calibration_point_end`, `calibration_finish`, `calibration_cancel`) with the same nine targets as the Tkinter GUI.
Each point has a 0.9 s settle and 1.3 s collection (about 20 s in total). The browser only draws the current target.

## Analytics

`SessionTracker` records real sessions (camera start to stop): clicks, tracking ratio, control time and 30 s timeline
buckets. Sessions shorter than 1 s are dropped. Data is stored atomically in `sessions.json`. No sample data exists.

## Frontend

Vite + React 19 + Tailwind v4 tokens. A slice-based external store (`useSyncExternalStore`) re-renders a component
only when its slice changes. Providers: preferences, toasts, confirmations, agent connection, UI.
