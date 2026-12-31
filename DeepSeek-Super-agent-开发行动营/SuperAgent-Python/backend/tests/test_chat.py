"""独立 SQLite 文件配合 06 Mock 子进程，不访问开发库。"""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select

from app import chat
from app import chat_store as store
from app.db.database import Base
from app.main import app

base = "/api/v1/chat/sessions"


@pytest.fixture
def client(tmp_path, monkeypatch):
    # 每个用例独享临时 SQLite 数据库和 Mock 工作区。这里能验证事务回滚，MySQL 行锁还需单独验证。
    engine = create_engine("sqlite:///" + str(tmp_path / "db"))
    Base.metadata.create_all(engine)
    monkeypatch.setattr(store, "engine", engine)
    monkeypatch.setattr(
        store,
        "cfg",
        store.Config(
            _env_file=None,
            runtime_agent="mock",
            runtime_env="local",
            runtime_root=tmp_path,
            chat_model=None,
        ),
    )
    monkeypatch.setattr(chat, "runtime", chat.Runtime(store.cfg))
    monkeypatch.setattr(chat, "ready", False)
    with TestClient(app) as c:
        yield c
    engine.dispose()


def new(client):
    return base + "/" + client.post(base, json={}).json()["data"]["session_id"]


def test_roundtrip(client):
    path = new(client)
    url = path + "/messages"
    assert client.get(base + "/unknown/messages").status_code == 404
    assert client.post(url, json={"content": " "}).status_code == 422
    assert client.post(url, json={"content": "学" * 11000}).status_code == 422
    for prefix in ["开始测试", "恢复测试会话"]:
        res = client.post(url, json={"content": "学"})
        events = [
            json.loads(line[6:]) for line in res.text.splitlines() if line.startswith("data: ")
        ]
        assert events[0]["type"] == "accepted"
        assert events[1]["type"] == "started", events
        assert events[2]["data"]["text"] == prefix
        assert events[-1]["data"]["saved"]
        msg = client.get(url).json()["data"]["messages"][-1]
        assert msg["content"] == "Mock: 学"
        assert msg["usage"]["source"] == "test"
        assert msg["usage"]["cost"] is None
    with store.engine.connect() as db:
        rows = db.execute(select(store.r)).all()
        assert len(rows) == 2 and all(
            row.runtime_id and row.runtime_id != row.run_id for row in rows
        )
    assert not client.post(path + "/stop", json={}).json()["data"]["accepted"]


def test_interrupted(client):
    path = new(client)
    job = chat.Job(path.split("/")[-1], "a")
    store.reserve(job)
    assert client.post(path + "/messages", json={"content": "b"}).status_code == 409
    store.recover()
    history = store.history(job.sid)
    assert history["status"] == "blocked"
    assert (
        len(history["messages"]) == 2 and history["messages"][1]["error"] == "service_interrupted"
    )


def test_usage():
    for cumulative, expected in [(True, 1300), (False, 2300)]:
        usage = None
        for n in [1000, 1300]:
            usage = chat.tokens(dict(input_tokens=n, cumulative=cumulative), usage)
        assert usage["input_tokens"] == expected
    assert chat.tokens({"input_tokens": 10})["input_tokens"] is None


def test_disconnect_and_retry(client, monkeypatch):
    job = chat.Job(new(client).split("/")[-1], "学")
    store.reserve(job)
    save = store.finish
    attempts = []

    def flaky(job, result):
        attempts.append(result["run_id"])
        if len(attempts) < 4:
            raise RuntimeError
        assert store.history(job.sid)["status"] == "save_failed"
        save(job, result)

    monkeypatch.setattr(store, "finish", flaky)
    job.closed = True
    asyncio.run(job.run())
    assert len(attempts) == 4 and len(set(attempts)) == 1
    assert store.history(job.sid)["messages"][-1]["content"] == "Mock: 学"


def test_first_transaction_rolls_back(client, monkeypatch):
    """第二条消息插入前制造故障，整组记录都不能留下。"""
    from unittest.mock import AsyncMock

    from sqlalchemy import event
    from sqlalchemy.exc import OperationalError

    path = new(client)
    submit = AsyncMock()
    monkeypatch.setattr(chat.runtime, "submit", submit)

    @event.listens_for(store.engine, "before_cursor_execute")
    def fail(conn, cursor, statement, params, context, many):
        if statement.startswith("INSERT INTO chat_messages") and "assistant" in params:
            raise OperationalError(None, None, Exception())

    url = path + "/messages"
    assert client.post(url, json={"content": "hello"}).status_code == 503
    assert client.get(url).json()["data"]["messages"] == []
    submit.assert_not_awaited()


def test_delayed_handle(client, monkeypatch):
    """提交已经开始，拿到句柄前连续点击两次停止。"""
    job = chat.Job(new(client).split("/")[-1], "/slow")
    store.reserve(job)
    submit = chat.runtime.submit

    async def delayed(req):
        job.stop()
        job.stop()
        return await submit(req)

    monkeypatch.setattr(chat.runtime, "submit", delayed)
    asyncio.run(job.run())
    assert store.history(job.sid)["messages"][-1]["status"] == "cancelled"


def test_limits(client, monkeypatch):
    monkeypatch.setattr(store.cfg, "chat_output", 8)
    job = chat.Job(new(client).split("/")[-1], "学习")
    store.reserve(job)
    for _ in range(129):
        job.emit("output", text="a")
    assert job.closed and job.queue.qsize() == 1
    asyncio.run(job.run())
    msg = store.history(job.sid)["messages"][-1]
    assert msg["truncated"] and msg["content"] == "Mock: "
    assert msg["usage"]["input_tokens"] == 3


@pytest.mark.parametrize(("scenario", "expected"), [("fail", "failed"), ("slow", "timed_out")])
def test_runtime_failure(client, monkeypatch, scenario, expected):
    from dataclasses import replace

    submit = chat.runtime.submit

    async def submit_scenario(req):
        return await submit(replace(req, scenario=scenario))

    monkeypatch.setattr(chat.runtime, "submit", submit_scenario)
    monkeypatch.setattr(store.cfg, "runtime_timeout", 1)
    url = new(client) + "/messages"
    res = client.post(url, json={"content": "a"})
    assert res.text.count("event: finished") == 1
    msg = client.get(url).json()["data"]["messages"][-1]
    assert msg["status"] == expected and msg["content"]


def test_save_failed_event(client, monkeypatch):
    job = chat.Job(new(client).split("/")[-1], "a")
    store.reserve(job)
    attempts = []

    def fail(*args):
        attempts.append(1)
        raise RuntimeError

    monkeypatch.setattr(store, "finish", fail)

    async def check():
        await job.run()
        stream = "".join([event async for event in job.stream()])
        assert (
            "save_failed" in stream
            and '"saved": false' in stream
            and '"status": "succeeded"' in stream
        )

    asyncio.run(check())
    assert len(attempts) == 4
    assert store.history(job.sid)["status"] == "save_failed"
    store.failures.discard(job.sid)


@pytest.mark.parametrize(
    ("result", "reason"),
    [
        (dict(status="failed", error="cleanup_unconfirmed"), "cleanup_unconfirmed"),
        (dict(status="failed", error="start_failed"), None),
        (dict(status="succeeded", started=store.now()), "resume_unavailable"),
    ],
)
def test_resume_policy(client, result, reason):
    job = chat.Job(new(client).split("/")[-1], "a")
    store.reserve(job)
    store.finish(job, result)
    assert store.history(job.sid)["error"] == reason


def test_resume_failure_keeps_history(client, monkeypatch):
    path = new(client)
    url = path + "/messages"
    client.post(url, json={"content": "first"})
    monkeypatch.setattr(store.cfg, "runtime_env", "docker")
    assert client.post(url, json={"content": "second"}).status_code == 409
    monkeypatch.setattr(store.cfg, "runtime_env", "local")
    chat.runtime.sessions.clear()
    response = client.post(url, json={"content": "second"})
    assert "event: started" not in response.text and "resume_failed" in response.text
    data = client.get(url).json()["data"]
    assert data["status"] == "blocked" and data["messages"][1]["content"] == "Mock: first"
    monkeypatch.setattr(store.cfg, "chat_owner", "someone-else")
    assert client.get(url).status_code == 404
    assert client.post(path + "/stop", json={}).status_code == 404
    assert client.get(base).json()["data"]["sessions"] == []


def test_usage_snapshot_and_cost():
    usage = None
    for i, o in [(1000, 100), (1300, 220), (1300, 220)]:
        usage = chat.tokens(
            dict(
                input_tokens=i,
                output_tokens=o,
                cumulative=True,
                source="claude.result",
                total_cost_usd=0.012,
            ),
            usage,
        )
    assert (usage["input_tokens"], usage["output_tokens"]) == (1300, 220)
    assert (usage["cost"], usage["currency"], usage["cost_source"]) == (0.012, "USD", "cli")


def test_local_choices(client, monkeypatch):
    """只有开启本机入口后才能选真实 CLI，消息请求不能覆盖会话归属。"""
    assert client.post(base, json={"cli": "codex"}).status_code == 422
    monkeypatch.setattr(store.cfg, "chat_local_choices", True)
    assert client.get(base).json()["data"]["choices"] == ["mock", "codex", "deepseek"]
    for cli in ("codex", "deepseek", "mock"):
        data = client.post(base, json={"cli": cli}).json()["data"]
        sid = data["session_id"]
        path = f"{base}/{sid}/messages"
        assert client.get(path).json()["data"]["cli"] == cli
        assert client.post(path, json={"cli": "other", "content": "x"}).status_code == 422
        job = chat.Job(sid, "test")
        store.reserve(job)
        assert chat.runtime_for(job.cli).cfg.runtime_agent == cli
        assert chat.runtime.cfg.runtime_agent == "mock"
    assert client.post(base, json={"cli": "other"}).status_code == 422
    assert client.post(base, json={"cli": "codex", "model": "other"}).status_code == 422


def test_first_message_creates_visible_history(client):
    # 旧空会话不展示，真实消息即使碰巧叫“新聊天”也不能被过滤。
    client.post(base, json={}).raise_for_status()
    assert client.get(base).json()["data"]["sessions"] == []
    for cli, content in [("mock", "  "), ("unknown", "hi")]:
        assert (
            client.post(base + "/messages", json=dict(cli=cli, content=content)).status_code == 422
        )
    with store.engine.connect() as db:
        assert len(db.execute(select(store.s)).all()) == 1
    client.post(base + "/messages", json=dict(cli="mock", content="新聊天")).raise_for_status()
    rows = client.get(base).json()["data"]["sessions"]
    assert len(rows) == 1 and rows[0]["title"] == "新聊天"
