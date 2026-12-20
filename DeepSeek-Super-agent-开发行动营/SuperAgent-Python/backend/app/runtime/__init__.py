"""第 06 讲：从提交 Agent 请求到收到最终结果。

从 backend 运行 python -m app.runtime --env local，先读 __main__.main。
沿 Runtime.submit → Handle.run → monitor → drain 跟踪一次请求。
对照 mock.py 的输出和 protocol.py 的解析，再回到 run 看最终状态如何确定。
调用方通过 events() 收过程，通过 wait() 取结果，最后由 Runtime.close 收尾。
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import suppress
from datetime import UTC, datetime
from uuid import uuid4

from .environments import ENVIRONMENTS
from .protocol import AGENTS, Config, Request


def now() -> str:
    return datetime.now(UTC).isoformat()


# 一个 Runtime 可以管理多次运行。runs 用运行 ID 找到本次操作，sessions 用测试会话 ID 找到关联目录。
# 例如接着上一次会话再提问，session 可以相同，但新请求会拿到新的运行 ID。
class Runtime:
    """管理一组运行。每次提交分配新的运行 ID，测试会话可以跨请求复用。"""

    def __init__(self, config: Config | None = None) -> None:
        self.cfg = config or Config()
        self.runs = {}
        self.sessions = {}
        self.closed = False

    async def submit(self, req: Request) -> "Handle":
        """校验请求和执行环境，返回可跟踪、取消本次任务的句柄。

        工作区、插件或环境自检失败时，异常直接交给提交者，此时还没有句柄。
        拿到句柄只表示任务已排入事件循环。启动失败等后续错误要从运行结果读取。
        """
        # 每次提交保留独立的配置快照，避免后续修改影响正在运行的任务。
        cfg = self.cfg.model_copy()
        if cfg.runtime_agent not in AGENTS or cfg.runtime_env not in ENVIRONMENTS:
            raise ValueError("unknown plugin")
        # 先解析 .. 和符号链接，再检查真实目录是否仍在允许范围内，避免只比较路径字符串。
        path = req.workspace.resolve(strict=True)
        if not path.is_dir() or not path.is_relative_to(cfg.runtime_root.resolve(strict=True)):
            raise ValueError("workspace outside root")
        # 两次选择相互独立：适配器决定“如何和 CLI 通信”，环境决定“在哪里启动 CLI”。
        # 每次运行单独创建适配器，因为它要暂存这次解析出的会话、用量和结果。
        adapter = AGENTS[cfg.runtime_agent]()
        if (
            not req.goal.strip()
            or req.context_materials
            or (req.model_id is not None and "model" not in adapter.capabilities)
        ):
            raise ValueError("empty goal or unsupported capability")
        if req.session is not None:
            if cfg.runtime_env == "docker":
                raise ValueError("docker resume unsupported")
            if adapter.source == "test" and self.sessions.get(req.session) != path:
                raise ValueError("unknown test session")
        env = ENVIRONMENTS[cfg.runtime_env](cfg, path, adapter.command(req, cfg))
        await env.check()
        # 上面的 await 可能让其他协程先执行 close()。自检结束后再检查，避免关闭后接收新任务。
        if self.closed:
            raise RuntimeError("runtime closed")
        handle = Handle(self, env, adapter, req.request_id)
        self.runs[handle.id] = handle
        # create_task 把 run() 交给事件循环调度。这里先返回句柄，调用方才能在运行途中读事件或取消。
        # create_task 把 run 交给事件循环调度，调用方可以在执行期间读事件或取消。
        # 如果在这里直接 await handle.run()，调用方拿到句柄时任务已经结束了。
        handle.task = asyncio.create_task(handle.run())
        return handle

    async def close(self) -> dict[str, int | str | None]:
        """停止接收任务，等待已有任务结束并重试清理。返回仍未确认回收的运行 ID 与资源标识。"""
        self.closed = True
        # 先向所有运行发出取消请求，再统一等待它们结束，避免第一项的清理拖延其余项的取消。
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
    """一次运行的控制入口。事件流只允许消费一次，句柄有效期间可以多次等待同一结果。"""

    state = "created"
    reason = started = None
    consumed = truncated = pending = False
    seq = buffered = 0

    def __init__(self, runtime, env, adapter, request_id):
        self.runtime, self.env, self.adapter = runtime, env, adapter
        self.cfg = env.cfg
        self.id, self.request_id = uuid4().hex, request_id
        # 三个对象分别负责不同的等待：
        # Queue 按顺序交付多条事件，Event 通知监控协程开始停止，Future 保存唯一的最终结果。
        self.queue = asyncio.Queue()
        self.stop = asyncio.Event()
        self.done = asyncio.get_running_loop().create_future()

    def check(self) -> None:
        if self.id not in self.runtime.runs:
            raise LookupError("run expired or released")

    def release(self) -> None:
        """移除已结束且清理完成的句柄。此后再调用 wait 或 events 会抛出 LookupError。"""
        if self.done.done() and not self.pending:
            self.runtime.runs.pop(self.id, None)
            if hasattr(self, "expiry"):
                self.expiry.cancel()

    async def wait(self) -> dict[str, object]:
        """等待最终结果。取消这次等待不会取消后台运行，要停止任务请调用 cancel。"""
        self.check()
        # 多个调用方共享同一个结果。取消其中一次等待时，其他调用方仍能取得结果。
        return await asyncio.shield(self.done)

    def events(self) -> AsyncIterator[dict[str, object]]:
        """取得唯一的异步事件流。用 async for 读取到 finished，重复订阅会抛出 RuntimeError。"""
        self.check()
        # 读一次队列就会取走一条消息。若允许两个订阅者同时读取，两人各自只能看到一部分事件。
        if self.consumed:
            raise RuntimeError("only one consumer")
        self.consumed = True
        return self.read()

    async def read(self) -> AsyncIterator[dict[str, object]]:
        """逐条交出事件并归还展示缓冲预算。队列为空时只暂停当前协程。"""
        while True:
            self.check()
            size, event = await self.queue.get()
            self.buffered -= size
            # yield 把这一条交给外面的 async for。调用方请求下一条时，才从这里往下执行。
            yield event
            if event["type"] == "finished":
                return

    def emit(self, kind, size=0, **data):
        """给事件加上运行 ID、序号和时间，再放进队列。调用方读取慢时也不在这里等待。"""
        # 只有真正入队的事件才编号，展示内容被截断后，后面的 finished 仍能接上前一个序号。
        self.seq += 1
        self.buffered += size
        self.queue.put_nowait(
            (size, dict(run_id=self.id, seq=self.seq, type=kind, time=now(), **data))
        )

    def output(self, text, stream):
        """按字节限制展示内容。截断后仍由 drain 读取并解析后续记录，避免漏掉最终结果。"""
        if self.truncated:
            return
        raw = text.encode()
        # 每条事件预留 256 字节元数据预算。展示内容超限后仍要解析后续的 result。
        limit = min(self.cfg.runtime_display, self.cfg.runtime_buffer - self.buffered - 256)
        if limit > 0:
            self.emit(
                "output",
                min(len(raw), limit) + 256,
                text=raw[:limit].decode(errors="ignore"),
                stream=stream,
            )
        if len(raw) > limit:
            self.truncated = True
            self.emit("output", truncated=True, text="展示输出已截断")

    def cancel(self) -> None:
        """请求停止并立即返回。调用方需要继续等待结果，才能确认取消是否生效。"""
        # 例如用户点了取消，先记下原因并唤醒 monitor。此时子进程可能还活着，最终状态要等 run 确认。
        self.claim("cancelled")

    def claim(self, reason):
        """记录第一个结束原因。后续清理失败仍可能使最终状态变为 failed。"""
        # 单事件循环内无 await，只有首次登记能改变结束原因。
        if self.reason is None:
            self.reason = reason
            if reason != "exit":
                self.state = "stopping"
                self.stop.set()

    async def drain(self, reader, stream):
        """连续读取一条管道，按换行符还原记录，直到读到文件结束标记（EOF）。"""
        # 读取边界可能落在中文字符中间，先按字节拼出完整的行，再解码。
        line = bytearray()
        while True:
            block = await reader.read(32768)
            parts = block.split(b"\n")
            for index, part in enumerate(parts):
                if self.stop.is_set():
                    break
                line.extend(part)
                # 单条记录过大时无法安全地继续解析，需要停止运行。这与只限制界面展示的 output 不同。
                if len(line) > self.cfg.runtime_record:
                    self.claim("protocol_error")
                    break
                # 例如一次读到两行半，前两行可以立刻解析，最后半行留给下次读取。
                # 读到空字节串表示管道已关闭，此时把没有换行符的最后一行也处理掉。
                if block and index == len(parts) - 1:
                    continue
                if line:
                    # 真实 CLI 的诊断流可能带路径和凭据。依旧排空管道，只展示 Mock 的测试诊断。
                    if stream == "stderr" and self.adapter.source != "test":
                        line.clear()
                        continue
                    try:
                        # stdout 按协议解析，stderr 只作诊断展示。parse 还会保存结果，即使没有可展示的文字。
                        text = (
                            self.adapter.parse(line)
                            if stream == "stdout"
                            else line.decode(errors="replace")
                        )
                        if text is not None:
                            self.output(text, stream)
                    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                        self.claim("protocol_error")
                line.clear()
            if not block:
                return

    async def feed(self):
        """将请求写到子进程的标准输入。Mock 可以保留管道，用关闭输入的方式通知它停止。"""
        writer = self.env.proc.stdin
        with suppress(ConnectionError):
            writer.write(self.env.cmd.stdin)
            # 这里的 drain 是 asyncio 写入端的流量控制，缓冲区太满时等待对方读取。
            # 上面的 Handle.drain 则是我们自己写的函数，负责持续读取子进程输出。
            await writer.drain()
            if not self.env.cmd.control_pipe or self.stop.is_set():
                writer.close()

    async def monitor(self):
        """并发处理输入、输出和退出确认，成功确认时返回退出码。

        正常路径等四项工作结束。取消或超时时先请求温和停止，必要时强制停止。
        两轮等待后仍未结束就抛出 TimeoutError，由 run 继续处理异常和资源回收。
        """
        proc = self.env.proc
        # 同时写入请求、排空两条管道并等待退出，避免任意一条管道写满后卡住整个进程。
        jobs = [
            asyncio.create_task(job)
            for job in (
                self.feed(),
                self.drain(proc.stdout, "stdout"),
                self.drain(proc.stderr, "stderr"),
                self.env.confirm(),
            )
        ]
        complete = asyncio.gather(*jobs)
        stopping = asyncio.create_task(self.stop.wait())
        try:
            # 这里等两件事中先发生的一件：整组工作完成，或收到停止通知。
            # 如果正常完成，下面的循环立即退出；否则先尝试正常停止，再按需强制终止。
            await asyncio.wait([complete, stopping], return_when=asyncio.FIRST_COMPLETED)
            for force, delay in [(False, self.cfg.runtime_grace), (True, self.cfg.runtime_force)]:
                if complete.done():
                    break
                try:
                    async with asyncio.timeout(delay):
                        with suppress(OSError, RuntimeError):
                            await self.env.stop(force)
                        # 第一轮等超时后还要继续确认退出。shield 让超时只结束这轮等待，保留底层任务。
                        await asyncio.shield(complete)
                except TimeoutError:
                    continue
            if not complete.done():
                raise TimeoutError
            # gather 的结果按传入顺序排列，所以最后一项是 env.confirm() 返回的退出码。
            return complete.result()[-1]
        finally:
            # 取消尚未完成的协程并等待它们退出。操作系统资源另由 cleanup 回收。
            stopping.cancel()
            for job in jobs:
                job.cancel()
            await asyncio.gather(complete, stopping, *jobs, return_exceptions=True)

    async def cleanup(self) -> bool:
        """在限定时间内回收资源。失败时保留 pending 标记，供 Runtime.close 重试。"""
        try:
            await asyncio.wait_for(self.env.cleanup(), self.cfg.runtime_force)
        except Exception:
            self.pending = True
            return False
        self.pending = False
        if self.done.done():
            self.release()
        return True

    # 一次运行的主流程。初读时先跟正常路径：start → monitor → cleanup → finished。
    # 再看取消和超时：两者都通过 claim 登记原因，最后在这里统一发布结果。
    async def run(self) -> None:
        """驱动一次运行，从启动到确认退出、清理资源，最后向事件流和等待者发布结果。"""
        # call_later 安排延迟回调，计时包含启动过程。到点时由 claim 登记超时。
        # 计时器只负责发出停止请求，实际停止和清理还可能需要额外时间。
        timer = asyncio.get_running_loop().call_later(
            self.cfg.runtime_timeout, self.claim, "timed_out"
        )
        code = error = None
        try:
            # 提交后可能立刻收到取消。尚未启动就跳过创建；若在 await start() 期间取消，
            # 拿到进程后仍进入 monitor，让它处理已经设置的停止信号。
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
            # 判断成功需要同时看进程和协议。可对照 mock.py 的 fail 场景：它输出了结果，却以 7 退出。
            error = (
                "nonzero_exit"
                if code
                else "agent_error"
                if a.error
                else "missing_result"
                if a.result is None
                else None
            )
        elif self.reason == "protocol_error" and not self.pending:
            error = self.reason
        if error:
            # 错误优先于最早登记的结束原因。例如取消后清理失败，不能向调用方承诺已取消。
            self.state = "failed"
        elif self.reason == "exit":
            self.state = "succeeded"
        else:
            self.state = self.reason
        if (
            self.state == "succeeded"
            and a.source == "test"
            and a.session
            and self.cfg.runtime_env == "local"
        ):
            self.runtime.sessions[a.session] = self.env.path
            if len(self.runtime.sessions) > 1024:
                self.runtime.sessions.pop(next(iter(self.runtime.sessions)))
        # 没有拿到退出码时用 exit_unknown 说明原因。只有确认成功才把 Agent 的文本作为答案返回。
        result = dict(
            run_id=self.id,
            status=self.state,
            started=self.started,
            ended=now(),
            exit_code=code,
            exit_unknown=None if code is not None else error or self.reason,
            text=a.result if self.state == "succeeded" else None,
            session=a.session,
            usage=a.usage,
            error=error,
            truncated=self.truncated,
            possibly_running=self.pending,
            resource=self.env.resource if self.pending else None,
        )
        if a.usage:
            self.emit("usage", usage=a.usage)
        if error:
            self.emit("error", error=error)
        # 同一个结果走两条路径：finished 告诉事件订阅者流已结束，set_result 唤醒所有等待结果的调用方。
        self.emit("finished", result=result)
        self.done.set_result(result)
        if not self.pending:
            # 十分钟内仍可取结果。未确认清理的句柄不自动释放，留给 close 重试。
            self.expiry = asyncio.get_running_loop().call_later(600, self.release)
        logging.getLogger("superagent.runtime").log(
            logging.ERROR if error else logging.INFO,
            json.dumps(
                dict(
                    run_id=self.id,
                    request_id=self.request_id,
                    status=self.state,
                    error=error,
                    resource=result["resource"],
                    timestamp=result["ended"],
                )
            ),
        )
