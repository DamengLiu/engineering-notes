import json
import logging
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException
from app.core.config import settings
from app.db.database import engine

# uvicorn app.main:app 会导入 app/main.py，取出下面的 app 对象。
# 导入时执行装饰器注册路由，收到匹配的请求时才调用对应函数。
app = FastAPI(title="SuperAgent API")
logger = logging.getLogger("superagent.request")
logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
# 本日志器直接写到标准输出，避免父日志器再输出一遍。
logger.propagate = False
if not logger.handlers:
    logger.addHandler(logging.StreamHandler(sys.stdout))

# status 是 HTTP 状态码（如 503），code 是前端可识别的业务码（如 DEPENDENCY_UNAVAILABLE）。
def response(request, code, message, data, status=200):
    return JSONResponse(status_code=status, content={"code": code, "message": message, "data": data, "request_id": request.state.request_id})

@app.middleware("http")
async def request_context(request: Request, call_next):
    # request.state 只属于本次请求。并发请求各自保存自己的标识，方便从响应查到日志。
    request.state.request_id = str(uuid4())
    start = time.perf_counter()
    try:
        # 把请求交给后续处理逻辑。等待期间事件循环可处理其他请求，拿到响应后再补响应头和日志。
        result = await call_next(request)
    except Exception as exc:
        # 兜底处理未捕获的异常。异常原文可能含连接信息，日志只记异常类型和请求标识等信息。
        logger.error(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "level": "ERROR", "service": "superagent-api", "error_type": type(exc).__name__, "request_id": request.state.request_id}))
        result = response(request, "INTERNAL_ERROR", "Internal server error", None, 500)
    result.headers["X-Request-ID"] = request.state.request_id
    logger.info(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "level": "INFO", "service": "superagent-api", "method": request.method, "path": request.url.path, "status_code": result.status_code, "duration_ms": round((time.perf_counter()-start)*1000, 2), "request_id": request.state.request_id}))
    return result

# 例如接口要求整数却收到字符串，FastAPI 在调用路由函数前就会校验失败。
@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return response(request, "VALIDATION_ERROR", "Invalid request", None, 422)

@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
    return response(request, code, "Not found" if exc.status_code == 404 else "Request failed", None, exc.status_code)

# live 只验证应用能应答。即使 MySQL 停了，进程仍可正常处理这个请求。
@app.get("/api/v1/health/live")
def live(request: Request):
    return response(request, "OK", "success", {"status": "alive"})

# PyMySQL 的查询会阻塞当前线程。这里用普通 def，FastAPI 会在线程池中执行这个路由。
@app.get("/api/v1/health/ready")
def ready(request: Request):
    try:
        # with 从连接池借出连接，离开代码块时自动归还，即使查询抛出异常也会清理。
        with engine.connect() as connection:
            # SELECT 1 无需访问业务表。查询成功仍需另用 alembic current 确认迁移版本。
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return response(request, "DEPENDENCY_UNAVAILABLE", "Database unavailable", {"status": "not_ready", "database": "down"}, 503)
    return response(request, "OK", "success", {"status": "ready", "database": "up"})
