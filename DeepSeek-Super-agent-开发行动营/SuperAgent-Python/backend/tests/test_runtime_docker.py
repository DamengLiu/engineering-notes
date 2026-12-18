"""Requires an existing local image. Never pull or build during tests."""

import asyncio
import json
import os
from pathlib import Path

import pytest

from app.runtime import Config, Request, Runtime
from app.runtime.environments import docker
from app.runtime.workspace import temporary_workspace


def test_docker():
    """让测试和命令行演示使用相同的临时目录权限策略，退出时仅清理本次工作区。"""
    with temporary_workspace(docker=True) as path:
        asyncio.run(exercise(path))


async def exercise(path: Path):
    """先检查引擎和预构建镜像，再逐个运行四种场景。依赖缺失时跳过，不能据此判断容器行为。"""
    cfg = Config(runtime_env="docker", runtime_agent="mock", runtime_root=path)
    try:
        await docker("version", "--format", "{{.Server.Version}}")
        await docker("image", "inspect", "--format", "{{.Id}}", cfg.runtime_image)
    except (OSError, RuntimeError, TimeoutError):
        pytest.skip("Docker Engine or prebuilt mock image unavailable")
    rt = Runtime(cfg)
    # 容器内读取宿主机创建的标记文件，确认挂载的是本次测试目录。
    (path / "marker").write_text("ok")
    if os.name == "posix":
        path.chmod(0o755)
    try:
        for mode, status in [
            ("success", "succeeded"),
            ("fail", "failed"),
            ("slow", "cancelled"),
            ("slow", "timed_out"),
        ]:
            cfg.runtime_timeout = 5 if status == "timed_out" else 30
            h = await rt.submit(Request("docker", path, scenario=mode))
            events = []
            async for e in h.events():
                events.append(e["type"])
                # 利用慢任务还活着的时间检查挂载和隔离参数。等取消后容器可能已被移除，就无法检查了。
                if e["type"] == "started" and status == "cancelled":
                    cid = h.env.resource
                    info = json.loads(await docker("inspect", cid))[0]
                    assert info["Config"]["WorkingDir"] == "/workspace"
                    assert info["Config"]["Entrypoint"][0] == "/usr/local/bin/python"
                    assert info["HostConfig"]["NetworkMode"] == "none"
                    assert not info["HostConfig"]["Privileged"]
                    assert info["Config"]["User"] == "65534:65534"
                    assert await docker("exec", cid, "cat", "/workspace/marker") == "ok"
                    h.cancel()
            result = await h.wait()
            assert result["status"] == status, result
            assert events.count("finished") == 1 and events[0] == "started"
            if mode == "success":
                assert "output" in events and result["text"] == "Mock: docker"
            assert not await docker("ps", "-aq", "--filter", "id=" + h.env.resource)
    finally:
        assert not await rt.close()
