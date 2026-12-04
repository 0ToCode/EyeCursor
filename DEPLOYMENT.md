# Deployment

EyeCursor has two parts with very different deployment stories:

| Part | Where it runs | Why |
|---|---|---|
| **Dashboard** (React) | Locally, Vercel, Render static, or any static host | It is only a web page. |
| **Agent** (Python / FastAPI) | **Always on the user's own computer** | It reads the webcam and moves the real mouse. A cloud server has neither. |

> **There is deliberately no Render web service for the agent.** A server in a data centre cannot see your webcam or
> move your cursor, and exposing local-control endpoints publicly would be unsafe. `render.yaml` therefore describes
> a **static site only**.

## 1. Local production-style run (recommended)

```bash
cd frontend && npm ci && npm run build && cd ..
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
python main.py --agent --open
```

The agent serves `frontend/dist` itself at `http://127.0.0.1:8765`, so no CORS setup is needed. The console prints a
link containing the pairing token; opening it pairs the browser automatically.

## 2. Dashboard on Vercel

1. Push the repository to GitHub.
2. In Vercel: **Add New > Project**, import the repository.
3. Settings: **Root Directory** `frontend`, **Framework** Vite, **Build Command** `npm run build`,
   **Output Directory** `dist` (these are also set in `frontend/vercel.json`).
4. Optional environment variable `VITE_AGENT_URL` (default `http://127.0.0.1:8765`; see `frontend/.env.example`).
5. Deploy. Never put a token in an environment variable: the token is secret and is entered in the browser.

### Connect the hosted dashboard to your local agent

Start the agent allowing exactly your dashboard origin:

```bash
python main.py --agent --allow-origin https://your-app.vercel.app
```

Then either open the pairing link the agent prints, rewritten with your hosted address
(`https://your-app.vercel.app/#agent=http://127.0.0.1:8765&token=<token>`), or open the dashboard and use
**Connect agent** to paste the address and token. The fragment after `#` is never sent to any server, and the
dashboard removes it from the address bar after reading it.

Until it is connected, the hosted dashboard shows a clear **Agent disconnected** banner with these instructions,
and never displays tracking data or camera video.

### Browser caveats (not verified)

Modern browsers restrict HTTPS pages talking to `127.0.0.1` (Chrome's Private Network Access / local-network
permission prompt; Safari and Firefox may block mixed content). The agent sends the required preflight headers and
this is covered by unit tests, but **a real hosted-HTTPS to local-agent connection was not tested in a browser**.
If it is blocked, use the local production-style run in section 1, which always works.

## 3. Dashboard on Render (optional, static only)

Use *New > Blueprint* with this repository; `render.yaml` creates a static site (build `npm ci && npm run build` in
`frontend`, publish `dist`, SPA rewrite). Then connect as in section 2 using the `onrender.com` origin.

## Agent command-line options

| Option | Meaning |
|---|---|
| `--host` / `--port` | Bind address (default `127.0.0.1:8765`). Non-loopback hosts are refused without `--unsafe-bind`. |
| `--allow-origin URL` | Allow a hosted dashboard origin (repeatable; exact `https://` origins, no wildcards). |
| `--view-only` | Camera and tracking work, but the mouse can never be moved. |
| `--no-hotkeys` | Disable the optional global F8 / ESC stop keys. |
| `--new-token` | Rotate the pairing token. |
| `--no-static` | Do not serve `frontend/dist`. |
| `--open` | Open the dashboard in the browser. |
| `--source` | Camera index or video / image file. |

| Environment variable | Meaning |
|---|---|
| `EYECURSOR_HOME` | Folder for the token, instead of `~/.eyecursor`. |
| `VITE_AGENT_URL` | Build-time default agent address of the dashboard. |

## Security checklist

- [ ] Agent bound to `127.0.0.1` (the default).
- [ ] Only your own dashboard origin passed to `--allow-origin`.
- [ ] Token never committed, shared or put in a build variable (rotate with `--new-token`).
- [ ] Not exposing port 8765 through a tunnel or reverse proxy.
- [ ] Emergency stop tested: F8 / Esc in the dashboard, the top-bar button, physical mouse into a screen corner.
