import argparse
import asyncio
import json
import logging
import os

from .workspace import temporary_workspace
from . import AGENTS, ENVIRONMENTS, Config, Request, Runtime


# 第 06 讲阅读起点：先用默认的 mock + local 跑一遍。
# 跟代码时先看这里的 submit → events → wait，再到 __init__.py 看 Handle.run。
async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", choices=ENVIRONMENTS)
    parser.add_argument("--scenario", default="success")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    cfg = Config(**({"runtime_env": args.env} if args.env else {}))
    root = cfg.runtime_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("workspace root unavailable")
    runtime = Runtime(cfg)
    with temporary_workspace(root, docker=cfg.runtime_env == "docker") as directory:
        # 这里模拟未来 Chat 服务提交的请求。临时目录仅供本次演示使用，退出 with 时自动清理。
        req = Request("分析会员提醒规则", directory, scenario=args.scenario)
        agent = AGENTS[cfg.runtime_agent]()
        plugin = ENVIRONMENTS[cfg.runtime_env]
        print(dict(registered=list(ENVIRONMENTS), agents=list(AGENTS), selected=cfg.runtime_env,
                   windows_single_mock_only=(os.name == "nt" and cfg.runtime_env == "local"),
                   external=plugin.external, container=plugin.isolated, operations=plugin.operations,
                   capabilities=agent.capabilities, claude_configured=bool(cfg.runtime_claude)))
        if args.check:
            await plugin(cfg, req.workspace, agent.command(req, cfg)).check()
            print("Selected configuration and dependencies OK. Login and model access untested.")
            return
        if cfg.runtime_agent != "mock":
            raise ValueError("demo accepts mock only")
        try:
            # 提交成功先拿到运行 ID，进程真正启动后才会收到 started。
            handle = await runtime.submit(req)
            print(handle.id)
            # 每次循环只取一条事件。下一条还没到时，当前协程让出执行机会，后台任务继续读 CLI。
            async for event in handle.events():
                print(json.dumps(event, ensure_ascii=False))
            # 这里为了演示先打印过程再检查结果。只关心成败的调用方也可以直接 await handle.wait()。
            if (await handle.wait())["status"] != "succeeded":
                raise SystemExit(1)
        finally:
            print("Unconfirmed:", await runtime.close())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(main())
