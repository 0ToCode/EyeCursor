# EyeCursor

**Eyeball-controlled cursor movement system.** Move your mouse with your eyes, using only an ordinary webcam.
Python / OpenCV engine, a local FastAPI agent, and a React dashboard to run it all.

* **Project of:** B.Tech CSE-IoT, GNIOT, Greater Noida
* **Engine:** Python, OpenCV, NumPy, PyAutoGUI (unchanged, with three tiny read-only additions, see `docs/ARCHITECTURE.md`)
* **New in 2.0:** local FastAPI agent + React dashboard. The classic Tkinter app still works exactly as before.

## Screenshots

> Captured on a machine **without a webcam**, against the simulated test harness (`tests/harness/simulated_agent.py`).
> The camera picture and the gaze in them are simulated. Replace them with your own captures from a real run.

| | |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Live tracking](docs/screenshots/live-tracking.png) |
| Dashboard (dark): readiness progress, statistics, live eye | Live tracking (simulated camera): detection and gaze |
| ![Calibration](docs/screenshots/calibration.png) | ![Cursor control](docs/screenshots/cursor-control.png) |
| Calibration: nine-point grid and progress | Cursor control and emergency stop |
| ![Analytics](docs/screenshots/analytics.png) | ![Light theme](docs/screenshots/dashboard-light.png) |
| Analytics from real recorded sessions (light theme) | Light theme (switch in the top bar or Settings) |
| ![Mobile](docs/screenshots/mobile.png) | |
| Phone layout | |

## Features

* **Dark and light themes** (follows your system, or switch in the top bar / Settings).
* **Dashboard** with an always-honest readiness path: agent, camera, face and eyes, calibration, cursor control.
* **Live tracking:** camera preview with the engine's own overlay, face / left eye / right eye indicators, pupil
  visualisation, gaze direction, clear camera-error messages with fixes.
* **Calibration:** the original nine-point calibration, run full screen from the dashboard. The agent owns the timing.
* **Cursor control:** explicit enable with confirmation, smoothing and steadiness sliders, live status, emergency stop.
* **Settings:** camera selection and scan, mirror, click mode (off, dwell, long blink), dwell time, smoothing, steadiness,
  overlay, application preferences. Only settings the Python engine really supports.
* **Analytics:** sessions, clicks, average duration, eye-tracking activity and session history from real recorded data.
  With no data there is an empty state, never fake numbers.
* **Help and about:** how it works, installation, calibration, enabling control, emergency stop, troubleshooting.
* **Safety first:** control never turns on by itself, needs a token, a calibration and a confirmation, turns off when the
  dashboard disconnects, and has five independent stop mechanisms. See [Security](#security-model).

## Architecture

```
React dashboard  (browser; local build or hosted on Vercel)
      |   HTTP (REST)  +  one WebSocket   - pairing token required
      v
Local Python FastAPI agent   (runs on YOUR computer, listens on 127.0.0.1 only)
      |
Existing EyeCursor engine  (eyecursor/engine.py - unchanged algorithms)
      |
OpenCV + webcam  +  PyAutoGUI
      |
The real mouse cursor
```

The webcam and the mouse **never** leave your computer: only the agent touches them. A hosted dashboard is just a
remote control that talks to the agent on `127.0.0.1`. Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Installation and quick start

You need **Python 3.9+**, a **webcam** and, for the dashboard, **Node.js 20+**.

### 1. Build the dashboard once

```bash
cd frontend
npm install
npm run build
cd ..
```

### 2. Start the agent

| System | Command |
|---|---|
| Windows | double-click `run_agent.bat` |
| Linux / macOS | `./run_agent.sh` |
| Manual | `python -m venv .venv`, activate it, `pip install -r backend/requirements.txt`, `python main.py --agent --open` |

The agent prints a dashboard link containing your **pairing token** and opens it. The dashboard is served by the agent
itself, so nothing else is needed. macOS asks for *Camera* and *Accessibility* permission for Terminal / Python;
Linux needs an X11 session (PyAutoGUI does not work on Wayland).

Optional global **F8 / ESC** stop keys that work in any window: `pip install -r backend/requirements-hotkeys.txt`.

### 3. Use it

1. **Start camera** on the dashboard. Check that Face and eyes are green.
2. **Calibrate** (about 20 seconds, move your eyes, not your head).
3. **Enable cursor control** and confirm. **F8 / Esc** switch it off.

### Run the frontend in development mode

```bash
cd frontend && npm run dev          # http://127.0.0.1:5173
python main.py --agent              # in another terminal; paste its address and token under "Connect agent"
```

### Agent options

`python main.py --agent --help` lists them: `--port`, `--allow-origin URL` (hosted dashboard), `--view-only`
(never move the mouse), `--no-hotkeys`, `--new-token`, `--no-static`, `--open`, `--source` (camera number or video file).

### The classic Tkinter app

`python main.py` (or `run.bat` / `run.sh`) starts the original desktop application, unchanged.

#### Clicking (optional, off by default)
The cursor is moved by the eyes; to click choose a **Click mode** in the *Settings* panel:

| Mode | How to click |
|---|---|
| **Dwell** | Keep your gaze still for about 1.2 s (adjustable 0.5 - 3 s, circle of 60 px). One click is made; move away to click again. |
| **Long blink** | Close **both eyes on purpose for about half a second**. Normal quick blinks are ignored. The click is made where the cursor was just before the eyes closed. |

A pause of 1 s is kept between two clicks. The *Click* line of the status panel shows the dwell progress / blink state and the number of clicks.
Clicks are real left mouse clicks - be careful when the cursor is over buttons such as *Close* or *Delete*.

Settings:
* *Smoothing (a)* - low value = steadier cursor, high value = faster response (default 0.2).
* *Steadiness (px)* - the cursor ignores movements smaller than this many pixels (default 15). Raise it if the cursor still shakes.
* In addition, the program takes the median of the last 5 eye measurements to remove sudden spikes.
Run `python main.py --source video.mp4` to test with a video file or an image instead of a webcam.

#### Emergency stop
* Press **ESC** or **F8** while the EyeCursor window has focus, or
* move the **physical mouse** into any screen corner (PyAutoGUI fail-safe), or
* just use the physical mouse: if it is moved by hand repeatedly, control is paused automatically.

#### Tips for good results
* Sit about 50-70 cm from the screen, camera at eye level, **even light on the face** (no window behind you).
* Keep the head still after calibration. If you move or change your seat, press *Calibrate* again.
* Glasses with strong reflections reduce accuracy.
* Webcam eye tracking is far less precise than a dedicated infrared eye tracker - it is good for moving the pointer
  to large targets, not for pixel-precise work. Increase smoothing if the cursor shakes.


## Security model

* The agent listens on **127.0.0.1 only** (it refuses other interfaces unless you pass `--unsafe-bind`).
* Every API call and the WebSocket need the secret **pairing token**, stored in `~/.eyecursor/agent_token` (mode 600).
  Wrong tokens are rate limited. The API explorer is disabled.
* Browsers must come from an **allow-listed origin** (CORS and a server-side check, also for WebSockets).
  A hosted dashboard must be allowed explicitly with `--allow-origin`. No wildcards.
* Cursor control is **never on by default** and needs: camera running, a valid calibration, an explicit
  `confirm: true`, and an agent that is not in `--view-only` mode.
* Dead-man switch: when the last dashboard disconnects, control is switched off.
* Global F8 / ESC can only switch control **off**, never on.

## Running the tests

```bash
pip install -r backend/requirements-dev.txt
python -m pytest tests                   # engine tests + API tests (no webcam or mouse needed)
cd frontend && npm test                  # dashboard unit tests
```

The report of what was tested, and what could not be, is in [`docs/TESTING_REPORT.md`](docs/TESTING_REPORT.md).
`tests/harness/simulated_agent.py` starts the whole stack with a *simulated* camera and gaze so the UI can be tried
without hardware. It is a test tool; it never controls the real mouse.

## Project structure

```
EyeCursor/
├── frontend/                 React dashboard (Vite, Tailwind, Recharts)
│   ├── src/pages/            Dashboard, LiveTracking, Calibration, CursorControl, Settings, Analytics, Help
│   ├── src/components/       ui/ (design system), features/ (eye, gaze pad, calibration overlay, charts)
│   ├── src/layouts/          sidebar, top bar, connection banner
│   ├── src/hooks/            agent connection, toasts, confirmations, readiness
│   ├── src/services/         API client, live store, storage, formatting (+ unit tests)
│   └── vercel.json           Vercel deployment
├── backend/                  Local FastAPI agent
│   ├── main.py               app factory + command line
│   ├── api/                  routes, WebSocket hub, schemas, auth dependencies, error format
│   └── services/             agent facade, calibration runner, sessions, security, hotkeys
├── eyecursor/                The original engine (camera, detector, calibration, mapper, controller, clicks, engine, gui)
├── tests/                    Engine tests + API tests + tests/harness (simulated agent)
├── docs/                     ARCHITECTURE.md, TESTING_REPORT.md, REPORT_MAPPING.md, screenshots/
├── main.py                   Tkinter app, or the agent with --agent
├── render.yaml               Optional static hosting of the dashboard on Render
├── README.md   DEPLOYMENT.md
└── run.sh run.bat run_agent.sh run_agent.bat
```

## Deployment

Short version: host the **dashboard** on Vercel (or Render static); the **agent always runs locally**. A cloud server
cannot read your webcam or move your mouse, so there is deliberately no Render service for the agent.
Step by step: [`DEPLOYMENT.md`](DEPLOYMENT.md).

## How the eye-tracking engine works

```
Webcam -> frame -> (mirror) -> face detection -> eye detection -> eye-box tracking -> pupil localisation
       -> gaze ratio (gx, gy) -> calibration mapping -> exponential filter -> clamping -> PyAutoGUI moveTo
```

| Stage | File | What happens |
|---|---|---|
| Image acquisition | `eyecursor/camera.py` | `cv2.VideoCapture` reads frames from the webcam (or a video/image file). |
| Face & eye detection | `eyecursor/detector.py` | Grayscale -> Haar cascade finds the face -> a second cascade finds the eyes in the upper face region. |
| Eye-region tracking | `eyecursor/detector.py` | The two eye rectangles are smoothed from frame to frame and kept for a few frames if detection fails briefly. |
| Eye-movement recognition | `eyecursor/detector.py` | The darkest compact blob inside each eye box is the pupil/iris; its centre relative to the box = **gaze ratio** (0..1). |
| Calibration | `eyecursor/calibration.py` | 9 targets give x_min, x_max, y_min, y_max (eye coordinates of the screen edges). |
| Coordinate mapping | `eyecursor/calibration.py` | `x_s = (x_e - x_min) / (x_max - x_min) * W`, same for y. |
| Exponential filtering | `eyecursor/mapper.py` | `f(t) = a * x(t) + (1 - a) * f(t-1)` removes jitter. A median of the last 5 eye measurements (before mapping) and a small dead zone (after filtering) make the cursor steadier. |
| Boundary clamping | `eyecursor/mapper.py`, `controller.py` | Coordinates are limited to the screen (3 px inside the edge to avoid the PyAutoGUI corner trigger). |
| Cursor movement | `eyecursor/controller.py` | `pyautogui.moveTo(x, y)` moves the real cursor. |
| Click actions (optional) | `eyecursor/clicks.py`, `engine.py` | Dwell click (gaze still for N seconds) or long-blink click (eye detector loses the eyes for 0.2 - 1.2 s while the face is visible); `pyautogui.click()`. |
| Real-time loop / backend | `eyecursor/engine.py` | Worker thread runs the whole pipeline continuously, the UI only reads its status and frames. |
| User interface | `eyecursor/gui.py` | Tkinter window with preview, status, controls, settings, log and the full-screen calibration. |

Settings are saved in `settings.json`, the calibration in `calibration.json` (both created automatically; delete them to reset).


Settings are saved in `settings.json`, the calibration in `calibration.json`, and usage statistics in `sessions.json`
(all created automatically, all git-ignored; delete them to reset).

## Limitations
* Clicking is limited to dwell click and long-blink click; there is no right-click, double-click, drag or scroll yet.
* Blink detection is simple (the eye detector no longer finds a closed eye), so it needs a clear view of the eyes and works best in good light.
* Accuracy depends on light, camera quality and head position (see tips above).
* Single user, single monitor. Linux needs X11 (PyAutoGUI does not work on Wayland).
* Future work: right-click / scroll gestures, facial-landmark based tracking, head-pose compensation, automatic re-calibration.
* Dashboard ideas: Windows / macOS verification on real hardware, right-click and scroll gestures in the UI, a
  per-session export, optional landmark-based tracking.
