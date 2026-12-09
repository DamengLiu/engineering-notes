# SuperAgent Python

第 05 课基础工程：工作台外壳、FastAPI 和 MySQL 服务状态检查。聊天、Agent、任务和账号尚未实现。

## 环境

Python 3.12、uv、Node.js 22、npm、Docker 和 Docker Compose。以下命令在 PowerShell 中从项目根目录执行。复制配置：

```powershell
Copy-Item .env.example .env
```

示例密码仅用于本机开发，不要提交 `.env`。MySQL 的初始化配置只在新数据卷首次创建时生效。

## 本机开发

```powershell
docker compose up -d mysql
docker compose ps  # 等待 mysql healthy
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

另开终端，在项目根目录执行：

```powershell
cd frontend
npm ci
npm run dev
```

打开 Vite 显示的地址；代理保留 `/api/v1/...` 路径。存活与就绪接口分别为 `http://127.0.0.1:8000/api/v1/health/live` 和 `/api/v1/health/ready`。根目录 `.env` 不依赖启动目录；环境变量优先。

## Compose 部署

从项目根目录执行，先等待 mysql 显示 healthy，再运行迁移：

```powershell
docker compose up -d mysql
docker compose ps
docker compose run --rm backend alembic upgrade head
docker compose up -d backend frontend
```

打开 http://localhost:8080。查看日志：`docker compose logs -f backend`；停止容器：`docker compose down`。该命令保留数据库卷。不要把 `docker compose down -v` 当作重启步骤，它会删除数据库数据。

## 验证

```powershell
cd backend
uv run pytest
uv run alembic current
cd ../frontend
npm ci
npm run build
```

在可丢弃的测试环境中，可用 `docker compose stop mysql` 验证 live 仍为 200、ready 为 503，页面显示不可用；用 `docker compose start mysql` 恢复，待健康后点击页面“重试”。不要对含有其他业务数据的数据库执行此操作。ready 只检查连接和查询，迁移状态需另用 `alembic current` 检查。

如果端口 3307 已被占用，修改 Compose 的本机端口映射和 `.env` 中 `DB_PORT`，不要停止其他服务。如果数据库配置变更后仍使用旧卷，请检查首次初始化时的配置；普通重启不会重建数据库用户。
