"""运行时的命令行入口。可加 --scenario fail 观察进程异常退出时的事件和结果。"""

import argparse
import asyncio
import json
import logging

from . import AGENTS, ENVIRONMENTS, Config, Request, Runtime
from .protocol import Command
from .workspace import temporary_workspace


async def check_codex_login(cfg, workspace, executable):
    """通过同一个 Local 环境查询登录状态，不打印 CLI 原文，不向模型提交任务。"""
    cmd = Command((executable, "login", "status"), b"", False)
    env = ENVIRONMENTS["local"](cfg, workspace, cmd)
    await env.check()
    try:
        await env.start()
        try:
            await asyncio.wait_for(env.proc.communicate(b""), 10)
        except TimeoutError:
            raise SystemExit("Codex 登录检查超时，请在终端检查 codex login status。") from None
        if env.proc.returncode:
            raise SystemExit(
                "无法确认 Codex 登录状态，请运行 codex login status，按需执行 codex login。"
            )
    finally:
        if env.proc:
            if env.proc.returncode is None:
                await env.stop(True)
            await asyncio.wait_for(env.cleanup(), cfg.runtime_force)


# 第 06 讲阅读起点：先用默认的 mock + local 跑一遍。
# 跟代码时先看这里的 submit → events → wait，再到 __init__.py 看 Handle.run。
async def main():
    """在一次性工作区中演示提交、订阅和等待。传入 --check 时仅检查所选配置与依赖。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", choices=ENVIRONMENTS)
    parser.add_argument("--scenario", default="success")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--agent", choices=AGENTS)
    parser.add_argument("--goal", help="本次工作目标，非 Mock 执行需显式提供")
    parser.add_argument("--model", help="覆盖本次 CLI 的默认模型")
    args = parser.parse_args()
    cfg = Config(**({"runtime_env": args.env} if args.env else {}))
    if args.agent:
        cfg.runtime_agent = args.agent
    # 保留默认 Mock 演示。单靠环境变量不能意外触发真实请求。
    if (
        not args.check
        and cfg.runtime_agent != "mock"
        and (not args.agent or not args.goal or not args.goal.strip())
    ):
        parser.error("real CLI requires explicit --agent and --goal")
    root = cfg.runtime_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("workspace root unavailable")
    runtime = Runtime(cfg)
    with temporary_workspace(root, docker=cfg.runtime_env == "docker") as directory:
        # 这里模拟未来 Chat 服务提交的请求。临时目录仅供本次演示使用，退出 with 时自动清理。
        req = Request(
            args.goal or "分析会员提醒规则", directory, scenario=args.scenario, model_id=args.model
        )
        agent = AGENTS[cfg.runtime_agent]()
        plugin = ENVIRONMENTS[cfg.runtime_env]
        print(
            dict(
                registered=list(ENVIRONMENTS),
                agents=list(AGENTS),
                selected=cfg.runtime_env,
                agent=cfg.runtime_agent,
                external=plugin.external,
                container=plugin.isolated,
                operations=tuple(
                    op for op in plugin.operations if op != "resume" or op in agent.capabilities
                ),
                capabilities=agent.capabilities,
            )
        )
        if args.check:
            cmd = agent.command(req, cfg)
            if cfg.runtime_agent == "codex":
                await check_codex_login(cfg, req.workspace, cmd.argv[0])
                print("Codex 登录检查通过。尚未验证网络连通性或模型权限。")
            else:
                await plugin(cfg, req.workspace, cmd).check()
                print(
                    "Selected configuration and dependencies OK. Login and model access untested."
                )
            return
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
            # 即使上面抛出 SystemExit 也会执行 finally。空字典表示没有待确认清理的资源。
            print("Unconfirmed:", await runtime.close())


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
