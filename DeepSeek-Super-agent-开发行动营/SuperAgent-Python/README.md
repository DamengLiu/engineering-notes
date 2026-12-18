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

## 第 06 讲 · 插件化运行时

在 SuperAgent-Python 根目录使用第 05 讲已同步的环境。无需启动 Web 或 MySQL。

```powershell
uv run --offline --directory backend python -m app.runtime --check
uv run --offline --directory backend python -m app.runtime
uv run --offline --directory backend python -m app.runtime --scenario stderr
uv run --offline --directory backend pytest -q -rs
```

演示只运行 Mock。默认在 workspaces 下新建一次性目录。服务端通过 .env.example 中的 RUNTIME_* 项选择适配器、环境、镜像和限制。自定义 RUNTIME_ROOT 请指定已存在的绝对目录。仅允许可信开发者控制工作区和配置，不能把路径、CLI、镜像或权限交给浏览器。Local 继承运行用户权限，无隔离。后端在容器中时 Local 也在容器中。

### 跟一次运行

1. [演示入口](backend/app/runtime/__main__.py) 提交目标“分析会员提醒规则”，超时 120 秒。自检通过后得到句柄。调用方保留一个 Runtime 实例，使用 await runtime.submit(Request(goal, workspace, request_id=...))。
2. [适配器](backend/app/runtime/protocol.py) 选择当前解释器、-I、mock.py，把 goal、scenario、session 编为一行 JSON 写入 stdin。原始 init 记录提供 test- 开头的模拟会话。两条 text 分别包含“开始测试”和目标。result 携带模拟文本与测试用量。
3. [运行管理器](backend/app/runtime/__init__.py) 用 async for event in handle.events() 依次交付 started、两条 output、usage、finished。seq 从 1 开始。stderr 单独标注。仅允许一个订阅者，断开后仍可重复 await handle.wait()。展示队列预算 1 MiB，单条 64 KiB，超限只提示一次。协议行独立限制 4 MiB，错误及结果另行保留。
4. handle.cancel() 登记取消。先正常停止，默认 5 秒后强制停止，再等 5 秒。Windows 只允许单进程 Mock，通过关闭输入管道请求停止，必要时终止进程。POSIX 使用独立进程组，无法保证清理自行脱组的进程。slow 等待停止，stubborn 模拟不响应，fail 返回 7，flood 同时压测两个管道。
5. 终态后 handle.release() 或等待 10 分钟。退出服务时 await runtime.close()，检查返回的运行 ID 与资源 ID。cleanup_unconfirmed 会保留句柄，可再次 await handle.cleanup()。运行记录不跨重启。Local Mock 只在同一 Runtime、同一目录识别最近 1024 个测试引用，不保存模型上下文。

### Docker 验收

需要本机 Linux Docker Engine。**首次构建可能下载 python:3.12-slim**。测试只检查已有镜像，不主动构建，不可用时跳过。

```powershell
docker build -t superagent-mock:06 backend/app/runtime
uv run --directory backend python -m app.runtime --env docker --check
uv run --directory backend python -m app.runtime --env docker
uv run --directory backend pytest tests/test_runtime_docker.py -q -rs
```

[执行环境](backend/app/runtime/environments.py) 在临时容器用 /usr/local/bin/python 执行 /opt/mock.py。仅挂载工作区到 /workspace，UID/GID 65534，禁网，1 CPU、256 MiB、64 PID。按容器 ID 停止并移除，不挂 Docker Socket 或认证目录。Docker 仅开放 Mock，拒绝恢复会话。容器不保证多租户安全隔离。

### Claude Code 与验收边界

本机检查了 Claude Code 2.1.346 的 --version、--help，并核对[非交互运行](https://code.claude.com/docs/en/headless)和[参数说明](https://code.claude.com/docs/en/cli-reference)。POSIX Local 可显式设置 RUNTIME_AGENT=claude、RUNTIME_CLAUDE 为绝对路径。需要部署方自行准备本地授权。自检只检查程序，不验证登录。使用 -p --verbose --output-format stream-json --include-partial-messages，禁用工具，目标走 stdin，可传 model_id 和 UUID 会话引用 --resume。context_materials 暂不支持。只展示 text_delta，避免重复展示 assistant，最终用量取 result.usage 和 total_cost_usd，未提供项为 null。

Windows 本机验证了 Mock 演示、取消、超时、输出限制和回收。Docker Engine 不可连接，未验证 Docker。未验证 POSIX 进程组。未获真实付费调用授权，也没有取得该版本完整官方或脱敏 JSONL 夹具。[离线测试](backend/tests/test_runtime.py) 使用合成记录，Claude 真实协议、授权、恢复和费用均未验证。

07 接入 Chat 与 SSE，08 补 Task 持久化、调度和中断处理。远程 Worker、受控会话目录、租户隔离和出网治理留待后续。
