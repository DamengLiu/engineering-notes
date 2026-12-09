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

app = FastAPI(title="SuperAgent API")
logger = logging.getLogger("superagent.request")
logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
logger.propagate = False
if not logger.handlers:
    logger.addHandler(logging.StreamHandler(sys.stdout))

def response(request, code, message, data, status=200):
    return JSONResponse(status_code=status, content={"code": code, "message": message, "data": data, "request_id": request.state.request_id})

@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = str(uuid4())
    start = time.perf_counter()
    try:
        result = await call_next(request)
    except Exception as exc:
        logger.error(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "level": "ERROR", "service": "superagent-api", "error_type": type(exc).__name__, "request_id": request.state.request_id}))
        result = response(request, "INTERNAL_ERROR", "Internal server error", None, 500)
    result.headers["X-Request-ID"] = request.state.request_id
    logger.info(json.dumps({"timestamp": datetime.now(timezone.utc).isoformat(), "level": "INFO", "service": "superagent-api", "method": request.method, "path": request.url.path, "status_code": result.status_code, "duration_ms": round((time.perf_counter()-start)*1000, 2), "request_id": request.state.request_id}))
    return result

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return response(request, "VALIDATION_ERROR", "Invalid request", None, 422)

@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    code = "NOT_FOUND" if exc.status_code == 404 else "HTTP_ERROR"
    return response(request, code, "Not found" if exc.status_code == 404 else "Request failed", None, exc.status_code)

@app.get("/api/v1/health/live")
def live(request: Request):
    return response(request, "OK", "success", {"status": "alive"})

@app.get("/api/v1/health/ready")
def ready(request: Request):
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return response(request, "DEPENDENCY_UNAVAILABLE", "Database unavailable", {"status": "not_ready", "database": "down"}, 503)
    return response(request, "OK", "success", {"status": "ready", "database": "up"})
