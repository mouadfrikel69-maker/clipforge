@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (set PY=py -3) else (set PY=python)

if not exist ".venv" (
  echo Creating virtual environment...
  %PY% -m venv .venv
)

call .venv\Scripts\activate.bat

if not exist ".venv\.installed" (
  echo Installing dependencies, this takes a few minutes the first time...
  python -m pip install --upgrade pip >nul
  python -m pip install -r requirements.txt
  if errorlevel 1 goto :fail
  echo done> ".venv\.installed"
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo.
  echo ffmpeg is missing. Install it with:  winget install Gyan.FFmpeg
  echo Then close this window and start again.
  echo.
  pause
  exit /b 1
)

python -m clipforge serve 8000
goto :eof

:fail
echo.
echo Dependency install failed. Check your internet connection and try again.
pause
