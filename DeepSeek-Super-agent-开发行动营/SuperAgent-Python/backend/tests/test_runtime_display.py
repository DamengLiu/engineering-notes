"""验证终端排版，不需要模型账号。"""

import asyncio
import json

from app.runtime.__main__ import display_events


class Replay:
    """重放片段和最终结果，模拟同一份回答从两个入口到达。"""

    def __init__(self, parts):
        self.parts = parts

    async def events(self):
        for text in self.parts:
            yield {"run_id": "test", "type": "output", "text": text}
        yield {"run_id": "test", "type": "finished", "result": await self.wait()}

    async def wait(self):
        return {"status": "succeeded", "text": "你好 Agent", "usage": {"output_tokens": 3}}


def test_stream(capsys):
    handle = Replay(["你", "好", " ", "Agent"])
    asyncio.run(display_events(handle, "deepseek", False))
    assert capsys.readouterr().out == "你好 Agent\nsucceeded · 输出 3 tokens\n"


def test_final_only(capsys):
    asyncio.run(display_events(Replay([]), "deepseek", False))
    assert capsys.readouterr().out.count("你好 Agent") == 1


def test_verbose(capsys):
    asyncio.run(display_events(Replay(["你好 Agent"]), "deepseek", True))
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [e["type"] for e in events] == ["output", "finished"]
    assert all(e["run_id"] == "test" for e in events)
