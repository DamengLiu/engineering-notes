"""用离线 Python 程序验证 Windows 进程树，测试不需要模型账号。"""

import asyncio
import os
import sys

import pytest

from app.runtime import Config
from app.runtime.environments import Local
from app.runtime.protocol import Command

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows Job only")


def test_windows_tree(tmp_path):
    """子进程回显 stdin 并创建孙进程；只杀引导进程会使 Job 仍有活动成员。"""

    async def exercise():
        program = """
import subprocess,sys,time
child = subprocess.Popen([sys.executable, "-I", "-c", "import time;time.sleep(30)"])
sys.stdout.buffer.write(sys.stdin.buffer.read())
sys.stdout.buffer.flush()
time.sleep(30)
"""
        data = "中文请求".encode()
        cmd = Command((sys.executable, "-I", "-c", program), data, False)
        env = Local(Config(runtime_root=tmp_path), tmp_path, cmd)
        await env.check()
        await env.start()
        try:
            env.proc.stdin.write(data)
            env.proc.stdin.close()
            assert await asyncio.wait_for(env.proc.stdout.readexactly(len(data)), 8) == data
            assert env.job.active() >= 3
        finally:
            await env.stop(True)
            await asyncio.wait_for(env.cleanup(), 5)
        assert env.job is None

    asyncio.run(exercise())
