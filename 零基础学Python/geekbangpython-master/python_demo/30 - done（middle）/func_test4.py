import time

# print(time.time())

def timmer(func):
    def wrapper():
        start_time = time.time()
        func()
        stop_time = time.time()
        print("运行时间是 %s 秒 " % (stop_time - start_time))
    return wrapper


@timmer
def i_can_sleep():
    time.sleep(1)


# start_time = time.time()
i_can_sleep()
# stop_time = time.time()

# print('函数运行了 %s 秒' %(stop_time-start_time))


# ============================================================
# 【装饰器 timmer 说明】
#
# 作用：给任意函数"外挂"计时功能，不修改原函数代码。
#
# 原理拆解：
#   1. timmer(func) 接收一个函数作为参数，返回一个新函数 wrapper。
#      → 这是"高阶函数"：收函数、返函数。
#
#   2. wrapper 内部用闭包记住了外层的 func：
#         start_time = time.time()   # 调用前记时间
#         func()                     # 执行原函数（被闭包捕获）
#         stop_time = time.time()    # 调用后记时间
#         print(差值)                 # 打印耗时
#
#   3. @timmer 是语法糖，等价于：
#         i_can_sleep = timmer(i_can_sleep)
#      注意：这一步在"函数定义时"就执行了，不是调用时。
#      执行后，名字 i_can_sleep 已指向 wrapper，原函数成了闭包里的 func。
#
#   4. 调用 i_can_sleep() 时，实际执行的是 wrapper()：
#      先计时 → 再调原函数 → 最后打印耗时（约 1.0 秒）。
#
# 意义：
#   被注释掉的手动计时代码每加一个函数就要复制一遍；
#   用 @timmer 后，任何函数加一行装饰器就自动拥有计时能力
#   （典型的"横切关注点"场景）。
#
# 已知局限（改进方向）：
#   - wrapper 无参数：被装饰函数若带参数会报错
#     → 应改为 def wrapper(*args, **kwargs)，并 return 结果
#   - 元信息丢失：i_can_sleep.__name__ 会变成 "wrapper"
#     → 可加 @functools.wraps(func)
#   - 命名：timmer 应为 timer（拼写问题，不影响逻辑）
#
# 一句话总结：
#   @timmer 把 i_can_sleep 替换成 wrapper；
#   调用时 wrapper 先计时、再通过闭包调原函数、最后打印耗时
#   —— 函数没变，行为被"包"了一层，这就是装饰器的本质。
# ============================================================
