"""只允许按模板清单复制输入。产物下载时重新读取，不能只相信登记时的路径。"""

import re
import stat
from pathlib import Path
from uuid import uuid4

from app import chat_store as store
from app.chat_store import now

templates = {
    "member": ("会员功能", "积分门槛示例", "member.py"),
    "article": ("内容资料", "含来源编号的开放日资料", "sources.md"),
}


def check(path: Path, directory=False):
    """逐级拒绝链接、Windows 联接点和非普通文件。"""
    info = path.lstat()
    if (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)
        or not directory
        and info.st_nlink != 1
    ):
        raise ValueError("unsafe file")
    return info


def prepare(workspace: str, template: str | None) -> Path:
    """随机目录必须首次创建。模板只读白名单中的一个文件，避免带入隐藏配置。"""
    root = store.cfg.runtime_root.resolve()
    path = root / workspace
    path.mkdir(parents=True)
    if template:
        base = store.cfg.task_template_root.resolve()
        if template not in templates:
            raise ValueError("invalid template")
        folder = base / template
        check(folder, True)
        file = folder / templates[template][2]
        if check(file).st_size > store.cfg.task_template_bytes:
            raise ValueError("template limit")
        with file.open("rb") as src:
            data = src.read(store.cfg.task_template_bytes + 1)
        if len(data) > store.cfg.task_template_bytes:
            raise ValueError("template limit")
        (path / file.name).write_bytes(data)
    return path


def inspect_file(workspace, name):
    """只接收 results 的直接子文件，下载时再次检查。"""
    if not re.fullmatch(r"[\w-][\w. -]{0,199}", name) or name.endswith((".", " ")):
        raise ValueError("invalid name")
    if not re.fullmatch(r"[a-f0-9]{32}", workspace):
        raise ValueError("invalid workspace")
    path = store.cfg.runtime_root.resolve() / workspace
    check(path, True)
    folder = path / "results"
    check(folder, True)
    file = folder / name
    size = check(file).st_size
    if size > store.cfg.task_file_bytes:
        raise ValueError("file limit")
    return file, size


def collect(workspace):
    """仅登记实际生成且通过检查的文件。"""
    root = store.cfg.runtime_root.resolve() / workspace
    folder = root / "results"
    items = []
    try:
        check(root, True)
        check(folder, True)
        for child in folder.iterdir():
            try:
                file, size = inspect_file(workspace, child.name)
            except (ValueError, OSError):
                continue
            items.append(
                dict(
                    artifact_id=uuid4().hex,
                    name=file.name,
                    type=file.suffix[1:][:64] or "file",
                    path="results/" + file.name,
                    size=size,
                    created_at=now(),
                )
            )
            if len(items) >= store.cfg.task_files:
                break
    except (OSError, ValueError):
        pass
    return items
