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

**[第 07 讲　聊天与流式回复](#chat07)**

- [7.1　整体介绍](#overview07)
- [7.2　环境准备与项目启动](#start07)
- [7.3　使用与功能验证](#verify07)
- [7.4　日常维护与常见问题](#ops07)

**第 08 讲　任务调度与 Watchdog**

- [8.1　功能概览](#overview08)
- [8.2　启动与版本确认](#start08)
- [8.3　操作与验收](#verify08)
- [8.4　维护与排障](#ops08)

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

[学习笔记 · 架构、执行链路与并发控制](./07-Chat聊天系统与多轮对话.md)

<a id="overview07"></a>

<details>
<summary><strong>7.1　整体介绍</strong></summary>

第 06 讲在终端运行一次任务。这一讲从网页发起对话，能看逐段回复、查历史、继续追问，也能在生成时停止。建议先用 Mock 走一遍，再试真实模型。

| 入口 | 怎么启动 | 适合做什么 |
| --- | --- | --- |
| [8090 本机工作台](http://127.0.0.1:8090) | 按 7.2 启动 | 本章主线。可选 Mock、Codex 和 DeepSeek |
| [8080 容器工作台](http://127.0.0.1:8080) | [整套 Compose 部署](../../SuperAgent-Python/README.md#compose) | 默认 Mock，后端容器无法直接使用 Windows 的 CLI |
| [5173 开发页面](http://127.0.0.1:5173) | [分别启动前后端](../../SuperAgent-Python/README.md#本机开发) | 调试 React，接口代理到 8000 |

只需选一个入口。8090 与 8080 使用不同的教学身份，列表分开。以下操作都在 8090 完成。

</details>

<a id="start07"></a>

<details>
<summary><strong>7.2　环境准备与项目启动</strong></summary>

#### 找到项目目录

Windows 本机准备 Docker Desktop（Linux 容器）、Python 3.12、uv、Node.js 22 和 npm。MySQL 由容器提供。用文件资源管理器打开 [SuperAgent-Python](../../SuperAgent-Python)，在地址栏输入 `pwsh` 回车，打开 PowerShell 7。下文每个新终端都从这里开始。

```powershell
Get-Location
Test-Path .\start-chat.cmd
docker --version
uv --version
node -v
npm.cmd -v
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

路径应以 `SuperAgent-Python` 结尾，文件检查返回 `True`。首次配置可参考 [.env.example](../../SuperAgent-Python/.env.example)，本机数据库默认连接 `127.0.0.1:3307`。保留已有账号密码，不提交 `.env`。首次安装依赖或下载镜像需要联网。

#### 一键启动或手动启动，二选一

先试 [8090 健康检查](http://127.0.0.1:8090/api/v1/health/ready)。已有本项目服务且返回 `ready` 时直接做下方验证。否则运行[启动脚本](../../SuperAgent-Python/start-chat.cmd)。

```powershell
.\start-chat.cmd
```

脚本检查并按需启动 Docker Desktop，等待 MySQL 就绪，准备依赖、构建网页、升级数据库，再启动本机后端。等到 **Uvicorn running on http://127.0.0.1:8090** 再打开网页，保留这个终端。

<details>
<summary>手动启动步骤 · 想弄清脚本做了什么，或定位哪一步失败时展开</summary>

逐行执行，某一步报错先停下。已启动 Docker Desktop 时可跳过第一行。首次安装或锁文件变化时执行 `npm.cmd --prefix frontend ci`，它会重装前端依赖。

```powershell
docker desktop start --timeout 120
docker compose up -d --wait mysql
uv sync --directory backend --locked
uv run --directory backend alembic upgrade head
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
uv run --directory backend python -m app.local_chat
```

第二行等数据库可用。接着同步 Python 环境、应用表结构变更。前端构建成功后得到 `frontend/dist`，最后一行同时提供网页和 API，无需再启动 Vite。

</details>

#### 另开终端验证

```powershell
docker compose ps mysql
uv run --directory backend alembic current
(Invoke-RestMethod http://127.0.0.1:8090/api/v1/health/ready).data
(Invoke-RestMethod http://127.0.0.1:8090/api/v1/chat/sessions).data.choices
```

依次确认 **healthy → 当前迁移 (head) → ready / up → mock、codex、deepseek**。第 07 讲为 0002，含第 08 讲的工程为 0003。若仍是 `health: starting`，等到 `healthy` 再查版本。模型列表仅说明入口已开放。

</details>

<a id="verify07"></a>

<details>
<summary><strong>7.3　使用与功能验证</strong></summary>

#### 选择运行方式

Mock 无需登录。真实调用会消耗对应账号额度。网页选择 CLI，具体模型版本沿用本机配置。使用运行后端的 Windows 账号，在终端检查要用的那一项。

- **Codex**　确认 `codex --version` 可用。用 `codex login status` 检查账号，未登录先执行 `codex login`。
- **DeepSeek**　项目通过 Claude Code 接入。确认 `claude --version` 可用。在 `$HOME\.claude\settings.json` 的 `env` 中检查 `ANTHROPIC_BASE_URL` 为 `https://api.deepseek.com/anthropic`，`ANTHROPIC_MODEL` 为账号可用的 `deepseek-` 开头的模型名，`ANTHROPIC_AUTH_TOKEN` 为有效密钥。不要把密钥贴进聊天或 Git。

```powershell
uv run --directory backend python -m app.runtime --env local --agent codex --check
uv run --directory backend python -m app.runtime --env local --agent deepseek --check
```

Codex 自检包含登录检查，DeepSeek 自检检查本地配置与依赖。网络、模型权限和回答质量仍需通过实际发送验证。

#### 五个实验

打开[工作台](http://127.0.0.1:8090)。点「新建聊天」，在模型菜单中选择模型。首次发送前只保留草稿，已有聊天从「历史会话」找回。

| 实验 | 操作 | 通过标准 |
| --- | --- | --- |
| ① 保存与刷新 | 新建聊天并选 Mock，发送 `07-Mock-check`，完成后按 F5 | 同一会话仍有一问一答，最终回复为 `Mock: 07-Mock-check`，用量标为测试 |
| ② 真实问答 | 新建聊天并选 DeepSeek，发送“分五段介绍 Python，每段约 50 字” | 显示生成中，随后出现正文和完成状态。短回复可能一次显示，可用下方 F12 核对 |
| ③ 切换与续聊 | 在 DeepSeek 发“记住代号蓝鲸37，只回复收到”。新建聊天并选 Codex，让它记住松果52。刷新后分别选回两段聊天，问“刚才的代号是什么？只输出代号” | 两个会话分别答出各自代号。第二轮问题中不带答案 |
| ④ 同会话冲突 | 复制工作台标签页，A、B 都选中①的会话。在 A 发 `/slow`，B 保持原页面。等 A 显示“恢复测试会话”，在 B 发送“重复测试” | B 提示会话占用，发送请求返回 409，历史不多出一轮 |
| ⑤ 断线与停止 | 保持④的慢任务运行，在 A 按 F5，选回原会话，点「停止」，稍后点「刷新历史」 | 刷新后仍能停止。第一轮已完成，第二轮已取消，保留已有片段 |

`/slow` 只在 Mock 生效。刷新后查询已保存的历史，不会重新订阅旧流。若发送途中断线，先查历史再决定是否重发。

#### 从页面核对到数据库

**浏览器**　发送前按 F12 → Network（网络），勾选 Preserve log（保留日志），筛选 `messages`。选中 POST 请求，在 EventStream 或 Response 中找 `accepted → started → output → usage → finished`。输出可有多段，用量可能缺失。成功时检查 `status=succeeded` 和 `saved=true`。再选 GET 查看历史，按 `run_id` 核对同一轮的两条消息。实验⑤在 B 页查看 POST 的状态码。

<details>
<summary>MySQL · 用一条只读查询核对四张表</summary>

完成①、④和⑤后，在项目根目录的 PowerShell 7 中整段粘贴。这里通过容器内已有的账号连接，无需在命令中填写密码。

```powershell
@'
SELECT s.cli, r.run_id, r.status, COUNT(m.message_id) AS messages,
       MAX(u.details->>'$.input_tokens') AS input_tokens,
       MAX(u.details->>'$.source') AS source
FROM chat_sessions s
JOIN chat_runs r ON r.session_id = s.session_id
JOIN chat_messages m ON m.run_id = r.run_id
LEFT JOIN chat_usage u ON u.run_id = r.run_id
WHERE s.owner = 'local-web-8090' AND s.title = '07-Mock-check'
GROUP BY s.cli, r.run_id, r.status, r.ended_at
ORDER BY r.ended_at DESC LIMIT 3;
'@ | docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u "$MYSQL_USER" "$MYSQL_DATABASE"'
```

按结束时间倒序取同名会话最近三轮。首次按示例操作，应该有两行，分别为 `cancelled` 和 `succeeded`，每行 `messages=2`。成功轮输入为 3、来源为 `test`，取消轮用量可能为空。若有重名会话，用网页 GET 返回的 `run_id` 对照。

</details>

**自动化测试**　这些命令验证 Chat、CLI 适配与 SSE 拆包，不调用真实模型。

```powershell
uv run --directory backend pytest -q tests/test_chat.py tests/test_cli_adapters.py
node --experimental-strip-types --test frontend/stream.test.mjs
```

本次在 Node 22.23.5 下验证，后端 24 项通过，前端 SSE 测试 1 项通过。看摘要中的失败和跳过数量，跳过项仍待验证。测试客户端弃用提示单独记录。

</details>

<a id="ops07"></a>

<details>
<summary><strong>7.4　日常维护与常见问题</strong></summary>

| 场景 | 处理方法 |
| --- | --- |
| 重开或更新代码 | 启动终端按 Ctrl+C 停止本机服务，再运行 `.\start-chat.cmd` 重新构建。关闭网页只会断开展示 |
| Docker API 找不到、数据库未就绪 | 启动 Docker Desktop，执行 `docker compose up -d --wait mysql`。用 `docker compose logs --tail 30 mysql` 查数据库日志 |
| 8090 打不开或端口占用 | 在启动终端看报错。用 `Get-NetTCPConnection -LocalPort 8090 -State Listen` 查监听进程，避免重复启动 |
| 只有 Mock 或真实调用失败 | 先核对入口，再按 7.3 自检对应 CLI。安装 CLI 后重新打开终端并启动服务 |
| 运行中、保存失败或会话阻塞 | 先刷新历史。保存失败会自动重试写库，避免立刻重复发送。恢复失败时新建聊天，清理未确认时按[故障说明](../../SuperAgent-Python/README.md#跟踪一次发送)核对旧资源 |
| workspaces 中有空目录 | 已有会话可能仍依赖原路径，保留关联目录 |

**下一讲**　如果处理任务的服务意外退出，谁能发现任务已经停滞？第 08 讲继续学习任务调度与 Watchdog。

</details>

<a id="task08"></a>

## 第 08 讲　任务调度与 Watchdog

[学习笔记 · 领取事务、异步调度与故障恢复](./08-任务调度与Watchdog.md)

<a id="overview08"></a>

<details open>
<summary><strong>8.1　功能概览</strong></summary>

用 [8090 工作台](http://127.0.0.1:8090) 体验从需求到交付的过程。可以直接进「任务」创建，也可以在聊天里预填目标。当前本机入口固定任务使用 **Mock + Local**，聊天的模型菜单只影响聊天。Mock 生成固定样例，可验证流程和文件，无法评价真实模型的代码质量。

</details>

<a id="start08"></a>

<details open>
<summary><strong>8.2　启动与版本确认</strong></summary>

首次准备依赖和 `.env` 见 [7.2](#start07)。在 [SuperAgent-Python](../../SuperAgent-Python) 打开 PowerShell 7。只运行一个后端进程；已有 Compose 后端时先核实并正常停服，MySQL 容器可以保留。

1. 确认没有重要运行后执行 `.\start-chat.cmd`，等待工作台就绪。新版脚本可重启同一目录下由新版脚本启动的实例；旧版请回原终端按 Ctrl+C。重启会打断生成并请求停止运行中的任务。
2. 另开同目录终端，执行以下只读检查。已有服务时可先检查，全部符合就不必重启。

```powershell
uv run --directory backend alembic current
$api = 'http://127.0.0.1:8090/api/v1'
(Invoke-RestMethod "$api/input-templates").data.templates | Select-Object id, name
(Invoke-WebRequest "$api/tasks").StatusCode
```

预期依次看到 **0003 (head)**、会员功能与内容资料两个模板、**200**。空任务列表也可以通过。浏览器按 Ctrl+F5，进入「任务」查看任务中心。

</details>

<a id="verify08"></a>

<details open>
<summary><strong>8.3　操作与验收</strong></summary>

#### 先完成一项交付

| 步骤 | 在网页上做什么 | 通过标准 |
| --- | --- | --- |
| ① 预填 | 在聊天输入框写“把会员门槛改为含 100 分”，点击「转为任务」。也可从任务中心直接创建 | 创建表单中能编辑目标，取消表单不产生任务 |
| ② 提交 | 模板选「会员功能」，验收填“提供代码、变更说明和检查记录”，点「确认创建」。切回工作台，再从任务列表打开 | 能看到同一任务的启动、输出和结束事件、测试用量，执行完成仍待审阅 |
| ③ 核对 | 下载 `member.py`、`changes.md`、`test.md`，检查 100 分是否包含在内，再点「接受结果」 | 可下载三个文件，审阅改变，原运行保留 |
| ④ 返工 | 另建「内容资料」任务，目标写“生成开放日草稿”。对照 `draft.md` 与 `sources.md` 的 S01、S02，要求修改并创建返工任务 | 新任务有独立 ID，关联父任务，旧结果仍可查 |

**Mock 太快，看不到排队？** 提交前按 F12，打开网络面板并筛选 `tasks`。查创建请求 POST 的响应 `data.status=queued`，再看详情 GET 的 `data.run`。页面首次刷新时可能已经结束。创建响应丢失时先查列表，避免重复提交。

#### 再观察排队、停止和超时

只在独立教学环境临时调整项目根目录 `.env`。记下四项原值，已有同名配置直接改值，重启后生效。演示期间总超时也会影响使用同一配置的其他运行。

```dotenv
TASK_CONCURRENCY=1
TASK_WATCH=1
TASK_IDLE=3
RUNTIME_TIMEOUT=15
```

- **排队取消**　不选模板，目标只填 `/slow`，确认 A 运行后立刻创建 B。趁 B 排队时取消，详情应为 `cancelled` 且 `run=null`。若 B 已被领取，改用下方自动化测试核对。
- **运行停止**　另建 `/slow`，静默超过 3 秒后观察同一段静默只提醒一次。在 15 秒前点停止，等待确认取消。停止中可能很短。
- **自然超时**　再建 `/slow`，这次不干预。预期为 `failed / timed_out`。用 `/fail` 对照普通执行失败。

实验结束后还原四项原值，原先不存在的配置移除本次新增行，确认没有运行中的工作再重启。默认值及更多配置见[项目说明](../../SuperAgent-Python/README.md#配置和故障恢复)。

#### 自动化复核

在工程根目录执行。前端首次需安装锁文件依赖（`npm.cmd --prefix frontend ci`），Windows 默认使用 Edge。

```powershell
uv run --directory backend pytest -q tests/test_tasks.py -rs
npm.cmd --prefix frontend run test:ui
```

后端使用临时 SQLite 和 Mock 模拟领取、写入故障、取消和重启。浏览器回归先构建前端，再启动独立临时服务（18741）。默认运行两项。要覆盖模型切换，在**新开的临时 PowerShell 窗口**先设 `$env:CHAT_LOCAL_CHOICES='true'` 再运行同一条前端命令，预期三项。切换用例只用 Mock 发送，结束后关闭该终端。

不要通过强杀日常工作台或断开开发库制造故障。

</details>

<a id="ops08"></a>

<details>
<summary><strong>8.4　维护与排障</strong></summary>

| 现象 | 先检查什么 |
| --- | --- |
| 健康检查正常，模板与任务均返回 404 | 查看 [在线路由](http://127.0.0.1:8090/openapi.json) 是否有 `/api/v1/tasks`。缺失时按 8.2 重启正确的后端，刷新浏览器 |
| 8090 被占用或重启超时 | 按 [7.4](#ops07) 核实所属进程。未知进程不要按端口强杀，也不要另起第二个调度器 |
| 有空位但队列不动 | 核实数据库连接和后端日志中的 `unconfirmed task`，检查最终写入是否成功、资源是否已退出 |
| 重启后任务中断 | 按运行时间、工作区和进程或容器归属核对残留资源，检查外部操作是否已完成。确认前不要重新提交或复用旧目录 |
| 执行完成但无法审阅 | 查看详情中的运行和清理确认状态。排队取消没有 Run，清理未确认时也不能提交审阅 |

</details>
