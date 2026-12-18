import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    # Windows 上不同权限的终端可能无法访问彼此创建的 pytest-current 链接。
    if os.name == "nt" and not config.option.basetemp and not os.getenv("PYTEST_DEBUG_TEMPROOT"):
        root = TemporaryDirectory(prefix="superagent-test-")
        config.add_cleanup(root.cleanup)
        config.option.basetemp = str(Path(root.name) / "run")
