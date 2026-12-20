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


async def display_events(handle, agent: str, verbose: bool):
    """第 06 讲：把 Runtime 事件流显示在终端，返回完整的运行结果。

    普通模式把文本增量接成连续正文，--verbose 则逐条打印原始事件。
    拼接只发生在终端显示时。第 07 讲聊天接口独立消费事件，不经过这里。
    """
    wrote_text = False
    fragments = agent in ("deepseek", "claude")
    async for event in handle.events():
        if verbose:
            print(json.dumps(event, ensure_ascii=False), flush=True)
        elif event["type"] == "output":
            # Claude Code 按文本增量返回，空格和换行也是正文的一部分，不能逐片 strip。
            if event.get("truncated"):
                print("\n[展示输出已截断]")
            else:
                print(event["text"], end="" if fragments else "\n", flush=True)
            wrote_text = True

    # finished 已经结束了事件流。wait() 取回同一次运行的结果，不会再次调用模型。
    # 正文已随 output 显示时，只补状态和用量，避免再打印一遍完整回答。
    result = await handle.wait()
    if not verbose:
        if wrote_text and fragments:
            print()
        elif not wrote_text and result.get("text"):
            # 有些 CLI 只提供最终结果，没有中间文本。
            print(result["text"])
        summary = [result["status"]]
        if result.get("error"):
            summary.append(result["error"])
        usage = result.get("usage") or {}
        for key, label in (("input_tokens", "输入"), ("output_tokens", "输出")):
            if usage.get(key) is not None:
                summary.append(f"{label} {usage[key]} tokens")
        print(" · ".join(summary))
    return result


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
    parser.add_argument("--verbose", action="store_true", help="显示配置、运行 ID 和原始 JSON 事件")
    args = parser.parse_args()
    # 仅调整命令行入口的运行摘要，避免日志与正文交错。
    logging.getLogger("superagent.runtime").disabled = not args.verbose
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
        if args.check or args.verbose:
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
            print(
                handle.id if args.verbose else f"[{cfg.runtime_agent} · {cfg.runtime_env}] 执行中…",
                flush=True,
            )
            result = await display_events(handle, cfg.runtime_agent, args.verbose)
            if result["status"] != "succeeded":
                if not args.verbose:
                    print("运行 ID:", handle.id)
                raise SystemExit(1)
        finally:
            # 即使上面抛出 SystemExit 也会执行 finally。空字典表示没有待确认清理的资源。
            remaining = await runtime.close()
            if remaining or args.verbose:
                print("Unconfirmed:", remaining)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
