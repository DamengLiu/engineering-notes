# 练习二 定义装饰器，实现不同颜色显示执行结果的功能
# 1、向装饰器传递参数，通过传递的参数获取到输出的颜色
# 2、被装饰函数的print()输出根据装饰器得到的颜色进行输出


# V2：装饰器工厂 —— 先接收颜色参数，再接收函数（三层结构）
#     定义装饰器，实现不同颜色显示执行结果的功能
import sys
# ANSI 前景色码：\033[<code>m 开始染色，\033[0m 恢复默认
COLORS = {
    "red": 31,
    "green": 32,
    "yellow": 33,
    "blue": 34,
}
# ↑ ANSI 转义序列是写给"终端"的控制指令，不是给人看的文字：
#   \033 是 ESC 控制字符，[31m = 前景红（32 绿、33 黄、34 蓝），\033[0m = 复位。
#   终端收到后不显示它们，而是切换显示状态，相当于"换一支笔"。


def color(name):
    code = COLORS[name]                  # 第 1 层：装饰器参数，装饰时就确定颜色
    # ── 第 1 层 color(name)：装饰"时"执行，负责收配置 ─────────────────
    # 执行时机：写下 @color("red") 的那一刻，而不是调用 gen_test(1) 时。
    # 作用    ：按名字查出颜色码，把 code=31 存进闭包 cell。
    # 返回    ：decorator 函数，交给第 2 层。
    # 为什么多这一层：@ 只给装饰器一次"接收被装饰函数"的机会，
    #   要想先传颜色参数，就必须在外面再套一层"工厂"。

    def decorator(func):                 # 第 2 层：接收被装饰的函数
        # ── 第 2 层 decorator(func)：紧跟着执行，负责收函数 ───────────
        # 执行时机：color("red") 返回后，立刻 decorator(原 gen_test)。
        # 作用    ：把原函数对象存进闭包 cell（func），再造出 wrapper。
        # 返回    ：wrapper 函数，交给第 3 层。
        # 注意    ：此刻全局名字 gen_test 已被重新绑定到 wrapper，
        #           原函数不再被这个名字引用，只活在 wrapper 的闭包里。

        def wrapper(*args, **kwargs):    # 第 3 层：接收调用时传的参数
            # ── 第 3 层 wrapper(*args, **kwargs)：真正"调用时"才执行 ──
            # 执行时机：gen_test(1) 时。
            # args   ：位置参数元组，gen_test(1) → (1,)
            # kwargs ：关键字参数字典，gen_test(i=1) → {'i': 1}
            # 星号的作用：定义处 * 是"收集"（打成 tuple/dict），
            #             调用处 * 是"展开"（拆回参数），
            #             所以 wrapper 不用知道原函数有几个参数。

            if not sys.stdout.isatty():  # 输出被重定向时（如 PyCharm 默认运行窗）只输出纯文本
                return func(*args, **kwargs)
                # ↑ isatty() 为 False 表示 stdout 不是真终端（管道、文件、运行窗）。
                #   此时 ANSI 码不会被解释，只会变成 ←[31m 之类的乱码，
                #   所以跳过染色，退化成纯函数调用。你这次运行看到纯文本就是这里生效。

            print("\033[%dm" % code, end="")   # 打开颜色
            # ↑ 开色码：code 来自第 1 层的闭包（red → 31）。
            #   end="" 不能省：默认 print 会换行，而颜色码是"看不见的开关"，
            #   后面若跟换行，屏幕上会多出一行空行。

            try:
                return func(*args, **kwargs)   # 函数内部的 print 都按该颜色输出
                # ↑ 原样穿透：args/kwargs 拆包转发，返回值也原样返回。
                #   原函数执行期间终端处于"红笔"状态，
                #   所以函数体完全不用知道颜色的存在，它的 print 自动变红。
            finally:
                print("\033[0m", end="")       # 无论是否异常，都恢复默认色
                # ↑ 复位码。放 finally 里保证抛异常时也执行；
                #   否则终端会一直停在红色，连后面的报错信息都是红的。
        return wrapper
        # ↑ 第 2 层必须 return wrapper，否则 gen_test 会被绑定成 None。

    return decorator
    # ↑ 第 1 层必须 return decorator，@ 才能拿到它去接收函数。


@color("red")
def gen_test(i):
    print("Hello word %d" % i)

# ── @ 语法糖展开 ─────────────────────────────────────────────────────
# 上面三行完全等价于：
#   def gen_test(i):
#       print("Hello word %d" % i)
#   gen_test = color("red")(gen_test)
# 一步拆三步：
#   color("red")            → decorator（第 1 层，code=31 进闭包）
#   decorator(原 gen_test)  → wrapper   （第 2 层，func=原函数进闭包）
#   gen_test(1)             → wrapper(1)（第 3 层，真正执行）
# 前两步在"定义时"发生，第三步在"调用时"发生。

@color("green")
def gen_test2(i):
    print("Hello word %d" % i)

# ↑ 另一套完全独立的闭包：另一个 wrapper，cell [code]=32，
#   cell [func] 指向原来的 gen_test2。红、绿互不干扰。

gen_test(1)
gen_test2(2)

# ── 调用时的完整链条 ─────────────────────────────────────────────────
# gen_test(1)
#   → wrapper(1)                     （gen_test 这个名字已指向 wrapper）
#   → args=(1,), kwargs={}
#   → 打印 \033[31m 开红 → 原 gen_test(1) 执行 print → finally 打印 \033[0m 复位
#
# 伪终端下截获到的实际字节：
#   '\x1b[31mHello word 1\n\x1b[0m'
#   = 开色（不可见） + 原函数的输出 + 复位（不可见）
#   可见原函数根本没变，也没收到颜色参数，颜色靠"时间顺序"包裹住它。


# ── 闭包里的"指针"链（运行时验证） ───────────────────────────────────
# gen_test ──名字──► wrapper
#                      ├─ 闭包 cell [code] = 31
#                      └─ 闭包 cell [func] ──► 原来的 gen_test 函数对象
#                                               └─ 里面才是 print("Hello word %d" % i)
#
# gen_test2 ──名字──► 另一个 wrapper
#                      ├─ 闭包 cell [code] = 32
#                      └─ 闭包 cell [func] ──► 原来的 gen_test2
#
# 运行时可用 gen_test.__closure__ 和 gen_test.__code__.co_freevars 查看，
# co_freevars 是 ('code', 'func')，两个 cell 的内容分别是 31 和原函数。


# ── 三层执行时机总览 ─────────────────────────────────────────────────
# 第 1 步  color("red")            → 返回 decorator（code=31 进闭包）
# 第 2 步  decorator(原 gen_test)  → 返回 wrapper（func=原函数进闭包）
# 第 3 步  gen_test(1)             → 执行 wrapper(1)
#
# 装饰器通用骨架：
#   def 工厂(配置):
#       def decorator(func):
#           def wrapper(*args, **kwargs):
#               前置动作(配置)
#               try:
#                   return func(*args, **kwargs)   # 参数/返回值都原样穿透
#               finally:
#                   后置动作()
#           return wrapper
#       return decorator


# # V1：装饰器模式
# def color(func):         # 外层：接收被装饰的函数
#     def wrapper(i):       # 内层：接收调用时传的参数
#         if (i==1) :
#             print("红色")
#         else:
#             print("绿色")
#         func(i)
#     return wrapper        # 必须 return
#
# @color
# def gen_test(i):
#     print("Hello word")
#
# gen_test(1)
# gen_test(2)
