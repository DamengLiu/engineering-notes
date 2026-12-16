import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from . import AGENTS, ENVIRONMENTS, Config, Request, Runtime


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
    with TemporaryDirectory(dir=root) as directory:
        req = Request("分析会员提醒规则", Path(directory), scenario=args.scenario)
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
            async for event in handle.events():
                print(json.dumps(event, ensure_ascii=False))
            if (await handle.wait())["status"] != "succeeded":
                raise SystemExit(1)
        finally:
            print("Unconfirmed:", await runtime.close())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(main())
