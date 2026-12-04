# 练习一 定义装饰器，用于打印函数执行的时间
# 1、统计函数开始执行和结束执行的时间
# 2、扩展练习：为装饰器传入超时时间，函数执行超过指定时间后退出

# 为装饰器传入超时时间，函数执行超过指定时间后退出
# signal.SIGALRM / signal.alarm 是 Unix 专有的，Windows 下没有这两个属性，
# 所以这里改用「子线程执行 + join 超时」的跨平台写法。
import time
import threading
# V4.2：装饰器中引入超时时间
def timeout(seconds=10, error_message="Timer expired"):
    # ── 第 1 层（装饰器工厂）：装饰时执行，不是调用时 ────────────────
    # @timeout(5) 等价于 getinfo = timeout(5)(getinfo)：
    #   timeout(5)            → 返回 decorator，seconds / error_message 进闭包
    #   decorator(原 getinfo) → 返回 wrapper，原函数进闭包
    # 注意：这里的"超时"只是让调用方最多等 seconds 秒，
    #       并不会真正终止原函数（见文件末尾说明）。

    def decorator(func):
        # ── 第 2 层：接收被装饰的函数 ────────────────────────────────
        # 此刻全局名字 getinfo 已被重新绑定到 wrapper，
        # 原函数不再被这个名字引用，只活在 wrapper 的闭包里。

        def wrapper(*args, **kwargs):
            # ── 第 3 层：getinfo('Test!') 调用时才执行 ───────────────
            outcome = {}                     # ① 跨线程"交接箱"：子线程无法用 return
                                             #    把结果交给主线程，用共享字典传递。

            def target():
                # 真正调用原函数的地方，运行在子线程里。
                try:
                    outcome["result"] = func(*args, **kwargs)   # ② 正常：存返回值
                except BaseException as e:   # 子线程里的异常带回主线程
                    outcome["error"] = e     # ③ 出错：先接住存起来，主线程稍后重新抛出
                                             #    否则子线程只会打印 traceback 后默默结束，
                                             #    主线程完全不知道发生过异常。

            worker = threading.Thread(target=target, daemon=True)  # ④ 创建子线程
            # daemon=True：守护线程。主线程结束时解释器不等它，进程直接退出，
            #              它会被强制终止（finally 也不保证执行）。
            # daemon=False（默认）：解释器退出前会等它跑完。
            worker.start()                   # ⑤ 子线程开跑，与主线程并行
            worker.join(seconds)             # ⑥ 主线程最多等 seconds 秒
            # join 返回的两种情况：
            #   a) 函数在 5 秒内跑完 → 线程已结束，join 提前返回
            #   b) 5 秒到了还没跑完   → join 超时返回，线程仍在跑
            # join 不会终止线程，只是主线程不再等。
            if worker.is_alive():            # ⑦ 还活着 = 5 秒内没跑完 = 超时
                raise TimeoutError(error_message)
                # 注意：这只是主线程"不等了、向上报告"，
                #       worker 仍在后台继续执行原函数！
            if "error" in outcome:           # ⑧ 原函数自己抛的错，原样还给调用方
                raise outcome["error"]
            return outcome["result"]         # ⑨ 正常返回原函数的结果
        return wrapper                       # 第 2 层必须 return wrapper
    return decorator                         # 第 1 层必须 return decorator


@timeout(5)
def getinfo(msg):
    print("getinfo start!")
    print("msg: %s" % msg)
    time.sleep(10)
    print("getinfo end!")
    return 1

# ↑ 装饰后 getinfo 实际指向 wrapper，调用 getinfo('Test!') 执行的是 wrapper('Test!')。
#   原函数的逻辑：打印 start / msg → 睡 10 秒 → 打印 end → 返回 1。
if __name__ == '__main__':
    try:
        getinfo('Test!')
    except TimeoutError as e:
        print("time out: %s" % e)

# ── 输出顺序（实测总耗时约 5 秒） ─────────────────────────────────────
# 1. getinfo start!           ← worker 子线程，t≈0
# 2. msg: Test!               ← worker 子线程，t≈0
# 3. time out: Timer expired  ← 主线程，t≈5，由上面的 except 打印
# 4. getinfo end!             ← 永远不会出现
#
# 时间轴：
#   t≈0   主线程调用 wrapper('Test!') → 启动 worker → join(5) 阻塞
#   t≈0   worker 执行原函数 → 打印前两句 → 进入 sleep(10)
#   t≈5   主线程 join 超时 → is_alive() 为 True → raise TimeoutError
#         → except 捕获并打印 "time out: Timer expired"
#   t≈5   主线程走到文件末尾 → 解释器退出
#   t=10  worker 本应打印 "getinfo end!"，但进程早已退出，daemon 线程被终止
#
# ── 重点：超时 != 函数停止 ───────────────────────────────────────────
# join(5) 只是"主线程最多等 5 秒"，不是给函数设的闹钟。
# raise TimeoutError 只表示主线程不等了，worker 仍在后台继续睡它的 10 秒。
# 对照实验（把时间缩短）：join(0.5) 超时返回后，worker 仍会在 2 秒时打印结束语句，
# 证明 join 超时不会终止线程。
# 在本程序里可以这样观察：
#   - 在 getinfo('Test!') 后面加 time.sleep(6)：主线程活到 t≈11，
#     worker 会在 t=10 打印 "getinfo end!"，尽管 t=5 已判定超时。
#   - 把 daemon 改成 False：解释器退出前会等 worker 跑完，
#     程序总耗时约 10 秒，并且会打印 "getinfo end!"。
# 结论：这类超时装饰器只能做到"调用方提前返回"，原函数的副作用
# （写文件、发请求、改状态等）可能仍会发生。Python 没有安全强杀线程的机制，
# 真要取消需要可中断设计（Event、子进程、asyncio 等）。
#
# ── daemon 控制什么 ─────────────────────────────────────────────────
# daemon=True 的唯一含义：主线程结束时，解释器不等这个子线程，
# 直接退出并强制终止它（不保证执行 finally / 清理代码）。
#   daemon=True  + 主线程 t≈5 结束  → 总耗时≈5s，无 end 输出
#   daemon=False + 主线程 t≈5 结束  → 总耗时≈10s，t=10 打印 end
#   daemon=True  + 主线程活到 11s    → 总耗时 11s，t=10 打印 end


# import time
#
# # V3.5：装饰器中引入超时时间
# def timmer(seconds):               # 第 1 层：接收装饰器参数（超时阈值）
#     def decorator(func):           # 第 2 层：接收被装饰的函数
#         def wrapper(i):            # 第 3 层：接收调用时传的参数
#             start_time = time.time()
#             print("test %d：函数体部分" % i)
#             func(i)                # 调用原函数
#             stop_time = time.time()
#             elapsed = stop_time - start_time
#             print("运行时间是 %s 秒" % elapsed)
#             if elapsed > seconds:  # 比较"实际耗时"，不是编号 i
#                 raise TimeoutError(f"{func.__name__} 超时（{elapsed:.2f}s > {seconds}s）")
#         return wrapper
#     return decorator
#
# @timmer(2)                         # 超时阈值 2 秒
# def gen_test(i):
#     time.sleep(5)
#
# for n in (1, 2):
#     try:
#         gen_test(n)
#     except TimeoutError as e:
#         print("time out: %s" % e)

# # V3：装饰器模式
# def timmer(func):         # 外层：接收被装饰的函数
#     def wrapper(i):       # 内层：接收调用时传的参数
#         start_time = time.time()
#         print("test %d：函数体部分" % i)
#         func(i)           # 调用原函数
#         stop_time = time.time()
#         print("运行时间是 %s 秒" %(stop_time - start_time))
#     return wrapper        # 必须 return
# # @timmer 等价于 gen_test1 = timmer(gen_test1)：
# # 装饰器返回什么，gen_test1 这个名字就变成什么。
# # 所以必须 return wrapper，把包装后的函数交出去，名字才能继续被调用。
# # 若不 return，函数隐式返回 None：原函数虽被包住、wrapper 也已定义，
# # 却没有东西把它交出来，gen_test1 拿到 None，调用即报
# # 'NoneType' object is not callable。
# #
# # 为什么是 wrapper 而不是 wrapper()：
# #   return wrapper   → 返回函数对象本身，不执行，
# #                      调用时机由以后的 gen_test(1) 决定（正确）
# #   return wrapper() → 括号表示当场调用，装饰阶段就执行，
# #                      名字拿到的是调用结果（通常是 None），缺参还会报 TypeError（错误）
#
# @timmer                   # 等价于 gen_test = timmer(gen_test(i))
# def gen_test(i):
#     time.sleep(1)
#
# gen_test(1)
# gen_test(2)

# # V2：提取公共过程，形成函数
# def gen_test(i, func):
#     start_time = time.time()
#     print("test %d：函数体部分" % i)
#     func()
#     stop_time = time.time()
#     print("运行时间是 %s 秒" %(stop_time - start_time))
#
# def func():
#     time.sleep(1)
#
# gen_test(1, func)
# gen_test(2, func)

# # V1：常规模式：过程实现
# def gen_test1():
#     start_time = time.time()
#     print("test1：函数体部分")
#     time.sleep(1)
#     stop_time = time.time()
#     print("运行时间是 %s 秒" %(stop_time - start_time))
#
# def gen_test2():
#     start_time = time.time()
#     print("test2：函数体部分")
#     time.sleep(1)
#     stop_time = time.time()
#     print("运行时间是 %s 秒" %(stop_time - start_time))
#
# gen_test1()
# gen_test2()
