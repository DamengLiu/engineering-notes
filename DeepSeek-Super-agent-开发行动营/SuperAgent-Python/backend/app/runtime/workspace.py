"""Disposable workspaces used by the runtime demo and Docker contract test."""

import csv
import os
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


def _allow_desktop_user(path: Path) -> None:
    # 提权时临时目录的 OWNER RIGHTS 可能属于 Administrators。Docker Desktop
    # 使用同一账号的普通令牌，需要用户 SID 的显式权限。只操作刚创建的空目录。
    system = Path(os.environ["SystemRoot"]) / "System32"
    identity = subprocess.check_output(
        [system / "whoami.exe", "/user", "/fo", "csv", "/nh"]
    ).decode("ascii", errors="replace")
    sid = next(csv.reader(identity.splitlines()))[-1]
    if not sid.startswith("S-1-"):
        raise RuntimeError("Cannot identify Docker workspace user")
    subprocess.run(
        [system / "icacls.exe", path, "/grant", f"*{sid}:(OI)(CI)M", "/Q"],
        check=True,
        stdout=subprocess.DEVNULL,
    )


@contextmanager
def temporary_workspace(root: Path | None = None, *, docker: bool) -> Iterator[Path]:
    """进入 with 时创建一次性目录，退出时由 TemporaryDirectory 清理。运行任务应在退出前收尾。"""
    with TemporaryDirectory(dir=root) as directory:
        path = Path(directory)
        if docker and os.name == "nt":
            _allow_desktop_user(path)
        # 把路径交给 with ... as 后的变量。调用方退出代码块时，生成器恢复执行并离开外层 with。
        yield path
