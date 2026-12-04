class Testwith(object):
    '''
    with 包含了 __enter__ 和 __exit__ 方法
    '''
    def __enter__(self):
        print('run now ')

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_tb is None:
            print('exit normal ')
        else:
            print('exit with exception')
            # return True   # 返回真值 = 抑制异常，不再向上抛


with Testwith():
    print('test')
    raise NameError('Exception')

# 执行结果与链路对应关系
# ----------------------
# run now                  <- __enter__（第 5-6 行），进入 with 时自动调用
# test                     <- with 块体（第 16 行）
# exit with exception      <- __exit__ 的 else 分支（第 8-12 行），抛异常后 exc_tb 不为 None
# Traceback ...            <- __exit__ 没有 return，隐式返回 None（假值）
# NameError: Exception        异常不被抑制，继续向上传播，顶层无人接住
#                             解释器打印 traceback，进程退出码 1
#
# 一句话：__enter__ -> 块体抛异常 -> __exit__ 打印「exit with exception」 -> 返回 None 不吞异常 -> 异常逃逸到顶层 -> traceback + exit 1
#
# 注：IDE 里 traceback 显示在最前面，是 stderr 先刷新、stdout 有缓冲的显示顺序问题；
#     真实执行顺序就是上面这个，traceback 发生在最后。
#
# 异常总结
# --------
# 类型：NameError（Python 内置异常类，平时变量名写错时自动抛的就是它）
# 消息：Exception（只是一个描述字符串，不是 Exception 类）
# 位置：with_test.py 第 17 行，手动 raise
# 性质：故意的，示例代码用来模拟「with 块内发生异常」，不是程序缺陷
# 处理：__exit__ 只打印、不返回真值 -> 异常未被抑制 -> 未捕获 -> exit code 1
# 解决：__exit__ 里 return True 即可吞掉异常，输出只剩前三行，退出码 0
