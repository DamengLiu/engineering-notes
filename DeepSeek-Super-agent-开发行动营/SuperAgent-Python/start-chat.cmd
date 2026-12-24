@echo off
setlocal
cd /d "%~dp0"
docker info >nul 2>&1 || docker desktop start --timeout 120 || goto fail
docker compose up -d --wait mysql || goto fail
cd frontend
if not exist node_modules\.bin\vite.cmd call npm.cmd ci
if errorlevel 1 goto fail
call npm.cmd run build || goto fail
cd ..\backend
if not exist .venv\Scripts\python.exe uv sync --frozen
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m alembic upgrade head || goto fail
echo Open http://127.0.0.1:8090 once Uvicorn is ready. Press Ctrl+C to stop.
.venv\Scripts\python.exe -m app.local_chat
exit /b %errorlevel%
:fail
echo Chat startup failed. Check the messages above.
pause
exit /b 1
