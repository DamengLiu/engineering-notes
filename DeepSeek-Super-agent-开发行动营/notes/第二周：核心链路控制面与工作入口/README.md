# SuperAgent Python

第二周 · 核心链路与工作入口

<details>
<summary><strong>目录</strong></summary>

**第 05 讲　控制面与前后端联调**

- [5.1　功能概览](#overview05)
- [5.2　初始化与启动](#start05)
- [5.3　实验验证](#verify05)
- [5.4　构建与部署](#build05)
- [5.5　日常维护](#ops05)

**第 06 讲　插件化运行时**

- [6.1　功能概览与快速启动](#start06)
- [6.2　实验验证](#verify06)
- [6.3　测试与构建](#build06)
- [6.4　配置与维护](#ops06)

[第 07 讲　聊天与流式回复](#chat07)

[第 08 讲　任务调度与 Watchdog](#task08)

</details>

## 第 05 讲　控制面与前后端联调

<a id="overview05"></a>

<details>
<summary><strong>5.1　功能概览</strong></summary>

搭建工作台，通过健康检查展示后端和数据库的可用状态。聊天、Agent、任务和账号功能留待后续课程实现。

`浏览器 → React / Vite :5173 → /api → FastAPI :8000 → MySQL :3307`

| 数据库 | live · 后端存活 | ready · 数据库可查询 | 工作台 |
| --- | --- | --- | --- |
| 正常或恢复 | 200 alive | 200 ready | 可用 |
| 停止 | 200 alive | 503 not_ready | 不可用 |

</details>

<a id="start05"></a>

<details>
<summary><strong>5.2　初始化与启动</strong></summary>

启动 Docker Desktop，准备 Python 3.12、uv、Node.js 22 和 npm。打开三个 **PowerShell 7** 终端，均从 `SuperAgent-Python` 根目录开始。终端 1、2 保持运行。Windows PowerShell 5.1 不支持 `&&`，请去掉每行末尾的 `&&`，逐行执行，遇到报错先停止。

若终端当前位于本篇笔记目录，先进入项目根目录。

```powershell
Set-Location ../../SuperAgent-Python
```

#### 创建本机配置 · 终端 1

已有 `.env` 会保留。

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

#### 初始化数据库与后端 · 终端 1

```powershell
docker compose up -d --wait mysql &&
docker compose ps mysql &&
cd backend &&
uv sync --locked &&
uv run alembic upgrade head &&
uv run alembic current &&
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

确认 MySQL 为 `healthy`，迁移版本为 `0001 (head)`，Uvicorn 监听 8000。示例密码仅供本机使用，请勿提交 `../../SuperAgent-Python/.env`。

打开 [API 文档](http://127.0.0.1:8000/docs) 确认后端已启动。

#### 安装前端依赖并启动工作台 · 终端 2

```powershell
cd frontend
if (!(Test-Path .\node_modules\.bin\vite.cmd)) {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw '依赖安装失败，请查看 5.5' }
}
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

打开 [工作台](http://127.0.0.1:5173/)，按 F12 打开网络面板，点击“重试”。确认 `GET /api/v1/health/ready` 返回 200，页面显示“可用”。

</details>

<a id="verify05"></a>

<details>
<summary><strong>5.3　实验验证</strong></summary>

#### 通过前端代理检查服务 · 终端 3

```powershell
$base = 'http://127.0.0.1:5173/api/v1/health'
curl.exe -i "$base/live"
curl.exe -i "$base/ready"
```

`live` 返回 `200 alive`，`ready` 返回 `200 ready`。从终端 1 找到同一请求的日志。

同一请求的响应头 `X-Request-ID`、响应体 `request_id` 和终端 1 日志中的 `request_id` 应一致。

#### 断开并恢复数据库 · 终端 3，可选

仅在独立测试库执行。沿用终端 3，暂停时点击工作台“重试”，按回车恢复数据库后再点一次。对照 5.1 检查结果。

```powershell
$base = 'http://127.0.0.1:5173/api/v1/health'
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

断库时 `live` 仍返回 200，`ready` 变为 503。恢复后再次点击「重试」，工作台应重新显示「可用」。

</details>

<a id="build05"></a>

<details>
<summary><strong>5.4　构建与部署</strong></summary>

#### 后端测试与前端构建 · 终端 3

```powershell
uv run --directory backend pytest -q -rs &&
npm --prefix frontend run build
```

查看测试摘要，跳过项单独确认。构建成功后生成 `../../SuperAgent-Python/frontend/dist`。**构建命令会退出，5173 仍需终端 2 保持运行。**

#### 本地预览构建产物

```powershell
Get-ChildItem frontend/dist &&
npm --prefix frontend run preview -- --host 127.0.0.1 --port 4173 --strictPort
```

打开 [构建预览](http://127.0.0.1:4173/) 检查页面和资源。检测服务状态还需后端与代理可用。按 `Ctrl+C` 退出预览。

#### Docker Compose 完整部署 · 可选

启动 Docker Desktop 并按 5.2 创建 `../../SuperAgent-Python/.env` 后，可直接部署，无需另开本机前后端。

```powershell
docker compose up -d --wait mysql &&
docker compose build backend frontend &&
docker compose run --rm backend alembic upgrade head &&
docker compose up -d backend frontend &&
docker compose ps
```

访问 [部署页面](http://127.0.0.1:8080/)。用 `docker compose logs -f backend` 查看日志，`docker compose down` 停止并保留数据卷。加 `-v` 会删除数据库数据。

</details>

<a id="ops05"></a>

<details>
<summary><strong>5.5　日常维护</strong></summary>

#### 再次启动 · 两个终端分别执行

```powershell
docker compose up -d --wait mysql &&
uv run --directory backend uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

#### 日常命令

完成首次配置后，在项目根目录执行。前后端各用一个终端。

| 操作 | 命令 |
| --- | --- |
| 启动数据库 | `docker compose up -d --wait mysql` |
| 启动后端 | `uv run --directory backend uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log` |
| 启动前端 | `npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort` |
| 测试 / 构建 | `uv run --directory backend pytest` / `npm --prefix frontend run build` |
| 查看容器 / 重启数据库 | `docker compose ps` / `docker compose restart mysql` |
| 同步后端依赖 | `uv sync --directory backend --locked` |
| 查看迁移 / 升级数据库 | `uv run --directory backend alembic current` / `uv run --directory backend alembic upgrade head` |
| 重装前端依赖 | `npm --prefix frontend ci` |
| 查看数据库日志 | `docker compose logs -f mysql` |
| 停止本机服务 | 前后端分别按 Ctrl+C，再执行 `docker compose stop mysql` |

#### 常见异常

| 现象 | 排查与处理 |
| --- | --- |
| `EPERM unlink` 或找不到 `tsc` | Vite 占用文件或依赖安装中断。先停止前端，再执行 `npm --prefix frontend ci`，成功后重启前端。 |
| 5173 拒绝连接或被占用 | 用 `Get-NetTCPConnection -LocalPort 5173 -State Listen` 查看监听进程。无监听时启动前端。已有本项目的 Vite 时直接访问，避免重复启动。 |
| 页面正常，接口失败 | 用 `curl.exe -i http://127.0.0.1:8000/api/v1/health/ready` 直连。连接失败查后端日志，返回 200 查 `../../SuperAgent-Python/frontend/vite.config.ts` 的代理。 |
| ready 返回 503 | 执行 `docker compose ps mysql`，核对 `../../SuperAgent-Python/.env`。已有数据卷沿用首次初始化的账号密码。 |
| 3307 被占用 | 同步修改 Compose 的宿主机端口和 `../../SuperAgent-Python/.env` 的 `DB_PORT`，容器端口保留 3306。 |
| pytest 出现 `StarletteDeprecationWarning` | 测试客户端的 httpx 弃用提示。检查摘要中的 `failed` 和 `skipped`，警告与失败分开看。 |

**下一讲**　工作台能检测服务状态了。提交一个工作目标后，怎样看到它开始执行、返回内容和结束？

</details>

## 第 06 讲　插件化运行时

[学习笔记 · 从运行句柄到真实 Agent 实验](./06-插件化运行时%20Agent%20Runtime.md)

<a id="start06"></a>

<details>
<summary><strong>6.1　功能概览与快速启动</strong></summary>

提交「分析会员提醒规则」，观察程序启动、输出和结束。默认用 Mock 模拟执行，不调用真实模型。**无需启动工作台、Web 后端或 MySQL。**

**运行环境**　PowerShell 7、Python 3.12、uv。请在 `SuperAgent-Python` 根目录执行。首次同步依赖可能需要联网。Windows PowerShell 5.1 不支持 `&&`，请去掉行末的 `&&`，每行成功后再执行下一行。

```powershell
uv sync --directory backend --locked &&
uv run --directory backend python -m app.runtime --env local --check &&
uv run --directory backend python -m app.runtime --env local
```

自检显示 `selected: local` 后，演示会打印运行 ID 和多行 JSON。按同一个 `run_id` 核对以下字段。

| seq | type | 这一步看什么 |
| --- | --- | --- |
| 1 | started | 执行程序已经启动 |
| 2 | output | 开始测试 |
| 3 | output | 分析会员提醒规则 |
| 4 | usage | `source=test`，模拟输入 3、输出 2 个 Token |
| 5 | finished | `status=succeeded`、`exit_code=0`，本次只出现一次 |

终端最后的 `Unconfirmed: {}` 表示关闭时没有待确认清理的资源。返回的 `Mock: 分析会员提醒规则` 是测试回显。

</details>

<a id="verify06"></a>

<details>
<summary><strong>6.2　实验验证</strong></summary>

#### 诊断输出与正常退出

```powershell
uv run --directory backend python -m app.runtime --scenario stderr
```

找到 `stream=stderr` 和 `mock diagnostic`。本次仍以 `succeeded` 结束。

#### 有输出但执行失败

```powershell
uv run --directory backend python -m app.runtime --scenario fail
```

预期终端命令以失败结束。查看 `finished` 中的 `status=failed`、`error=nonzero_exit` 和 `exit_code=7`。这里的 7 是 Mock 子进程的退出码。

#### 输出限制、取消与会话恢复

下面用专项测试复现。按顺序可整段执行，也可单独复制一行。

```powershell
uv run --directory backend pytest -v tests/test_runtime.py::test_flood
uv run --directory backend pytest -v tests/test_runtime.py::test_stop
uv run --directory backend pytest -v tests/test_runtime.py::test_start_race
uv run --directory backend pytest -v tests/test_runtime.py::test_success
```

| 看到 PASSED | 已验证的行为 |
| --- | --- |
| test_flood | 暂停消费事件时展示内容会截断，仍能取得结果。单条协议记录超限会报错 |
| test_stop | 重复取消、请求正常停止、强制停止和超时能得到对应状态 |
| test_start_race | 启动途中收到取消请求，取得进程后仍会停止 |
| test_success | 同一运行管理器、同一工作区可继续使用测试会话引用，不代表模型记住了上一轮内容 |

</details>

<a id="build06"></a>

<details>
<summary><strong>6.3　测试与构建</strong></summary>

#### 本讲测试与全量回归

```powershell
uv run --directory backend pytest tests/test_runtime.py -v
uv run --directory backend pytest -q -rs
```

Windows 首次验收时 Docker Engine 未连接，13 项通过、1 项跳过。后续已单独跑通 Docker 集成测试（1 passed）。复跑时以当前摘要和跳过原因为准。

#### 构建执行容器 · 可选

第 05 讲部署整套应用，这里只给一次 Mock 执行准备临时容器。启动 Docker Desktop，使用 Linux 容器。首次构建可能下载 `python:3.12-slim`。

```powershell
docker info &&
docker build -t superagent-mock:06 backend/app/runtime &&
docker image ls superagent-mock
```

#### 换到 Docker 执行同一目标

```powershell
uv run --directory backend python -m app.runtime --env docker --check &&
uv run --directory backend python -m app.runtime --env docker &&
uv run --directory backend pytest tests/test_runtime_docker.py -v -rs
```

确认选中 `docker`，按 6.1 核对事件。集成测试检查工作区挂载、禁网、非特权用户、取消、超时与容器清理。只有 `PASSED` 才表示本次验证通过。Docker 不支持跨容器恢复会话。

</details>

<a id="ops06"></a>

<details>
<summary><strong>6.4　配置与维护</strong></summary>

#### 日常复跑

```powershell
uv run --directory backend python -m app.runtime
```

| 操作 | 从项目根目录执行 |
| --- | --- |
| 仅自检 | `uv run --directory backend python -m app.runtime --check` |
| 离线运行，需已同步依赖 | `uv run --offline --directory backend python -m app.runtime` |
| 模拟失败 | `uv run --directory backend python -m app.runtime --scenario fail` |
| 大量输出，建议优先跑 6.2 专项测试 | `uv run --directory backend python -m app.runtime --scenario flood` |
| 切换容器 | `uv run --directory backend python -m app.runtime --env docker` |

#### 配置速查

参照 [配置示例](../../SuperAgent-Python/.env.example) 修改项目根目录的 `.env`，重新运行命令生效。

| 配置项 | 默认值 | 用途 |
| --- | --- | --- |
| `RUNTIME_AGENT` / `RUNTIME_ENV` | `mock` / `local` | 演示只接受 Mock。Local 继承当前用户权限，不提供隔离 |
| `RUNTIME_ROOT` | 项目下的 `workspaces` | 演示在其中创建临时目录，自定义时填已有目录的绝对路径 |
| `RUNTIME_TIMEOUT` | 120 秒 | 单次运行超时 |
| `RUNTIME_GRACE` / `RUNTIME_FORCE` | 各 5 秒 | 正常停止与强制停止的等待时间 |
| `RUNTIME_BUFFER` / `RUNTIME_DISPLAY` | 1048576 / 65536 字节 | 展示缓冲和单条展示上限 |
| `RUNTIME_RECORD` | 4194304 字节 | 单条协议记录上限 |
| `RUNTIME_IMAGE` | `superagent-mock:06` | Docker 测试镜像 |

#### 常见异常

| 现象 | 处理 |
| --- | --- |
| 自检找不到工作区 | 执行 `Test-Path ./workspaces -PathType Container`，自定义目录时核对 `RUNTIME_ROOT` |
| Docker 无法连接或测试跳过 | 运行 `docker info` 和 `docker image inspect superagent-mock:06`，缺镜像时按 6.3 构建 |
| 出现 `cleanup_unconfirmed` | 记录运行 ID 和资源 ID，先核实进程或容器是否仍在运行，避免重复提交 |
| Windows 真实 CLI 自检受限 | Windows Local 只开放单进程 Mock。Claude Code 2.1.346 已核对命令帮助，未验证真实调用、协议兼容和会话恢复 |

Local 使用运行用户的权限，不适合多租户隔离。POSIX 进程组清理尚未实测。

**下一讲**　终端已经能显示执行过程。如何在工作台直接发送消息，边生成边看到回复？

</details>

<a id="chat07"></a>

## 第 07 讲　聊天与流式回复

待开发。计划在工作台发送消息、查看流式回复并继续追问。

<a id="task08"></a>

## 第 08 讲　任务调度与 Watchdog

待开发。计划提交后台任务，离开页面后再查看进度和结果。
