@echo off
cd /d "%~dp0desktop"
if not exist ".venv" (
    echo Creating Python virtual environment...
    python -m venv .venv
    .venv\Scripts\pip install --upgrade pip
    .venv\Scripts\pip install -r requirements.txt
)
echo Launching Ta'reeb Live...
.venv\Scripts\python run_desktop.py --open-browser %*
