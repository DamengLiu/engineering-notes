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
    with temporary_workspace(docker=True) as path:
        asyncio.run(exercise(path))


async def exercise(path: Path):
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
        for mode, status in [("success", "succeeded"), ("fail", "failed"),
                             ("slow", "cancelled"), ("slow", "timed_out")]:
            cfg.runtime_timeout = 5 if status == "timed_out" else 30
            h = await rt.submit(Request("docker", path, scenario=mode))
            events = []
            async for e in h.events():
                events.append(e["type"])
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
