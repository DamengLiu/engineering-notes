"""pytest 在收集用例时自动加载本文件，测试模块不需要手动导入。"""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    """在临时目录工厂初始化前设置独立目录。保留调用方显式指定的路径，测试结束后清理自建目录。"""
    # Windows 上不同权限的终端可能无法访问彼此创建的 pytest-current 链接。
    if os.name == "nt" and not config.option.basetemp and not os.getenv("PYTEST_DEBUG_TEMPROOT"):
        root = TemporaryDirectory(prefix="superagent-test-")
        config.add_cleanup(root.cleanup)
        config.option.basetemp = str(Path(root.name) / "run")
