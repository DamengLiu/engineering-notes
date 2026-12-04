def new_tips(argv):
    def tips(func):
        def nei(a, b):
            print('start %s %s' % (argv, func.__name__))
            res = func(a, b)
            print('stop')
            return res
        return nei
    return tips

@new_tips('add_module')
def add(a, b):
    return (a + b)

@new_tips('sub_module')
def sub(a, b):
    return (a - b)

print(add(4, 5))
print(sub(7, 3))

# =============================================================================
# 【输出解读】
#
#   start add_module add
#   stop
#   9
#   start sub_module sub
#   stop
#   4
#
# 要点：9 和 4 不是 add/sub 内部打印的，而是第 19、20 行最外层的 print 打印的。
#       因为 add 里写的是 return (a + b)，只返回值、不打印；
#       nei 里写的是 res = func(a, b) ... return res，只接值、再透传。
#       所以 9 必须等 nei 整个执行完、把值返回给调用方之后，才会被外层 print 印出来。
#       顺序必然是 start → stop → 9，三者不会交错。
#
# =============================================================================
# 【调用链（以 add(4, 5) 为例）】
#
#   阶段一：模块加载时完成"贴标签"，此时函数体一行都没执行
#       @new_tips('add_module')    等价于: add = new_tips('add_module')(add)
#       new_tips('add_module')  -> 返回 tips      (闭包捕获 argv='add_module')
#       tips(原add函数)          -> 返回 nei       (闭包捕获 func=原add函数)
#       模块全局名 add 被重新绑定为 nei
#
#   阶段二：第 19 行 print(add(4, 5))，此时 add 已经是 nei
#       add(4, 5)
#         └─ nei(4, 5)                      闭包: argv='add_module', func=原add
#              print('start add_module add')   -> 输出第 1 行
#              res = func(4, 5)                -> 原add执行，返回 9，不打印
#              print('stop')                   -> 输出第 2 行
#              return res                      -> nei 返回 9
#       print(9)                              -> 输出第 3 行
#
#   装饰器的本质：被装饰函数只管算数(return)，装饰器只管横切逻辑(打日志)，
#   结果的打印/使用责任交还调用方。
#
# =============================================================================
# 【为什么是 start add_module add 而不是 nei】
#
#   func.__name__ 取的是闭包捕获的“原始函数对象”，它一直是 'add'，从未被改名。
#   被重新绑定的只是模块全局名 add（现在指向 nei），原对象本身没变。
#
#   提醒：现代写法应给 nei 加 @functools.wraps(func)，否则 nei 会丢掉原函数的
#         __name__/__doc__。本例因为用闭包里的 func.__name__ 取值，才恰好正常。
#
# =============================================================================
# 【与上一版对比：为什么会打出 None】
#
#   旧版: nei 里只写 func(a, b)，没有 return        -> nei 隐式返回 None
#         add 里写 print(a + b)，没有 return        -> add 隐式返回 None
#         输出: start / 9 / stop / None
#              其中 9 是 add 内部打的，夹在 start 和 stop 中间；
#              最后的 None 是最外层 print 打印 nei 的返回值。
#
#   新版: nei 用 return res 透传，add 用 return (a + b) 返回
#         输出: start / stop / 9
#              9 挪到了最外层，None 消失。
#
#   结论：装饰器返回的包装函数 nei 是“新函数”，返回值完全由 nei 自己的 return 决定。
#        不写 return，原函数算出的值就被丢掉了 —— 这就是最经典的装饰器坑：
#        转发参数，也要转发返回值。
# =============================================================================
# 【延伸：多层装饰器的执行方向是洋葱式】
#
#   @A
#   @B
#   def f(): ...
#   等价于 f = A(B(f))，即“由内向外贴、由外向内调”。
#   若 A、B 都打日志，输出顺序为：A-start / B-start / 函数体 / B-stop / A-stop
# =============================================================================