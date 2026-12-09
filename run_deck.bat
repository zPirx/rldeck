@echo off
rem run_deck.bat - start rldeck on Windows: backend (uvicorn :8000) and frontend (vite :5173) in two windows.
rem   First start builds .venv: uv sync when uv is installed, else py -3.12 -m venv and pip from requirements.txt.
rem   Runs on the CPU: TensorFlow 2.16 has no native Windows GPU; run run_deck.sh --gpu inside WSL2 for the GPU.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where uv >nul 2>nul
  if not errorlevel 1 (
    uv sync || goto :fail
  ) else (
    py -3.12 -m venv .venv || goto :fail
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
    ".venv\Scripts\python.exe" -m pip install -e . || goto :fail
  )
)
if not exist "frontend\node_modules" (
  pushd frontend
  call npm install || goto :fail
  popd
)
set TF_CPP_MIN_LOG_LEVEL=2
set CUDA_VISIBLE_DEVICES=-1
start "rldeck backend" cmd /k ".venv\Scripts\python.exe -m uvicorn apps.rldeck.api.main:app --port 8000 --reload"
start "rldeck frontend" cmd /k "cd frontend && npm run dev"
echo rldeck started: backend :8000, frontend :5173 - close both windows to stop.
exit /b 0
:fail
echo rldeck setup failed - delete .venv and start again once the cause is fixed.
exit /b 1
