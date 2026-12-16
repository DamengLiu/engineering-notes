import asyncio
import json
from app.runtime import Handle

import pytest

from app.runtime import Config, Request, Runtime
from app.runtime.environments import Local
from app.runtime.protocol import Claude


def run(fn):
    def test(tmp_path):
        asyncio.run(fn(Runtime(Config(runtime_root=tmp_path)), tmp_path))
    return test


async def collect(handle):
    result = await handle.wait()
    assert result is await handle.wait()
    events = [e async for e in handle.events()]
    assert [e["seq"] for e in events] == list(range(1, len(events)+1))
    assert [e["result"] for e in events if e["type"] == "finished"] == [result]
    with pytest.raises(RuntimeError):
        handle.events()
    return result, events


@run
async def test_success(rt, path):
    h = await rt.submit(Request("中文", path, scenario="stderr"))
    result, events = await collect(h)
    assert result["text"] == "Mock: 中文"
    assert result["usage"]["source"] == "test"
    assert events[0]["type"] == "started"
    assert [e["text"] for e in events if e.get("stream") == "stdout"] == ["开始测试", "中文"]
    assert any(e.get("stream") == "stderr" for e in events)
    h.cancel()
    h.release()
    with pytest.raises(LookupError):
        await h.wait()
    resumed = await rt.submit(Request("next", path, session=result["session"]))
    assert (await resumed.wait())["session"] == result["session"]
    assert not await rt.close()


@run
async def test_flood(rt, path):
    rt.cfg.runtime_buffer = 10000
    h = await rt.submit(Request("end", path, scenario="flood"))
    assert (await asyncio.wait_for(h.wait(), 10))["text"] == "Mock: end"
    assert h.buffered <= 10000
    result, events = await collect(h)
    assert result["truncated"] and sum(bool(e.get("truncated")) for e in events) == 1
    rt.cfg.runtime_record = 1024
    h = await rt.submit(Request("end", path, scenario="flood"))
    assert (await h.wait())["error"] == "protocol_error"


@run
async def test_stop(rt, path):
    h = await rt.submit(Request("x", path))
    h.cancel()
    result, events = await collect(h)
    assert result["status"] == "cancelled" and len(events) == 1
    rt.cfg.runtime_grace = .1
    for mode in ("slow", "stubborn"):
        h = await rt.submit(Request("x", path, scenario=mode))
        async for e in h.events():
            if e["type"] == "output":
                break
        h.cancel()
        h.cancel()
        h.claim("timed_out")
        assert (await h.wait())["status"] == "cancelled"
    rt.cfg.runtime_timeout = .15
    h = await rt.submit(Request("x", path, scenario="slow"))
    assert (await collect(h))[0]["status"] == "timed_out"


@run
async def test_validation(rt, path):
    for kwargs in [dict(model_id="x"), dict(session="test-invalid"), dict(context_materials=("x",))]:
        with pytest.raises(ValueError):
            await rt.submit(Request("x", path, **kwargs))
    with pytest.raises(ValueError):
        await rt.submit(Request("x", path.parent))
    for name in ("unknown", "docker"):
        rt.cfg.runtime_env = name
        with pytest.raises(ValueError):
            await rt.submit(Request("x", path, session="invalid"))


@run
async def test_failures(rt, path):
    h = await rt.submit(Request("x", path, scenario="fail"))
    assert (await collect(h))[0]["exit_code"] == 7
    async def broken(self):
        raise OSError("SECRET")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Local, "start", broken)
        h = await rt.submit(Request("x", path))
        result, events = await collect(h)
        assert [e["type"] for e in events] == ["error", "finished"]
        assert "SECRET" not in str(events)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Local, "cleanup", broken)
        h = await rt.submit(Request("x", path))
        result, _ = await collect(h)
        assert result["error"] == "cleanup_unconfirmed" and result["resource"]
        h.release()
        assert h.id in rt.runs
    assert not await rt.close()


@run
async def test_start_race(rt, path):
    # 用两个事件把启动暂停在进程创建前，稳定复现启动和取消交错的场景。
    entered, resume = asyncio.Event(), asyncio.Event()
    start = Local.start
    async def delayed(self):
        entered.set()
        await resume.wait()
        await start(self)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Local, "start", delayed)
        h = await rt.submit(Request("x", path, scenario="slow"))
        await entered.wait()
        h.cancel()
        resume.set()
        result, _ = await collect(h)
        assert result["status"] == "cancelled" and result["exit_code"] is not None


@run
async def test_synthetic_protocol(rt, path):
    req = Request("x", path)
    env = Local(rt.cfg, path, None)
    h = Handle(rt, env, Claude(), req.request_id)
    lines = [{"type":"system","subtype":"init","session_id":"test"},
             {"type":"other"}, {"type":"stream_event","event":{"delta":{"type":"text_delta","text":"中"}}},
             {"type":"assistant","usage":{"input_tokens":3}},
             {"type":"result","result":"中","is_error":False,"usage":{"input_tokens":3}}]
    raw = "\n".join(json.dumps(e, ensure_ascii=False) for e in lines).encode()
    class Reader:
        async def read(self, n):
            return next(parts, b"")
    # 每次只返回一个字节，强制把中文字符拆开，验证解码时机。
    parts = iter(bytes([b]) for b in raw)
    await h.drain(Reader(), "stdout")
    assert h.queue.get_nowait()[1]["text"] == "中"
    assert h.adapter.result == "中" and h.adapter.usage["input_tokens"] == 3
    assert h.adapter.usage["total_cost_usd"] is None
    failed = Claude()
    failed.parse(b'{"type":"result","is_error":true}')
    assert failed.error and failed.usage is None
    with pytest.raises(KeyError):
        Claude().parse(b'{"type":"result"}')


def test_expiry_and_logging(tmp_path, caplog):
    async def exercise():
        rt = Runtime(Config(runtime_root=tmp_path))
        loop = asyncio.get_running_loop()
        original = loop.call_later
        def accelerated(seconds, callback, *args, **kwargs):
            return original(.01 if seconds == 600 else seconds, callback, *args, **kwargs)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(loop, "call_later", accelerated)
            h = await rt.submit(Request("SECRET", tmp_path, request_id="trace", scenario="fail"))
            assert (await h.wait())["status"] == "failed"
            assert h.id in caplog.text and "trace" in caplog.text and "SECRET" not in caplog.text
            await asyncio.sleep(.03)
            with pytest.raises(LookupError):
                await h.wait()
    asyncio.run(exercise())
