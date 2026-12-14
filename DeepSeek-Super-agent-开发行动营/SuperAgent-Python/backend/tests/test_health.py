from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from app.main import app

# TestClient 在测试进程内把请求交给 FastAPI，路由和中间件都会执行，无需启动 Uvicorn。
client = TestClient(app)

def test_live_and_request_id():
    result = client.get("/api/v1/health/live", headers={"X-Request-ID": "untrusted"})
    assert result.status_code == 200
    assert result.json()["data"] == {"status": "alive"}
    assert result.json()["request_id"] == result.headers["X-Request-ID"] != "untrusted"

def test_ready():
    # 在路由使用连接的地方临时替换 connect，退出 with 后自动恢复。真实连通性另用 curl 验证。
    with patch("app.main.engine.connect"):
        result = client.get("/api/v1/health/ready")
    assert result.status_code == 200
    assert result.json()["data"]["database"] == "up"

def test_database_down_does_not_affect_liveness():
    # side_effect 让每次连接都抛出异常。把 secret 写入异常，便于断言响应没有泄露原文。
    with patch("app.main.engine.connect", side_effect=OperationalError("secret", {}, Exception("secret"))):
        result = client.get("/api/v1/health/ready")
        assert client.get("/api/v1/health/live").status_code == 200
    assert result.status_code == 503
    assert result.json()["code"] == "DEPENDENCY_UNAVAILABLE"
    assert "secret" not in result.text
    assert result.headers["X-Request-ID"] == result.json()["request_id"]

def test_not_found():
    result = client.get("/api/v1/missing")
    assert result.status_code == 404
    assert result.json()["code"] == "NOT_FOUND"
    assert result.headers["X-Request-ID"] == result.json()["request_id"]


def test_validation_and_internal_errors():
    @app.get("/api/test/validation")
    def requires_number(number: int):
        return number
    @app.get("/api/test/error")
    def crashes():
        raise RuntimeError("sensitive detail")
    validation = client.get("/api/test/validation?number=bad")
    assert validation.status_code == 422
    assert validation.json()["code"] == "VALIDATION_ERROR"
    failure = client.get("/api/test/error")
    assert failure.status_code == 500
    assert failure.json()["code"] == "INTERNAL_ERROR"
    assert "sensitive detail" not in failure.text
    assert failure.json()["request_id"] == failure.headers["X-Request-ID"]
