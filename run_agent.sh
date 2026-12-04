#!/usr/bin/env bash
# One-click start of the EyeCursor agent for Linux / macOS (creates the virtual environment on first run).
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Creating virtual environment ..."
  python3 -m venv .venv || { echo "Install Python 3.9+ (Linux: sudo apt install python3-venv)"; exit 1; }
  . .venv/bin/activate
  pip install --upgrade pip && pip install -r backend/requirements.txt || exit 1
else
  . .venv/bin/activate
fi
python main.py --agent --open "$@"
