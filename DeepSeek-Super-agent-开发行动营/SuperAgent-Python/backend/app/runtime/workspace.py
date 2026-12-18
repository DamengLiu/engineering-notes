"""Disposable workspaces used by the runtime demo and Docker contract test."""
import csv
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory


def _allow_desktop_user(path: Path):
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
        check=True, stdout=subprocess.DEVNULL,
    )


@contextmanager
def temporary_workspace(root=None, *, docker: bool):
    with TemporaryDirectory(dir=root) as directory:
        path = Path(directory)
        if docker and os.name == "nt":
            _allow_desktop_user(path)
        yield path
