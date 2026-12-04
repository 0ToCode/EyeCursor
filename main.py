"""EyeCursor - Eyeball-Controlled Cursor Movement System.

    python main.py            classic Tkinter desktop application (unchanged)
    python main.py --agent    local agent for the web dashboard (FastAPI; webcam and mouse stay on this computer)
                              extra options are passed on, see:  python main.py --agent --help
"""
import argparse
import sys

from eyecursor.config import Settings


def _enable_dpi_awareness() -> None:
    """Windows: make sure screen coordinates are real pixels (display scaling of 125 %, 150 % ...)."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def main() -> None:
    if "--agent" in sys.argv[1:]:
        argv = [a for a in sys.argv[1:] if a != "--agent"]
        from backend.main import main as agent_main   # imported lazily: FastAPI is not needed for the Tkinter app
        sys.exit(agent_main(argv))

    _enable_dpi_awareness()
    parser = argparse.ArgumentParser(description="Eyeball-Controlled Cursor Movement System")
    parser.add_argument("--source", help="camera number (default 0) or path to a video/image file")
    parser.add_argument("--agent", action="store_true", help="run the local agent for the web dashboard instead of the Tkinter window")
    args = parser.parse_args()

    settings = Settings.load()
    if args.source is not None:
        settings.camera_source = args.source

    from eyecursor.gui import run   # imported here so that --help works without Tkinter
    run(settings)


if __name__ == "__main__":
    main()
