"""浏览器验收专用。独立 SQLite 和 Mock，不连接开发库或真实模型。"""

import tempfile
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine

from app import chat, chat_store, main
from app.db.database import Base

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="task-ui-") as folder:
        root = Path(folder)
        chat_store.cfg = chat_store.Config(_env_file=None, runtime_root=root / "work")
        main.engine = chat_store.engine = create_engine("sqlite:///" + str(root / "test.db"))
        chat.runtime = chat.Runtime(chat_store.cfg)
        Base.metadata.create_all(main.engine)
        main.app.mount("/", StaticFiles(directory="../frontend/dist", html=True))
        try:
            uvicorn.run(main.app, host="127.0.0.1", port=18741, log_level="warning")
        finally:
            main.engine.dispose()
