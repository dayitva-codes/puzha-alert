@echo off
rem Double-click to run PuzhaAlert. The first run installs what it needs (a few minutes).
cd /d "%~dp0"
if "%PUZHA_VENV%"=="" set "PUZHA_VENV=%USERPROFILE%\.venvs\puzha-alert"
if "%PUZHA_PORT%"=="" set "PUZHA_PORT=8765"
where python >nul 2>nul || (echo Python is missing. Install it from https://www.python.org/downloads/ and tick "Add to PATH". & pause & exit /b 1)
if not exist "%PUZHA_VENV%\Scripts\python.exe" python -m venv "%PUZHA_VENV%" || (pause & exit /b 1)
"%PUZHA_VENV%\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt || (echo Install failed. Check your internet connection. & pause & exit /b 1)
echo.
echo PuzhaAlert is starting. Open http://localhost:%PUZHA_PORT% in your browser. Close this window to stop it.
"%PUZHA_VENV%\Scripts\python.exe" -m uvicorn app:app --port %PUZHA_PORT%
