import json
import sys
import time
import uuid

sys.stdout.reconfigure(encoding="utf8", line_buffering=True)
# 首行是完整请求。慢任务保留输入管道，便于 Windows 通过关闭管道通知它退出。
req = json.loads(sys.stdin.readline())
mode = req["scenario"]


def emit(kind, **data):
    print(json.dumps(dict(type=kind, **data), ensure_ascii=False))


emit("init", session_id=req["session"] or "test-" + uuid.uuid4().hex)
emit("text", text="恢复测试会话" if req["session"] else "开始测试")
if mode == "slow":
    sys.stdin.read()  # EOF 请求正常停止
    sys.exit()
if mode == "stubborn":
    time.sleep(60)
if mode == "stderr":
    print("mock diagnostic", file=sys.stderr)
if mode == "flood":
    for i in range(512):
        emit("text", text=str(i) + "x" * 4096)
        print(str(i) + "y" * 4096, file=sys.stderr)
emit("text", text=req["goal"])
emit("result", result="Mock: " + req["goal"], is_error=False,
     usage={"input_tokens": 3, "output_tokens": 2})
sys.exit(7 if mode == "fail" else 0)
