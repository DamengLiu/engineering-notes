# SuperAgent Python

<details open="open">
<summary style="font-size: 1.5rem; line-height: 1.6"><strong>第 05 讲　项目基础搭建与前后端联调</strong></summary>

<details>
<summary style="font-size: 1.2rem; line-height: 1.8"><strong>🎯 5.1　目标概览</strong></summary>

搭建工作台，通过健康检查展示后端和数据库的可用状态。聊天、Agent、任务和账号功能留待后续课程实现。

`浏览器 → React / Vite :5173 → /api → FastAPI :8000 → MySQL :3307`

| 数据库 | live · 后端存活 | ready · 数据库可查询 | 工作台 |
| --- | --- | --- | --- |
| 正常或恢复 | 200 alive | 200 ready | 可用 |
| 停止 | 200 alive | 503 not_ready | 不可用 |

</details>

<details>
<summary style="font-size: 1.2rem; line-height: 1.8"><strong>🧪 5.2　实验验证</strong></summary>

启动 Docker Desktop，准备 Python 3.12、uv、Node.js 22 和 npm。打开三个 **PowerShell 7** 终端，均从 `SuperAgent-Python` 根目录开始。终端 1、2 保持运行。

#### 01–03　配置、数据库与后端 · 终端 1

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

```powershell
docker compose up -d --wait mysql &&
docker compose ps mysql &&
cd backend &&
uv sync --locked &&
uv run alembic upgrade head &&
uv run alembic current &&
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

确认 MySQL 为 `healthy`，迁移版本为 `0001 (head)`，Uvicorn 监听 8000。示例密码仅供本机使用，请勿提交 `.env`。

#### 04　启动前端 · 终端 2

```powershell
cd frontend
if (!(Test-Path .\node_modules\.bin\vite.cmd)) {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw '依赖安装失败，请查看 5.3' }
}
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

打开 [工作台](http://127.0.0.1:5173/)，按 F12 打开网络面板，点击“重试”。确认 `GET /api/v1/health/ready` 返回 200，页面显示“可用”。

#### 05　验证代理与日志 · 终端 3

```powershell
$base = 'http://127.0.0.1:5173/api/v1/health'
curl.exe -i "$base/live"
curl.exe -i "$base/ready"
```

同一请求的响应头 `X-Request-ID`、响应体 `request_id` 和终端 1 日志中的 `request_id` 应一致。

#### 06　断库与恢复 · 可选

仅在独立测试库执行。沿用终端 3，暂停时点击工作台“重试”，按回车恢复数据库后再点一次。对照 5.1 检查结果。

```powershell
try {
    docker compose stop mysql
    curl.exe -i "$base/live"
    curl.exe -i "$base/ready"
    Read-Host '检查工作台后按回车恢复 MySQL'
} finally {
    docker compose up -d --wait mysql
}
curl.exe -i "$base/live"
curl.exe -i "$base/ready"
```

#### 07　测试与构建 · 终端 3

```powershell
uv run --directory backend pytest &&
npm --prefix frontend run build
```

预期 5 项测试通过，生成 `frontend/dist/`。**构建完成后命令会退出，访问 5173 仍需保持终端 2 运行。**

</details>

<details>
<summary style="font-size: 1.2rem; line-height: 1.8"><strong>🛠️ 5.3　使用与维护</strong></summary>

#### 日常命令

完成首次配置后，在项目根目录执行。前后端各用一个终端。

| 操作 | 命令 |
| --- | --- |
| 启动数据库 | `docker compose up -d --wait mysql` |
| 启动后端 | `uv run --directory backend uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log` |
| 启动前端 | `npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort` |
| 测试 / 构建 | `uv run --directory backend pytest` / `npm --prefix frontend run build` |
| 查看数据库日志 | `docker compose logs -f mysql` |
| 停止本机服务 | 前后端分别按 Ctrl+C，再执行 `docker compose stop mysql` |

#### Docker Compose 部署

启动 Docker Desktop 并按 5.2 创建 `.env` 后，可直接部署，无需另开本机前后端。

```powershell
docker compose up -d --wait mysql &&
docker compose build backend frontend &&
docker compose run --rm backend alembic upgrade head &&
docker compose up -d backend frontend
```

访问 [部署页面](http://127.0.0.1:8080/)。用 `docker compose logs -f backend` 查看日志，`docker compose down` 停止并保留数据卷。加 `-v` 会删除数据库数据。

#### 常见异常

| 现象 | 排查与处理 |
| --- | --- |
| `EPERM unlink` 或找不到 `tsc` | Vite 占用文件或依赖安装中断。先停止前端，再执行 `npm --prefix frontend ci`，成功后重启前端。 |
| 5173 拒绝连接或被占用 | 用 `Get-NetTCPConnection -LocalPort 5173 -State Listen` 查看监听进程。无监听时启动前端。已有本项目的 Vite 时直接访问，避免重复启动。 |
| 页面正常，接口失败 | 用 `curl.exe -i http://127.0.0.1:8000/api/v1/health/ready` 直连。连接失败查后端日志，返回 200 查 `frontend/vite.config.ts` 的代理。 |
| ready 返回 503 | 执行 `docker compose ps mysql`，核对 `.env`。已有数据卷沿用首次初始化的账号密码。 |
| 3307 被占用 | 同步修改 Compose 的宿主机端口和 `.env` 的 `DB_PORT`，容器端口保留 3306。 |
| pytest 出现 `StarletteDeprecationWarning` | 测试客户端的 httpx 弃用提示。若显示 5 passed，测试已通过。 |

</details>

</details>
