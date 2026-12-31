@echo off
setlocal
cd /d "%~dp0" || goto fail
docker info >nul 2>&1 || docker desktop start --timeout 120 || goto fail
docker compose up -d --wait mysql || goto fail
cd frontend || goto fail
if not exist node_modules\.bin\vite.cmd call npm.cmd ci
if errorlevel 1 goto fail
call npm.cmd run build || goto fail
cd ..\backend || goto fail
if not exist .venv\Scripts\python.exe uv sync --frozen
if errorlevel 1 goto fail

rem Run the Python section below with this project's interpreter.
.venv\Scripts\python.exe -c "import sys,pathlib;exec(pathlib.Path(sys.argv[1]).read_text(encoding='utf8').split('# BEGIN PYTHON')[-1])" "%~f0"
if not errorlevel 1 exit /b 0
:fail
echo Chat startup failed. Check the messages above.
pause
exit /b 1

# BEGIN PYTHON
import ctypes, socket, subprocess, sys, time
from _thread import interrupt_main
from pathlib import Path
from threading import Thread
from urllib.request import urlopen

if subprocess.check_output(['docker', 'compose', 'ps', '--status', 'running', '--services', 'backend']).strip():
    sys.exit('请先停止 Compose 后端，避免两个调度器同时工作。')

# 每个工程独享一个 Windows 事件。进程退出后系统自动回收，无需 PID 文件。
win = ctypes.WinDLL('kernel32', use_last_error=True)
win.CreateEventW.restype = ctypes.c_void_p
name = 'Local\\SuperAgent-' + str(Path.cwd()).lower().replace(chr(92), '/')
def claim():
    ctypes.set_last_error(0)
    handle = win.CreateEventW(None, True, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    return ctypes.c_void_p(handle), ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS

# 首次直接启动；重复启动只通知同目录旧实例退出，不按端口杀进程。
event, exists = claim()
if exists:
    print('正在等待旧工作台正常关闭...', flush=True)
    win.SetEvent(event)
    for _ in range(120):
        win.CloseHandle(event)
        time.sleep(0.5)
        event, exists = claim()
        if not exists:
            break
    else:
        sys.exit('旧服务尚未退出，已取消启动。')

with socket.socket() as probe:
    try:
        probe.bind(('127.0.0.1', 8090))
    except OSError:
        sys.exit('8090 被其他程序占用，已保留原进程。')

subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'], check=True)
from app.local_chat import main

def monitor():
    # 就绪后等待下一次双击，模拟 Ctrl+C 让 Uvicorn 完成资源清理。
    while win.WaitForSingleObject(event, 500) == 258:
        try:
            with urlopen('http://127.0.0.1:8090/api/v1/health/ready', timeout=2):
                print('工作台已就绪：http://127.0.0.1:8090', flush=True)
                break
        except OSError:
            pass
    if win.WaitForSingleObject(event, -1) == 0:
        interrupt_main()

Thread(target=monitor, daemon=True).start()
try:
    main()
except KeyboardInterrupt:
    pass
