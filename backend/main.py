"""EyeCursor local agent - application factory and command line entry point.

    python -m backend.main                       # or:  python main.py --agent
    python -m backend.main --allow-origin https://my-dashboard.vercel.app
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import inspect
import ipaddress
import os
import sys
import webbrowser
from pathlib import Path
from typing import Iterable, Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from .api.errors import install_error_handlers
from .api.routes import public as public_routes, router as api_routes
from .api.ws import Hub, router as ws_router
from .services.agent import Agent
from .services.hotkeys import HotkeyService
from .services.security import DEFAULT_PORT, LOCAL_DEV_ORIGINS, OriginPolicy, load_or_create_token

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC = ROOT / "frontend" / "dist"
MONITOR_S = 0.2


def create_app(*, engine=None, settings=None, token: Optional[str] = None, extra_origins: Iterable[str] = (),
               view_only: bool = False, enable_hotkeys: bool = True, hotkeys: Optional[HotkeyService] = None,
               settings_path: Optional[str] = None, sessions_path: Optional[str] = None,
               static_dir: Optional[Path] = None, port: int = DEFAULT_PORT) -> FastAPI:
    """Build the FastAPI app.  Every collaborator can be injected, which is how the tests run it without hardware."""
    from eyecursor.config import APP_DIR, SETTINGS_PATH, Settings
    from eyecursor.engine import EyeCursorEngine

    settings_path = settings_path or SETTINGS_PATH
    sessions_path = sessions_path or os.path.join(APP_DIR, "sessions.json")
    if engine is None:
        settings = settings or Settings.load(settings_path)
        engine = EyeCursorEngine(settings)
    settings = engine.settings
    token = token or load_or_create_token()

    origins = OriginPolicy(list(LOCAL_DEV_ORIGINS) + [f"http://127.0.0.1:{port}", f"http://localhost:{port}"])
    for o in extra_origins:
        origins.add(o)

    agent = Agent(engine, settings, token=token, origins=origins, view_only=view_only,
                  settings_path=settings_path, sessions_path=sessions_path)
    agent.hotkeys = hotkeys or HotkeyService(agent.emergency_stop, enabled=enable_hotkeys)
    hub = Hub(agent)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        agent.hotkeys.start()

        async def monitor():
            while True:
                try:
                    agent.tick()
                except Exception:
                    pass
                await asyncio.sleep(MONITOR_S)

        tasks = [asyncio.create_task(monitor()), asyncio.create_task(hub.run())]
        try:
            yield
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await asyncio.get_running_loop().run_in_executor(None, agent.shutdown)

    app = FastAPI(title="EyeCursor Agent", version=__version__, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)   # no public API explorer on a local control service
    app.state.agent, app.state.hub = agent, hub
    install_error_handlers(app)

    cors_options = dict(allow_origins=sorted(origins.allowed), allow_credentials=False,
                        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                        allow_headers=["authorization", "content-type"], max_age=600)
    if "allow_private_network" in inspect.signature(CORSMiddleware.__init__).parameters:
        cors_options["allow_private_network"] = True       # newer Starlette answers the PNA preflight itself
    app.add_middleware(CORSMiddleware, **cors_options)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        # Chrome "Private Network Access": a public https page may only reach 127.0.0.1 if the agent opts in
        # (fallback for Starlette versions whose CORSMiddleware cannot do this itself).
        response: Response = await call_next(request)
        if request.method == "OPTIONS" and request.headers.get("access-control-request-private-network") == "true" \
                and response.headers.get("access-control-allow-origin"):
            response.headers["Access-Control-Allow-Private-Network"] = "true"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(public_routes)
    app.include_router(api_routes)
    app.include_router(ws_router)

    static = Path(static_dir) if static_dir else DEFAULT_STATIC
    if (static / "index.html").is_file():
        _mount_dashboard(app, static)
    app.state.serves_dashboard = (static / "index.html").is_file()
    return app


def _mount_dashboard(app: FastAPI, static: Path) -> None:
    """Serve the built React dashboard from the agent itself (same origin -> no CORS, one command to run)."""
    if (static / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(static / "assets")), name="assets")
    index = static / "index.html"
    page_headers = {"Cache-Control": "no-store", "Content-Security-Policy": "frame-ancestors 'none'",
                    "X-Frame-Options": "DENY"}

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/") or path == "ws":
            return JSONResponse({"error": {"code": "not_found", "message": "Unknown API route."}}, status_code=404)
        candidate = (static / path).resolve()
        if path and candidate.is_file() and static.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(index, headers=page_headers)


# ====================================================================== command line
def _enable_dpi_awareness() -> None:
    """Windows: make sure screen coordinates are real pixels (display scaling of 125 %, 150 % ...)."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="eyecursor-agent", description="EyeCursor local agent (webcam + mouse stay on this computer).")
    p.add_argument("--host", default="127.0.0.1", help="interface to listen on (default 127.0.0.1 = this computer only)")
    p.add_argument("--port", type=int, default=DEFAULT_PORT)
    p.add_argument("--allow-origin", action="append", default=[], metavar="URL",
                   help="web origin of a hosted dashboard that may connect, e.g. https://eyecursor.vercel.app (repeatable)")
    p.add_argument("--view-only", action="store_true", help="never allow mouse control (camera preview and calibration only)")
    p.add_argument("--no-hotkeys", action="store_true", help="do not register the global F8 / ESC emergency-stop keys")
    p.add_argument("--new-token", action="store_true", help="create a new pairing token (invalidates the old one)")
    p.add_argument("--no-static", action="store_true", help="do not serve the built dashboard (frontend/dist)")
    p.add_argument("--open", action="store_true", help="open the dashboard in the default browser")
    p.add_argument("--source", help="camera number or video/image file (overrides settings.json for this run)")
    p.add_argument("--unsafe-bind", action="store_true",
                   help="allow listening on a non-loopback interface (NOT recommended: exposes the webcam and mouse)")
    return p


def main(argv: Optional[list] = None) -> int:
    args = build_parser().parse_args(argv)
    if not _is_loopback(args.host) and not args.unsafe_bind:
        print(f"Refusing to listen on {args.host}: the agent controls your webcam and mouse and must stay on this "
              "computer.  Use 127.0.0.1 (default), or pass --unsafe-bind if you really know what you are doing.")
        return 2
    _enable_dpi_awareness()

    from eyecursor.config import SETTINGS_PATH, Settings
    settings = Settings.load(SETTINGS_PATH)
    if args.source is not None:
        settings.camera_source = args.source
    try:
        from eyecursor.engine import EyeCursorEngine
        engine = EyeCursorEngine(settings)
    except Exception as exc:
        print(f"Could not start the EyeCursor engine: {exc}")
        print("Tip: OpenCV must be version 4.x (pip install -r requirements.txt).")
        return 1

    token = load_or_create_token(rotate=args.new_token)
    static_dir = None if args.no_static else DEFAULT_STATIC
    try:
        app = create_app(engine=engine, token=token, extra_origins=args.allow_origin, view_only=args.view_only,
                         enable_hotkeys=not args.no_hotkeys, static_dir=static_dir or ROOT / "__none__", port=args.port)
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        return 2

    base = f"http://127.0.0.1:{args.port}"
    local_url = f"{base}/#token={token}"
    bar = "=" * 72
    print(f"\n{bar}\n EyeCursor agent {__version__}  -  listening on {base}  (this computer only)\n{bar}")
    if app.state.serves_dashboard:
        print(f" Dashboard : {local_url}")
    else:
        print(" Dashboard : not built yet (run `npm install && npm run build` in ./frontend) or use the dev server / hosted site.")
    print(f" Agent URL : {base}")
    print(f" Token     : {token}")
    print(" Hosted dashboard: open it, click 'Connect agent' and paste the Agent URL and Token.")
    print(f"   (allowed origins: {', '.join(args.allow_origin) or 'none besides localhost'})")
    print(f" Mode      : {'VIEW-ONLY (mouse control disabled)' if args.view_only else 'mouse control available after calibration + confirmation'}")
    print(" Emergency stop: F8 / ESC (global if 'pynput' works), mouse into a screen corner, or the red button in the dashboard.")
    print(" Keep the token secret. Stop the agent with Ctrl+C.\n")

    if args.open and app.state.serves_dashboard:
        webbrowser.open(local_url)

    import uvicorn
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning", ws_ping_interval=20, ws_ping_timeout=20)
    return 0


if __name__ == "__main__":
    sys.exit(main())
