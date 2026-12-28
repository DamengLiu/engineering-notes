# 第 07 课｜Chat 聊天系统与多轮对话

在同一个 Mock 聊天里，你先发“你好”，再发 `/slow`，看到“恢复测试会话”后点了停止。第一条回复仍是“已完成”，第二条保留部分文字，标成“已取消”。**为什么能单独停掉第二轮，又能在刷新后找回两轮记录？**

[第 06 课笔记](./06-插件化运行时%20Agent%20Runtime.md) · [启动与验证](./README.md#start07) · [课程要求](../../materials/第2周：核心链路—控制面与工作入口/07-实现Chat-AI执行文档.md)

<details open style="margin:1.5em 0">
<summary><strong style="font-size:1.28em">全文目录</strong></summary>

<div style="margin:1em 0;line-height:1.8"><strong style="color:#70C9BC">第一节　整体认识与核心架构</strong><br>
<em>谁管理整段对话，谁负责这一次执行？</em><br>
　1.1　从终端走到工作台 · 1.2　整体架构与核心组件职责 · 1.3　八个对象，各自回答一个问题 · 1.4　两轮对话，哪些东西变了？</div>

<div style="margin:1em 0;line-height:1.8"><strong style="color:#70C9BC">第二节　核心执行链路</strong><br>
<em>从点击发送到刷新后读到答案，系统做了哪几次确认？</em><br>
　2.1　跟踪一次发送 · 2.2　为什么文字能逐段出现？ · 2.3　网页断开后，谁还在工作？</div>

<div style="margin:1em 0;line-height:1.8"><strong style="color:#70C9BC">第三节　数据设计与上下文管理</strong><br>
<em>刷新能看到历史，为什么还要单独验证模型记忆？</em><br>
　3.1　四张表怎么关联？ · 3.2　“蓝鲸37”实验验证了什么？ · 3.3　怎样读懂 Token 和费用？</div>

<div style="margin:1em 0;line-height:1.8"><strong style="color:#70C9BC">第四节　并发控制与异常恢复</strong><br>
<em>行锁已经释放，为什么第二个请求还是不能执行？</em><br>
　4.1　用户又补了一句，应该听哪一句？ · 4.2　两个窗口同时发送，谁能成功？ · 4.3　行锁和业务占用各管多久？ · 4.4　出了故障，先找最后成功的一步 · 4.5　回答已经生成，数据库却没写进去</div>

<div style="margin:1em 0;line-height:1.8"><strong style="color:#70C9BC">第五节　工程复盘与自查</strong><br>
<em>你能从页面现象判断该查哪一层吗？</em><br>
　5.1　读源码时抓住三条线 · 5.2　源码导航 · 5.3　复现实验 · 5.4　六个容易混淆的判断 · 5.5　合上笔记，试着回答</div>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第一节　整体认识与核心架构</strong></summary>

*谁管理整段对话，谁负责这一次执行？*

### 1.1　从终端走到工作台

第 05 课打通网页、后端和数据库。第 06 课让 Runtime 在终端演示中启动程序、读取输出、响应取消。第 07 课把这些能力接到网页，新增会话管理、逐段展示和历史查询。

本机入口 [8090](http://127.0.0.1:8090) 可新建 Mock、Codex、DeepSeek 会话。其中 Mock 只做测试回显。默认 Compose 入口 [8080](http://localhost:8080) 使用 Mock。两个入口使用不同的教学身份，列表分开。每个身份按单实例运行。

### 1.2　整体架构与核心组件职责

```text
React 工作台 ── 发送、停止、查历史 ──→ Chat 后端（FastAPI）
             ←── SSE 事件或 JSON ──┘       │
                                            ├── MySQL 保存对话和执行记录
                                            └── Runtime 管理本次执行
                                                 ├── 适配器  组装命令、解读输出
                                                 └── 执行环境  启动、停止、清理
```

以 DeepSeek 为例，**适配器**知道怎样让 Claude Code 使用 DeepSeek 配置、怎样读懂它输出的事件。**Local 执行环境**负责在指定工作目录启动程序。CLI 再与模型服务通信。适配器与执行环境共同完成一次运行，解决的是“怎么交流”和“在哪里运行”两个问题。

这样分工后，网页只需理解统一的聊天事件。更换 CLI 时，协议差异主要留在适配器里。当前 Codex 和 DeepSeek 使用 Local，Docker 临时执行环境用于 Mock 等验证，不支持跨容器续聊。

### 1.3　八个对象，各自回答一个问题

| 对象 | 你想知道什么 | 在项目中的作用 |
| --- | --- | --- |
| Session | 打开的是哪段聊天？ | 关联身份、标题、CLI 和工作区 |
| Message | 谁说了什么？ | 每轮一条用户消息、一条助手消息 |
| Chat Run | 这次发送处理得怎样？ | 串起两条消息、业务状态和用量 |
| Runtime Run | 底层实际执行的是哪次任务？ | 拿到句柄后才能将执行 ID 关联到 Chat Run |
| Handle | 怎么读取或停止这次执行？ | 后端在内存中用它读事件、请求取消、等结果 |
| CLI 会话引用 | CLI 应找回哪段上下文？ | 指向可恢复的 CLI 会话 |
| Workspace | CLI 在哪个目录运行？ | 同一聊天沿用独立工作目录 |
| Usage | 这轮消耗多少？ | 记录已知用量、费用及来源 |

### 1.4　两轮对话，哪些东西变了？

下面用简写还原开头的实验。表中的句柄名称只用来区分对象。

| 用户输入 | 平台会话 | Chat Run | 消息对 | Runtime Run / 句柄 | CLI 引用 | 结果 |
| --- | --- | --- | --- | --- | --- | --- |
| 你好 | S1 | R1 | M1、M2 | T1 / H1 | 获得 C1 | 已完成 |
| /slow | S1 | R2 | M3、M4 | T2 / H2 | 传入 C1 | 已取消 |

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　为什么同一段聊天要有两种 Run 和两个句柄？</strong></summary>

Chat 先记下 R2，随后才向 Runtime 提交。如果工作目录检查失败，R2 仍需记录失败，此时可能根本没有 T2。提交成功后，H2 只控制第二轮。第一轮的 H1 可以释放，续聊靠 C1 找回上下文。

</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第二节　核心执行链路</strong></summary>

*从点击发送到刷新后读到答案，系统做了哪几次确认？*

### 2.1　跟踪一次发送

在 DeepSeek 会话中发送“请帮我制定一份七天 Python 学习计划”。顺着箭头读，尤其注意两次写库的位置。

```text
网页           Chat 后端                 MySQL              Runtime / CLI
 │── POST ───→│── 锁会话、查占用 ──────→│
 │            │── 建本轮和两条消息 ────→│
 │            │←─ 提交成功，释放行锁 ───│
 │            │── accepted 入展示队列
 │            │── 后台提交任务 ────────────────────────────→│
 │            │←─ 取得句柄，关联 Runtime Run ID ────────────│
 │←─ SSE ─────│←─ 启动事件、回复片段、用量和结果 ──────────│
 │            │── 保存最终结果，更新占用 →│
 │←─ finished │←─ 提交成功 ─────────────│
 │── GET ────→│── 查询历史 ────────────→│
 │←─ 已保存的消息与状态 ────────────────│
```

第一次写库时，助手消息允许为空。第二次写库时，Chat 填入最终文本，保存状态、CLI 引用与用量。若 CLI 同时给出片段和可靠的完整答案，完整答案会替换累计文本，避免重复拼接。

### 2.2　为什么文字能逐段出现？

网页用 `fetch` 发一次 POST，后端保持 HTTP 响应开放，按 SSE（服务器发送事件）格式陆续发送数据。每个事件都有类型、会话 ID、本轮 ID、序号和具体数据。

| 事件 | 能确认什么 |
| --- | --- |
| `accepted` | 初始记录已提交，前端可以清空草稿 |
| `started` | CLI 已启动，页面显示生成中 |
| `output` | 有可展示的片段，前端追加文字 |
| `usage` | 收到用量信息，具体字段可能缺失 |
| `error` | 出现异常，查看错误类别 |
| `finished` | 本轮处理有了结果，分别检查 `status` 和 `saved` |

**拿到句柄只说明可以跟踪任务。** 若启动失败，可能直接从等待启动进入失败，根本看不到 `started`。

### 2.3　网页断开后，谁还在工作？

[Job.execute](../../SuperAgent-Python/backend/app/chat.py) 是 Runtime 事件的唯一读取者。它把展示事件放进队列，让 `Job.stream` 送给网页，同时保留后台保存结果所需的数据。队列上限为 128 条，满载时关闭展示流，后台继续处理。

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　刷新、点击停止和后端崩溃，各会切断什么？</strong></summary>

刷新断开展示流，重新打开只查历史，不会接回旧流。点击停止会让 Chat 找到本轮句柄并请求取消，等到最终状态才能确认。后端崩溃则会丢失内存中的句柄与未保存结果，恢复办法见第四节。

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　网页已经看到文字，为什么结束后还要查历史？</strong></summary>

屏幕上可能只有片段。重新查询可以拿到保存后的最终文本、状态和用量。即使已看到完整文字，也要检查 saved 才能判断保存是否成功。

</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第三节　数据设计与上下文管理</strong></summary>

*刷新能看到历史，为什么还要单独验证模型记忆？*

### 3.1　四张表怎么关联？

```text
chat_sessions  S1
  ├── chat_runs  R1 ──┬── chat_messages  M1 用户“你好”、M2 助手“Mock: 你好”
  │                   └── chat_usage     R1 测试输入 3、输出 2
  └── chat_runs  R2 ──┬── chat_messages  M3 用户“/slow”、M4 助手“恢复测试会话”
                      └── chat_usage     R2 未报告的用量留空
```

一个会话有多轮执行，每轮关联两条消息，最多一条用量记录。按会话 ID 查整段历史，按 Run ID 追查某次取消或费用。保存记录时，用户和助手消息各有独立的 Message ID。

### 3.2　“蓝鲸37”实验验证了什么？

第一轮请 DeepSeek 记住“蓝鲸37”，第二轮只问“刚才的代号是什么？”你得到“蓝鲸37”。这说明第二轮利用到了上文。刷新能看到第一轮，只能验证网页找得回记录。

当前项目会把数据库中的 CLI 引用传给 Runtime。Codex 从 `thread.started` 取得线程 ID，下一轮用 `exec resume` 恢复。DeepSeek 经 Claude Code 使用 `--resume`。点击另一个模型按钮会新建会话，继续原话题要在列表里选回原会话。

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　为什么 workspaces 里的空目录也要保留？</strong></summary>

数据库保存消息和引用，CLI 自己管理会话状态。恢复时还要找到原工作路径及相应的会话文件。工作目录即使为空，仍可能被数据库引用。若恢复失败，系统保留历史并提示新建聊天。

</details>

### 3.3　怎样读懂 Token 和费用？

此前一次 Codex 实测中，只要求记住短代号，首轮就报告输入 23,464、输出 5。输入可能包含系统提示、工具说明和上下文。缓存读取与输入可能重叠，按 CLI 口径解释。

- **同一轮**多次报告累计输出 100、220、220，最终记 220。明确报告增量 100、120 时才相加。
- **不同轮**按 Run ID 统计。若两轮已知费用合计 0.05 美元，另一轮为 `NULL`，只能报告已知金额和缺失笔数。当前项目记录 CLI 报告的费用，不自行估价。

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第四节　并发控制与异常恢复</strong></summary>

*行锁已经释放，为什么第二个请求还是不能执行？*

### 4.1　用户又补了一句，应该听哪一句？

第一条是“制定学习计划”，五秒后又补充“只安排七天”。最新需求值得优先考虑，但第一轮可能已在生成。换成“删掉刚才方案的第三部分”，第二轮甚至要等第一轮写出第三部分。

| 处理方式 | 适用条件与代价 |
| --- | --- |
| 并行 | 独立任务可以并行，共用上下文时可能发生冲突 |
| 拒绝 | 当前项目同一会话返回 409，让用户决定等待还是停止 |
| 排队 | 保留先后顺序，可能继续执行用户已不需要的任务 |
| 自动取消 | 适合明确约定以最新输入为准的产品，可能误停有价值的工作 |

### 4.2　两个窗口同时发送，谁能成功？

如果 A 和 B 都先查到空闲，再分别创建运行，两次检查都会通过。这就是竞态条件。[reserve](../../SuperAgent-Python/backend/app/chat_store.py) 在同一短事务内锁定会话行、检查状态、创建记录并写入占用。

```text
时间 ↓    请求 A                         请求 B（同一会话）
          获得 S1 行锁
          检查空闲                       请求同一行锁，等待
          建 R1、两条消息，写入 R1
          提交事务，释放行锁 ──────────→ 获得行锁
          后台执行中                     读到 current_run = R1
                                         返回 409，结束事务
          保存成功、确认结束
          清空 current_run               此后可重新发送
```

### 4.3　行锁和业务占用各管多久？

酒店前台办理入住时，要防止两个人把同一间房同时分出去。办完手续，前台就能接待下一位客人，房间仍显示已入住。

| 机制 | 保护什么 | 何时释放 |
| --- | --- | --- |
| 数据库行锁 | 检查和写入之间不被另一请求抢占 | 本次事务提交或回滚 |
| `current_run` | 标明哪一轮正在占用会话 | 正常收尾时，按本轮 ID 核对并清空 |

**能拿到锁，只代表轮到你检查房态。** 不必在模型生成期间一直占用数据库连接。即使占用字段为空，还要看有没有阻塞原因。

### 4.4　出了故障，先找最后成功的一步

| 故障发生在哪里 | 项目怎么处理 |
| --- | --- |
| 创建初始记录失败 | 整组回滚，不启动 CLI |
| CLI 启动或执行失败、超时 | 保留用户消息和已收到的可展示内容，记录最终状态 |
| 用户停止或浏览器断开 | 前者请求取消，后者只结束展示 |
| 资源清理无法确认 | 记录阻塞原因，防止继续发送 |
| 服务突然崩溃 | 重启后首次访问 Chat，遗留占用标记为执行中断并阻塞，不自动重跑 |

### 4.5　回答已经生成，数据库却没写进去

网页看到了方案 A。此时再调用模型可能得到方案 B，既可能重复计费，又让用户刷新后看到另一份答案。如果任务还会发送邮件，重新执行可能把邮件发两遍。

**优先重试失败的那一步。** Chat 保留方案 A，报告 `save_failed` 和 `saved=false`，阻止续聊，仅重试写库，最多再试 3 次。成功后刷新查看，仍失败则保持阻止。此时若进程崩溃，内存中的 A 可能丢失。

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　为什么 status=succeeded 和 saved=false 可以同时出现？</strong></summary>

前者说明模型执行成功，后者说明最终事务没有确认成功。SSE 送达的文字只能证明展示链路工作过。执行、展示、保存要分别判断。

</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第五节　工程复盘与自查</strong></summary>

*你能从页面现象判断该查哪一层吗？*

### 5.1　读源码时抓住三条线

分层让 CLI 差异留在适配器中。异步任务让执行与展示各自推进。短事务和按轮保存让系统能定位失败环节，减少重复执行。

### 5.2　源码导航

| 追踪顺序 | 文件与阅读入口 |
| --- | --- |
| 发送与重查 | [Chat.tsx](../../SuperAgent-Python/frontend/src/Chat.tsx) 的 send、refresh |
| 接收与占用 | [chat.py](../../SuperAgent-Python/backend/app/chat.py) 的 send → [chat_store.py](../../SuperAgent-Python/backend/app/chat_store.py) 的 reserve |
| 执行与续聊 | [Runtime.submit](../../SuperAgent-Python/backend/app/runtime/__init__.py) → [适配器的 command、parse](../../SuperAgent-Python/backend/app/runtime/protocol.py) |
| 展示与保存 | [stream.ts](../../SuperAgent-Python/frontend/src/stream.ts) 的 events 解析展示流。后台由 Job.save 调用 finish 写入[四张表](../../SuperAgent-Python/backend/app/db/chat.py) |

### 5.3　复现实验

按 [README 7.3](./README.md#verify07) 先做 Mock 的刷新与停止，再用不同代号验证两种真实 CLI。前者看保存和取消，后者看上下文是否延续。真实调用消耗账号额度。

### 5.4　六个容易混淆的判断

| 看到的现象 | 还要确认什么 |
| --- | --- |
| 拿到句柄 | 是否收到 started |
| 换了 Run | 是否沿用 CLI 引用 |
| 历史还在 | 追问能否用到上文 |
| SSE 断开 | 后台是否仍在执行 |
| 行锁释放 | 会话是否空闲且未阻塞 |
| 网页有答案 | 最终结果是否保存成功 |

### 5.5　合上笔记，试着回答

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　① 新增一种模型，先改哪里？</strong></summary>

先看现有 CLI 能否通过配置支持。协议不同再增加适配器，并检查后端允许列表和前端选择入口。

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　② 从点击发送到刷新后看到回答，哪些步骤不能漏？</strong></summary>

先锁定会话并提交初始记录，再由后台通过句柄读取运行事件，SSE 传递片段。最后保存结果和用量，网页重查历史。

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6">Q&A　③ 模型执行成功，最终写库失败，还要再生成一次吗？</strong></summary>

保留原结果，重试保存。先判断哪一步失败，再决定重试范围，尤其要避免重复产生费用或外部操作。

</details>

**通往第 08 课**　如果连持有句柄的后台进程都消失了，谁来发现任务已经失去响应？又怎样判断它能否安全重试？这正是任务调度与 Watchdog 要解决的问题。

</details>
