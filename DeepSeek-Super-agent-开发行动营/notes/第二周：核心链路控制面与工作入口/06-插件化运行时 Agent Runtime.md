# 第 06 课｜插件化运行时 Agent Runtime

给 Agent 发一句“分析会员提醒规则”，在它回答到一半时按下停止。谁收到这条指令？怎么知道它真的停了？

[课程要求](../../materials/第2周：核心链路—控制面与工作入口/06-插件化运行时-AI执行文档.md) · [本机启动与验收](./README.md#start06) · [最小示例](../../homework/runtime-demo/demo.py)　·　在 PyCharm 中打开源码，按 `Ctrl+G` 跳到标注行。

<details open style="margin:1.5em 0">
<summary><strong style="font-size:1.28em">全文目录</strong></summary>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第一节　整体认识</strong><br>
<em>第 05 课已经能收到请求，为什么还需要 Runtime？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
1.1　从一次请求说起　 ·　1.2　容易卡住的几个概念
</div>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第二节　插件化设计</strong><br>
<em>换一个 AI 工具，和把任务搬进容器，需要改同一段代码吗？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
2.1　选谁来执行　 ·　2.2　选在哪里运行
</div>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第三节　一次任务的运行过程</strong><br>
<em>拿到句柄、看到第一条输出、执行成功，分别发生在什么时候？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
3.1　跟着三行代码走　 ·　3.2　读懂一次真实的 Mock 日志　 ·　3.3　停止显示和停止执行有什么区别
</div>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第四节　动手验证</strong><br>
<em>不用模型额度，能验证到哪一步？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
4.1　从最小示例到 Docker　 ·　4.2　让两个真实 Agent 回答同一个问题
</div>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第五节　工程复盘</strong><br>
<em>遇到异常时，先看哪一层？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
5.1　启动失败，先找最后成功的一步　 ·　5.2　从一行提问到十几条输出
</div>

</details>

---

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第一节　整体认识</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">第 05 课已经能收到请求，为什么还需要 Runtime？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">1.1　从一次请求说起</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

上一课点击“重试”，后端查完数据库就能返回健康状态。这次，Agent 可能先读文件，再调用模型和工具，几十秒后才给出回答。等待期间，用户还想看到进度、随时停止。

直接调模型 API 时，应用可以自己组织每轮工具调用。本项目让 **Agent CLI**（命令行程序）负责这轮工作，Python 的 **Runtime** 负责启动它、听它输出、在必要时停止它。

```text
控制面提交目标和工作目录
          ↓
Runtime ──┬── Agent 适配器：用什么命令，怎样读懂回答
          └── 执行环境：在哪里启动，怎样停止
          ↓
CLI 进程输出消息 → Runtime 整理成事件和最终结果
```

</div>
</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">1.2　容易卡住的几个概念</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

**运行句柄（RunHandle）到底是什么？** 想象点餐后拿到一张取餐单。单号能标识这份订单，凭单还能查进度、申请取消。代码里的 `handle.id` 是单号，`handle` 则是能执行这些操作的 Python 对象，项目里叫 `Handle`。

- **异步**　如果提交时一直等到答案生成才返回，你就没机会通过句柄中途叫停。这里先拿句柄，稍后再等结果。
- **父子进程**　运行示例的 Python 是父进程，它启动的 Mock CLI 是另一个独立程序。两边的进程号不同。
- **输入与输出**　可以把 `stdin`、`stdout`、`stderr` 理解为输入、正常输出、诊断信息三条通道。看到诊断信息时，还要结合最终状态判断成败。
- **流式输出与 SSE**　CLI 边生成边输出，Runtime 边读边发事件。第 07 课才通过 SSE 把这些消息从后端持续推给浏览器。

</div>
</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第二节　插件化设计</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">换一个 AI 工具，和把任务搬进容器，需要改同一段代码吗？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">2.1　选谁来执行</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

在 [protocol.py](../../SuperAgent-Python/backend/app/runtime/protocol.py) 看各个适配器。每个 CLI 接受的参数、返回的消息格式都可能不同。适配器把统一请求翻译成命令，再把输出翻译成项目认识的事件。

| 选择 | 在本项目中怎么用 |
|---|---|
| Mock | 按剧本输出，能重复模拟成功、失败和慢任务，不消耗模型额度 |
| Claude Code | 通过 `claude` 命令执行任务 |
| Codex | 通过 Codex CLI 执行，使用自己的登录配置 |
| DeepSeek | 复用配置了 DeepSeek 的 Claude Code，启动的仍是 `claude` |

</div>
</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">2.2　选在哪里运行</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

[environments.py](../../SuperAgent-Python/backend/app/runtime/environments.py) 负责进程或容器的启动和停止。用同一个 Mock 分别跑 Local 和 Docker，就能单独验证环境切换。

| 环境 | 隔离方式 | 本课 |
|---|---|---|
| Local | 在宿主机直接启动进程，调试方便 | 已实测 |
| Docker | 容器限制可见文件与资源，共享容器宿主的内核 | 用 Mock 实测 |
| gVisor | 用用户态内核处理大量系统调用 | 概念对照 |
| microVM | 用轻量虚拟机提供独立客户机内核 | 概念对照 |

**换工具时先看适配器，换运行位置时先看环境。** 两者可以分别扩展，但实际组合还要满足镜像、程序和凭证要求。Mock 镜像通过验收，只能证明这条 Mock 链路可用。

</div>
</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第三节　一次任务的运行过程</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">拿到句柄、看到第一条输出、执行成功，分别发生在什么时候？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">3.1　跟着三行代码走</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

打开 [命令行入口](../../SuperAgent-Python/backend/app/runtime/__main__.py)，从第 138 行提交请求，再看第 43 行如何读事件。下面把分散的步骤放在一起，省略展示逻辑。

```python
handle = await runtime.submit(req)    # 提交并拿到句柄
async for event in handle.events():   # 有新消息就处理
    print(event)
result = await handle.wait()          # 等待最终结果
```

[Runtime.submit](../../SuperAgent-Python/backend/app/runtime/__init__.py)（第 36 行）先检查工作目录和插件配置。检查失败时拿不到句柄。通过后任务排入事件循环，随后由 `Handle.run`（第 297 行）负责执行。**此时即使已有运行 ID，CLI 仍可能启动失败。**

</div>
</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">3.2　读懂一次真实的 Mock 日志</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

这次本地复跑产生了 5 条事件。同一个 `run_id` 表示同一次任务，`seq` 表示先后顺序。

```text
1  started   开始执行
2  output    开始测试
3  output    分析会员提醒规则
4  usage     模拟用量，输入 3、输出 2
5  finished  本次运行结束
```

事件告诉我们“刚才发生了什么”，最终结果回答“整件事办成了吗”。看到 `finished` 后仍要看 `status`。这次是 `succeeded`，退出码为 0。支持恢复的 Agent 还会返回会话标识，供下一次运行接着聊。一次会话可以包含多次运行。

</div>
</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">3.3　停止显示和停止执行有什么区别</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

跳出读消息的循环，只会让主程序不再读。主动停止要调用 `handle.cancel()`，然后用 `wait()` 确认结果。用户取消对应 `cancelled`，超过时间限制对应 `timed_out`。

CLI 还可能启动其他程序，形成进程树。项目在 Windows 上用 [Job 对象](../../SuperAgent-Python/backend/app/runtime/windows_job.py) 管理这组进程。若结果里 `possibly_running` 为真，说明退出尚未确认，还需检查资源。

</div>
</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第四节　动手验证</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">不用模型额度，能验证到哪一步？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">4.1　从最小示例到 Docker</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

在 `SuperAgent-Python/backend` 目录打开 PowerShell，使用已安装依赖的虚拟环境。以下四组实验均使用 Mock。

```powershell
$py = ".\.venv\Scripts\python.exe"

# ① 对比正常结束与第二条消息后取消，观察父子进程号和退出码
& $py ../../homework/runtime-demo/demo.py
& $py ../../homework/runtime-demo/demo.py --cancel

# ② 对比连续正文与上面的 5 条原始事件
& $py -m app.runtime --agent mock --env local
& $py -m app.runtime --agent mock --env local --verbose

# ③ 验证主动取消和超时
& $py -m pytest tests/test_runtime.py -k test_stop -q

# ④ 启动 Docker Desktop 并准备好 Mock 镜像后执行
& $py -m pytest tests/test_runtime_docker.py -v -rs
```

本次复跑时，最小示例收到第二条消息后取消，退出码为 1；正式 Runtime 的停止测试通过。两者分别观察操作系统退出码和业务状态。Docker 在此前 Windows 实验中通过（1 passed，12.07 秒）。若显示 `SKIPPED`，请先按[镜像构建步骤](./README.md#build06)检查引擎与镜像。

</div>
</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">4.2　让两个真实 Agent 回答同一个问题</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

第 ⑤ 个实验沿用之前的实测记录。以下命令会调用真实模型并消耗额度，需先配置好两个 CLI 的访问环境。

```powershell
$q = "什么是 Agent Runtime？只用一句不超过40字的中文回答，不使用工具，不读取文件。"
& $py -m app.runtime --env local --agent codex --goal $q
& $py -m app.runtime --env local --agent deepseek --goal $q
```

| 单次实测 | 耗时 | 输入 / 输出 Token | 文本事件 |
|---|---:|---:|---:|
| Codex | 12.55 秒 | 19,383 / 22 | 1 条 |
| DeepSeek | 5.25 秒 | 2,689 / 524 | 17 条 |

两次都成功退出。Codex 提到了任务执行、工具调用和状态管理，DeepSeek 强调调用模型与工具完成任务。两边的统计口径和上下文可能不同，单次结果只用来观察执行差异。

</div>
</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第五节　工程复盘</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">遇到异常时，先看哪一层？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">5.1　启动失败，先找最后成功的一步</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

**Docker 有时跳过，有时启动失败。** 跳过时检查引擎和预构建镜像。若日志已走到 `docker create` 并出现 `access_denied`，就检查 Windows 临时目录的挂载权限。项目还隔离了 pytest 工作区。相同终端重跑也曾成功，仅凭终端名称无法判断原因。

**终端已登录，Codex 仍然超时。** 这次查到 Runtime 的环境变量白名单漏了代理。修复后按需传递代理和 `CODEX_HOME`，保留对数据库密码等无关配置的隔离。可用 `& $py -m app.runtime --agent codex --env local --check` 先检查登录状态。

</div>
</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">5.2　从一行提问到十几条输出</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

**为什么短问题用了 19,383 个输入 Token？** CLI 还可能带入系统指令、工具说明与项目上下文。其中报告了 11,392 个缓存读取 Token。仅靠用量汇总，无法精确分摊每一项。优化时可以固定问题，对比不同工作目录和工具配置。

**为什么 DeepSeek 一两个字就换行？** 之前终端把每个输出片段连同运行 ID 一起打印。现在默认把片段连续显示，排查时加 `--verbose` 仍能看原始事件。显示方式变了，模型用量不会因此减少。

**留一道自查题**　把第 ② 组命令加上 `--scenario fail`。还能看到 `finished` 吗？找到最终状态和退出码，再想想第 07 课的聊天页面应该在什么时候提示用户“生成失败”。

> **实测对照**　第 6 条事件仍是 `finished`，但状态为 `failed`，错误为 `nonzero_exit`，退出码为 7。页面应按最终状态提示失败。

</div>
</details>

</details>
