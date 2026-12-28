"""单进程调度入口。Scheduler 管名额，Worker 独占事件流，巡检只读进度和句柄。"""

import asyncio
import logging
import re
from time import monotonic

from sqlalchemy.exc import SQLAlchemyError

from app import chat_store as store
from app import task_files
from app import task_store as db
from app.chat import tokens
from app.runtime import Runtime
from app.runtime.protocol import Request

call = asyncio.to_thread
log = logging.getLogger("superagent.tasks")


def clean(text):
    """屏蔽常见凭据和本机路径。原始异常、stderr 和进程信息不送往页面。"""
    for secret in (store.cfg.db_password, str(store.cfg.runtime_root)):
        if secret:
            text = text.replace(secret, "[hidden]")
    return re.sub(
        r"(?i)(?:\b(?:bearer|password|token|api[_-]?key|secret)\b[\s:='\"-]+\S+|sk-[\w-]+|(?:[a-z]:[\\/]|(?<!\w)/(?=[^\s/]+/))[^\s]+)",
        "[hidden]",
        text,
    )


class Worker:
    """一次领取对应一个对象。请求停止后仍要等 Runtime 报告退出和清理结果。"""

    def __init__(self, scheduler, task):
        self.scheduler = scheduler
        self.task = task
        self.rid = task["run_id"]
        self.start = self.last = monotonic()
        self.warned = False
        self.handle = None
        self.reason = None
        self.ended = False
        self.remaining = store.cfg.task_output
        self.parts = []
        self.cut = False
        self.metrics = tokens(None)

    async def stop(self, reason):
        """与句柄发布都在事件循环内执行。登记原因到调用 cancel 之间没有 await。"""
        if self.ended or self.reason or (self.handle and self.handle.reason):
            return False
        self.reason = reason
        if self.handle:
            self.handle.cancel()
        return await call(db.save, self.rid, status="stopping", error=reason)

    async def check(self, now):
        """只有真实事件重置提醒。超时先登记，避免底层 cancelled 覆盖 timed_out。"""
        cfg = store.cfg
        if self.ended or self.reason:
            return
        if self.handle and self.handle.reason:
            return
        if now - self.start >= cfg.runtime_timeout:
            await self.stop("timed_out")
        elif now - self.last > cfg.task_idle and not self.warned:
            self.warned = True
            await call(db.save, self.rid, "warning", "no_recent_output")

    async def consume(self):
        """预算耗尽后继续排空事件流，保留最终结果和用量。"""
        async for event in self.handle.events():
            self.last = monotonic()
            self.warned = False
            kind = event["type"]
            if kind == "started":
                await call(db.save, self.rid, kind)
            elif kind == "usage":
                self.metrics = tokens(event["usage"], self.metrics)
            elif (
                kind == "output"
                and not self.cut
                and (event.get("stream") == "stdout" or event.get("truncated"))
            ):
                raw = clean(event.get("text", "")).encode()
                self.cut = bool(event.get("truncated")) or len(raw) > self.remaining
                piece = raw[: self.remaining].decode(errors="ignore")
                self.remaining = max(0, self.remaining - len(raw))
                self.parts.append(piece)
                await call(db.save, self.rid, kind, piece, self.cut)
        return await self.handle.wait()

    async def execute(self):
        cfg = store.cfg
        task = self.task
        if self.reason:
            return {}
        path = await call(task_files.prepare, task["workspace"], task["input_template_id"])
        if not self.reason and monotonic() - self.start >= cfg.runtime_timeout:
            self.reason = "timed_out"
        if self.reason:
            return {}
        goal = task["goal"]
        scenario = (
            goal[1:]
            if cfg.runtime_agent == "mock" and goal in ("/slow", "/fail", "/flood")
            else "success"
        )
        prompt = f"目标：{goal}\n验收要求：{task['acceptance_criteria']}\n请将交付文件直接放在 results 目录。"
        async with asyncio.timeout(cfg.task_start_timeout):
            self.handle = await self.scheduler.runtime.submit(
                Request(
                    prompt, path, model_id=cfg.chat_model, scenario=scenario, task_delivery=True
                )
            )
        # submit 等自检时也可能收到停止请求，拿到句柄立刻补发。
        if self.reason:
            self.handle.cancel()
        await call(db.save, self.rid, runtime_id=self.handle.id)
        return await self.consume()

    async def run(self):
        """故障时先停止，再有限重试最终事务。无法确认清理则持续阻止新领取。"""
        cfg = store.cfg
        blocked = self.scheduler.blocked
        result = {}
        fault = None
        unsafe = False
        try:
            async with asyncio.timeout(
                cfg.runtime_timeout + cfg.runtime_grace + cfg.runtime_force + cfg.task_start_timeout
            ):
                result = await self.execute()
        except Exception as exc:
            log.error("task %s: %s", self.rid, type(exc).__name__)
            fault = "storage_error" if isinstance(exc, SQLAlchemyError) else "execution_error"
            if isinstance(exc, (TimeoutError, LookupError)):
                fault = "handle_timeout" if isinstance(exc, TimeoutError) else "handle_lost"
                unsafe = True
            if self.handle:
                self.handle.cancel()
                try:
                    result = await asyncio.wait_for(
                        self.handle.wait(), cfg.runtime_grace + cfg.runtime_force + 5
                    )
                except Exception:
                    unsafe = True
        self.ended = True
        unsafe = unsafe or bool(
            result.get("possibly_running") or result.get("error") == "cleanup_unconfirmed"
        )
        error = fault or result.get("error")
        status = result.get("status", "failed")
        if unsafe:
            blocked.add(self.rid)
            status, error = "interrupted", fault or "cleanup_unconfirmed"
        elif fault:
            status = "failed"
        elif self.reason == "storage_error":
            status, error = "interrupted", "storage_error"
        elif self.reason == "timed_out" or status == "timed_out":
            status, error = "failed", "timed_out"
        elif self.reason and status in ("cancelled", "failed") and not error:
            status = "cancelled" if self.reason == "cancelled" else "interrupted"
            error = None if status == "cancelled" else self.reason
        elif status not in ("succeeded", "cancelled"):
            status = "failed"
        if self.handle and not unsafe:
            self.handle.release()
        files = [] if unsafe else await call(task_files.collect, self.task["workspace"])
        raw = clean(
            result["text"] if result.get("text") is not None else "".join(self.parts)
        ).encode()
        if result.get("usage") and self.metrics["source"] is None:
            self.metrics = tokens(result["usage"])
        for attempt in range(cfg.task_retries + 1):
            try:
                await call(
                    db.finish,
                    self.task,
                    status,
                    error,
                    self.metrics,
                    files,
                    cleanup_confirmed=not unsafe,
                    resource=result.get("resource"),
                    cli_session=result.get("session"),
                    runtime_id=self.handle.id if self.handle else None,
                    result=raw[: cfg.task_output].decode(errors="ignore"),
                    truncated=bool(
                        self.cut or result.get("truncated") or len(raw) > cfg.task_output
                    ),
                )
                if not unsafe:
                    blocked.discard(self.rid)
                return
            except SQLAlchemyError:
                blocked.add(self.rid)
                log.error("unconfirmed task %s", self.rid)
                status, error = "interrupted", "storage_error"
                if attempt < cfg.task_retries:
                    await asyncio.sleep(cfg.task_retry_delay)


class Scheduler:
    """只让一个循环领取。直到 Worker 最终事务完成才归还名额。"""

    def __init__(self):
        self.runtime = Runtime(store.cfg)
        self.active = {}
        self.blocked = set()
        self.lock = asyncio.Lock()
        self.wake = asyncio.Event()
        self.closing = False
        self.ready = False

    async def cancel(self, tid):
        async with self.lock:
            accepted, status, stopping = await call(db.cancel_queued, tid)
            if status == "running" and tid in self.active:
                accepted = await self.active[tid].stop("cancelled")
            return dict(
                task_id=tid,
                status=status,
                accepted=accepted,
                stop_requested=stopping or (accepted and status == "running"),
            )

    async def worker(self, job):
        try:
            await job.run()
        except Exception as exc:
            self.blocked.add(job.rid)
            log.error("worker %s: %s", job.rid, type(exc).__name__)
        finally:
            self.active.pop(job.task["task_id"])
            self.wake.set()

    async def dispatch(self):
        async with self.lock:
            if not self.ready:
                await call(db.recover)
                self.ready = True
            while (
                not self.closing
                and not self.blocked
                and len(self.active) < store.cfg.task_concurrency
            ):
                task = await call(db.claim)
                if not task:
                    break
                job = Worker(self, task)
                self.active[task["task_id"]] = job
                if self.blocked or self.closing:
                    # 领取事务等待期间可能发生故障。已领到的记录不再交给 CLI。
                    job.reason = "service_interrupted"
                job.future = asyncio.create_task(self.worker(job))

    async def loop(self, watch=False):
        cfg = store.cfg
        while not self.closing:
            try:
                if watch:
                    jobs = list(self.active.values())
                    if jobs:
                        try:
                            running = await call(db.running_ids)
                        except SQLAlchemyError:
                            running = set()
                        for job in jobs:
                            try:
                                if job.rid in running:
                                    await job.check(monotonic())
                                else:
                                    await job.stop("storage_error")
                            except SQLAlchemyError:
                                log.warning("watchdog write failed: %s", job.rid)
                                if not job.reason:
                                    job.reason = "storage_error"
                                    if job.handle:
                                        job.handle.cancel()
                else:
                    self.wake.clear()
                    await self.dispatch()
            except SQLAlchemyError:
                log.warning("task storage unavailable")
            if self.closing:
                return
            if watch:
                await asyncio.sleep(cfg.task_watch)
            else:
                try:
                    await asyncio.wait_for(self.wake.wait(), cfg.task_scan)
                except TimeoutError:
                    pass

    def start(self):
        self.dispatcher = asyncio.create_task(self.loop())
        self.watchdog = asyncio.create_task(self.loop(True))

    async def close(self):
        """先关闭领取，再等待在途领取发布，最后统一停止并等待清理。"""
        self.closing = True
        self.wake.set()
        self.watchdog.cancel()
        await asyncio.gather(self.dispatcher, self.watchdog, return_exceptions=True)
        jobs = list(self.active.values())
        await asyncio.gather(*(j.stop("service_interrupted") for j in jobs), return_exceptions=True)
        await asyncio.gather(*(j.future for j in jobs))
        await self.runtime.close()
