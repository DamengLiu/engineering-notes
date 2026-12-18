"""第 06 讲的本地验收。先看 test_success 和 collect，再对照 Handle.run 阅读异常、取消和清理测试。"""

import asyncio
import json

import pytest

from app.runtime import Config, Handle, Request, Runtime
from app.runtime.environments import Local
from app.runtime.protocol import Claude


def run(fn):
    """用装饰器把异步用例包装成 pytest 可直接调用的同步函数。每个用例用自己的临时目录和事件循环。"""

    def test(tmp_path):
        asyncio.run(fn(Runtime(Config(runtime_root=tmp_path)), tmp_path))

    return test


async def collect(handle):
    """先等终态再读事件。验证等待可重复、事件按序到达、最终结果只发布一次且事件流不能重复订阅。"""
    result = await handle.wait()
    assert result is await handle.wait()
    events = [e async for e in handle.events()]
    assert [e["seq"] for e in events] == list(range(1, len(events) + 1))
    assert [e["result"] for e in events if e["type"] == "finished"] == [result]
    with pytest.raises(RuntimeError):
        handle.events()
    return result, events


@run
async def test_success(rt, path):
    """从中文输入跟到输出、用量和测试会话。释放运行句柄后，会话引用仍能用于下一次提交。"""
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
    """故意延迟消费事件，区分展示缓冲超限与单条协议记录过大的处理方式。"""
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
    """覆盖启动前取消、运行中重复取消和超时。手动追加的超时请求不应覆盖先到的取消。"""
    h = await rt.submit(Request("x", path))
    h.cancel()
    result, events = await collect(h)
    assert result["status"] == "cancelled" and len(events) == 1
    rt.cfg.runtime_grace = 0.1
    for mode in ("slow", "stubborn"):
        h = await rt.submit(Request("x", path, scenario=mode))
        async for e in h.events():
            if e["type"] == "output":
                break
        h.cancel()
        h.cancel()
        h.claim("timed_out")
        assert (await h.wait())["status"] == "cancelled"
    rt.cfg.runtime_timeout = 0.15
    h = await rt.submit(Request("x", path, scenario="slow"))
    assert (await collect(h))[0]["status"] == "timed_out"


@run
async def test_validation(rt, path):
    """用非法参数、越界目录和不支持的会话组合验证提交阶段就能拒绝请求。"""
    for kwargs in [
        dict(model_id="x"),
        dict(session="test-invalid"),
        dict(context_materials=("x",)),
    ]:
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
    """区分非零退出、启动异常和清理失败。清理未确认时应保留资源标识，让 close 能重试。"""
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
    """在启动中途取消，确认刚创建的进程不会遗漏停止请求，并且最终拿到了退出码。"""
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
    """用手工构造的字节流验证中文分片、错误结果与用量解析。本用例不调用真实 Claude。"""
    req = Request("x", path)
    env = Local(rt.cfg, path, None)
    h = Handle(rt, env, Claude(), req.request_id)
    lines = [
        {"type": "system", "subtype": "init", "session_id": "test"},
        {"type": "other"},
        {"type": "stream_event", "event": {"delta": {"type": "text_delta", "text": "中"}}},
        {"type": "assistant", "usage": {"input_tokens": 3}},
        {"type": "result", "result": "中", "is_error": False, "usage": {"input_tokens": 3}},
    ]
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
    """缩短句柄保留时间验证过期，借助 pytest 的 caplog 检查日志能关联请求且未记录测试密钥。"""

    async def exercise():
        rt = Runtime(Config(runtime_root=tmp_path))
        loop = asyncio.get_running_loop()
        original = loop.call_later

        def accelerated(seconds, callback, *args, **kwargs):
            return original(0.01 if seconds == 600 else seconds, callback, *args, **kwargs)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(loop, "call_later", accelerated)
            h = await rt.submit(Request("SECRET", tmp_path, request_id="trace", scenario="fail"))
            assert (await h.wait())["status"] == "failed"
            assert h.id in caplog.text and "trace" in caplog.text and "SECRET" not in caplog.text
            await asyncio.sleep(0.03)
            with pytest.raises(LookupError):
                await h.wait()

    asyncio.run(exercise())
