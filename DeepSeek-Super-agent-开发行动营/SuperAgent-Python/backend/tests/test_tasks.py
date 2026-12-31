"""用临时数据库、独立工作区和第六讲 Mock 验证任务，不依赖本机开发库。"""

import asyncio
import time
from threading import Event

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError

from app import chat_store as store
from app import task_files
from app import task_store as db
from app.db.database import Base
from app.main import app
from app.scheduler import Scheduler, Worker
from app.tasks import Create, enqueue

base = "/api/v1/tasks"


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "test.db"))
    Base.metadata.create_all(engine)
    monkeypatch.setattr(store, "engine", engine)
    monkeypatch.setattr(
        store,
        "cfg",
        store.Config(
            _env_file=None,
            runtime_root=tmp_path / "work",
            task_scan=0.05,
            task_concurrency=1,
            task_retry_delay=0.05,
        ),
    )
    yield
    engine.dispose()


def wait(c, url, status):
    for _ in range(200):
        item = c.get(url).json()["data"]
        if item["status"] == status:
            return item
        time.sleep(0.03)
    raise AssertionError(item)


def create(c, goal, **kw):
    data = c.post(base, json=dict(goal=goal, **kw)).json()["data"]
    assert data["status"] == "queued"
    return base + "/" + data["task_id"]


def test_queue(isolated, monkeypatch):
    # A 在提交前等待屏障，此时 B/C 只能排队。即使 A 最终写入失败也不能先启动 B。
    gate = Event()
    retry = Event()
    failed = Event()
    original = db.finish

    def finish(*args, **kw):
        if not failed.is_set():
            failed.set()
            raise SQLAlchemyError()
        assert retry.wait(5)
        original(*args, **kw)

    monkeypatch.setattr(db, "finish", finish)
    prepare = task_files.prepare

    def hold(*args):
        assert gate.wait(5)
        return prepare(*args)

    monkeypatch.setattr(task_files, "prepare", hold)
    with TestClient(app) as c:
        first = create(c, "A")
        wait(c, first, "running")
        second = create(c, "/slow")
        third = create(c, "C")
        assert c.post(third + "/cancel").json()["data"]["accepted"]
        assert wait(c, third, "cancelled")["run"] is None
        assert c.post(first + "/review", json={"status": "accepted"}).status_code == 409
        gate.set()
        assert failed.wait(5)
        assert wait(c, second, "queued")["run"] is None
        retry.set()
        assert wait(c, first, "interrupted")["run"]["error"] == "storage_error"
        wait(c, second, "running")
        assert c.post(second + "/cancel").json()["data"]["stop_requested"]
        wait(c, second, "cancelled")
        assert not c.post(second + "/cancel").json()["data"]["accepted"]


@pytest.mark.parametrize("template", ["article", "member"])
def test_delivery(isolated, template):
    with TestClient(app) as c:
        assert c.post(base, json={"goal": "  "}).status_code == 422
        assert c.post(base, json={"goal": "x", "input_template_id": "../"}).status_code == 404
        url = create(c, "示例", input_template_id=template)
        task = wait(c, url, "succeeded")
        run = task["run"]
        assert task["review_status"] == "pending" and run["usage"]["source"] == "test"
        assert run["result"].count("示例") == 1 and "runtime_id" not in run
        events = c.get(url + "/events").json()["data"]["events"]
        assert events[-1]["type"] == "finished"
        assert [i["sequence"] for i in events] == list(range(1, len(events) + 1))
        files = c.get(url + "/artifacts").json()["data"]["artifacts"]
        assert len(files) >= 2
        file = c.get(files[0]["download_url"])
        assert file.content and "attachment" in file.headers["content-disposition"]
        body = dict(status="accepted")
        review = c.post(url + "/review", json=body).json()["data"]
        assert review == c.post(url + "/review", json=body).json()["data"]
        assert wait(c, url, "succeeded")["review_status"] == "accepted"
        summary = c.get(base).json()["data"]["tasks"][0]
        assert summary["review_status"] == "accepted" and summary["cleanup_confirmed"]
        child = create(c, "/fail", parent_task_id=task["task_id"])
        assert wait(c, child, "failed")["run"]["error"] == "nonzero_exit"
        cursor = c.get(url + "/events?limit=1").json()["data"]["next_cursor"]
        assert c.get(child + "/events?cursor=" + cursor).status_code == 422


def test_watch(isolated):
    async def exercise():
        enqueue(Create(goal="x"))
        job = Worker(Scheduler(), db.claim())
        store.cfg.runtime_timeout = 400
        await job.check(job.start + 121)
        await job.check(job.start + 150)
        assert not job.reason
        await job.check(job.start + 401)
        await job.run()
        with store.engine.connect() as conn:
            assert conn.scalar(select(db.r.c.error)) == "timed_out"
            assert list(conn.scalars(select(db.e.c.type).order_by(db.e.c.sequence))) == [
                "warning",
                "error",
                "finished",
            ]

    asyncio.run(exercise())


def test_recover(isolated):
    enqueue(Create(goal="x"))
    old = db.claim()
    assert db.claim() is None
    enqueue(Create(goal="y"))
    db.recover()
    assert db.claim()["goal"] == "y"
    with store.engine.connect() as conn:
        assert db.lookup(conn, old["task_id"])[1].error == "service_interrupted"


def test_live_stop_and_timeout(isolated):
    store.cfg.runtime_timeout = 2
    with TestClient(app) as c:
        first = create(c, "/slow")
        for _ in range(150):
            events = c.get(first + "/events").json()["data"]["events"]
            if any(i["type"] == "output" for i in events):
                break
            time.sleep(0.01)
        assert events[0]["type"] == "started"
        assert c.post(first + "/cancel").json()["data"]["accepted"]
        assert wait(c, first, "cancelled")["run"]["cleanup_confirmed"]
        second = create(c, "/slow")
        assert wait(c, second, "failed")["run"]["error"] == "timed_out"


def test_limits_and_ownership(isolated):
    store.cfg.task_output = 8
    with TestClient(app) as c:
        url = create(c, "token=private-value")
        result = wait(c, url, "succeeded")
        assert "private-value" not in str(result)
        assert result["run"]["truncated"] and result["run"]["usage"]["input_tokens"] == 3
        assert len(result["run"]["result"].encode()) <= 8
        assert c.get(base).status_code == 200
        link = c.get(url + "/artifacts").json()["data"]["artifacts"][0]["download_url"]
        store.cfg.chat_owner = "other"
        assert c.get(link).status_code == 404
        assert c.get(url).status_code == 404


def test_template_and_file_limits(isolated):
    folder = task_files.prepare("a" * 32, None)
    assert not list(folder.iterdir())
    store.cfg.task_template_bytes = 1
    with pytest.raises(ValueError):
        task_files.prepare("b" * 32, "member")
    (folder / "results").mkdir()
    (folder / "results" / "x.html").write_text("<script></script>")
    assert task_files.collect(folder.name)[0]["type"] == "html"
    with pytest.raises(ValueError):
        task_files.inspect_file(folder.name, "../x.html")
    store.cfg.task_file_bytes = 1
    assert not task_files.collect(folder.name)


def test_cancel_during_submit(isolated, monkeypatch):
    async def exercise():
        scheduler = Scheduler()
        enqueue(Create(goal="/slow"))
        job = Worker(scheduler, db.claim())
        submit = scheduler.runtime.submit

        async def delayed(req):
            await job.stop("cancelled")
            return await submit(req)

        monkeypatch.setattr(scheduler.runtime, "submit", delayed)
        await job.run()
        with store.engine.connect() as conn:
            row = conn.execute(select(db.r)).first()
            assert row.runtime_id and row.status == "cancelled"
        await scheduler.runtime.close()

    asyncio.run(exercise())


def test_cleanup_unconfirmed_blocks_next(isolated, monkeypatch):
    """底层即使返回 cancelled，清理未确认时也不允许审阅或补发名额。"""

    async def exercise():
        scheduler = Scheduler()
        enqueue(Create(goal="A"))
        task = db.claim()
        job = Worker(scheduler, task)

        async def uncertain():
            return dict(status="cancelled", possibly_running=True, resource="mock-process")

        monkeypatch.setattr(job, "execute", uncertain)
        await job.run()
        scheduler.ready = True
        second = enqueue(Create(goal="B"))
        await scheduler.dispatch()
        assert not scheduler.active and job.rid in scheduler.blocked
        with store.engine.connect() as conn:
            first, run = db.lookup(conn, task["task_id"])
            assert first.status == "interrupted" and not run.cleanup_confirmed
            assert run.resource == "mock-process" and run.error == "cleanup_unconfirmed"
            assert db.lookup(conn, second["task_id"])[1] is None

    asyncio.run(exercise())


def test_watch_reset(isolated):
    """同一段静默只提醒一次。真实输出后再静默，可以再次提醒。"""

    class Stream:
        reason = None

        async def events(self):
            yield dict(type="output", stream="stdout", text="hello")

        async def wait(self):
            return {}

    async def exercise():
        store.cfg.runtime_timeout = 600
        enqueue(Create(goal="A"))
        job = Worker(Scheduler(), db.claim())
        job.handle = Stream()
        job.start -= 200
        job.last = job.start
        await job.check(job.start + 150)
        await job.check(job.start + 180)
        await job.consume()
        await job.check(job.last + 121)
        with store.engine.connect() as conn:
            assert list(conn.scalars(select(db.e.c.type).order_by(db.e.c.sequence))) == [
                "warning",
                "output",
                "warning",
            ]

    asyncio.run(exercise())
