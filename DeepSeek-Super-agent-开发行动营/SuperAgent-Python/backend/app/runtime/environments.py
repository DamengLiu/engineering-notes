"""执行环境负责管理外部资源。submit 先调用 check，随后 Handle.run 和 monitor 负责启动、停止和回收。"""

import asyncio
import logging
import os
import re
import signal
from contextlib import suppress
from pathlib import Path

PIPE = asyncio.subprocess.PIPE


async def docker(*args):
    """执行短时 Docker 管理命令并返回标准输出。超时会结束本次客户端进程，容器仍需单独确认。"""
    proc = await asyncio.create_subprocess_exec("docker", *args, stdout=PIPE, stderr=PIPE)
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
            reason = next(
                (key for key, hints in reasons.items() if any(hint in message for hint in hints)),
                "unknown",
            )
            logging.getLogger("superagent.runtime").error(
                "docker create failed: reason=%s exit_code=%s", reason, proc.returncode
            )
        raise RuntimeError("Docker command failed: " + args[0])
    return data.decode().strip()


class Local:
    """让宿主机直接运行命令。proc 是进程对象，resource 记录它的进程号（PID）。"""

    external = isolated = False
    operations = ("start", "stop", "resume")
    resource = proc = job = None

    def __init__(self, cfg, path, cmd):
        self.cfg, self.path, self.cmd = cfg, path, cmd

    async def check(self):
        """提前检查可执行文件。Windows 外部 CLI 必须使用原生可执行文件和 Job 管理进程树。"""
        if os.name == "nt" and not self.cmd.control_pipe:
            if Path(self.cmd.argv[0]).suffix.lower() != ".exe":
                raise ValueError("Windows CLI requires a native .exe")
            from . import windows_job  # noqa: F401
        exe = Path(self.cmd.argv[0])
        if not exe.is_absolute() or not exe.is_file() or not os.access(exe, os.X_OK):
            raise ValueError("CLI unavailable")
        if self.cmd.control_pipe and not Path(self.cmd.argv[-1]).is_file():
            raise ValueError("mock missing")

    async def start(self):
        """在请求的工作目录创建子进程，把三条管道交给 Handle.feed 和 Handle.drain。"""
        # 只传入运行所需的环境变量，避免子进程继承后端的数据库密码等配置。
        keys = ["SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG"]
        if not self.cmd.control_pipe:
            keys.extend(
                ["HOME", "PATH", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PATHEXT", "COMSPEC"]
            )
        # Codex 登录信息从用户目录读取，网络出口由终端代理决定。只传必要字段，
        # 避免把数据库密码或其他 Agent 的密钥带进 CLI，也不改变 DeepSeek 的网络路径。
        if self.cfg.runtime_agent == "codex" and not self.cmd.control_pipe:
            keys.append("CODEX_HOME")
            for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY"):
                keys.extend((key, key.lower()))
        argv = self.cmd.argv
        controlled = os.name == "nt" and not self.cmd.control_pipe
        if controlled:
            from .windows_job import WindowsJob, gated

            argv = gated(argv)
        env = {k: os.environ[k] for k in keys if k in os.environ}
        # 三个 PIPE 把父子进程连接起来。父进程向 stdin 写目标，从 stdout 读事件，从 stderr 读诊断信息。
        self.proc = await asyncio.create_subprocess_exec(
            *argv,
            cwd=self.path,
            env=env,
            start_new_session=os.name == "posix",
            stdin=PIPE,
            stdout=PIPE,
            stderr=PIPE,
        )
        self.resource = self.proc.pid
        if controlled:
            try:
                self.job = WindowsJob(self.proc.pid)
                self.proc.stdin.write(b"!")
            except Exception:
                # 未能加入 Job 就不执行 CLI，禁止降级为无法回收的普通进程。
                with suppress(ProcessLookupError):
                    self.proc.kill()
                raise

    async def stop(self, force):
        """按 force 选择温和停止或强制终止。在 Windows 上关闭输入会让 slow 场景读到 EOF。"""
        with suppress(ProcessLookupError):
            if os.name == "posix":
                # 启动时创建了独立会话，因此可以只向本次运行的进程组发送信号。
                os.killpg(self.resource, signal.SIGKILL if force else signal.SIGTERM)
            elif self.job:
                # CLI 输入在发送目标后已关闭，Windows 没有通用的温和停止信号。
                self.job.stop()
            elif force:
                self.proc.kill()
            else:
                self.proc.stdin.close()

    async def confirm(self):
        """等待主进程退出并返回退出码。在 POSIX 系统上还要确认同组进程全部结束。"""
        code = await self.proc.wait()
        if self.job:
            while self.job.active():
                await asyncio.sleep(0.03)
        if os.name == "posix":
            while True:
                try:
                    # 信号 0 只检查进程组是否存在。主进程退出后，同组子进程可能仍在运行。
                    os.killpg(self.resource, 0)
                except ProcessLookupError:
                    break
                await asyncio.sleep(0.03)
        return code

    async def cleanup(self):
        """关闭仍打开的输入端，再次确认退出，避免只发出停止信号就判定回收成功。"""
        if self.proc.stdin:
            self.proc.stdin.close()
        await self.confirm()
        if self.job:
            self.job.close()
            self.job = None


class Docker(Local):
    """将任务放在临时容器中。本机客户端负责传输数据，Docker Engine 管理容器生命周期。"""

    external = isolated = True
    operations = ("start", "stop")

    async def check(self):
        """检查引擎和本地镜像，并执行容器内探针。此时还没有挂载本次任务的工作目录。"""
        image = self.cfg.runtime_image
        if not re.fullmatch(r"[\w][\w./:-]*", image) or "," in str(self.path):
            raise ValueError("invalid image or bind path")
        await docker("version", "--format", "{{.Server.Version}}")
        # 自检和实际启动使用同一镜像 ID，避免标签在两次操作之间指向不同镜像。
        self.image = await docker("image", "inspect", "--format", "{{.Id}}", image)
        await docker(
            "run",
            "--rm",
            "--network=none",
            "--user=65534:65534",
            "--entrypoint",
            self.cmd.argv[0],
            self.image,
            "-I",
            "-c",
            "import json,uuid;open('/opt/mock.py').close()",
        )

    async def start(self):
        """创建受限容器，再连接输入输出。轮询容器状态，确认启动后才允许向调用方发布 started。"""
        # 先 create 拿到容器 ID，再通过 start -ai 接入它的输入和输出。
        # self.proc 是本机 Docker 客户端，self.resource 才是后续停止和清理使用的容器 ID。
        self.resource = await docker(
            "create",
            "-i",
            "--init",
            "--network=none",
            "--user=65534:65534",
            "--cpus=1",
            "--memory=256m",
            "--pids-limit=64",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--workdir=/workspace",
            "--mount",
            # 绑定挂载让容器通过 /workspace 访问宿主目录。引擎能启动也可能因目录权限不足而挂载失败。
            f"type=bind,src={self.path},dst=/workspace",
            "--entrypoint",
            self.cmd.argv[0],
            self.image,
            *self.cmd.argv[1:],
        )
        self.proc = await asyncio.create_subprocess_exec(
            "docker", "start", "-ai", self.resource, stdin=PIPE, stdout=PIPE, stderr=PIPE
        )
        # Docker 客户端启动不代表容器已经运行。短任务可能在第一次检查前就已退出。
        for _ in range(100):
            state = await docker("inspect", "--format", "{{.State.Status}}", self.resource)
            if state in ("running", "exited"):
                return
            if state != "created" or self.proc.returncode is not None:
                raise RuntimeError("container start failed")
            await asyncio.sleep(0.05)
        raise TimeoutError("container start unconfirmed")

    async def stop(self, force):
        """对容器发送 TERM 或 KILL 信号。是否退出由 confirm 另行检查。"""
        await docker("kill", "--signal", "KILL" if force else "TERM", self.resource)

    async def confirm(self):
        """等待客户端并核对容器退出状态。容器退出码为零时仍需保留客户端的失败信息。"""
        code = await self.proc.wait()
        # 客户端断开时，容器仍可能在执行。这里再向 Engine 查询容器本身的状态和退出码。
        status = await docker(
            "inspect", "--format", "{{.State.Status}} {{.State.ExitCode}}", self.resource
        )
        if not status.startswith("exited "):
            raise RuntimeError("container exit unconfirmed")
        return int(status.split()[1]) or code

    async def cleanup(self):
        """按本次创建时取得的容器 ID 强制移除容器，并等待附着的客户端退出。"""
        await docker("rm", "-f", self.resource)
        if self.proc:
            await self.proc.wait()


ENVIRONMENTS = {"local": Local, "docker": Docker}
