@echo off
REM FedShield one-click launcher (Windows). Opens http://127.0.0.1:8000
REM Needs Python 3.10+ and Node 18+ on PATH. The model bundle is downloaded from the GitHub release if missing.
setlocal
cd /d "%~dp0"
set "BUNDLE_URL=https://github.com/dharanikarthi/FedShieldtd/releases/download/v1.0.0/fedshield_work.zip"

if exist ".venv\Scripts\python.exe" goto :venv_ok
echo [1/4] Creating Python environment...
python -m venv .venv || goto :fail
".venv\Scripts\python" -m pip install -q --upgrade pip
".venv\Scripts\pip" install -q -r requirements.txt || goto :fail
goto :bundle
:venv_ok
echo [1/4] Python environment ready

:bundle
if exist "work\models\nfpc_full.pkl" goto :bundle_ok
if exist "deploy\fedshield_work.zip" goto :unzip
echo [2/4] Downloading the model bundle: 147 MB from GitHub release v1.0.0...
if not exist deploy mkdir deploy
curl -L --fail -o "deploy\fedshield_work.zip" "%BUNDLE_URL%" || goto :fail
:unzip
echo [2/4] Unpacking the model bundle...
powershell -NoProfile -Command "Expand-Archive -Force 'deploy\fedshield_work.zip' '.'" || goto :fail
goto :ui
:bundle_ok
echo [2/4] Model artefacts ready

:ui
if exist "ui\dist\index.html" goto :ui_ok
echo [3/4] Building the UI...
pushd ui
call npm ci || goto :fail_ui
call npm run build || goto :fail_ui
popd
goto :run
:ui_ok
echo [3/4] UI already built

:run
echo [4/4] Starting FedShield on http://127.0.0.1:8000   (Ctrl+C to stop)
echo       Sign in by picking a role. Demo password if asked: fedshield
start "" cmd /c "timeout /t 6 >nul & start http://127.0.0.1:8000"
".venv\Scripts\python" -m uvicorn fedshield.api.server:app --host 127.0.0.1 --port 8000
goto :eof

:fail_ui
popd
:fail
echo.
echo Setup failed - see the message above.
pause
exit /b 1
