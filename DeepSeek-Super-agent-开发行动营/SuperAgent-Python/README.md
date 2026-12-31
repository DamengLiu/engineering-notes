# SuperAgent Python · 第 08 课

工作台支持新建会话、流式展示、停止和查询历史。默认使用 06 的 Mock CLI 子进程和 Local。仅用于受信任的本地教学环境，固定身份 `CHAT_OWNER=local` 和固定 Agent `superagent`。同一个数据库的每个教学身份只运行一个后端进程，避免另一个实例把正在执行的任务判成中断。

## 网页使用 Codex 和 DeepSeek（Windows）

1. 打开 [真实对话工作台](http://127.0.0.1:8090)。若未启动，在本目录双击 `start-chat.cmd`，或在 PowerShell 执行 `.\start-chat.cmd`。等到显示 Uvicorn running，再打开网页。保持终端运行，结束使用时按 Ctrl+C。
2. 点击「新建聊天」，选择 Codex 或 DeepSeek。核对输入框左下角的模型，输入问题，点击箭头发送。Enter 发送，Shift + Enter 换行。真实请求消耗对应账户额度，Mock 只做模拟测试。
3. 点击输入框内的模型名称可选其他模型并新建独立会话。要续聊，从左侧历史会话搜索并选回原记录。切换页面不会停止后台任务，需要取消时点「停止」。刷新后可点「刷新历史」查看保存结果。
4. 验证记忆时，先发“记住代号蓝鲸 37，只回复收到”，再在同一会话问“刚才的代号是什么？”。

再次双击 `start-chat.cmd` 会重新构建前端并重启本项目的 8090 后端，无需寻找旧窗口。重启会停止正在生成的回答并请求取消运行中的任务，重要工作请等执行结束后再重启。看到“工作台已就绪”后刷新网页。若端口属于其他程序、Compose 后端运行中或旧进程清理超时，脚本会中止启动。只会重启由同目录新版脚本启动的工作台，不按端口结束未知进程。

脚本启动 Docker Desktop 和 MySQL，构建前端、应用迁移并运行本机服务。需要本机 CLI 已授权，详见下方「真实 CLI」。模型版本沿用各 CLI 的配置。8090 使用独立身份 `local-web-8090`，不与 8080 的默认 Mock 工作台混用聊天记录。请勿将本机入口转发到公网。

## 启动默认 Mock 工作台

在本目录执行。首次使用时从 `.env.example` 复制一份 `.env`，设置数据库密码，保留已有环境文件。两种方式选一种。

### Compose

```powershell
docker compose up -d --build --wait
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
```

确认版本为 0003，打开 [工作台](http://localhost:8080)。先等迁移完成再发消息。Nginx 将 /api 转发到后端，关闭响应缓冲，读取超时 180 秒。Compose 在后端容器内运行 Local，工作区使用 agent_workspaces 卷。升级前如旧容器中有重要文件，请先备份 /app/workspaces。重建容器会丢失内存引用。MySQL 历史保存在数据卷。

### 本机开发

使用 Python 3.12、uv、Node 22.23 和 MySQL 8。若已运行整套 Compose，先停止其中的 backend 和 frontend。

```powershell
docker compose up -d --wait mysql
Set-Location backend
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

另开终端进入 frontend，执行 `npm ci` 和 `npm run dev`，打开 [Vite 工作台](http://localhost:5173)。Vite 将 /api 转发到本机 8000。默认数据库端口 3307。

## 第 08 讲 · 任务调度与 Watchdog

只运行一个后端实例、一个进程，禁止多副本、多个 Uvicorn worker 或同时运行本机和 Compose 后端。已有 07 数据库按上文执行 `alembic upgrade head`，新增 [0003 的五张表](backend/migrations/versions/0003_tasks.py)。Windows 的 `start-chat.cmd` 会构建前端、执行迁移，使用独立身份 local-web-8090。聊天里临时切换模型不会改变任务 CLI。不要在不同部署间共用同一身份而切换工作区。

### 十分钟验证

1. 打开「任务 → 新建任务」，目标填“把会员门槛改为含 100 分”，选择会员功能，验收写“提供代码、变更说明和检查记录”。点击确认后切回工作台，再从任务列表打开。应看到 started、输出、finished、Mock 测试用量和三个下载链接。Mock 只生成固定示例，测试记录只核对表达式。
2. 选择内容资料，创建开放日草稿。对照 draft.md 和 sources.md 的 S01、S02，选择接受或要求修改。执行成功仍待审阅。返工创建新 ID、关联旧任务，工作区重新准备。聊天里可将草稿、最近需求或指定消息转为任务。点回答下方的「转为任务」会带入同一轮的用户需求，可勾选附带该轮回答。抽屉内可修改标题和目标，确认后才创建，取消不会清空聊天草稿。
3. 在独立测试环境设 `TASK_CONCURRENCY=1`、`TASK_WATCH=1`、`TASK_IDLE=3`、`RUNTIME_TIMEOUT=15` 后重启。用目标 `/slow` 占住名额，第二项可在排队时取消。第一项无输出只提醒一次，点停止后等待确认。另建一次不停止应得到 failed / timed_out。用 `/fail` 验证非零退出。默认总超时与静默阈值同为 120 秒，因此默认通常先超时。
4. 在 backend 运行 `uv run pytest -q tests/test_tasks.py`，临时 SQLite 覆盖写入故障、未领取和已领取重启、延迟句柄等情况，避免强杀本机进程。

### 跟踪执行

从 [Tasks.tsx](frontend/src/Tasks.tsx) 到 [tasks.py](backend/app/tasks.py) 的 enqueue。POST /api/v1/tasks 只提交 queued。随后 [Scheduler.dispatch](backend/app/scheduler.py) 调用 [claim](backend/app/task_store.py)，条件更新和唯一运行记录同时提交。Worker 调用第六讲 Runtime，独占事件流。任务页每 3 秒查询详情、增量事件和文件，离开或隐藏页面会暂停查询，后台继续执行。创建响应丢失时先刷新列表核对，重发会新建任务。

接口沿用课程的 /api/v1/tasks、详情、events、cancel、artifacts、文件 content、review 及 /api/v1/input-templates。事件分页默认 50、最大 100，next_cursor 为空表示本页已到末尾，额外提供 resume_cursor 供下次轮询。详情增加清理确认和运行配置。用量沿用聊天字段，最终累计快照不重复相加，缓存单列，未知值为 null。取消排队没有 Run，不能审阅。

### 配置和故障恢复

本机改项目 .env 后重启。Compose 已传入上述四个演示变量，其余需在 backend.environment 显式传入。默认每 5 秒扫描（TASK_SCAN），并发 2，Watchdog 每 30 秒巡检，静默超过 120 秒提醒，提交句柄期限 TASK_START_TIMEOUT 为 30 秒。运行时沿用 RUNTIME_AGENT、RUNTIME_ENV、CHAT_MODEL 和第六讲的工具权限。默认 mock + local，真实适配器的只读限制仍然有效，可能没有文件。Docker 插件需重建含新版 mock.py 的第六讲镜像并确认挂载权限。

TASK_TEMPLATE_ROOT 默认 backend/templates，部署时提供只读目录，仅复制白名单中的 member/member.py 或 article/sources.md，总上限 TASK_TEMPLATE_BYTES 为 10485760 字节。结果只登记 results 直接子文件，TASK_FILES 默认 20，TASK_FILE_BYTES 默认 5242880。TASK_OUTPUT 默认 1048576 字节，分别限制保存的输出和结果。文件按附件下载，请检查内容后使用。Local 仅用于受信任教学，目录和文本脱敏无法替代沙箱，勿提交凭据或敏感文件。

最终写入失败会暂停新领取，默认每 2 秒重试一次、最多 3 次（TASK_RETRY_DELAY、TASK_RETRIES）。恢复写入后记 interrupted，确认清理后才继续。重试耗尽或清理未确认时检查日志中的 Run ID、task_runs 的 workspace、resource 和数据库连接。Windows 可通过 Get-Process 核对进程与启动时间，Linux 用 ps，容器用 docker ps 和 docker inspect 核对挂载。先确认归属和外部操作，再人工处置并重启。服务重启会把旧运行记为 service_interrupted，不接管旧 CLI、不自动重跑，未领取任务继续排队。中断标记不能证明旧进程已经退出。

### 浏览器回归

在 backend 完成 uv sync、frontend 完成 npm ci 后，在 frontend 执行 `npm run test:ui`。脚本构建前端，在 127.0.0.1:18741 使用独立临时 SQLite 和 Mock，验证预填、提交、审阅、Markdown、模板重试、停止和窄屏布局。Windows 默认使用本机 Edge，其他系统需先安装 Playwright Chromium。任务列表额外返回 review_status 和 cleanup_confirmed，更新前端后请同步重启后端。

## 亲手验证

1. 新建聊天，发送“学”。最终只显示一次“Mock: 学”，刷新后内容相同，用量标为测试。
2. 在同一会话发送 `/slow`，等待“恢复测试会话”，点停止。取消后保留已收片段。此命令只在 Mock 下触发慢任务。
3. 再发送 `/slow`，关闭页面。重新打开并选择原会话，刷新历史可查看运行状态，仍可停止。未收到确认就断线时先核对历史，避免重复发送。切换会话不会重订阅旧流。
4. 在 backend 执行 `uv run pytest -q -rs`。Docker 插件测试需要本机已存在 06 的 Mock 镜像。在 frontend 执行 `node --experimental-strip-types --test stream.test.mjs`、`npm run format:check` 和 `npm run build`。

## 跟踪一次发送

从 [Chat.tsx](frontend/src/Chat.tsx) 的 send 进入 [chat.py](backend/app/chat.py)。[chat_store.py](backend/app/chat_store.py) 的 reserve 锁定会话并提交两条消息与一轮运行。Job.execute 独自读取 Runtime 事件。Job.save 用最终文本替换片段，finish 按本轮 ID 释放占用。数据库结构见 [0002](backend/migrations/versions/0002_chat.py)。

- 服务端可设置 CHAT_INPUT 和 CHAT_OUTPUT，默认分别为 32768 和 1048576 个 UTF-8 字节。06 另有限制单次展示和缓冲的配置。SSE 最多排队 128 条，满时丢弃展示队列并断流，后台继续读取和保存。空闲时每 15 秒发送心跳。
- 用量采用适配器声明的累计或增量口径。缓存项独立保留，不直接与输入相加。只采用 CLI 给出的实际美元费用，未配置价格估算，未知值及 Mock 费用保持 null。
- 保存失败时，浏览器收到 save_failed 和 saved=false。服务最多再写库 3 次，不重启 CLI。失败期间禁止继续发送。重试成功后刷新查看。
- 异常重启后，首次访问 Chat 会把遗留占用标为 failed / service_interrupted，保留历史并阻塞旧会话。内存中的未保存文本无法恢复。Mock 引用只在当前 Runtime 内有效，重启后旧引用恢复失败需新建聊天。Docker 临时环境不支持续聊。Codex 在 Local 的新聊天中保存线程 ID，后续调用 `codex exec --sandbox read-only --json resume <thread_id> -`。请保留原账号、工作区和 Codex 会话文件。旧版临时会话无法补回上下文，需新建聊天。第 06 课独立演示仍默认使用临时线程。
- 遇到 cleanup_unconfirmed 或 service_interrupted，先停止接收请求，按会话、运行时间、runtime_id 和工作区核对进程树、容器挂载及占用。无法确认归属时保持阻塞。确认旧资源已退出后优先新建聊天。确需解除时，管理员先备份，在停服状态核对所属身份、CLI、授权、工作区与实际可恢复的 CLI 引用，确认没有活动轮次，再在事务中锁定该行，仅在 current_run 为空且阻塞原因符合预期时清除 blocked，复查后提交。缺少恢复条件时保留原记录。

## 真实 CLI

仅在已授权费用和独立工作区中启用。本机安装对应 CLI 并以运行后端的账号完成授权。设置 RUNTIME_ENV=local，RUNTIME_ROOT 指向专用目录。Claude Code 使用 RUNTIME_AGENT=claude 和 RUNTIME_CLAUDE 可执行文件路径。DeepSeek 使用 RUNTIME_AGENT=deepseek，沿用 06 的 Claude Code 用户配置、DeepSeek 端点和模型。Codex 使用 RUNTIME_AGENT=codex，完成 codex login，必要时指定 RUNTIME_CODEX。CHAT_MODEL 可固定模型，Mock 请留空。凭据由 CLI 管理。Compose 镜像默认没有宿主机 CLI 和登录状态，未挂载 Docker Socket。
