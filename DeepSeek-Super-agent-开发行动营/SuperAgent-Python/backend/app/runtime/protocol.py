"""适配器负责翻译两次：提交时把 Request 转成 Command，执行时将 CLI 的每行 JSON 解析为文本或结果。"""

import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from pydantic import PositiveFloat, PositiveInt

from app.core.config import ROOT, Settings


# 沿用第 05 讲的 .env 加载规则，只在创建运行时的时候校验这些扩展配置。
class Config(Settings):
    """从项目配置读取插件选择、超时和输出预算。PositiveInt 等字段在创建配置时检查取值。"""

    model_config = {"allow_inf_nan": False, "validate_assignment": True}
    runtime_agent: str = "mock"
    runtime_env: str = "local"
    runtime_root: Path = ROOT / "workspaces"
    runtime_timeout: PositiveFloat = 120
    runtime_grace: PositiveFloat = 5
    runtime_force: PositiveFloat = 5
    runtime_buffer: PositiveInt = 1024**2
    runtime_display: PositiveInt = 65536
    runtime_record: PositiveInt = 4 * 1024**2
    runtime_image: str = "superagent-mock:06"
    runtime_claude: str = ""


@dataclass(frozen=True)
class Request:
    """一次运行的输入。frozen=True 限制创建后重新赋值，避免不同步骤悄悄改写同一个请求。"""

    # Request 描述上层想做的事。可执行文件和环境由服务端配置选择，调用方只提交目标等业务信息。
    goal: str
    workspace: Path
    session: str | None = None
    model_id: str | None = None
    context_materials: tuple[str, ...] = ()
    scenario: str = "success"
    request_id: str | None = None


@dataclass(frozen=True)
# 适配器构造启动参数，执行环境负责创建进程。目标经 stdin 传入，避免出现在命令行中。
class Command:
    """启动说明。argv 是程序及参数，stdin 是要写入管道的字节，control_pipe 表示是否保留输入通道。"""

    argv: tuple[str, ...]
    stdin: bytes
    control_pipe: bool


class Protocol:
    """每次运行使用独立的解析器，在多条记录之间保存会话、结果和累计用量。"""

    session = result = usage = None
    error = False

    # 输入是从 stdout 拼好的一行 JSON。以 Mock 为例，init 保存会话，text 返回要展示的文字，
    # result 留给 Handle.run 判断成败。后者还要等进程退出，才能产生运行层的 finished。
    def parse(self, raw):
        """解析一条完整记录。返回 None 时无需展示文本，但会话或结果可能已经更新。"""
        event = json.loads(raw.decode("utf8"))
        kind = event["type"]
        if kind == "result":
            if self.result is not None or not isinstance(event["is_error"], bool):
                raise ValueError
            self.error = event["is_error"]
            self.result = event.get("result", "") if self.error else event["result"]
            if not isinstance(self.result, str):
                raise ValueError
            # 最终用量取 result 的累计值。中间事件可能重复报告同一批 Token，不能再次相加。
            usage = event.get("usage") or {}
            cost = event.get("total_cost_usd")
            if usage or cost is not None:
                self.usage = {
                    key: usage.get(key)
                    for key in (
                        "input_tokens",
                        "output_tokens",
                        "cache_read_input_tokens",
                        "cache_creation_input_tokens",
                    )
                }
                for value in [*self.usage.values(), cost]:
                    if value is not None and (type(value) not in (float, int) or value < 0):
                        raise ValueError
                self.usage.update(
                    source=self.source, total_cost_usd=cost, cumulative=True, unit="tokens/USD"
                )
        elif (kind == "init" and self.source == "test") or (
            kind == "system" and event.get("subtype") == "init"
        ):
            self.session = event.get("session_id")
            if self.session is not None and not isinstance(self.session, str):
                raise ValueError
        elif kind == "text" and self.source == "test":
            return event["text"]
        elif kind == "stream_event" and self.source != "test":
            # 只展示文本增量，避免后续 assistant 完整消息把同一段文字再显示一遍。
            delta = event["event"].get("delta", {})
            if delta.get("type") == "text_delta":
                return delta["text"]
        else:
            logging.getLogger(__name__).debug(
                "ignored event type=%s", kind if kind in ("assistant", "system") else "other"
            )


class Mock(Protocol):
    """构造离线测试命令。用固定场景复现成功、异常退出、超时和大量输出。"""

    source = "test"
    capabilities = ("resume", "usage")

    def command(self, req: Request, cfg: Config) -> Command:
        """按执行环境选择解释器，将目标、场景和会话编码成 mock.py 读取的首行 JSON。"""
        if req.scenario not in ("success", "fail", "stderr", "slow", "stubborn", "flood"):
            raise ValueError("unknown mock scenario")
        # Local 复用当前虚拟环境的解释器。容器看不到宿主机路径，因此 Docker 分支改用镜像内的路径。
        argv = (sys.executable, "-I", str(Path(__file__).with_name("mock.py")))
        if cfg.runtime_env == "docker":
            argv = ("/usr/local/bin/python", "-I", "/opt/mock.py")
        data = dict(goal=req.goal, scenario=req.scenario, session=req.session)
        return Command(argv, json.dumps(data).encode() + b"\n", True)


class Claude(Protocol):
    """将运行请求转换成 Claude CLI 参数，复用逐行解析逻辑。"""

    source = "claude.result"
    capabilities = ("model", "resume", "usage")

    def command(self, req: Request, cfg: Config) -> Command:
        """构造非交互调用，将目标通过标准输入传入；返回命令时尚未启动进程。"""
        if not cfg.runtime_claude or cfg.runtime_env != "local" or req.scenario != "success":
            raise ValueError("Claude requires explicit local configuration")
        # -p 让 CLI 非交互执行。stream-json 便于逐行解析，partial messages 用于接收增量片段。
        args = [
            cfg.runtime_claude,
            "-p",
            "--verbose",
            "--output-format",
            "stream-json",
            "--include-partial-messages",
            "--tools",
            "",
        ]
        if req.session is not None:
            args.extend(["--resume", str(UUID(req.session))])
        if req.model_id is not None:
            if not req.model_id.strip() or req.model_id.startswith("-"):
                raise ValueError("invalid model")
            args.extend(["--model", req.model_id])
        return Command(tuple(args), req.goal.encode(), False)


AGENTS = {"mock": Mock, "claude": Claude}
