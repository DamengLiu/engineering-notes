"""使用合成事件和离线子进程验证两种 CLI，无需登录或调用模型。"""

import asyncio
import json
import sys
from pathlib import Path

import pytest

from app.runtime import Config, Request, Runtime
from app.runtime.__main__ import check_codex_login
from app.runtime.protocol import Codex, Command, DeepSeek


def configure_home(tmp_path, monkeypatch, url="https://api.deepseek.com/anthropic"):
    """仅在临时目录模拟用户配置，避免测试依赖开发者的真实账号。"""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    directory = tmp_path / ".claude"
    directory.mkdir()
    settings = {
        "env": {
            "ANTHROPIC_BASE_URL": url,
            "ANTHROPIC_MODEL": "deepseek-v4-flash",
            "ANTHROPIC_AUTH_TOKEN": "FAKE_TOKEN",
        }
    }
    (directory / "settings.json").write_text(json.dumps(settings), encoding="utf8")


def test_commands(tmp_path, monkeypatch):
    configure_home(tmp_path, monkeypatch)
    cfg = Config(runtime_env="local", runtime_claude=sys.executable, runtime_codex=sys.executable)
    req = Request("测试任务", tmp_path)
    codex = Codex().command(req, cfg)
    deep = DeepSeek().command(req, cfg)
    assert codex.argv[1:3] == ("exec", "--json") and codex.argv[-1] == "-"
    assert "read-only" in codex.argv and "--ephemeral" in codex.argv
    assert "stream-json" in deep.argv and deep.argv[-1] == "deepseek-v4-flash"
    for cmd in (codex, deep):
        assert cmd.stdin.decode() == req.goal
        assert req.goal not in str(cmd.argv) and "FAKE_TOKEN" not in str(cmd)
    with pytest.raises(ValueError):
        Codex().command(Request("x", tmp_path, session="old"), cfg)
    cfg.runtime_env = "docker"
    for adapter in (Codex(), DeepSeek()):
        with pytest.raises(ValueError):
            adapter.command(req, cfg)


def test_provider_mismatch(tmp_path, monkeypatch):
    configure_home(tmp_path, monkeypatch, "https://example.org/anthropic")
    with pytest.raises(ValueError, match="DeepSeek"):
        DeepSeek().command(Request("x", tmp_path), Config(runtime_claude=sys.executable))


def test_codex_incomplete_and_failed():
    """中间消息不能代替完成事件；工具内容和错误原文也不能当回答展示。"""
    adapter = Codex()
    assert (
        adapter.parse(
            b'{"type":"item.completed","item":{"type":"command_execution","text":"secret"}}'
        )
        is None
    )
    adapter.parse(b'{"type":"item.completed","item":{"type":"agent_message","text":"partial"}}')
    assert adapter.result is None
    adapter.parse(b'{"type":"turn.failed","message":"secret"}')
    assert adapter.error and adapter.usage is None
    with pytest.raises(ValueError):
        Codex().parse(b'{"type":"turn.completed","usage":{"input_tokens":-1}}')


@pytest.mark.parametrize("name", ["codex", "deepseek"])
def test_local_cli_round_trip(tmp_path, monkeypatch, name):
    """只替换外部二进制，实际经过 submit、输入管道、协议解析、退出确认和清理。"""
    events = {
        "codex": [
            {"type": "item.completed", "item": {"type": "agent_message", "text": "中文"}},
            {
                "type": "turn.completed",
                "usage": {"input_tokens": 4, "cached_input_tokens": 2, "output_tokens": 1},
            },
        ],
        "deepseek": [
            {"type": "stream_event", "event": {"delta": {"type": "text_delta", "text": "中文"}}},
            {
                "type": "result",
                "is_error": False,
                "result": "中文",
                "usage": {"input_tokens": 4, "output_tokens": 1},
            },
        ],
    }
    # 不访问网络，用子进程断言真实的环境白名单，防止今后再次丢失代理或误传密码。
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:12345")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    monkeypatch.setenv("DB_PASSWORD", "private")
    script = """
import os
import sys
assert 'DB_PASSWORD' not in os.environ
if sys.argv[2] == 'codex':
    assert os.environ['HTTPS_PROXY'] == 'http://127.0.0.1:12345'
    assert os.environ['CODEX_HOME'] == os.getcwd()
else:
    assert 'HTTPS_PROXY' not in os.environ and 'CODEX_HOME' not in os.environ
assert sys.stdin.buffer.read().decode() == '测试'
print('PRIVATE_DIAGNOSTIC',file=sys.stderr)
print(sys.argv[1])
"""

    def offline(self, req, cfg):
        records = "\n".join(json.dumps(e) for e in events[name])
        return Command(
            (sys.executable, "-I", "-c", script, records, name), req.goal.encode(), False
        )

    monkeypatch.setattr(Codex if name == "codex" else DeepSeek, "command", offline)

    async def exercise():
        rt = Runtime(Config(runtime_agent=name, runtime_env="local", runtime_root=tmp_path))
        try:
            h = await rt.submit(Request("测试", tmp_path))
            seen = [e async for e in h.events()]
            result = await h.wait()
            assert result["status"] == "succeeded" and result["text"] == "中文"
            assert [e["type"] for e in seen] == ["started", "output", "usage", "finished"]
            assert "PRIVATE_DIAGNOSTIC" not in str(seen)
            assert result["usage"]["input_tokens"] == 4
            if name == "codex":
                assert result["usage"]["cache_read_input_tokens"] == 2
        finally:
            assert not await rt.close()

    asyncio.run(exercise())


@pytest.mark.parametrize("code", [0, 1])
def test_login_check(tmp_path, code, capsys):
    """用 Python 执行临时 login 脚本，模拟 CLI 已登录和未登录，不依赖本机账号。"""
    (tmp_path / "login").write_text(
        "import sys\nassert sys.argv[1:] == ['status']\n"
        f"print('PRIVATE_AUTH_DETAIL', file=sys.stderr)\nsys.exit({code})",
        encoding="utf8",
    )
    cfg = Config(runtime_agent="codex", runtime_env="local")
    check = check_codex_login(cfg, tmp_path, sys.executable)
    if code:
        with pytest.raises(SystemExit, match="codex login status"):
            asyncio.run(check)
    else:
        asyncio.run(check)
    assert "PRIVATE_AUTH_DETAIL" not in str(capsys.readouterr())


def test_codex_chat_resume(tmp_path):
    """只使用明确的线程 ID 恢复，禁止切换到其他线程或静默重开。"""
    cfg = Config(runtime_env="local", runtime_codex=sys.executable)
    first = Codex()
    cmd = first.command(Request("one", tmp_path, persist_session=True), cfg)
    assert "--ephemeral" not in cmd.argv and "read-only" in cmd.argv
    thread = "019aaaab-1234-7000-8000-111111111111"
    started = json.dumps({"type": "thread.started", "thread_id": thread}).encode()
    assert first.parse(started) is None and first.session == thread

    second = Codex()
    req = Request("two", tmp_path, session=first.session)
    resume = second.command(req, cfg)
    assert resume.argv[-3:] == ("resume", thread, "-")
    assert "read-only" in resume.argv and resume.stdin == b"two"
    with pytest.raises(ValueError):
        second.parse(started.replace(b"111111111111", b"222222222222"))
    with pytest.raises(ValueError):
        second.parse(b'{"type":"turn.completed"}')
    second.parse(started)
    second.parse(b'{"type":"turn.completed","usage":{"cache_write_input_tokens":3}}')
    assert second.session == thread and second.usage["cache_creation_input_tokens"] == 3
