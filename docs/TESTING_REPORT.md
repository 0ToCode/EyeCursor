# Testing report

Environment: Linux cloud container, **no webcam, no display, no physical mouse**. Python (venv), Node 20.

## Automated results (actually run)

| Suite | Command | Result |
|---|---|---|
| Engine + API (pytest) | `python -m pytest tests -q` | **124 passed, 1 skipped** (skipped: the original optional `face_sample.png` test) |
| Dashboard unit tests | `cd frontend && npm test` | **16 passed** |
| Production build | `cd frontend && npm run build` | OK (about 1 MB; charts chunk 456 kB) |
| Browser end-to-end (Playwright, Chromium) | against the simulated harness | **17 / 17 steps passed, 0 console errors** |

The original engine tests were not modified. New tests cover authentication, origin checks, rate limiting, WebSocket
auth and dead-man switch, camera errors, calibration lifecycle, control enable/confirm/emergency stop, settings
validation, analytics and session recording. Tests use a dummy mouse controller; the real mouse is never touched.

After the visual redesign (themes, card styling, readiness progress bar) the full E2E suite was re-run (17/17) and the
theme switch was checked: toggle, persistence across reload, and the Settings control.

E2E steps: pairing banner, pairing link, wrong token, all 7 navigation links, deep links and 404, camera preview,
nine-point calibration, Esc cancel and retry, control confirmation, F8, Emergency stop, settings, analytics and table
toggle, Help, and a 390 px mobile layout without horizontal scroll.

## Important caveat about the E2E run

E2E used `tests/harness/simulated_agent.py`: a **simulated** detector, a still grey picture and a dummy mouse. It
proves the dashboard, API, WebSocket, calibration flow and safety logic work together. It does **not** prove real eye
tracking. The harness is test-only and labelled as such; the product contains no demo or fake-camera mode.

## Could not be tested

- Real webcam capture and Haar face / eye / pupil detection on live video.
- Real PyAutoGUI cursor movement and clicks (dwell / long blink).
- The optional global F8 / ESC hotkeys (pynput) on a real desktop.
- Calibration accuracy on a real screen.
- A hosted HTTPS dashboard connecting to the local agent in Chrome / Safari / Firefox (Private Network Access prompt);
  only the preflight headers are unit tested.
- Windows and macOS, and `run_agent.bat`.
- Actual Vercel and Render deployments, and the GitHub Actions workflow (`.github/workflows/ci.yml`).
