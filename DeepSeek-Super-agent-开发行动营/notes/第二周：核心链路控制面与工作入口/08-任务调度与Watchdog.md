# 第 08 课｜任务调度与 Watchdog

“满 100 分就算达标。”这句话在聊天里说清楚了，接下来还要改代码、做检查、交付结果。

**把工作交给 Agent 以后，平台怎么安排执行、处理意外？等我回来，又该凭什么验收？**

[第 07 课笔记](./07-Chat聊天系统与多轮对话.md) · [启动与实验](./README.md#start08) · [课程要求](../../materials/第2周：核心链路—控制面与工作入口/08-任务调度与Watchdog-AI执行文档.md)

<details open style="margin:1.5em 0">
<summary><strong style="font-size:1.28em">全文目录</strong></summary>

<strong style="color:#70C9BC">第一节　任务系统概览</strong><br>
<em>Chat 已经能在后台运行，为什么还需要 Task？</em>

- 1.1　Chat 与 Task
- 1.2　整体架构与执行流程

<strong style="color:#70C9BC">第二节　任务模型与事务设计</strong><br>
<em>一张工作单什么时候才有执行记录？断电后还能再领吗？</em>

- 2.1　Task、TaskRun 与数据关系
- 2.2　创建事务与领取事务
- 2.3　并发竞争与崩溃恢复

<strong style="color:#70C9BC">第三节　异步执行与并发控制</strong><br>
<em>只有两个空位，调度器怎样让十项工作轮流执行？</em>

- 3.1　Scheduler 与并发控制
- 3.2　Worker 与 Runtime

<strong style="color:#70C9BC">第四节　运行监督与故障处理</strong><br>
<em>任务没动静、停不下来，或结果没存好，怎么判断下一步？</em>

- 4.1　Watchdog 与超时机制
- 4.2　任务取消机制
- 4.3　任务执行与数据一致性
- 4.4　资源清理与调度恢复

<strong style="color:#70C9BC">第五节　任务交付与验收</strong><br>
<em>任务页显示执行成功，还要看什么才能接受结果？</em>

- 5.1　文件交付、人工审阅与返工

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第一节　任务系统概览</strong></summary>

### 1.1　Chat 与 Task

[会员样例](../../SuperAgent-Python/backend/templates/member/member.py) 里有一行判断：`return points > 100`。积分恰好是 100 的会员，差这一分就被挡在了门外。

在 Chat 里，很快就能讨论出怎么改。可要是今天有十项工作，机器一次只能跑两项，关掉网页之前，至少得把剩下八项安排好。

这就用到了 **Task，一张可以排队、跟踪和验收的工作单**。从聊天转为任务时，先把讨论结果写清楚。

> **目标**　会员积分达到 100 分即可通过。\
> **验收要求**　交付修改后的代码、变更说明，以及 99、100、101 分的检查结果。

确认创建后，Worker 按这张工作单执行。来源会话只保留关联，后续聊天也不会改写已提交的目标。

### 1.2　整体架构与执行流程

![从保存工作单到启动 CLI，MySQL 保存记录，Watchdog 巡检 Worker](./images/08-flow.svg)

沿着上排读：Task Service 保存工作单，Scheduler 有空位才领取，Worker 调用第 06 课的 Runtime 启动 CLI。

下排两个组件贯穿执行过程。MySQL 保存队列和运行记录，Watchdog 定期检查进展。文件留在独立工作区，等用户回来审阅。

---

#### Q&A｜为什么需要调度器

**Q1.** 第 07 课已经用 `asyncio.create_task()` 实现了后台执行，关闭浏览器也不影响运行。为什么还需要 Scheduler 和数据库任务队列？

<details>
<summary><strong style="color:#9ABCE6">展开参考答案与解析</strong></summary>

**A1　关掉网页和关掉后端，丢失的东西不同。**

关掉网页，后端的协程还在运行。后端进程退出，内存中的协程也会消失。假设十项工作只来得及启动两项，剩余八项靠数据库里的排队记录才能找回来。

Scheduler 决定按什么顺序领、一次领几项。领到工作后，仍然用 `create_task()` 安排 Worker。

</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第二节　任务模型与事务设计</strong></summary>

### 2.1　Task、TaskRun 与数据关系

刚提交的会员任务 A 还在排队。此时数据库里有一张 Task，**还没有 TaskRun**。

工作单回答“用户交了什么活”，执行记录回答“平台接手后发生了什么”。排队时取消，只需更新工作单。执行结束后，Run 仍要保留，供用户回看结果。

<details>
<summary><strong style="color:#9ABCE6">看表结构　五张表怎么关联？</strong></summary>

```text
tasks  工作单
└─ task_runs  领取时创建，每项最多一条
   ├─ task_events     执行事件，按序号回看
   ├─ task_usage      用量和来源
   └─ task_artifacts  交付文件的索引
```

打开[数据模型](../../SuperAgent-Python/backend/app/db/tasks.py)，先找 `task_runs.task_id` 的唯一约束，再顺着 `run_id` 找到过程、用量和文件。同一张工作单最多有一条执行记录，返工会另建任务。

</details>

### 2.2　创建事务与领取事务

**创建时**，[任务接口](../../SuperAgent-Python/backend/app/tasks.py) 写入状态为 `queued` 的工作单，提交后通知调度器。哪怕通知丢了，下一轮扫描也能找到它。

**领取时**，[claim()](../../SuperAgent-Python/backend/app/task_store.py) 要把两件事放进同一笔事务：

![领取事务提交后进入运行，插入失败回滚则保留排队状态](./images/08-claim.svg)

只有“改成运行中”和“创建执行记录”一起提交，Worker 才能启动 Runtime。

<details>
<summary><strong style="color:#9ABCE6">看源码　为什么不能先查到 queued，再直接更新？</strong></summary>

读取队列时，另一项操作可能也选中了 C。关键是写入时再检查一次。下面是领取操作的简化 SQL。

```sql
UPDATE tasks SET status = 'running'
WHERE task_id = 'C' AND status = 'queued';
```

更新 1 行才插入 Run。更新 0 行就放弃本次领取。比如用户先取消了 C，条件就不再成立；若领取先提交，取消请求则转交给 Worker。

UPDATE 完成后仍持有行锁，直到事务提交或回滚。等提交成功再调用 Runtime，避免把几分钟的模型执行时间算进数据库事务里。

</details>

### 2.3　并发竞争与崩溃恢复

领取和取消都要求 C 仍在排队。谁先提交，谁就改变了这个条件。服务突然断电时，重启后的程序也得先查清楚，**上一次领取有没有提交**。

本课以领取事务的提交为界。服务重启后，未领取的继续排队；已领取但没有最终结果的标为中断；已经结束的保留原结果。

本课选择每个任务 ID 最多执行一次，代价是个别任务可能一次也没跑。重复提交创建请求会生成两个 ID，两张工作单仍可能各执行一次。

---

#### Q&A｜任务 C 还能再领吗

**Q1.** 最大并发为 2。依次完成下面的操作，每一步之后，Task 和 TaskRun 各有多少条记录？

1. 提交 A、B、C、D，调度器尚未领取。
2. 领取 A、B。
3. 取消排队中的 D。
4. A 完成，成功领取 C。

下面两题都从第 3 步结束后开始，分别考虑领取 C 时发生的意外。

**Q2.** 更新 C 的状态成功，插入 TaskRun 失败，事务正常回滚。C 应该是什么状态？这次能启动 Runtime 吗？

**Q3.** 领取事务已提交，恰好在调用 Runtime 前断电。重启后，C 应该恢复为 queued，还是标记为 interrupted？

<details>
<summary><strong style="color:#9ABCE6">展开参考答案与解析</strong></summary>

**A1　数的是累计记录，不是正在运行的数量。**

| 操作完成后 | Task | TaskRun |
| --- | ---: | ---: |
| 提交四项 | 4 | 0 |
| 领取 A、B | 4 | 2 |
| 取消 D | 4 | 2 |
| A 完成，领取 C | 4 | 3 |

D 没有被领过，A 的执行记录也不会因为结束而删除。

**A2　C 仍为 queued，这次不能启动 Runtime。** 回滚撤销了状态更新，Run 仍只有 A、B 两条。没有人取消 C，下一轮可以再领。

**A3　C 标记为 interrupted，不自动重跑。** 做题时知道断电发生在哪一秒，重启后的程序却只看到“已领取，缺少启动信息”。如果 CLI 已经启动、还没来得及写回，也会留下同样的记录。

就像 M10 重启指令发出后丢了回执，直接再发一次可能让服务器重启两遍。先核实现场，才能判断工作是否还需要做。

</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第三节　异步执行与并发控制</strong></summary>

### 3.1　Scheduler 与并发控制

上一节解决了同一项工作被争抢的问题。十张不同的工作单仍然可以各领一次，谁把其中八张留在队列里？

[Scheduler.dispatch()](../../SuperAgent-Python/backend/app/scheduler.py) 先检查运行集合 active，有空位才领取。排队顺序由创建时间和任务 ID 决定。创建任务可以立即唤醒调度器，平时默认每 5 秒扫描一次。

假设 A、B、C 各需要 10、20、30 秒，主要时间都在等外部操作。

```text
第  0 秒   A、B 开始，C 等待
第 10 秒   A 收尾完成，C 接手空位
第 20 秒   B 完成，C 继续
第 40 秒   C 完成
```

这里的关键是，A 等待外部操作时，调度循环还能继续安排 B。当前工程用异步锁保护领取过程，名额只在一个后端进程内有效。

### 3.2　Worker 与 Runtime

回到 A。领取成功时，页面已经显示“运行中”，Worker 可能还在复制会员样例。要确认 CLI 真正启动，可以找第一条 `started` 事件。

在 [Worker 源码](../../SuperAgent-Python/backend/app/scheduler.py) 里，沿着三个方法就能跟完这次执行。

- **execute**　准备独立目录，把目标和验收要求交给 Runtime，拿到运行句柄。
- **consume**　持续读取事件，更新最近活动时间，保存输出。
- **run**　组织整个过程，最后汇总文件、用量和执行结果。

[Runtime 的事件流](../../SuperAgent-Python/backend/app/runtime/__init__.py) 只能由一个消费者读取。这里由 Worker 独占，任务页默认每 3 秒查询一次已保存的记录。关掉网页，轮询停了，Worker 仍在工作。

---

#### Q&A｜并发控制放在哪里

**Q1.** 领取 A 后，调度循环直接执行 `await worker(A)`，和调用 `asyncio.create_task(worker(A))` 有什么区别？如果希望 A、B 并发执行，该选哪一种？

**Q2.** 最大并发为 2。先领取全部 10 项任务，创建 10 条 Run，再用 `Semaphore(2)` 限制实际执行数量。看起来只有两项在跑，设计有什么问题？此时服务崩溃会怎样？

<details>
<summary><strong style="color:#9ABCE6">展开参考答案与解析</strong></summary>

**A1　关键看调度循环自己是否要等 A 完成。** 直接 await 时，其他协程可以推进，但这个循环要等 A 返回才能领 B。用 create_task 安排 A，再检查名额，就可以接着安排 B。并发上限仍由调度器负责。

**A2　两种方案同时运行的数量相同，崩溃后的结果却不同。**

| 此时十项工作都还没结束 | 先领完再限流 | 有空位才领取 |
| --- | ---: | ---: |
| 正在执行 | 2 | 2 |
| 数据库中仍在排队 | 0 | 8 |
| 重启后标为中断 | 10 | 2 |

先领完会让八项尚未获得执行机会的工作也失去继续排队的资格。问题出在限制名额的时机。

</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第四节　运行监督与故障处理</strong></summary>

### 4.1　Watchdog 与超时机制

三分钟没有输出，Agent 可能卡住了，也可能正在等测试跑完。Watchdog 分开看两个时间。

| 看哪段时间 | 从何时算起 | 到了阈值怎么办 |
| --- | --- | --- |
| 静默时间 | 最近一次真实事件，最初从启动算起 | 超过阈值提醒一次 |
| 总运行时间 | 本次运行开始 | 达到时限就请求停止 |

假设每 30 秒检查一次，静默阈值 120 秒，总时限 10 分钟。

- **第 150 秒**　首次发现静默超过 120 秒，提醒一次。第 180 秒仍然安静，不重复提醒。
- **第 200 秒**　收到新输出，静默重新计时。到第 330 秒还没动静，才再次提醒。
- **第 600 秒**　即使前一秒刚收到输出，总时限也到了，仍要请求停止。

本机默认两项时限都是 120 秒，超时检查优先。想先看到提醒，再观察超时，可以用[实验 8.3 的配置](./README.md#verify08)。

刷新页面、普通日志和巡检警告都不算新进展。否则 Watchdog 每发一次提醒，就会替静默中的任务重新计时。

### 4.2　任务取消机制

点下“停止”后，页面可能先显示“停止中”。从按下按钮到进程退出，还隔着两件事：**把请求送到 Runtime，等它确认清理结果。**

最容易丢掉请求的时刻，恰好在任务刚启动的几秒钟。Worker 还在等 Runtime 返回句柄，用户已经点了停止。此时没法调用句柄上的取消方法，但可以先记下原因。

![第 2 秒登记取消，第 3 秒 Worker 取得句柄后补发停止请求](./images/08-cancel.svg)

如果只在点击时检查一次，第 2 秒找不到句柄，事情就到此为止了。关键的一步在第 3 秒：**拿到句柄的 Worker 还要回头查一次。**

<details>
<summary><strong style="color:#9ABCE6">看源码　取消先到、句柄先到，两种顺序怎么兼顾？</strong></summary>

把 [Worker.stop() 和 execute()](../../SuperAgent-Python/backend/app/scheduler.py) 放在一起读。下面省略了参数、重复请求检查和写库。

```python
# stop()：先登记。句柄已经回来，就在这里取消。
self.reason = reason
if self.handle:
    self.handle.cancel()

# execute()：等待结束。取消请求先到，就在这里补发。
self.handle = await self.scheduler.runtime.submit(request)
if self.reason:
    self.handle.cancel()
```

课堂上用一个布尔值表示“有人要求停止”。工程里保存的是原因，还能区分用户取消和系统超时。

两段代码在同一事件循环内运行。写入原因到检查句柄之间、保存句柄到检查原因之间都没有 await，另一协程不会在这两段中途插进来。如果准备目录时已经收到停止请求，Worker 在提交前就能跳过启动。

</details>

请求受理后，TaskRun 先进入 stopping，Task 仍显示运行中。等 Runtime 确认退出，再根据最先有效登记的停止原因确定结果。

### 4.3　任务执行与数据一致性

回到那个空出来的名额。假设部署平台一次只部署一个应用，M10 已通过健康检查，M11 在排队。偏偏在保存 M10 的最终结果时，数据库连接断了。

| 去哪里看 | 看到的 M10 |
| --- | --- |
| 应用服务器 | 新版本已运行 |
| Worker 内存 | 已拿到成功结果 |
| 数据库 | 仍显示运行中 |

如果连接时好时坏，可能领得到 M11，却又写不回结果。等 M12 也跑完，后端一旦重启，内存里的回执就丢了。原本只要查 M10，现在得逐台核对版本和日志。

所以，当前工程在首次保存失败时就暂停领取。默认间隔 2 秒，最多再写 3 次。

### 4.4　资源清理与调度恢复

换一种情况。数据库一直正常，平台也记下了停止请求，可旧进程迟迟没有回报退出。此时拉起新进程，可能连端口都绑定不上。

源码里也有两个集合。Worker 收尾后会从 `active` 移除，表示少了一项运行。只要 `blocked` 里还有未解决的异常，调度器即使有空位也会等。

如果后端崩溃，Watchdog 也随进程停止。下次启动时，[recover()](../../SuperAgent-Python/backend/app/task_store.py) 会处理遗留记录，但它无法替人核实旧进程是否仍在运行。

---

#### Q&A｜任务出了意外，下一步怎么办

**Q1.** 总时限 10 分钟，静默阈值 2 分钟。任务连续 5 分钟没输出，该怎么办？换一种情况，任务每分钟都有输出，到了第 10 分钟还没完成呢？

如果 Watchdog 先登记了超时，用户随后点击停止，Runtime 最终返回 cancelled 并确认退出，平台该记录什么？

**Q2.** Worker 正在等待 `runtime.submit()` 返回。第 2 秒用户点停止，第 3 秒才拿到句柄。两次分别要做什么，才能保证取消请求不丢失？

**Q3.** 并发上限为 1，M10 部署成功，最终写库失败。能否立即执行 M11？应该重试什么？如果数据库已恢复，但 Runtime 报告 `cleanup_unconfirmed`，现在能继续吗？

<details>
<summary><strong style="color:#9ABCE6">展开参考答案与解析</strong></summary>

**A1　静默只提醒，总时限到了就请求停止。** 5 分钟没有输出，同一段静默只提醒一次。每分钟有输出也不会延长 10 分钟的总时限。

本例记为 `failed / timed_out`。底层的 cancelled 说明执行是怎么停下来的。Watchdog 最先登记的原因说明为什么停，后来的点击不能改写它。

**A2　第 2 秒记下原因，第 3 秒补发取消。** 如果只在点击时查一次句柄，查到空值就返回，Worker 随后会照常往下跑。先把原因留在同一个 Worker 上，等它拿到句柄立即检查并调用取消。此后还要等退出确认。

**A3　两次都得等，但要核实的事情不同。**

| 卡在哪里 | 等什么 | 为什么 |
| --- | --- | --- |
| 最终写库失败 | 只重试保存结果 | 重新部署会再次影响 M10，继续派发还可能丢失更多结果 |
| 写库恢复，清理未确认 | 核实旧进程、端口和容器 | 数据库有了记录，旧进程却可能仍占着资源 |

本课在重试写入成功后记录 `interrupted / storage_error`，保留故障信息。这不能证明 M10 部署失败。若写入重试耗尽，当前实例保持阻塞。最终状态保存、资源退出都得到确认，才可解除对应阻塞。

</details>

</details>

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第五节　任务交付与验收</strong></summary>

### 5.1　文件交付、人工审阅与返工

回到会员任务。Worker 已经退出，三个文件也都能下载。先读 changes.md，看它声称改了什么；再对照 member.py 和 test.md，检查代码与验证记录能否支持这个结论。

[Mock 交付代码](../../SuperAgent-Python/backend/app/runtime/mock.py) 检查的是源码中是否包含预期表达式。看到检查通过，还得分清它检查了代码文本，还是实际运行过函数。

**执行成功和待审阅可以同时成立。** 运行结束、清理确认后，审阅人再决定接受结果还是要求修改。

**学习复盘**

创建了工作单，还没到领取；点了停止，还要等进程退出；拿到检查记录，也得看它到底测了什么。最后一道题，试着站在验收人的位置做一次判断。

---

#### Q&A｜这份交付可以接受吗

**Q1.** 需求是将会员门槛从“超过 100 分”改为“满 100 分”。平台显示执行成功、待审阅。假设交付的检查记录只有下面两项。

| 输入 | 预期结果 | 实际结果 |
| --- | --- | --- |
| 99 分 | 不通过 | 不通过 |
| 101 分 | 通过 | 通过 |

两项都符合预期。现在可以点“接受结果”吗？还需要验证什么？如果不通过，如何返工？

<details>
<summary><strong style="color:#9ABCE6">展开参考答案与解析</strong></summary>

**A1　先补测恰好 100 分。** 即使一行代码都没改，99 和 101 也能得到表里的结果。只有 100 这个整数能区分两条规则：旧规则拒绝，新规则应当通过。

检查实际交付的函数，运行 `eligible(100)`，确认返回 True，并核对另外两个输入的实际结果。上面的示例记录本身不能证明新规则生效。

若仍不通过，选择“要求修改”，写明输入、期望和实际结果。返工时创建新任务，用 `parent_task_id` 关联原任务。原执行记录和文件留作对照，新工作区不会自动继承旧目录，需选好输入并写清修改要求。

</details>

</details>
