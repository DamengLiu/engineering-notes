import asyncio
import json
import logging
from contextlib import suppress
from datetime import UTC, datetime
from uuid import uuid4

from .environments import ENVIRONMENTS
from .protocol import AGENTS, Config, Request


def now():
    return datetime.now(UTC).isoformat()


class Runtime:
    def __init__(self, config=None):
        self.cfg = config or Config()
        self.runs = {}
        self.sessions = {}
        self.closed = False

    async def submit(self, req: Request):
        # 每次提交保留独立的配置快照，避免后续修改影响正在运行的任务。
        cfg = self.cfg.model_copy()
        if cfg.runtime_agent not in AGENTS or cfg.runtime_env not in ENVIRONMENTS:
            raise ValueError("unknown plugin")
        path = req.workspace.resolve(strict=True)
        if not path.is_dir() or not path.is_relative_to(cfg.runtime_root.resolve(strict=True)):
            raise ValueError("workspace outside root")
        adapter = AGENTS[cfg.runtime_agent]()
        if not req.goal.strip() or req.context_materials or (
                req.model_id is not None and "model" not in adapter.capabilities):
            raise ValueError("empty goal or unsupported capability")
        if req.session is not None:
            if cfg.runtime_env == "docker":
                raise ValueError("docker resume unsupported")
            if adapter.source == "test" and self.sessions.get(req.session) != path:
                raise ValueError("unknown test session")
        env = ENVIRONMENTS[cfg.runtime_env](cfg, path, adapter.command(req, cfg))
        await env.check()
        if self.closed:
            raise RuntimeError("runtime closed")
        handle = Handle(self, env, adapter, req.request_id)
        self.runs[handle.id] = handle
        handle.task = asyncio.create_task(handle.run())
        return handle

    async def close(self):
        self.closed = True
        runs = list(self.runs.values())
        for handle in runs:
            handle.cancel()
        await asyncio.gather(*(h.task for h in runs))
        remaining = {}
        for h in runs:
            if h.pending and not await h.cleanup():
                remaining[h.id] = h.env.resource
        return remaining


class Handle:
    state = "created"
    reason = started = None
    consumed = truncated = pending = False
    seq = buffered = 0

    def __init__(self, runtime, env, adapter, request_id):
        self.runtime, self.env, self.adapter = runtime, env, adapter
        self.cfg = env.cfg
        self.id, self.request_id = uuid4().hex, request_id
        self.queue = asyncio.Queue()
        self.stop = asyncio.Event()
        self.done = asyncio.get_running_loop().create_future()

    def check(self):
        if self.id not in self.runtime.runs:
            raise LookupError("run expired or released")

    def release(self):
        if self.done.done() and not self.pending:
            self.runtime.runs.pop(self.id, None)
            if hasattr(self, "expiry"):
                self.expiry.cancel()

    async def wait(self):
        self.check()
        # 多个调用方共享同一个结果。取消其中一次等待时，其他调用方仍能取得结果。
        return await asyncio.shield(self.done)

    def events(self):
        self.check()
        if self.consumed:
            raise RuntimeError("only one consumer")
        self.consumed = True
        return self.read()

    async def read(self):
        while True:
            self.check()
            size, event = await self.queue.get()
            self.buffered -= size
            yield event
            if event["type"] == "finished":
                return

    def emit(self, kind, size=0, **data):
        self.seq += 1
        self.buffered += size
        self.queue.put_nowait((size, dict(run_id=self.id, seq=self.seq, type=kind,
                                         time=now(), **data)))

    def output(self, text, stream):
        if self.truncated:
            return
        raw = text.encode()
        # 每条事件预留 256 字节元数据预算。展示内容超限后仍要解析后续的 result。
        limit = min(self.cfg.runtime_display, self.cfg.runtime_buffer - self.buffered - 256)
        if limit > 0:
            self.emit("output", min(len(raw), limit) + 256,
                      text=raw[:limit].decode(errors="ignore"), stream=stream)
        if len(raw) > limit:
            self.truncated = True
            self.emit("output", truncated=True, text="展示输出已截断")

    def cancel(self):
        self.claim("cancelled")

    def claim(self, reason):
        # 单事件循环内无 await，只有首次登记能改变结束原因。
        if self.reason is None:
            self.reason = reason
            if reason != "exit":
                self.state = "stopping"
                self.stop.set()

    async def drain(self, reader, stream):
        # 读取边界可能落在中文字符中间，先按字节拼出完整的行，再解码。
        line = bytearray()
        while True:
            block = await reader.read(32768)
            parts = block.split(b"\n")
            for index, part in enumerate(parts):
                if self.stop.is_set():
                    break
                line.extend(part)
                if len(line) > self.cfg.runtime_record:
                    self.claim("protocol_error")
                    break
                if block and index == len(parts) - 1:
                    continue
                if line:
                    try:
                        text = (self.adapter.parse(line) if stream == "stdout"
                                else line.decode(errors="replace"))
                        if text is not None:
                            self.output(text, stream)
                    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                        self.claim("protocol_error")
                line.clear()
            if not block:
                return

    async def feed(self):
        writer = self.env.proc.stdin
        with suppress(ConnectionError):
            writer.write(self.env.cmd.stdin)
            await writer.drain()
            if not self.env.cmd.control_pipe or self.stop.is_set():
                writer.close()

    async def monitor(self):
        proc = self.env.proc
        # 同时写入请求、排空两条管道并等待退出，避免任意一条管道写满后卡住整个进程。
        jobs = [asyncio.create_task(job) for job in (
            self.feed(), self.drain(proc.stdout, "stdout"), self.drain(proc.stderr, "stderr"),
            self.env.confirm())]
        complete = asyncio.gather(*jobs)
        stopping = asyncio.create_task(self.stop.wait())
        try:
            await asyncio.wait([complete, stopping], return_when=asyncio.FIRST_COMPLETED)
            for force, delay in [(False, self.cfg.runtime_grace), (True, self.cfg.runtime_force)]:
                if complete.done():
                    break
                try:
                    async with asyncio.timeout(delay):
                        with suppress(OSError, RuntimeError):
                            await self.env.stop(force)
                        await asyncio.shield(complete)
                except TimeoutError:
                    continue
            if not complete.done():
                raise TimeoutError
            return complete.result()[-1]
        finally:
            stopping.cancel()
            for job in jobs:
                job.cancel()
            await asyncio.gather(complete, stopping, *jobs, return_exceptions=True)

    async def cleanup(self):
        try:
            await asyncio.wait_for(self.env.cleanup(), self.cfg.runtime_force)
        except Exception:
            self.pending = True
            return False
        self.pending = False
        if self.done.done():
            self.release()
        return True

    async def run(self):
        timer = asyncio.get_running_loop().call_later(
            self.cfg.runtime_timeout, self.claim, "timed_out")
        code = error = None
        try:
            if not self.reason:
                self.state = "starting"
                await self.env.start()
                self.started = now()
                if not self.reason:
                    self.state = "running"
                self.emit("started")
                code = await self.monitor()
                self.claim("exit")
        except Exception:
            error = "execution_failed" if self.started else "start_failed"
            self.claim(error)
            if self.env.proc and self.env.proc.returncode is None:
                with suppress(Exception):
                    await asyncio.wait_for(self.env.stop(True), self.cfg.runtime_force)
        finally:
            timer.cancel()

        # 发出停止信号后仍需确认资源已回收。清理失败时保留句柄和资源标识供重试。
        if self.env.resource and not await self.cleanup():
            error = "cleanup_unconfirmed"
        a = self.adapter
        if self.reason == "exit" and not self.pending:
            error = ("nonzero_exit" if code else "agent_error" if a.error else
                     "missing_result" if a.result is None else None)
        elif self.reason == "protocol_error" and not self.pending:
            error = self.reason
        if error:
            self.state = "failed"
        elif self.reason == "exit":
            self.state = "succeeded"
        else:
            self.state = self.reason
        if (self.state == "succeeded" and a.source == "test" and a.session
                and self.cfg.runtime_env == "local"):
            self.runtime.sessions[a.session] = self.env.path
            if len(self.runtime.sessions) > 1024:
                self.runtime.sessions.pop(next(iter(self.runtime.sessions)))
        result = dict(run_id=self.id, status=self.state, started=self.started, ended=now(),
                      exit_code=code, exit_unknown=None if code is not None else error or self.reason,
                      text=a.result if self.state == "succeeded" else None, session=a.session,
                      usage=a.usage, error=error, truncated=self.truncated,
                      possibly_running=self.pending, resource=self.env.resource if self.pending else None)
        if a.usage:
            self.emit("usage", usage=a.usage)
        if error:
            self.emit("error", error=error)
        self.emit("finished", result=result)
        self.done.set_result(result)
        if not self.pending:
            self.expiry = asyncio.get_running_loop().call_later(600, self.release)
        logging.getLogger("superagent.runtime").log(logging.ERROR if error else logging.INFO,
            json.dumps(dict(run_id=self.id, request_id=self.request_id, status=self.state,
                            error=error, resource=result["resource"], timestamp=result["ended"])))
