# SuperAgent Python · 第 07 课

工作台支持新建会话、流式展示、停止和查询历史。默认使用 06 的 Mock CLI 子进程和 Local。仅用于受信任的本地教学环境，固定身份 `CHAT_OWNER=local` 和固定 Agent `superagent`。每个数据库只运行一个后端进程，避免另一个实例把正在执行的任务判成中断。

## 启动

在本目录执行。首次使用时从 `.env.example` 复制一份 `.env`，设置数据库密码，保留已有环境文件。两种方式选一种。

### Compose

```powershell
docker compose up -d --build --wait
docker compose exec backend alembic upgrade head
docker compose exec backend alembic current
```

确认版本为 0002，打开 [工作台](http://localhost:8080)。先等迁移完成再发消息。Nginx 将 /api 转发到后端，关闭响应缓冲，读取超时 180 秒。Compose 默认只传数据库和日志配置。Local 在后端容器内执行，容器重建后工作目录和内存引用可能丢失。MySQL 历史保存在数据卷。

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
- 异常重启后，首次访问 Chat 会把遗留占用标为 failed / service_interrupted，保留历史并阻塞旧会话。内存中的未保存文本无法恢复。Mock 引用只在当前 Runtime 内有效，重启后旧引用恢复失败需新建聊天。Docker 临时环境和 Codex 临时运行也不支持续聊。
- 遇到 cleanup_unconfirmed 或 service_interrupted，先停止接收请求，按会话、运行时间、runtime_id 和工作区核对进程树、容器挂载及占用。无法确认归属时保持阻塞。确认旧资源已退出后优先新建聊天。确需解除时，管理员先备份，在停服状态核对所属身份、CLI、授权、工作区与实际可恢复的 CLI 引用，确认没有活动轮次，再在事务中锁定该行，仅在 current_run 为空且阻塞原因符合预期时清除 blocked，复查后提交。缺少恢复条件时保留原记录。

## 真实 CLI

仅在已授权费用和独立工作区中启用。本机安装对应 CLI 并以运行后端的账号完成授权。设置 RUNTIME_ENV=local，RUNTIME_ROOT 指向专用目录。Claude Code 使用 RUNTIME_AGENT=claude 和 RUNTIME_CLAUDE 可执行文件路径。DeepSeek 使用 RUNTIME_AGENT=deepseek，沿用 06 的 Claude Code 用户配置、DeepSeek 端点和模型。Codex 使用 RUNTIME_AGENT=codex，完成 codex login，必要时指定 RUNTIME_CODEX。CHAT_MODEL 可固定模型，Mock 请留空。凭据由 CLI 管理。Compose 镜像默认没有宿主机 CLI 和登录状态，未挂载 Docker Socket。
