# SuperAgent Python

第 05 课基础工程：工作台外壳、FastAPI 和 MySQL 服务状态检查。聊天、Agent、任务和账号尚未实现。

## 环境

Python 3.12、uv、Node.js 22、npm、Docker 和 Docker Compose。以下命令在 PowerShell 中从项目根目录执行。复制配置：

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

示例密码仅用于本机开发，不要提交 `.env`。MySQL 的初始化配置只在新数据卷首次创建时生效。

## 第 05 课本机实操与验收

打开三个 PowerShell 窗口，都从包含 `docker-compose.yml` 的 `SuperAgent-Python` 目录开始。前两个窗口保持运行，第三个窗口用来发请求。

### 窗口 1 · 启动 MySQL、迁移并运行后端

```powershell
# 先启动 Docker Desktop，等引擎就绪
docker compose up -d --wait mysql
docker compose ps mysql
cd backend
uv sync --locked
uv run alembic upgrade head
uv run alembic current  # 第 05 课应显示 0001 (head)
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

确认 MySQL 显示 `healthy`，迁移版本为 `0001 (head)`，最后看到 Uvicorn 监听 8000。任一步报错先停在该步排查。

### 窗口 2 · 启动前端

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

打开 Vite 显示的地址。切换任务、工作成果和管理，检查空状态或后续实现提示。回到工作台，按 F12 打开网络面板，点击“重试”，确认出现 `GET /api/v1/health/ready`，页面显示“可用”。

### 窗口 3 · 验证请求经过前端代理到达后端

将 5173 换成窗口 2 实际显示的端口。若请求失败，将端口换成 8000 直连后端。直连成功时优先检查 Vite 地址和代理配置。

```powershell
$base = 'http://127.0.0.1:5173/api/v1/health'
curl.exe -i "$base/live"
curl.exe -i "$base/ready"
```

任选一次请求，对照响应头 `X-Request-ID`、响应体 `request_id` 和窗口 1 同一条日志的 `request_id`，三者应一致。再次请求应产生新的标识。

### 窗口 3 · 验证断库与恢复

仅在独立测试库执行。保持前后端运行，每组命令后点击工作台“重试”。即使断库结果不符合预期，也要执行恢复命令。

```powershell
docker compose stop mysql
curl.exe -i "$base/live"
curl.exe -i "$base/ready"
```

```powershell
docker compose up -d --wait mysql
curl.exe -i "$base/live"
curl.exe -i "$base/ready"
```

| MySQL | live（进程存活） | ready（可查询数据库） | 工作台 |
| --- | --- | --- | --- |
| 正常 | 200 alive | 200 ready / up | 可用 |
| 停止 | 200 alive | 503 not_ready / down | 不可用 |
| 恢复 | 200 alive | 200 ready / up | 可用 |

断库时还应看到业务码 `DEPENDENCY_UNAVAILABLE`，响应和日志中不应出现密码、连接串或异常堆栈。

结束时在前后端窗口分别按 Ctrl+C，在根目录执行 `docker compose stop mysql`。

## Compose 部署

从项目根目录执行，先等待 mysql 显示 healthy，再运行迁移：

```powershell
docker compose up -d --wait mysql
docker compose run --rm backend alembic upgrade head
docker compose up -d backend frontend
```

打开 http://localhost:8080。查看日志：`docker compose logs -f backend`；停止容器：`docker compose down`。该命令保留数据库卷。不要把 `docker compose down -v` 当作重启步骤，它会删除数据库数据。

## 单元测试与前端构建

在项目根目录执行，预期看到 5 项测试通过，且前端成功生成 `dist`。

```powershell
cd backend
uv run pytest
cd ../frontend
npm ci
npm run build
```

pytest 使用模拟连接。ready 只检查连接和查询，迁移状态需另用 `alembic current` 检查。

如果端口 3307 已被占用，修改 Compose 的本机端口映射和 `.env` 中 `DB_PORT`，不要停止其他服务。如果数据库配置变更后仍使用旧卷，请检查首次初始化时的配置；普通重启不会重建数据库用户。
