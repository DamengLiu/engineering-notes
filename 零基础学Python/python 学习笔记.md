# 零基础学 Python · 学习笔记

第一次跑 Python，先看一行代码是怎么执行的。等写到文件搜索器、聊天室和小数据库，再来看数据往哪走、任务怎么分。下面把 [Python 知识树](materials/python_knowledge_map.jpg) 上的知识点放回做过的练习里，碰到卡住的问题，可以直接从目录找对应案例。

## 全文目录

- **一、语言基础** · 程序由谁运行？如何选择数据结构和控制流程？
  - 1.1 程序从哪里开始运行
  - 1.2 类型、变量与运算
  - 1.3 根据操作选择数据结构
  - 1.4 条件和循环怎样配合
- **二、文件、输入输出与异常** · 数据怎么进出程序？发生错误时怎么收尾？
  - 2.1 把输入、计算和输出分开看
  - 2.2 文件读写的三个选择
  - 2.3 异常怎样处理，资源怎样归还 `middle`
- **三、函数、模块与面向对象** · 代码怎么复用？状态由谁持有？
  - 3.1 函数的输入、输出和作用域
  - 3.2 迭代器按需取值，闭包保留状态 `middle`
  - 3.3 装饰器的两段执行过程 `middle → hard`
  - 3.4 模块组织代码，对象组织状态 `middle`
- **四、多线程** · 任务怎么分配、共享状态怎么保护、程序怎么结束？
  - 4.1 从生产者与消费者理解等待 `hard`
  - 4.2 文件搜索器：目录树怎么分给线程 `hard`
  - 4.3 本机聊天室：谁持有共享状态，谁负责收尾 `hard`
- **五、标准库、第三方库与综合项目** · 如何借助库解决问题？一个小工程怎样分层？
  - 5.1 按问题查库
  - 5.2 网页已经拿到了，为什么结果还是空的 `middle`
  - 5.3 dbdb：从一行字典赋值读懂存储分层 `hard`

`middle` 和 `hard` 沿用练习目录的难度标记。练习源码位于本笔记旁的 `code/` 目录，可通过正文里的代码链接打开。

## 一、语言基础

### 1.1 程序从哪里开始运行

想试一下 `2 + 3`，在终端输入 `python` 就能进入交互模式。要从头跑一遍自己的练习，就用 `python 脚本.py`。Python 解释器会打开那个文件，执行里面的代码。

虚拟环境解决项目之间的依赖隔离。用 PyCharm 时，项目解释器和运行配置共同影响你实际使用哪个 Python。排查「终端能跑、IDE 里报错」时，先比较 `sys.executable`，再检查当前工作目录。解释器决定从哪里找包，工作目录决定相对路径从哪里找文件。

回看 [hello_world.py](code/python_demo/04-done/hello_world.py)、PyCharm 安装与配置（`materials/setup_pycharm_win10.pdf`）。


### 1.2 类型、变量与运算

手里有 100 美元，汇率写着「1 美元兑 6.78 元人民币」。把这两个数存成 `usd` 和 `rate`，就能在代码里写 `usd * rate`。<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">拿不准乘还是除时，先写单位。</strong> 这里是「美元 × 人民币/美元」，美元约掉，得到的是人民币。报价方向反过来时，也用同样的方法检查。

读从终端拿来的数字时，先问当前值是什么类型。`"100" + "20"` 得到字符串 `"10020"`，`int("100") + int("20")` 才得到 `120`。格式化输出是最后一步，计算过程中保留数值类型。

回看 [美元换算练习](code/exercise/3-变量-done/3_01_usd_to_cny.py)。

### 1.3 根据操作选择数据结构

一份成绩，如果常做的是按姓名查分，字典用起来最顺手。如果常做的是判断某个名字有没有出现，集合就够了。选类型时先问一句，<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">下一步要怎么用这份数据？</strong>

| 要做的事 | 适合的类型 | 例子 |
|---|---|---|
| 按位置取值或截取一段 | 字符串、列表、元组 | `"hello"[:2]` 得到 `"he"` |
| 按顺序保存，还要增删 | 列表 | 用 `append()` 添加，用 `remove()` 删除 |
| 把几个位置固定的值放在一起 | 元组 | 用 `(month, day)` 表示日期边界 |
| 凭名字或编号查值 | 字典 | 用 `scores["Alice"]` 查分数 |
| 去重或判断成员是否存在 | 集合 | `set("hello")` 里只会有一个 `l` |

字符串和元组都是不可变序列，切片或拼接会得到结果值，原来的内容保持原样。需要直接增删同一份数据时，用列表。

回看 [序列练习](code/exercise/4-序列-done/README.md)、[映射和集合练习](code/exercise/6-映射和集合-done/README.md)。

### 1.4 条件和循环怎样配合

要判断一个数是不是偶数，写一次 `if` 就够了。要从 1 到 100 挑出所有偶数，把这次判断放进循环。<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">循环负责逐个看，分支负责决定留不留。</strong>

- **数字分段。** 先拿 `10`、`11`、`40` 这些边界值走一遍，确认每个值落在哪一段。
- **循环筛选。** 用 `for` 找偶数时，记住 `range()` 不包含右端点。用 `while` 找三的倍数时，检查每轮有没有更新计数。
- **控制当前轮。** `continue` 跳到下一轮，`break` 退出当前循环，`pass` 只是占位，程序会继续往下走。

星座练习把月日放进 `(month, day)`，再与日期边界比较。读这段代码时，可以先挑一个临界日期，看看它最终被分到哪个区间。

回看 [条件练习](code/exercise/5-条件和循环-done/5_1_if.py)、[循环练习](code/exercise/5-条件和循环-done/5_2_loop.py)、[星座练习](code/python_demo/10-done/zodiac_v3.py)。

## 二、文件、输入输出与异常

### 2.1 把输入、计算和输出分开看

在终端敲下 `10 20 30`，你眼里是三个数，`input()` 收到的是一整行字符串。要得到 `60`，这行文字得经过三步。

1. `input()` 读到整行字符串。
2. `split()` 拆成三个字符串，再用 `int()` 转为整数。
3. 求和得到 `60`，再决定把结果显示出来还是交给调用方。

排查时也按这个顺序看。先确认读到了什么，再检查拆分和转换，最后才查计算逻辑。

<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">结果交给谁？</strong> `print()` 把答案显示给人，`return` 把答案交给调用方。后面读 3.3 的装饰器练习时，可以沿着原函数、包装函数和调用方看结果是怎么传过去的。

回看 [输入与求和](code/exercise/9-函数-done/9_1_input_and_sum.py)。

### 2.2 文件读写的三个选择

同样是打开文件，想记下今天的日期和想再添一条记录，用的模式可能不同。动手前看三个地方。

- **位置。** 相对路径从当前工作目录解析。找不到文件时，先核对这个目录。
- **模式。** `r` 读取，`w` 写入并截断已有内容，`a` 在末尾追加。
- **编码。** 读写文本时约定同一种编码。

<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">先把文本读对，再处理内容。</strong> 日期练习先写入日期字符串，再读前四个字符。三国人物统计可以拆成三步分别验证。

```text
读取文本 → 匹配人物名 → 汇总结果
```

如果统计结果为空，先确认读到的文本里确实有人名，再单独检查匹配规则。

回看 [日期文件练习](code/exercise/7-文件和输入输出-done/7_file.py)、[三国人物统计](code/python_demo/26-done/sanguo_v3.py)。

### 2.3 异常怎样处理，资源怎样归还 `middle`

先看异常发生在哪一行和它的类型。未定义名字、列表越界、字典缺键分别对应 `NameError`、`IndexError`、`KeyError`。知道自己能处理哪一种，再写对应的 `except`。`finally` 适合放需要执行的清理逻辑。

从 `with open(...)` 走到自定义上下文管理器，可以观察更完整的过程。第 38 讲故意在 `with` 块里抛出 `NameError`。下面是代码的执行顺序。

```text
__enter__ → 块内打印 test 并抛错 → __exit__ 收到异常信息 → NameError 继续向外传播
```

这里的 `__exit__` 隐式返回 `None`，异常因此继续传播。仅在确实要处理并消化异常时才返回真值。IDE 中 `stdout` 的普通输出和 `stderr` 的 traceback 可能以不同顺序显示，判断执行顺序时以控制流为准。

<strong style="color: color-mix(in srgb, currentColor 58%, #AB7029)">动手想一想。</strong> 如果 `__exit__` 打印了退出信息，这能说明异常已被处理了吗？检查它的返回值，再判断外层会不会收到异常。

回看 [异常练习](code/exercise/8-错误和异常-done/8_except_error.py)、[with_test.py](code/python_demo/38-done-middle/with_test.py)。

## 三、函数、模块与面向对象

### 3.1 函数的输入、输出和作用域

先用求和、最大最小值、阶乘练习分清参数、局部变量和返回值。再看位置参数、关键字参数和可变参数。`*args`、`**kwargs` 在函数定义处收集参数，在调用处展开参数，这个区别会在装饰器转发参数时用到。

写递归时，可以用一个很小的输入手算，分别标出「什么时候停止」和「上一层拿到下一层的结果后做什么」。

回看 [求最大最小值](code/exercise/9-函数-done/9_2_max_min.py)、[阶乘练习](code/exercise/9-函数-done/9_3_fact.py)、[函数系列实验](code/python_demo/22-done-middle/func_test.py)。

### 3.2 迭代器按需取值，闭包保留状态 `middle`

对迭代器连喊两次 `next()`，它就往前交出两个值。看 `frange()` 时，可以把 `yield` 当作暂停键，交出这次的值，下次来取时再从暂停处继续。用 `iter()` 可以先拿到迭代器。

**组合操作。** `map()` 对元素做变换，`filter()` 决定哪些元素留下，`zip()` 将多个输入按位置配对。先把每一步单独跑通，再组合。

```python
values = map(int, ["1", "2"])
print(list(values))  # [1, 2]
print(list(values))  # []
```

第一次 `list()` 已经取完这个迭代器。需要反复遍历结果时，可以把第一次生成的列表保存下来。

<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">两个计数器会串号吗？</strong> 先调用 `counter(5)` 和 `counter(10)`，拿到两个 `add_one()`。第一个按两下，得到 `6`、`7`。第二个第一次按，依然是 `11`。因为两个函数各自记住了自己的 `cnt`。下一节的 `wrapper` 也能这样记住原函数。

回看 [迭代与高阶函数实验](code/python_demo/22-done-middle/func_test.py)、[闭包计数器](code/python_demo/28-done-middle/func_test2.py)。

### 3.3 装饰器的两段执行过程 `middle → hard`

用计时练习看演进：先在调用前后手写计时，再提取公共逻辑，最后让装饰器返回一个包装函数。带参数装饰器多一层，用来提前收下配置。以第 31 讲为例：

- **定义阶段。** `add = new_tips("add_module")(add)`。外层接收配置，中间层接收原函数，模块名 `add` 最后绑定到包装函数。
- **调用阶段。** `add(4, 5)` 执行包装函数，依次打印 `start`、调用原函数取得 `9`、打印 `stop`、返回 `9`。最外层 `print()` 随后才打印结果。

<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">哪里丢了返回值？</strong> 沿着「原函数 → 包装函数 → 调用方」逐层检查。

- 原函数只调用 `print()`，包装函数拿到 `None`。
- 包装函数忘写 `return`，调用方拿到 `None`。

定义阶段的 `return wrapper` 交出去的是函数本身，等到调用时才执行。

两道课后练习各有一个值得留下的边界。颜色练习通过 ANSI 控制码向终端发出改色指令，支持情况取决于输出环境。超时练习用线程实现等待上限，`Thread.join(timeout)` 到点返回时，工作线程可能仍在运行，详见第四章。

回看 [基础计时装饰器](code/python_demo/30-done-middle/func_test4.py)、[带参数装饰器与输出对照](code/python_demo/31-done-hard/func_test5.py)、[超时练习](code/exercise/11-装饰器-done-hard/11_1_decorator_time.py)、[终端变色练习](code/exercise/11-装饰器-done-hard/11_2_decorator_color.py)。

### 3.4 模块组织代码，对象组织状态 `middle`

模块把相关函数和类集中到文件里。`import` 使模块可用，也会在首次正常导入时执行模块顶层代码。把脚本入口放在 `if __name__ == "__main__":` 下，直接运行时就能演示，被其他模块导入时也能复用其中的定义。

用字典表示玩家时，角色信息和值单独存放，打印和更新交给外部代码。用 `Player` 时，实例持有名字、血量和职业，也提供相应的操作。读类时先问：**它持有什么状态？这些状态什么时候建立、谁可以修改？** 这个办法可以直接用来读下一章的聊天室。

回看 [导入示例](code/python_demo/33-done/mod_test.py)、[Player 与继承示例](code/python_demo/35-done-middle/class_test.py)。

## 四、多线程

### 4.1 从生产者与消费者理解等待 `hard`

把 `Queue(5)` 想成只有五个位置的任务筐。筐满了，放任务的人卡在 `put()` 等空位。筐空了，领任务的人卡在 `get()` 等新任务。任务拿到手后还要做，**做完再调用 `task_done()`**。

| 方法 | 等待条件 | 练习中的用途 |
|---|---|---|
| `Thread.join()` | 指定线程退出 | 文件搜索结束后回收工作线程 |
| `Thread.join(timeout)` | 指定线程退出或等待时间到达 | 超时练习限制调用方等待时间 |
| `Queue.join()` | 队列中所有已提交任务完成 | 文件搜索等待目录扫描全部结清 |

超时练习里，`Thread.join(timeout)` 返回后可以用 `is_alive()` 检查线程。只要工作线程还活着，它就可能继续执行原函数，包括写文件之类的副作用。这个实现给调用方设了等待上限。

回看 [生产者与消费者](code/python_demo/40-done-hard/con_cus.py)、[超时装饰器](code/exercise/11-装饰器-done-hard/11_1_decorator_time.py)。

### 4.2 文件搜索器：目录树怎么分给线程 `hard`

先往「任务筐」里放根目录。线程 1 扫到 `A1`、`A2` 后把它们放进去，线程 2 和线程 3 就能各领一个继续扫。某个线程发现更深的子目录时，还可以继续投新任务。搜索逐层发现目录，多个线程的实际扫描进度可以不同。

<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">筐空了只能说明当前任务都被领走了。</strong> 如果线程 2 还在扫 `A1`，它可能继续发现新目录。现行版本用 `Queue.join()` 等任务结清，然后给每个工作线程发退出标记，最后用 `Thread.join()` 等线程退出。`get()` 和 `task_done()` 成对，也是异常路径能正常收尾的条件。

| 版本 | 谁遍历目录 | 谁匹配文件 | 谁收集结果 |
|---|---|---|---|
| 队列版，现行实现 | 工作线程扫描目录并投递子目录 | 工作线程 | 工作线程在锁内写共享结果 |
| 线程池版，保留在注释中 | 主线程用 `os.walk()` 提供目录 | 线程池工作线程 | 各任务返回自己的结果，由主线程汇总 |

对照这两版时，值得带走的是**先划清任务边界，再决定要共享什么**。工作线程只返回各自的结果时，就能把汇总集中到一个地方。

回看 [文件搜索器及线程池对照](code/exercise/12-多线程-done-hard/12_1_filename_search.py)。

### 4.3 本机聊天室：谁持有共享状态，谁负责收尾 `hard`

Alice 在终端敲下 `@Bob 你好`。这句「你好」怎么出现在 Bob 的屏幕上？Alice 的服务端会话拆出收件人和正文，房间找到 Bob 的会话。随后 Bob 的会话把一行 UTF-8 文本写入连接，由 Bob 的客户端后台线程读到并显示。

| 主体 | 负责什么 |
|---|---|
| `ChatServer` | 监听端口、接入连接，并持有一个共享房间 |
| `ChatRoom` | 登记在线用户、查在线和投递消息 |
| `ChatHandler` | 服务端内部每条连接的会话，处理登录、命令与清理 |
| `ChatClient` | 在终端读取键盘，同时在后台接收消息 |

V1 里，会话直接操作服务端的在线名单。V2 把查重、登记、群发和私聊集中到房间。读 V2 时，可以分开看三件事。

- **登记。** 名单锁把查重和登记放在一起保护。
- **发消息。** 在名单锁内查找接收者，释放名单锁后再发送。每条连接用自己的发送锁，防止多个线程同时向同一连接写消息。
- **断线。** 对应会话发起清理，房间核对连接身份后再注销。

<strong style="color: color-mix(in srgb, currentColor 58%, #AB7029)">动手想一想。</strong> 两个人同时注册同一个名字，为什么「先查重，之后再加锁登记」仍会出错？读完这一节，应能指出哪两步必须一起保护。

回看 [聊天室 V1](code/exercise/12-多线程-done-hard/12_2_2_chat_room_V1.py)、[聊天室 V2](code/exercise/12-多线程-done-hard/12_2_3_chat_room_V2.py)、[设计与本机运行说明](code/exercise/12-多线程-done-hard/chat-room-design.md)。

## 五、标准库、第三方库与综合项目

### 5.1 按问题查库

| 问题 | 对照知识点 | 练习入口 |
|---|---|---|
| 怎么取时间、看时间结构 | `time`、`datetime` | [时间练习](code/python_demo/47-done/time_test.py) |
| 怎么判断路径、拼接路径 | `os`、`os.path`、`pathlib` | [目录练习](code/python_demo/49-done/dir_test.py) |
| 怎么组织一维或多维数据 | NumPy `ndarray`、形状 | [NumPy 练习](code/python_demo/51-done/numpy_test.py) |
| 怎么操作带行列标签的数据 | pandas `Series`、`DataFrame` | [pandas 练习](code/python_demo/55-done/pandas_test.py) |
| 怎么从 CSV 读数据并展示 | pandas 读取、Matplotlib 与 Seaborn 绘图 | [鸢尾花绘图练习](code/python_demo/59-done/plt_test.py) |

日志、命令行参数、归档、JSON 和测试等主题可以按需从 标准库讲义（`materials/std_lib.pdf`） 回查。原图里的 TensorFlow 作为课程索引保留。数据工具这里主要用本地已有的数组、表格和绘图案例。

### 5.2 网页已经拿到了，为什么结果还是空的 `middle`

<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">先确认哪一步失败。</strong> 网页已经拿到，就单独检查提取规则。第 66 讲旧正则期待的是 `class="title">…</div>` 一类结构，练习所用图书页面把书名放在链接的 `title` 属性里。页面即使获取成功，提取规则和实际结构对不上，`findall()` 也会返回 `[]`。

**拿一行 HTML 试试。** 例如对 `<a href="catalogue/example/index.html" title="Example Book">`，两个捕获组分别得到链接和书名。

**最后处理空格。** `re.sub(r"\s", "", name)` 会得到 `ExampleBook`，`name.strip()` 只处理首尾空白。选择哪种写法取决于输出是否需要保留书名中间的空格。

下一讲的 BeautifulSoup 可以按标签和属性解析 HTML。可以把它和正则版放在一起回看，观察页面属性顺序或标签嵌套变化时，两种写法各依赖哪些条件。

回看 [正则提取](code/python_demo/66-done-middle/pachong5.py)、[分步骤练习](code/python_demo/66-done-middle/pachong5_min.py)、[BeautifulSoup 示例](code/python_demo/69-done/pachong6.py)。

### 5.3 dbdb：从一行字典赋值读懂存储分层 `hard`

从 `test.py` 里的一个动作读起。写下 `db["name"] = "Alice"`，在当前连接里马上读得到 `Alice`。接着调用 `commit()`，关掉文件再打开，还是能读到它。<strong style="color: color-mix(in srgb, currentColor 58%, #008F79)">关掉再开，数据库去哪里找刚才写下的值？</strong> 带着这个问题往下看四层代码。

| 层次 | 职责 | 读代码时观察什么 |
|---|---|---|
| 接口 `interface.py` | 接收字典式读取、赋值、删除、提交和关闭 | `db[key]` 和 `db[key] = value` 分别走哪个入口 |
| 逻辑 `logical.py` | 管理根引用、对象引用、写锁与提交 | 当前连接为什么能读到待提交的修改 |
| 树 `binary_tree.py` | 按键查找、插入和删除节点 | 修改路径上哪些节点是新的，哪些子树可复用 |
| 存储 `physical.py` | 读写字节记录与文件头根地址 | 重新打开时，从哪里找到整棵树的入口 |

这个案例有三个值得画在纸上的设计点。

1. **按需加载。** 打开文件先取得根地址。沿树查找时，再通过引用读取需要的节点或值。
2. **路径复制。** 插入或修改时，沿受影响的路径构造新节点，复用未改变的子树。
3. **提交顺序。** 先写值和子节点，才能在父节点保存它们的地址。等新树准备好，再更新文件头里的根地址。关闭再打开时，就能沿已提交的根地址找到数据。

<strong style="color: color-mix(in srgb, currentColor 58%, #AB7029)">动手想一想。</strong> 试着解释去掉 `commit()` 再重开的结果。把「当前连接用的内存根」和「文件头记录的根地址」分别画出来，判断两次读取各从哪个入口开始。

最后顺手厘清源码与构建产物。`dbdb/` 是回看和修改源码的入口，`setup.py` 描述包的构建配置。构建目录里的副本用于构建或分发。

回看 [dbdb 读写示例](code/python_demo/71-done-hard/code/dbdb/test.py)、[dbdb 项目结构与设计](code/python_demo/71-done-hard/code/README-dbdb-design.md)、[包配置](code/python_demo/71-done-hard/code/setup.py)。
