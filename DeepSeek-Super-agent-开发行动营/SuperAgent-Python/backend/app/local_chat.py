"""本机真实对话入口。只对回环地址开放，复用已构建的前端和现有 MySQL。"""

import os
from pathlib import Path

import uvicorn
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware


def main() -> None:
    """在加载 FastAPI 前固定本机配置，与 Compose 的教学身份分开。"""
    os.environ.update(
        RUNTIME_AGENT="mock",
        RUNTIME_ENV="local",
        CHAT_OWNER="local-web-8090",
        CHAT_LOCAL_CHOICES="true",
    )
    from app.main import app

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def same_origin(request: Request, call_next):
        # 外部页面不能借浏览器发起付费请求。
        if request.method == "POST" and (
            request.headers.get("origin") not in ("http://127.0.0.1:8090", "http://localhost:8090")
            or request.headers.get("content-type", "").split(";")[0] != "application/json"
        ):
            return JSONResponse({"message": "Local web requests only"}, status_code=403)
        return await call_next(request)

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    app.mount("/", StaticFiles(directory=dist, html=True), name="workbench")
    uvicorn.run(app, host="127.0.0.1", port=8090, access_log=False)


if __name__ == "__main__":
    main()
