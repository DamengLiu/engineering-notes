import  threading
from threading import  current_thread

class Mythread(threading.Thread):
    def run(self):
        print(current_thread().name, 'start')
        print('run')
        print(current_thread().name, 'stop')


t1 = Mythread()
t1.start()
t1.join()

print(current_thread().name, 'end')

# 2. join() 只保证 t1 和主线程的顺序
#
# 你的代码：
#   t1.start()
#   t1.join()
#
#   print(current_thread().name, 'end')
#
# t1.join() 的含义是：主线程阻塞等待 t1 结束。
# 所以对于 t1 来说，执行顺序是：
#   1. t1 的 stop 一定先打印
#   2. t1 结束
#   3. join 返回
#   4. 主线程打印 end
#
# 也就是说，主线程的 MainThread end 一定在 t1 的 stop 之后。
#
# 注意：join() 只保证“主线程等待 t1 结束”这一层顺序，
# 并不保证其他线程之间的输出顺序。