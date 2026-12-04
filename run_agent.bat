@echo off
REM One-click start of the EyeCursor agent for Windows (creates the virtual environment on first run).
cd /d "%~dp0"
if not exist .venv (
    echo Creating virtual environment ...
    python -m venv .venv || (echo Python 3.9+ is required. Install it from python.org and tick "Add to PATH". & pause & exit /b 1)
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip
    pip install -r backend\requirements.txt || (echo Installation failed. & pause & exit /b 1)
) else (
    call .venv\Scripts\activate.bat
)
python main.py --agent --open %*
pause
