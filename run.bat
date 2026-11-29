@echo off
REM FedShield one-click launcher (Windows). Opens http://localhost:8000
REM Needs: Python 3.10+ and Node 18+ on PATH. Model artefacts: work\ or deploy\fedshield_work.zip
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Creating Python environment...
  python -m venv .venv || goto :fail
  ".venv\Scripts\python" -m pip install -q --upgrade pip
  ".venv\Scripts\pip" install -q -r requirements.txt || goto :fail
) else echo [1/4] Python environment ready

if not exist "work\models\nfpc_full.pkl" (
  if exist "deploy\fedshield_work.zip" (
    echo [2/4] Unpacking model bundle...
    powershell -NoProfile -Command "Expand-Archive -Force 'deploy\fedshield_work.zip' '.'" || goto :fail
  ) else if defined FEDSHIELD_BUNDLE_URL (
    echo [2/4] Bundle will be downloaded by the server from FEDSHIELD_BUNDLE_URL
  ) else (
    echo [2/4] ERROR: no model artefacts. Put fedshield_work.zip in deploy\ or set FEDSHIELD_BUNDLE_URL.
    goto :fail
  )
) else echo [2/4] Model artefacts ready

if not exist "ui\dist\index.html" (
  echo [3/4] Building the UI...
  pushd ui
  call npm ci || (popd & goto :fail)
  call npm run build || (popd & goto :fail)
  popd
) else echo [3/4] UI already built

echo [4/4] Starting FedShield on http://localhost:8000  (Ctrl+C to stop)
echo       Logins: bank_a / bank_b / bank_c / admin / rbi   password: fedshield (or your FEDSHIELD_DEMO_PASSWORD)
start "" cmd /c "timeout /t 6 >nul & start http://127.0.0.1:8000"
".venv\Scripts\python" -m uvicorn fedshield.api.server:app --port 8000
goto :eof

:fail
echo.
echo Setup failed - see the message above.
pause
exit /b 1
