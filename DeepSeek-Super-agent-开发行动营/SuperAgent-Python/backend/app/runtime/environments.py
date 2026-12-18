import asyncio
import logging
import os
import re
import signal
from contextlib import suppress
from pathlib import Path

PIPE = asyncio.subprocess.PIPE


async def docker(*args):
    proc = await asyncio.create_subprocess_exec("docker", *args, stdout=PIPE,
                                                stderr=PIPE)
    try:
        data, stderr = await asyncio.wait_for(proc.communicate(), 10)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    if proc.returncode:
        # 只记录固定分类，避免 Docker 原始报错泄露宿主路径或请求内容。
        if args[0] == "create":
            message = stderr.lower()
            reasons = {
                "access_denied": (b"denied", b"forbidden", b"not permitted"),
                "bind_mount": (b"mount", b"bind source", b"file sharing"),
                "image": (b"no such image", b"pull access"),
                "engine": (b"connect", b"daemon is not running"),
                "invalid_option": (b"invalid", b"unknown flag"),
            }
            reason = next((key for key, hints in reasons.items()
                           if any(hint in message for hint in hints)), "unknown")
            logging.getLogger("superagent.runtime").error(
                "docker create failed: reason=%s exit_code=%s", reason, proc.returncode)
        raise RuntimeError("Docker command failed: " + args[0])
    return data.decode().strip()


class Local:
    external = isolated = False
    operations = ("start", "stop", "resume")
    resource = proc = None

    def __init__(self, cfg, path, cmd):
        self.cfg, self.path, self.cmd = cfg, path, cmd

    async def check(self):
        if os.name == "nt" and not self.cmd.control_pipe:
            raise ValueError("Windows process tree unsupported, single-process mock only")
        exe = Path(self.cmd.argv[0])
        if not exe.is_absolute() or not exe.is_file() or not os.access(exe, os.X_OK):
            raise ValueError("CLI unavailable")
        if self.cmd.control_pipe and not Path(self.cmd.argv[-1]).is_file():
            raise ValueError("mock missing")

    async def start(self):
        # 只传入运行所需的环境变量，避免子进程继承后端的数据库密码等配置。
        keys = ["SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG"]
        if not self.cmd.control_pipe:
            keys.extend(["HOME", "PATH"])
        env = {k: os.environ[k] for k in keys if k in os.environ}
        # 三个 PIPE 把父子进程连接起来。父进程向 stdin 写目标，从 stdout 读事件，从 stderr 读诊断信息。
        self.proc = await asyncio.create_subprocess_exec(
            *self.cmd.argv, cwd=self.path, env=env, start_new_session=os.name == "posix",
            stdin=PIPE, stdout=PIPE, stderr=PIPE)
        self.resource = self.proc.pid

    async def stop(self, force):
        with suppress(ProcessLookupError):
            if os.name == "posix":
                # 启动时创建了独立会话，因此可以只向本次运行的进程组发送信号。
                os.killpg(self.resource, signal.SIGKILL if force else signal.SIGTERM)
            elif force:
                self.proc.kill()
            else:
                self.proc.stdin.close()

    async def confirm(self):
        code = await self.proc.wait()
        if os.name == "posix":
            while True:
                try:
                    # 信号 0 只检查进程组是否存在。主进程退出后，同组子进程可能仍在运行。
                    os.killpg(self.resource, 0)
                except ProcessLookupError:
                    break
                await asyncio.sleep(.03)
        return code

    async def cleanup(self):
        if self.proc.stdin:
            self.proc.stdin.close()
        await self.confirm()


class Docker(Local):
    external = isolated = True
    operations = ("start", "stop")

    async def check(self):
        image = self.cfg.runtime_image
        if not re.fullmatch(r"[\w][\w./:-]*", image) or "," in str(self.path):
            raise ValueError("invalid image or bind path")
        await docker("version", "--format", "{{.Server.Version}}")
        # 自检和实际启动使用同一镜像 ID，避免标签在两次操作之间指向不同镜像。
        self.image = await docker("image", "inspect", "--format", "{{.Id}}", image)
        await docker("run", "--rm", "--network=none", "--user=65534:65534",
                     "--entrypoint", self.cmd.argv[0], self.image, "-I", "-c",
                     "import json,uuid;open('/opt/mock.py').close()")

    async def start(self):
        # 先 create 拿到容器 ID，再通过 start -ai 接入它的输入和输出。
        # self.proc 是本机 Docker 客户端，self.resource 才是后续停止和清理使用的容器 ID。
        self.resource = await docker(
            "create", "-i", "--init", "--network=none", "--user=65534:65534", "--cpus=1",
            "--memory=256m", "--pids-limit=64", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--workdir=/workspace",
            "--mount", f"type=bind,src={self.path},dst=/workspace",
            "--entrypoint", self.cmd.argv[0], self.image, *self.cmd.argv[1:])
        self.proc = await asyncio.create_subprocess_exec(
            "docker", "start", "-ai", self.resource, stdin=PIPE, stdout=PIPE, stderr=PIPE)
        # Docker 客户端启动不代表容器已经运行。短任务可能在第一次检查前就已退出。
        for _ in range(100):
            state = await docker("inspect", "--format", "{{.State.Status}}", self.resource)
            if state in ("running", "exited"):
                return
            if state != "created" or self.proc.returncode is not None:
                raise RuntimeError("container start failed")
            await asyncio.sleep(.05)
        raise TimeoutError("container start unconfirmed")

    async def stop(self, force):
        await docker("kill", "--signal", "KILL" if force else "TERM", self.resource)

    async def confirm(self):
        code = await self.proc.wait()
        # 客户端断开时，容器仍可能在执行。这里再向 Engine 查询容器本身的状态和退出码。
        status = await docker("inspect", "--format", "{{.State.Status}} {{.State.ExitCode}}",
                              self.resource)
        if not status.startswith("exited "):
            raise RuntimeError("container exit unconfirmed")
        return int(status.split()[1]) or code

    async def cleanup(self):
        await docker("rm", "-f", self.resource)
        if self.proc:
            await self.proc.wait()


ENVIRONMENTS = {"local": Local, "docker": Docker}
