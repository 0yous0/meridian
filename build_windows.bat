@echo off
cd /d "%~dp0"
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate.bat
pip install -r requirements.txt pyinstaller
pyinstaller --onefile --windowed --name Meridian --add-data "data;data" --add-data "assets;assets" main.py
echo.
echo Done. Your game is in dist\Meridian.exe
pause
