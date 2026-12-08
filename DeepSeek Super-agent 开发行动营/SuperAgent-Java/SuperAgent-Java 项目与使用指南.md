# SuperAgent Java 项目与使用指南

> 本文以 2026 年 12 月 8 日的本机环境为例。项目版本和 Docker 资源可能随更新变化；命令默认在 Windows PowerShell 中执行。

## 一、项目概况

SuperAgent 是面向企业的 AI 协作工作系统：员工可以与 AI 协作处理任务，形成的文件、工作方法和记忆留在公司系统中。它通过 Claude Code、Codex 等现有 Agent CLI 执行工作，并提供任务、项目、模型配置和协作等能力。

本目录介绍的是 **Java 版 SuperAgent**。它是一个 Maven 多模块项目，使用 Spring Boot 提供服务，并通过浏览器使用。

| 项目 | 位置 |
| --- | --- |
| 本地代码 | `D:\Develop\Study\SuperAgent` |
| 本文所在资料目录 | `D:\Develop\Study\DeepSeek Super-agent 开发行动营\SuperAgent-Java` |
| Git 仓库 | https://github.com/oryx-labs/SuperAgent |
| 项目网站 | https://oryx-labs.github.io/SuperAgent/ |
| 本机访问地址 | http://localhost:18080 |

检查时，本地分支为 `main`，最新提交为 `82dafb7`。这只是检查时的快照，不代表后续版本。

### 主要模块

项目像一栋分层建筑：底层定义基本规则和存储方式，中间层处理业务，上层提供界面和启动入口。

| 模块 | 主要职责 |
| --- | --- |
| `superagent-core`、`superagent-api` | 基础领域模型、接口及请求响应数据 |
| `superagent-storage` | 数据库访问，业务数据使用 MySQL |
| `superagent-runtime` | 调用 Agent CLI，管理运行时能力 |
| `superagent-platform` | 用户、系统设置、模型提供商和连接器 |
| `superagent-skills`、`superagent-worktypes` | 技能、工作类型与工作规范 |
| `superagent-project`、`superagent-files` | 项目和工作文件 |
| `superagent-agent`、`superagent-task` | AI 对话、记忆、协作和任务执行 |
| `superagent-orchestrator` | 编排 SuperAgent 的工作和任务分配 |
| `superagent-web`、`superagent-ui` | HTTP 接口、认证和浏览器界面 |
| `superagent-server` | 启动入口，将各模块组合为可运行服务 |
| `superagent-plugins` | 编码、写作等任务插件 |

完整模块分层和开发约定见代码目录中的 `CLAUDE.md`。

## 二、运行环境、依赖与构建

### 2.1 需要哪些组件

| 组件 | 作用 | 当前情况 |
| --- | --- | --- |
| Java | 运行和编译 Java 程序；项目使用 Java 21 | Windows 默认是 Java 8，另有 Java 26；运行中的 Docker 应用使用 Java 21 |
| Maven | 管理 Java 依赖并构建多模块项目 | 本机已安装；项目没有 Maven Wrapper |
| Docker Desktop | 运行应用和数据库容器 | 本机已安装，当前环境使用 Docker Desktop 的 Linux 引擎 |
| MySQL | 保存业务数据 | 现有容器使用 MySQL 8.0，数据保存在独立数据卷 |
| Node.js 和 Agent CLI | 为应用调用相关 Agent 提供运行环境 | Dockerfile 在镜像中准备 Node.js 及多个 Agent CLI |

**本机 Java 和容器内 Java 是两套环境。** 使用已经构建好的 Docker 镜像启动时，Windows 默认 Java 8 不会替代容器里的 Java 21；若要直接在 Windows 本机构建，则需另外配置符合项目要求的 Java 和 Maven 环境。

### 2.2 依赖如何准备，镜像如何构建

项目的 `docker/Dockerfile` 使用多阶段构建：先准备 Java、Node.js 和 Agent CLI 等运行环境；再用 Maven 下载依赖、构建项目并生成发布包；最后把发布包放进运行镜像。Maven 依赖使用构建缓存，后续构建可复用缓存，但缓存可用性取决于 Docker 环境。

代码目录中已有本地镜像 `superagent-local:latest`，镜像创建时间为 2026 年 12 月 7 日。昨天具体使用的构建命令和初始化步骤未找到原始记录，不能据此断定。

如果将来需要按当前 Dockerfile 从代码重新构建，可在项目根目录执行：

```powershell
cd D:\Develop\Study\SuperAgent
docker build -f docker/Dockerfile -t superagent-local:latest .
```

这是根据 Dockerfile 提供的构建方式整理的命令，**本次没有重新执行验证**。首次构建可能需要下载基础镜像、Maven 依赖和 CLI；项目 Dockerfile 的构建阶段跳过测试。重新构建会更新同名镜像标签，现有容器不会自动使用新镜像；重新创建前应先核对数据卷和配置。

### 2.3 镜像、容器和数据卷

可以把它们理解成：**镜像是程序模板，容器是运行实例，数据卷是独立保存数据的地方**。删除容器不等于删除镜像或数据卷；反过来，删除数据卷可能丢失数据。

本机检查到的资源：

| 类型 | 名称 | 用途 |
| --- | --- | --- |
| 镜像 | `superagent-local:latest` | SuperAgent 程序和运行环境 |
| 镜像 | `mysql:8.0` | 当前 MySQL 容器的镜像 |
| 容器 | `superagent-app` | 运行 SuperAgent，映射端口 18080 |
| 容器 | `superagent-mysql` | 运行 MySQL，本机映射端口 3306 |
| 数据卷 | `superagent-mysql-data` | MySQL 数据 |
| 数据卷 | `superagent-app-data` | 应用数据，挂载到 `/app/data` |
| 数据卷 | `superagent-app-logs` | 应用日志，挂载到 `/app/logs` |
| 数据卷 | `superagent-app-home` | 应用用户目录，挂载到 `/home/superagent` |

这些卷应随现有环境保留。尤其应用数据中的密钥和数据库内容相互关联，迁移或重建时需要一起核对。

## 三、启动与使用

### 3.1 日常启动

先打开 Docker Desktop，等待引擎启动。打开 PowerShell，依次执行：

```powershell
docker start superagent-mysql
docker start superagent-app
```

浏览器打开 **http://localhost:18080**。数据库先启动，应用随后启动；如果应用启动时数据库尚未就绪，应检查日志确认连接结果。

查看运行状态：

```powershell
docker ps -a --filter name=superagent
```

`superagent-app` 显示 `Up` 表示容器正在运行，显示 `healthy` 表示镜像的健康检查通过。查看应用和数据库日志：

```powershell
docker logs --tail 100 superagent-app
docker logs --tail 100 superagent-mysql
```

也可以检查接口：

```powershell
Invoke-RestMethod http://localhost:18080/api/v1/meta
```

2026 年 12 月 8 日实际验证：应用健康检查通过，日志显示 MySQL 连接成功，接口返回 HTTP 200、`status: up`。

### 3.2 停止与重新启动

先停止应用，再停止数据库：

```powershell
docker stop superagent-app
docker stop superagent-mysql
```

下次按 3.1 的顺序启动。`docker start` 复用现有容器和数据卷，不需要每次重新构建镜像。

### 3.3 首次使用

项目 README 提供的基本流程是：打开首页，选择 **Register an organization** 注册组织，然后在 **Models** 页面配置该组织的模型和密钥。具体界面可能随版本变化；本次已验证服务接口，但未完整验证注册、登录和模型调用流程。

模型密钥、数据库密码等敏感信息应保存在系统配置中，不要写进笔记或提交到 Git。

### 3.4 当前环境与项目 Compose 的区别

项目提供 `docker/docker-compose.yml` 和 `docker/.env`，README 也提供了 Compose 启动方式。但当前可用环境是分别创建的 `superagent-mysql` 和 `superagent-app`：数据库使用 MySQL 8.0 和 `superagent-mysql-data`；项目 Compose 配置使用 MySQL 8.4，并定义另一组数据卷。

因此，**日常使用上面的 `docker start` 即可**。直接执行 Compose 可能创建另一套容器和数据，并与现有端口冲突；若要迁移到 Compose，应先核对镜像、配置和数据卷。

## 四、常见问题

### 4.1 页面打不开

先确认 Docker Desktop 已启动，再运行 `docker ps -a --filter name=superagent`。如果容器未运行，按 3.1 启动；如果应用退出或一直不健康，查看 `docker logs --tail 100 superagent-app`。也可访问 `/api/v1/meta`，检查服务是否响应。

若 18080 已被其他程序占用，容器可能无法绑定端口；先确认占用者，不要随意停止其他服务。

### 4.2 数据库连接失败

检查 `superagent-mysql` 是否运行，并查看数据库及应用日志。当前应用连接的是 `host.docker.internal:3306`，对应本机映射的 MySQL 端口。数据库刚启动时可能需要一点准备时间；如持续失败，再核对端口、账户和连接配置。不要在聊天或文档中粘贴数据库密码。

### 4.3 新建容器提示启动脚本不存在

**现象**：直接使用现有 `superagent-local:latest` 创建容器时，曾出现 `exec /app/bin/docker-entrypoint.sh failed: No such file or directory`。

**原因**：检查发现镜像内脚本使用 Windows CRLF 换行；Linux 解释脚本首行时因此无法找到解释器。

**当前处理**：现有 `superagent-app` 已绕过脚本，直接运行镜像里的 Java 程序并验证成功，日常直接启动该容器即可。如果未来重新构建镜像，应先检查 shell 脚本的换行格式，再验证镜像默认入口；单纯重新创建同一镜像的默认容器不能解决问题。

### 4.4 本机 Maven 构建失败

本次检查时，Windows 默认 Java 是 8，而项目要求 Java 21。临时切换到本机 Java 26 后尝试构建，又遇到 Maven 无法创建本地仓库 `D:\Develop\repository`；因此本机构建未通过，不能说明项目代码本身构建失败。

如果需要本机构建，先配置 Java 21，使用 `java -version` 和 `mvn -version` 确认两者实际使用的版本，再检查 Maven 本地仓库路径和写入权限。现有 Docker 日常启动不依赖此本机 Maven 环境。

### 4.5 清理 Docker 时哪些东西要留

保留正在使用的两个容器、`superagent-local:latest` 镜像和上表列出的数据卷。容器、镜像与数据卷的生命周期不同，清理前先确认对象；尤其不要为了释放空间直接删除数据卷。

---

**依据**：项目 `README.md`、`CLAUDE.md`、`docker/Dockerfile`、`docker/docker-compose.yml`；2026 年 12 月 8 日的本机 Docker 检查与服务验证。近三天可访问聊天中未找到 12 月 7 日构建过程的原始对话，相关历史细节仍待补充。
