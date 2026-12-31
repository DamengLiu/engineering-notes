"""从 send 跟踪一次发送。Job 独占 Runtime 事件，浏览器只消费有限的展示队列。"""

import asyncio
import json
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool as call

from app import chat_store as store
from app.runtime import Runtime
from app.runtime.protocol import Request as Goal

runtime = Runtime(store.cfg)
alternatives: dict[str, Runtime] = {}


def runtime_for(cli: str) -> Runtime:
    """每种 CLI 独享配置和句柄表，避免并发聊天时改写另一个任务的配置。"""
    if cli == store.cfg.runtime_agent:
        return runtime
    if cli not in alternatives:
        config = store.cfg.model_copy(
            update={"runtime_agent": cli, "chat_model": store.model_for(cli)}
        )
        alternatives[cli] = Runtime(config)
    return alternatives[cli]


jobs = {}
tasks = set()
ready = False
lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app):
    """正常停服时等待收尾。异常掉电由下次首次访问时的 recover 处理。"""
    global ready, runtime
    ready = False
    if runtime.closed:
        runtime = Runtime(store.cfg)
    try:
        yield
    finally:
        for job in list(jobs.values()):
            job.stop()
        await asyncio.gather(runtime.close(), *(other.close() for other in alternatives.values()))
        alternatives.clear()
        await asyncio.gather(*tasks, return_exceptions=True)


async def initialize():
    """数据库离线时仍允许 05 健康检查；首次 Chat 请求成功后只恢复一次。"""
    global ready
    async with lock:
        if not ready:
            await call(store.recover)
            ready = True


router = APIRouter(prefix="/api/v1/chat/sessions", dependencies=[Depends(initialize)])


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NewSession(Empty):
    cli: str | None = None


class Prompt(Empty):
    content: str


class FirstPrompt(Prompt):
    cli: str


def ok(request, data):
    return dict(code="OK", message="success", data=data, request_id=request.state.request_id)


@router.post("")
def create(request: Request, body: NewSession):
    return ok(request, store.create(body.cli))


@router.get("")
def listing(request: Request):
    return ok(request, store.listing())


@router.get("/{sid}/messages")
def history(request: Request, sid: str):
    return ok(request, store.history(sid))


def tokens(raw: dict | None, previous: dict | None = None) -> dict:
    """06 的最终结果是累计快照。只有明确标注增量的事件才累加。"""
    raw = raw or {}
    cost = raw.get("total_cost_usd") if raw.get("source") != "test" else None
    result = dict(
        source=raw.get("source"),
        cost=cost,
        currency="USD" if cost is not None else None,
        cost_source="cli" if cost is not None else None,
    )
    for name, key in zip(
        ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens"),
        ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"),
        strict=True,
    ):
        value = raw.get(key) if isinstance(raw.get("cumulative"), bool) else None
        if raw.get("cumulative") is False and previous and value is not None:
            value += previous.get(name) or 0
        result[name] = value
    return result


class Job:
    """一轮发送的内存状态。取消和句柄发布都在同一事件循环中完成。"""

    def __init__(self, sid: str, content: str) -> None:
        self.new_cli: str | None = None
        self.sid = sid
        self.content = content
        self.rid = uuid4().hex
        self.ids = dict(user_message_id=uuid4().hex, assistant_message_id=uuid4().hex)
        self.queue = asyncio.Queue(128)
        self.seq = 0
        self.handle = None
        self.cancelled = self.cut = self.closed = False
        self.text = ""
        self.size = 0
        self.usage = tokens(None)

    def emit(self, kind, **data):
        if self.closed:
            return
        # 浏览器消费太慢时关闭这条展示流，避免排队拖住 CLI。后台任务仍会保存结果，稍后可查历史。
        if self.queue.full():
            self.closed = True
            while not self.queue.empty():
                self.queue.get_nowait()
            self.queue.put_nowait(None)
            return
        self.seq += 1
        event = dict(type=kind, session_id=self.sid, run_id=self.rid, sequence=self.seq, data=data)
        self.queue.put_nowait(event)

    async def stream(self):
        try:
            while True:
                try:
                    event = await asyncio.wait_for(self.queue.get(), 15)
                except TimeoutError:
                    # SSE 中冒号开头的行是注释。它让连接保持活跃，前端不会把它当成回答。
                    yield ": ping\n\n"
                    continue
                if event is None:
                    break
                yield f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
                if event["type"] == "finished":
                    break
        finally:
            self.closed = True

    def stop(self):
        if not self.cancelled:
            self.cancelled = True
            if self.handle:
                self.handle.cancel()

    def append(self, text, cut=False):
        if self.cut:
            return
        remaining = store.cfg.chat_output - self.size
        raw = text.encode()
        part = raw[:remaining].decode(errors="ignore")
        self.size += len(part.encode())
        self.text += part
        self.cut = cut or len(raw) > remaining
        self.emit("output", text=part, truncated=self.cut)

    async def execute(self) -> dict:
        """提交只取得句柄。收到 started 才标记运行，最后通过 wait 取得完整结果。"""
        if self.cancelled:
            return dict(status="cancelled")
        if not self.ref:
            await call(self.path.mkdir, parents=True, exist_ok=True)
        if self.cancelled:
            return dict(status="cancelled")
        selected = runtime_for(self.cli)
        cfg = selected.cfg
        scenario = "slow" if cfg.runtime_agent == "mock" and self.content == "/slow" else "success"
        self.handle = await selected.submit(
            Goal(
                self.content,
                self.path,
                session=self.ref,
                persist_session=True,
                model_id=cfg.chat_model,
                scenario=scenario,
                request_id=self.rid,
            )
        )
        if self.cancelled:
            self.handle.cancel()
        # Chat 的 rid 在写入数据库前就生成；Runtime 的 id 要等提交成功才有。保存二者便于对照日志。
        await self.record(runtime_id=self.handle.id)
        async for event in self.handle.events():
            match event["type"]:
                case "started":
                    self.emit("started")
                    await self.record(status="running", started_at=event["time"])
                case "output":
                    if event.get("truncated"):
                        self.append("", True)
                    elif event.get("stream") == "stdout":
                        self.append(event["text"])
                case "usage":
                    self.usage = tokens(event["usage"], self.usage)
        result = await self.handle.wait()
        self.handle.release()
        return result

    async def record(self, **values):
        try:
            await call(store.progress, self, **values)
        except SQLAlchemyError:
            # 临时断库不能中断读取。最终事务会补写运行 ID 和开始时间。
            pass

    async def run(self) -> None:
        try:
            try:
                result = await self.execute()
            except Exception:
                if self.handle:
                    self.stop()
                    result = await self.handle.wait()
                else:
                    result = dict(
                        status="failed", error="resume_failed" if self.ref else "start_failed"
                    )
            await self.save(result)
        finally:
            jobs.pop(self.rid, None)

    async def save(self, result: dict) -> None:
        """先通知保存失败，再仅重试数据库。重试期间不再发 SSE 或执行命令。"""
        if result.get("text") is not None:
            raw = result["text"].encode()
            self.text = raw[: store.cfg.chat_output].decode(errors="ignore")
            clipped = len(raw) > store.cfg.chat_output
            if clipped and not self.cut:
                self.emit("output", text="", truncated=True)
            self.cut = clipped
        if result.get("usage") and result["usage"].get("cumulative") is not False:
            self.usage = tokens(result["usage"])
        if self.usage["source"]:
            self.emit("usage", **self.usage)
        if result.get("error"):
            self.emit("error", code=result["error"], message="执行失败，请检查会话状态")
        for attempt in range(4):
            try:
                await call(store.finish, self, result)
            except Exception:
                store.failures.add(self.sid)
                if not attempt:
                    self.emit("error", code="save_failed", message="保存失败，请稍后刷新")
                    self.emit("finished", status=result["status"], saved=False, truncated=self.cut)
                if attempt < 3:
                    await asyncio.sleep(0.25 * 2**attempt)
            else:
                store.failures.discard(self.sid)
                if not attempt:
                    self.emit("finished", status=result["status"], saved=True, truncated=self.cut)
                return


@router.post("/messages")
async def first_message(body: FirstPrompt):
    return await submit(uuid4().hex, body, body.cli)


@router.post("/{sid}/messages")
async def send(sid: str, body: Prompt):
    return await submit(sid, body)


async def submit(sid: str, body: Prompt, new_cli: str | None = None):
    """首次事务成功后，即使客户端尚未收到 accepted，后台也会继续。"""
    if not body.content.strip() or len(body.content.encode()) > store.cfg.chat_input:
        raise HTTPException(422)
    job = Job(sid, body.content)
    job.new_cli = new_cli
    # 提交刚完成时，另一个请求可能已查到 current_run。提前登记以便接收停止。
    jobs[job.rid] = job
    try:
        await call(store.reserve, job)
    except BaseException:
        jobs.pop(job.rid, None)
        raise
    # accepted 表示数据库已经接收这一轮。等到 Runtime 真正启动进程，execute 才会发出 started。
    job.emit("accepted", **job.ids)
    worker = job.run()
    try:
        # 后台任务负责执行和保存，下面的 StreamingResponse 只负责读队列。浏览器断开后无需重跑任务。
        task = asyncio.create_task(worker)
    except Exception:
        worker.close()
        jobs.pop(job.rid, None)
        await job.save(dict(status="failed", error="registration_failed"))
    else:
        tasks.add(task)
        task.add_done_callback(tasks.discard)
    return StreamingResponse(
        job.stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def current(sid):
    with store.engine.connect() as db:
        row = store.owned(db, sid)
        return row.current_run, store.summary(row)


@router.post("/{sid}/stop")
async def stop(request: Request, sid: str, body: Empty):
    rid, item = await call(current, sid)
    job = jobs.get(rid)
    accepted = job is not None and sid not in store.failures
    if accepted:
        job.stop()
    return ok(
        request,
        dict(
            session_id=sid,
            run_id=rid if accepted else None,
            accepted=accepted,
            status=item["status"],
        ),
    )
