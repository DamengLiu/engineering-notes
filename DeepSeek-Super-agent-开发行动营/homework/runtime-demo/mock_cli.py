"""由 demo.py 的 Runtime.start() 启动，用三条固定消息模拟命令行程序的执行进度。"""

import os
import time

for step in ("开始分析", "正在读取文件", "分析完成"):
    # 输出接到管道时，Python 可能先缓存文字。flush=True 让父进程及时读到每一行，
    # 这样它才能在收到第二条消息后、第三条消息发出前请求取消。
    print(f"[Mock CLI 子进程 {os.getpid()}] {step}", flush=True)
    if step != "分析完成":
        # 只暂停这个子进程，父进程仍可以处理已经收到的消息。
        time.sleep(1)
