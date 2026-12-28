"""模拟外部命令行程序。它从 stdin 读取请求，向 stdout 写协议记录，向 stderr 写诊断信息。"""

import json
import sys
import time
import uuid
from pathlib import Path

sys.stdout.reconfigure(encoding="utf8", line_buffering=True)
# 首行是完整请求。慢任务保留输入管道，便于 Windows 通过关闭管道通知它退出。
req = json.loads(sys.stdin.readline())
mode = req["scenario"]


# 这里运行在独立的 Python 子进程中。print 每次写一行 JSON，父进程的 Handle.drain 负责读回这些行。
def emit(kind, **data):
    """把事件类型和附加字段合成一行 JSON。行缓冲让父进程在程序退出前就能读到这条记录。"""
    print(json.dumps(dict(type=kind, **data), ensure_ascii=False))


emit("init", session_id=req["session"] or "test-" + uuid.uuid4().hex)
emit("text", text="恢复测试会话" if req["session"] else "开始测试")
if mode == "slow":
    sys.stdin.read()  # EOF 请求正常停止
    sys.exit()
# 故意不读输入，便于测试关闭管道后仍不退出的情形。
if mode == "stubborn":
    time.sleep(60)
if mode == "stderr":
    print("mock diagnostic", file=sys.stderr)
# 同时往两条管道写入大量数据，用来检查调用方不读事件时，运行层能否继续排空管道。
if mode == "flood":
    for i in range(512):
        emit("text", text=str(i) + "x" * 4096)
        print(str(i) + "y" * 4096, file=sys.stderr)
# 只有任务请求才生成示范交付物。聊天和第六讲命令行不会写入这些文件。
if req.get("task_delivery") and mode == "success":
    folder = Path("results")
    folder.mkdir()
    if Path("member.py").is_file():
        code = Path("member.py").read_text("utf8").replace("> 100", ">= 100")
        (folder / "member.py").write_text(code, "utf8")
        (folder / "changes.md").write_text("Mock 示例：100 分也满足会员门槛。", "utf8")
        # 用固定输入核对生成文本，不执行模板中的任意代码。
        matched = "return points >= 100" in code
        (folder / "test.md").write_text(
            f"静态检查门槛表达式匹配：{matched}。未执行单元测试。", "utf8"
        )
    elif Path("sources.md").is_file():
        sources = Path("sources.md").read_text("utf8")
        (folder / "draft.md").write_text(
            "# Mock 开放日草稿\n每周三开放 [S01]，请提前一天预约 [S02]。", "utf8"
        )
        (folder / "sources.md").write_text(sources, "utf8")
    else:
        (folder / "result.md").write_text("Mock 示例交付", "utf8")
emit("text", text=req["goal"])
emit(
    "result",
    result="Mock: " + req["goal"],
    is_error=False,
    usage={"input_tokens": 3, "output_tokens": 2},
)
# 故意让 fail 场景在输出正常结果后返回非零退出码，用来检查运行层是否也验证了进程状态。
sys.exit(7 if mode == "fail" else 0)
