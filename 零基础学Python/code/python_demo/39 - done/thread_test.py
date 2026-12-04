import  threading
import  time
from threading import current_thread

def myThread(arg1, arg2):
    print(current_thread().name, 'start')
    print('%s %s' % (arg1, arg2))
    time.sleep(1)
    print(current_thread().name, 'stop')


threads = []
for i in range(1, 6, 1):
    # 线程对象没有 start 之前不执行；start 之后由操作系统调度
    t1 = threading.Thread(target=myThread, args=(i, i + 1))
    t1.start()
    # t1.join()
    threads.append(t1)

print(current_thread().name, 'end')

# 输出：
# Thread-1 start
# run
# Thread-1 stop
# MainThread end
#
# 为什么多线程 print 会“乱”
#
# print(current_thread().name, 'start') 看起来是一行，但它不是原子操作。
# Python 的 print 内部大致会分多次写：
#   1. 写 current_thread().name
#   2. 写空格
#   3. 写 'start'
#   4. 写换行
#
# 线程调度可能发生在这些步骤之间。例如两个线程同时打印：
#   print(current_thread().name, 'start')
#
# 可能出现：
#   Thread-1 (myThread)Thread-2 (myThread) start
#    start
#
# 原因：A 线程写完线程名后被切走，B 线程插进来写了自己的线程名；
# 然后 A/B 继续写 start，导致输出交错。