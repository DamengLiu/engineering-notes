# 第 05 课｜搭建 SuperAgent 控制面与前后端核心链路

点击工作台的“重试”，跟着一次请求看懂系统分工、后端启动、数据库查询和异常处理。

[课程要求](../../materials/第2周：核心链路控制面与工作入口/05-SuperAgent-Python项目初始化-AI执行文档.md) · [本机启动与验收](../../SuperAgent-Python/README.md)　·　在 PyCharm 预览区点击链接打开本地文件，按 `Ctrl+G` 定位到标注的行号。

<details open style="margin:1.5em 0">
<summary><strong style="font-size:1.28em">全文目录</strong></summary>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第一节　技术选型与整体架构</strong><br>
<em>还没接入大模型，为什么先做一个能查数据库的工作台？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
1.1 建设目标　 ·　1.2 技术选型　 ·　1.3 架构设计　 ·　1.4 整体链路
</div>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第二节　Python 后端启动机制</strong><br>
<em>还没有人点击“重试”，哪些代码已经执行了？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
2.1 启动入口　 ·　2.2 配置加载　 ·　2.3 数据库初始化　 ·　2.4 应用与路由注册
</div>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第三节　请求处理机制</strong><br>
<em>点击“重试”后，谁决定调用 ready()，又是谁在等待 MySQL？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
3.1 请求接收　 ·　3.2 中间件　 ·　3.3 路由调度　 ·　3.4 数据库访问
</div>

<div style="margin:1.15em 0 0.25em 1.35em;line-height:1.8">
<strong style="color:#70C9BC;font-size:1.1em">第四节　响应与异常处理机制</strong><br>
<em>如果工作台显示“不可用”，怎么判断是哪一步出了问题？</em>
</div>
<div style="margin:0.3em 0 1em 2.55em;line-height:1.9">
4.1 统一响应　 ·　4.2 异常分层　 ·　4.3 日志追踪　 ·　4.4 前端状态更新
</div>

</details>

---

<details open style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第一节　技术选型与整体架构</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">还没接入大模型，为什么先做一个能查数据库的工作台？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">1.1　建设目标</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

假设用户提交“整理本周项目进展”。用户想知道任务有没有被接收、执行到了哪一步、失败后去哪里查。这些问题涉及两类职责。

- **控制面**接收并协调任务，记录提交人、执行状态和结果位置。即使执行失败，用户也能查到任务状态。
- **执行面**负责运行 Agent，读取资料、调用模型和工具，生成项目进展摘要。

**第 05 课先验证什么？**

先让工作台回答一个可以亲手验证的问题——后端现在可用吗？

点击一次“重试”，工作台发出请求，后端查询真实数据库，返回状态和请求标识。沿途可以检查前端入口、API 转发、数据库访问和错误反馈。

任务调度、Agent Runtime 和模型调用留到后续课程。将来遇到 Agent 调用失败，也可以先用这条链路排查基础服务。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">1.2　技术选型</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

| 要解决的问题 | 当前选择 | 取舍 |
|---|---|---|
| 工作台如何随请求结果变化？ | React + TypeScript | 状态驱动页面更新，类型检查能提前发现部分错误。运行时仍要判断响应内容。 |
| 如何快速建立 API，方便接入 AI 工具？ | Python + FastAPI | Python 的 AI 生态丰富，FastAPI 根据类型注解处理参数校验。同步调用仍需合理调度，重计算任务可考虑独立 Worker。 |
| 如何保存结构化数据并演进表结构？ | MySQL + SQLAlchemy + Alembic | MySQL 提供事务与约束，SQLAlchemy 管理访问，Alembic 记录结构变更。部署时要单独执行迁移。 |

**刚接触 Python 工程，先分清三组经常一起出现的工具。**

| 容易混淆的组件 | 各自负责哪一步 |
|---|---|
| Uvicorn 与 FastAPI | Uvicorn 负责监听端口、收发 HTTP 数据。FastAPI 负责路由匹配、参数校验和调用处理函数。 |
| SQLAlchemy 与 PyMySQL | SQLAlchemy 提供连接池和 SQL 执行接口。PyMySQL 负责按 MySQL 协议与数据库通信。 |
| Pydantic Settings 与 Alembic | 前者把环境配置读成 Python 对象，后者把数据库表结构从一个版本升级到另一个版本。 |

还有一组工具主要在开发时使用。uv 根据 `pyproject.toml` 和 `uv.lock` 准备 Python 环境，npm 根据前端依赖文件安装包，pytest 执行自动化测试。排查启动问题时，先看失败发生在安装、启动还是接收请求的阶段。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">1.3　架构设计</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

前端负责交互，后端集中处理业务和数据库访问。浏览器只需知道 API 路径，数据库凭据留在服务端。

```text
浏览器 → 前端代理 → FastAPI → MySQL
          转发请求    处理请求    执行查询
```

**为什么两个接口都写在 main.py？**

当前只有存活和就绪检查。过早拆分会增加空目录和转发代码。等路由增多再按模块组织接口，业务规则反复使用时提取 Service，查询逻辑需要复用时再考虑 Repository。

沿着实际目录找代码时，可以先按“我想改什么”定位。

| 想核对的问题 | 入口 | 重点看什么 |
|---|---|---|
| 页面什么时候发请求？ | `frontend/src/main.tsx` | 首次加载和手动重试共用的函数 |
| 环境配置从哪里读？ | `backend/app/core/config.py` | 根目录、字段类型、默认值 |
| 连接如何复用？ | `backend/app/db/database.py` | 引擎、连接池、超时配置 |
| HTTP 请求如何处理？ | `backend/app/main.py` | 中间件、异常处理器、路由 |
| 表定义和建表顺序在哪里？ | `backend/app/db/models.py` 与 `backend/migrations/` | 当前模型和按版本执行的变更 |
| 如何复现错误？ | `backend/tests/test_health.py` | 模拟断库、路径错误和参数错误 |

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">1.4　整体链路</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

点击“重试”，[checkStatus()](../../SuperAgent-Python/frontend/src/main.tsx)（第 11 行）发起 `GET /api/v1/health/ready`。浏览器访问当前站点，代理保留原路径并转发到后端。两种环境共用同一行前端请求代码。

| 环境 | 浏览器入口 | 代理转发目标 | 后端访问 MySQL |
|---|---|---|---|
| 本地开发 | [127.0.0.1:5173](http://127.0.0.1:5173/)（默认） | [Vite](../../SuperAgent-Python/frontend/vite.config.ts)（第 3 行） → 127.0.0.1:8000 | 127.0.0.1:3307 |
| [Compose 部署](../../SuperAgent-Python/docker-compose.yml) | [localhost:8080](http://localhost:8080/) | [Nginx](../../SuperAgent-Python/frontend/nginx.conf)（第 5 行） → backend:8000 | mysql:3306 |

浏览器入口需先启动对应服务，本地端口以 Vite 实际输出为准。读这张表时，先确定**谁在访问谁**。本机运行的后端访问 3307，Docker 将这个端口映射到 MySQL 容器内的 3306。后端也运行在 Compose 中时，它可以在内部网络直接访问 `mysql:3306`。此时后端容器里的 `127.0.0.1` 指向它自己。

**跟一次转发**

1. 打开浏览器开发者工具，在网络面板筛选 `ready`，点击“重试”。
2. 查看请求地址。浏览器访问的是 Vite 的端口，默认是 5173。
3. 在后端窗口找到同一条 `GET /api/v1/health/ready` 日志，核对路径是否完整。

为什么要核对路径？如果代理误删了 `/api`，后端实际收到的就是 `/v1/health/ready`。即使 MySQL 完全正常，也会因为找不到路由而返回 404。

</div>

</details>

<details style="margin:0.65em 0 0.75em 1.4em">
<summary><span style="font-size:1.08em;font-weight:600;color:#D5AC71">思考与解答</span>　设计取舍（4 题）</summary>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>1. 为什么先搭建控制面基础工程，再接入 Agent Runtime 和大模型？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

先让请求有统一入口、数据有存放位置、错误有迹可查。这样接入执行能力后，任务提交、状态反馈和问题排查都有现成的基础。比如任务失败时，可以先查后端和数据库，再查执行器和模型，逐步确定故障在哪一段。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>2. 为什么选择 Python + FastAPI？结合 Agent 系统，它有哪些优势和局限？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

Python 便于集成模型 API、Agent 框架和工具库。FastAPI 利用类型注解做校验，减少接口样板代码，适合快速迭代。代价是需要通过测试和类型检查约束动态代码，阻塞调用也要妥善调度。遇到大量 CPU 计算时，还要评估多进程或独立 Worker。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>3. 为什么现在没有完整的 Controller、Service、Repository 分层？什么时候值得拆分？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

只有两个健康检查接口时，增加三层很容易让每一层都只转发一次调用。等任务、聊天等接口增多，可以先按模块拆分路由。多个入口都要执行相同的任务校验时，把规则放进 Service。多处重复查询或更新任务时，再把数据访问集中到 Repository。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>4. 为什么前端统一使用 /api 相对路径？Vite 和 Nginx 各承担什么职责？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

浏览器向当前站点发请求，前端不必写死后端的域名与端口，也避免了浏览器直接跨源访问后端。开发时 Vite 提供开发服务器、热更新和 API 代理。Compose 部署时 Nginx 提供构建好的静态文件，并把 /api/ 请求转发给后端。

</div>

</details>

</details>

</details>

<details style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第二节　Python 后端启动机制</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">还没有人点击“重试”，哪些代码已经执行了？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">2.1　启动入口</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

在 `SuperAgent-Python/backend` 中运行：

```powershell
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

uv 使用项目环境运行 Uvicorn。冒号左边的 `app.main` 指向 [app/main.py](../../SuperAgent-Python/backend/app/main.py)（第 13 行），右边的 `app` 是 Uvicorn 要加载的应用对象。读源码时先跟着两个 import 走。

```text
main.py 开始导入
  ├─ config.py     创建 settings
  ├─ database.py   复用 settings，创建 engine
  └─ 回到 main.py  创建 app，注册处理函数
```

如果习惯了从 `if __name__ == "__main__"` 找入口，这里容易迷路。启动命令已经把“运行服务器”的职责交给 Uvicorn。应用模块只需提供一个可供调用的对象。理解加载动作时，可以先把 `app.main:app` 读作 `from app.main import app`。

**用断点区分启动和请求**

| 启动前设置断点 | 单步执行后可以看到什么 |
|---|---|
| `settings = Settings()` | 配置对象已经有了数据库地址和端口 |
| `engine = create_engine(...)` | 引擎已经创建，还没执行健康检查 |
| `app = FastAPI(...)` | 应用对象已经创建，下面的装饰器才开始注册路由 |

启动时依次放行这三个断点。等终端显示服务已启动，再点击“重试”。只要进程没有重启，初始化断点通常不会再次命中。此时要跟踪请求，应把断点移到 `request_context()`。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">2.2　配置加载</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

[settings = Settings()](../../SuperAgent-Python/backend/app/core/config.py)（第 20 行）在模块首次导入时执行。以端口为例，先看环境变量 DB_PORT，再看项目根目录的 .env，最后用默认值 3307。Pydantic 负责把配置转换并校验为整数。

同一解释器按相同模块名再次导入时，Python 通常从 `sys.modules` 取出已有模块。因此两个文件可以共用一个配置对象。修改 .env 后需重启进程重新读取。

有两个路径容易混淆。启动命令从 `backend` 执行，是为了让 Python 能找到 `app` 包。配置文件则通过 `Path(__file__).resolve().parents[3]` 定位，从 `config.py` 所在的 core 目录逐层向上，经过 app 和 backend，最终回到项目根目录。

| 改动 | 预计在哪一步看到效果 |
|---|---|
| 将 DB_PORT 改成无法转换为整数的文本 | 创建 Settings 对象时校验失败 |
| 将 DB_PORT 指向一个没有 MySQL 的合法端口 | 配置可以加载，取连接时才会失败 |
| 运行中只修改 .env | 当前 settings 仍保存原值，重启后重新加载 |

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">2.3　数据库初始化</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

[create_engine()](../../SuperAgent-Python/backend/app/db/database.py)（第 11 行）根据配置创建引擎和连接池，实际取连接要等到 `engine.connect()`。所以端口填成非法字符串可能在启动时就报错，而 MySQL 停机通常要到查询时才会暴露。

**迁移单独执行**

[Alembic](../../SuperAgent-Python/backend/migrations/env.py) 复用应用的引擎定义，导入模型以注册表结构。执行 `uv run alembic upgrade head` 时，[首个迁移脚本](../../SuperAgent-Python/backend/migrations/versions/0001_system_metadata.py) 负责建表。用 `uv run alembic current` 核对版本，本课应为 `0001 (head)`。

**区分模型、迁移和实际的表**

[SystemMetadata](../../SuperAgent-Python/backend/app/db/models.py) 描述 Python 侧看到的表结构。迁移里的 `upgrade()` 记录这一版要执行的建表操作。MySQL 里的真实表则是执行迁移之后得到的结果。只改模型文件，已有数据库不会自动改变。

可以在 backend 目录执行 `uv run alembic upgrade head --sql`，离线查看计划生成的 SQL。找到 `CREATE TABLE system_metadata` 和 key 的唯一约束，再对照迁移脚本。这个命令不会修改数据库，也无法证明真实库已经完成升级。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">2.4　应用与路由注册</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

[main.py](../../SuperAgent-Python/backend/app/main.py)（第 18 行）创建 FastAPI 应用，初始化日志，再注册中间件、异常处理器和路由。装饰器 `@app.get("/api/v1/health/ready")` 把请求方法和路径关联到 `ready` 函数。此时函数体里的 SQL 还没有执行。

用两条路由把注册与调用分开观察。

| 启动时登记的方法和路径 | 请求到达后调用 | 会访问数据库吗 |
|---|---|---|
| GET /api/v1/health/live | `live(request)` | 不会 |
| GET /api/v1/health/ready | `ready(request)` | 会 |

在普通练习脚本里，常常是自己写一行 `ready(...)` 主动调用函数。这里由框架保留函数引用，在请求匹配后准备参数并调用它。这种由框架决定调用时机的方式，体现了控制反转。

</div>

</details>

<details style="margin:0.65em 0 0.75em 1.4em">
<summary><span style="font-size:1.08em;font-weight:600;color:#D5AC71">思考与解答</span>　启动时机（3 题）</summary>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>1. 为什么 main.py 和 database.py 都导入 settings，却通常只初始化一次？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

两个模块需要的配置字段不同，却都从 app.core.config 取同一个对象。首次导入时执行顶层代码并创建 settings，之后相同模块名通常命中模块缓存。如果启动多个服务进程，每个进程会各自初始化，不能把它理解为跨进程共享。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>2. 为什么 MySQL 没有启动，FastAPI 仍然可以启动？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

这个工程把引擎创建和实际连接分开。启动时准备连接信息和连接池，执行 ready() 时才向数据库取连接。因此停库后 live 仍能正常响应。这个判断针对当前应用本身，Compose 的服务启动顺序还会受到健康检查依赖的约束。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>3. 启动时已经执行了 @app.get(...)，为什么没有执行 ready() 内部的 SQL？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

装饰器在模块加载时接收函数对象，登记请求方法、路径和处理函数。只有匹配到请求，框架才会调用函数体。可以把断点放在装饰器和查询语句上，分别观察启动和点击重试时命中了哪一处。

</div>

</details>

</details>

</details>

<details style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第三节　请求处理机制</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">点击“重试”后，谁决定调用 ready()，又是谁在等待 MySQL？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">3.1　请求接收</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

代理把 GET 请求交给监听 8000 端口的 Uvicorn。Uvicorn 处理 HTTP 通信，通过 ASGI 接口调用 FastAPI 应用。想跟踪自己的代码，可以从 [main.py 第 33 行](../../SuperAgent-Python/backend/app/main.py) 开始打断点。

同一个地址可以从两个入口访问。在 PowerShell 中分别执行下列命令，第二条的端口按 Vite 输出调整。

```powershell
curl.exe -i http://127.0.0.1:8000/api/v1/health/ready
curl.exe -i http://127.0.0.1:5173/api/v1/health/ready
```

第一条直接访问后端，第二条和工作台走相同的代理路径。如果直连得到 200，代理请求却没有到达后端，优先看前端服务和转发目标。两次调用各自生成请求标识，比较时看状态码和业务数据即可。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">3.2　中间件</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

`request_context()` 为本次请求生成唯一标识，存在 `request.state` 中，再记录开始时间。不同请求各自保存标识，多个接口共用这一段逻辑。

```python
result = await call_next(request)
```

读到这一行先停一下。中间件把请求交给后续处理流程，等拿到响应后才继续。此时事件循环还可以处理其他请求。

把中间件理解成围绕业务函数的一对动作，就容易读懂跳转顺序。

```text
进入时    生成 request_id，记录开始时间
等待时    后续路由处理请求，产生响应
返回时    补响应头，计算耗时，写日志
```

这里的标识存放在本次请求的 state 上。假设 A 正在等数据库，B 又进来了，两次请求如果共用一个全局变量，B 可能覆盖 A 的标识。将它放在请求上下文中，两个请求就可以分别追踪。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">3.3　路由调度</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

FastAPI 用 GET 和路径匹配 [ready()](../../SuperAgent-Python/backend/app/main.py)（第 63 行），根据 `request: Request` 传入本次请求对象。

```text
事件循环线程    request_context() 等待后续响应
                       ↓ 调度
工作线程        ready() 调用同步数据库驱动
```

PyMySQL 会同步等待数据库。把路由写成普通 `def`，FastAPI 会安排工作线程执行它。只把函数改成 `async def`，里面的同步查询仍会阻塞执行它的线程。

**谁传入 request？**

注册路由时，FastAPI 会分析函数签名。看到参数类型是 `Request`，框架会提供请求对象，前端无需把 request 作为查询参数发送。换成测试里的 `number: int`，这个普通参数就要从请求中读取并校验，传入 `bad` 会在进入函数体之前失败。

本课曾用 TestClient 模拟数据库连接并跟踪执行线程，观察到 `request_context()` 在事件循环线程执行，`ready()` 和它直接调用的 `response()` 在同一个工作线程执行。框架调度的是同步路由，路由里的每个普通函数不会各自启一个线程。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">3.4　数据库访问</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

[main.py 第 66～68 行](../../SuperAgent-Python/backend/app/main.py) 是本次请求真正访问数据库的位置。

```python
with engine.connect() as connection:
    connection.execute(text("SELECT 1"))
```

先借连接，再执行查询。成功进入 `with` 后，即使查询抛出异常，退出时也会清理连接，正常情况下归还连接池。复用旧连接前，`pool_pre_ping` 会检查连接是否仍然有效。

**用断点确认资源何时释放**

在 main.py 第 66、68、71 行打断点。第 66 行准备取连接，第 68 行可以看到 connection 对象，成功路径到第 71 行时已经退出 with。若在获取连接时就失败，第 68 行不会执行。

再试一次断库场景，观察程序从哪里转向异常处理。两种失败都可能返回 503，但断点能帮你区分它们。

| 最后命中的数据库操作 | 说明 |
|---|---|
| 第 66 行取连接，未到第 68 行 | 取连接时已经失败，SQL 尚未执行 |
| 第 68 行执行查询，随后进入异常分支 | 已取得连接，执行查询时才出现问题 |

连接、读、写超时分别配置为 3 秒。它们约束不同阶段，连接池等待、失效连接重试等也可能占用时间。因此不能用“整个 HTTP 请求必须在 3 秒内返回”判断代码是否生效。

</div>

</details>

<details style="margin:0.65em 0 0.75em 1.4em">
<summary><span style="font-size:1.08em;font-weight:600;color:#D5AC71">思考与解答</span>　执行与资源（3 题）</summary>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>1. 为什么请求先经过 request_context()，再执行 ready()？这样设计有什么好处？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

请求标识和计时要覆盖整个路由处理过程，因此需要先准备好上下文。路由处理结束后，中间件还能用同一标识写响应头和日志。把这些公共逻辑放在一处，各接口就能专注于自己的业务，也不容易遗漏日志。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>2. 为什么当前 ready() 使用普通 def，而没有使用 async def？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

PyMySQL 是同步驱动，查询过程中线程需要等待。FastAPI 把普通 def 路由交给线程池执行，事件循环可以继续调度其他请求。只改函数声明不会改变驱动的行为。若希望异步等待数据库，应同时考虑异步驱动、引擎和调用方式。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>3. 为什么用 with 管理数据库连接？一直不释放会发生什么？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

成功取得连接后，无论正常离开还是查询抛出异常，上下文管理器都会执行清理。若连接一直被占用，连接池可能耗尽，新请求就要等待甚至超时。等待连接的同步任务还会占用工作线程，因此两类资源可能互相影响。

</div>

</details>

</details>

</details>

<details style="margin:1.45em 0;">
<summary><strong style="color:#70C9BC;font-size:1.36em">第四节　响应与异常处理机制</strong></summary>

<div style="margin:0.65em 0 1.1em 1.5em;line-height:1.75;font-style:italic">如果工作台显示“不可用”，怎么判断是哪一步出了问题？</div>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">4.1　统一响应</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

查询成功时，`ready()` 返回 200。捕获到数据库异常时，它返回 503。两条路径都调用 [response()](../../SuperAgent-Python/backend/app/main.py)（第 27 行）构造 JSON 响应。

以断库为例，HTTP 状态码是 503，响应体进一步说明哪项依赖不可用。下面的请求标识为示例。

```json
{
  "code": "DEPENDENCY_UNAVAILABLE",
  "message": "Database unavailable",
  "data": {"status": "not_ready", "database": "down"},
  "request_id": "example-id"
}
```

回到 `return response(...)`，它先调用项目自己的辅助函数，再由 `JSONResponse` 把 Python 字典序列化为 JSON。HTTP 状态码位于响应本身，响应体里的字段则有不同的读者。

| 字段 | 解决的问题 |
|---|---|
| code | 前端需要区分哪类结果，例如依赖不可用 |
| message | 人在调试时能读到什么简要说明 |
| data | 当前接口实际返回了哪些数据 |
| request_id | 应该到日志里查哪一次请求 |

例如正常时 HTTP 状态为 200，业务码是 OK，data 里还有状态 ready 和数据库状态 up。先看状态码，再看业务字段，就能区分请求失败和结果不符合页面预期。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">4.2　异常分层</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

| 发生了什么 | 谁处理 | 返回结果 |
|---|---|---|
| 数据库连接或查询抛出 SQLAlchemyError | [ready()](../../SuperAgent-Python/backend/app/main.py)（第 69 行） | 503，依赖不可用 |
| 请求路径不存在 | [http_error()](../../SuperAgent-Python/backend/app/main.py)（第 52 行） | 404，未找到资源 |
| 请求参数校验失败 | [validation_error()](../../SuperAgent-Python/backend/app/main.py)（第 48 行） | 422，参数不合法 |
| 其他未处理异常传回中间件 | [request_context()](../../SuperAgent-Python/backend/app/main.py)（第 38 行） | 500，内部错误 |

数据库异常已在路由中转换为响应，因此中间件收到的是一个 503 响应。它会照常记录请求日志。可以在 [test_health.py](../../SuperAgent-Python/backend/tests/test_health.py) 中对照这几种情况。

**一次 503 会不会再被改成 500？**

不会。执行到 `except SQLAlchemyError` 时，路由已经处理了异常并正常返回响应。中间件的 `await call_next(request)` 得到结果后继续执行。只有未处理的异常从这里抛出，才进入项目中间件的兜底分支。

可以用 `uv run pytest -q` 在 backend 目录复习这些路径。测试用 patch 临时替换数据库连接，让它主动抛出含有 secret 的异常，再检查响应中没有该内容。这样能稳定验证错误处理。真实数据库能否连接仍要用 HTTP 实测。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">4.3　日志追踪</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

回到第三节暂停的 `await call_next(request)`。取得响应后，[中间件后半段](../../SuperAgent-Python/backend/app/main.py)（第 42 行）加入响应头、记录路径、状态码和耗时，再把响应交回框架发送。

**亲手追踪一次请求**

打开浏览器开发者工具的网络面板，点击“重试”，选中最新的 ready 请求。复制响应头 `X-Request-ID`，核对响应体和后端终端日志里的 `request_id`。三处应一致，再点一次应得到新标识。

例如页面上看到 503，就用这次响应的标识定位对应日志，按顺序看三项。

1. `method` 和 `path` 确认查的是这次 GET ready 请求。
2. `status_code` 确认应用返回了什么，结合响应体的业务码判断原因。
3. `duration_ms` 帮助判断时间主要花在哪里。它从中间件开始计时到取得响应为止，不包含完整的网络往返与页面渲染。

如果浏览器报错却没有对应访问日志，先确认日志级别允许输出 INFO，再检查请求是否到达这一个后端进程。

</div>

</details>

<details style="margin:0.88em 0 0.88em 1.4em">
<summary><strong style="color:#9ABCE6;font-size:1.17em">4.4　前端状态更新</strong></summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

[checkStatus()](../../SuperAgent-Python/frontend/src/main.tsx)（第 14 行）解析响应。HTTP 成功且 `data.status` 为 `ready` 时，页面显示“可用”。收到 503 时，`fetch()` 通常仍会返回响应，前端根据 `response.ok` 判为不可用。网络或 JSON 解析失败也会显示“不可用”。

**对照两个接口**

工作台只请求 ready。要区分后端进程和数据库的状态，需要再查一次 live。

| 独立测试库状态 | live | ready | 点击“重试”后 |
|---|---|---|---|
| 正常 | 200 | 200，up | 可用 |
| 停止 | 200 | 503，down | 不可用 |
| 恢复 | 200 | 200，up | 可用 |

live 能应答，说明后端进程仍在运行。ready 只执行 `SELECT 1`，即使返回 200 也无法确认业务表已经建好。断库练习仅在独立测试库中进行，操作见 [README](../../SuperAgent-Python/README.md)。

**为什么停掉数据库后，页面有时还显示“可用”？**

工作台保存的是上一次检查的结果。组件首次挂载时会检查一次，此后由按钮手动触发，没有定时轮询。点击后先进入 loading，并暂时禁用按钮。收到结果后，React 根据新状态更新页面。

| 网络面板里的现象 | 下一步优先检查 |
|---|---|
| 503，且 JSON 中数据库为 down | 查 MySQL 服务状态和连接配置 |
| 代理返回错误页面，无法解析 JSON | 直连后端，检查代理及后端进程 |
| 200，但页面仍显示不可用 | 看响应体的 data.status 是否为 ready |

**一次断库恢复如何验收？**

保持前后端进程运行，在独立测试库停止后点一次“重试”，记下 503 响应的请求标识。恢复数据库并等待健康检查通过，再点一次，找到新的 200 响应。

用这两个标识回查日志。两次请求的路径相同，状态码不同，页面也从“不可用”变为“可用”。这样就能确认工作台展示的是新请求的结果。

</div>

</details>

<details style="margin:0.65em 0 0.75em 1.4em">
<summary><span style="font-size:1.08em;font-weight:600;color:#D5AC71">思考与解答</span>　排查问题（3 题）</summary>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>1. 为什么要单独封装 response()？各接口自定义返回格式会怎样？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

统一封装后，状态说明、业务数据和请求标识都有固定位置。若一个接口返回 result，另一个返回 data，前端就要为每个接口单独写解析和异常判断。后端也容易重复组装字段或漏掉请求标识。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>2. 为什么 request_id 同时出现在响应头、响应体和后端日志中？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

响应头方便浏览器和代理工具查看，响应体方便前端代码读取或提供给用户反馈，后端日志则保存该次处理的记录。并发请求可能在同一秒访问同一路径，仅靠时间和路径很难区分。用同一个标识就能准确找到用户说的那一次。

</div>

</details>

<details style="margin:0.5em 0 0.5em 1.2em">
<summary>3. 为什么数据库异常在 ready() 中捕获，其他未预料的异常交给中间件兜底？</summary>

<div style="margin:0.85em 0 1.45em 1.5em;max-width:48em;line-height:1.85">

路由最了解当前检查的依赖，可以把数据库异常解释成明确的 503。框架异常处理器负责路径和参数等通用问题。其余未捕获异常由中间件统一返回 500，日志保留错误类型和请求标识。这样既能给出有用的错误信息，也减少将内部异常原文暴露给用户的风险。

</div>

</details>

</details>

</details>
