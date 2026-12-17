@echo off
rem Installs Eleven Creator: Python environment, dependencies and the interface.
rem Needs Python 3.10+, Node.js 20+ and FFmpeg on the PATH.
cd /d "%~dp0"
where ffmpeg >nul 2>nul || echo FFmpeg is not on the PATH yet: the app shows an Install FFmpeg button.
if not exist .venv (python -m venv .venv || (echo Could not create the Python environment. & pause & exit /b 1))
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt || (pause & exit /b 1)
cd ui
call npm install --no-audit --no-fund || (pause & exit /b 1)
call npm run build || (pause & exit /b 1)
cd ..
echo.
echo Done. Open "Eleven Creator.bat".
pause
