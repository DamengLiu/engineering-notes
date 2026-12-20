"""第 06 讲：用两个 Python 进程观察一次运行从启动到结束的过程。

在本目录执行 python demo.py 看完整输出，再用 python demo.py --cancel 对比。
从文件末尾的主程序读起，跟进 Runtime.start()，再看 RunHandle 如何操作同一个子进程。
"""

import os
from pathlib import Path
import subprocess
import sys


class RunHandle:
    """每个句柄只管理这一次启动的子进程。"""

    def __init__(self, process):
        self.process = process

    def events(self):
        """逐行返回子进程的输出。没有新行且管道仍打开时，父进程会在这里等。"""
        # 子进程每打印一行，这里就读到一条消息。
        for line in self.process.stdout:
            # yield 把这一行交给主程序处理。外层循环取下一条时，才继续往下读。
            yield line.rstrip()

    def cancel(self):
        """请求终止这次启动的子进程，随后由 wait() 确认它已经退出。"""
        self.process.terminate()

    def wait(self):
        """等待子进程退出并返回退出码。正常跑完示例时为 0，取消时的值取决于系统。"""
        return self.process.wait()


class Runtime:
    """负责启动 Mock CLI，把后续的读取、取消和等待交给运行句柄。"""

    def start(self):
        """创建进程后就返回句柄，主程序可以在任务执行期间读取消息。"""
        # 从 demo.py 的位置找同目录脚本，即使在其他目录执行也能找到它。
        script = Path(__file__).with_name("mock_cli.py")
        # sys.executable 让子进程沿用当前 Python 解释器。-X utf8 让它按 UTF-8 输出，
        # 父进程再用相同编码读取管道，避免中文消息乱码。
        process = subprocess.Popen(
            [sys.executable, "-X", "utf8", str(script)],
            # PIPE 把子进程的标准输出接到 process.stdout，供 events() 逐行读取。
            stdout=subprocess.PIPE,
            encoding="utf-8",
        )
        print(f"[Runtime 父进程 {os.getpid()}] 启动了子进程 {process.pid}")
        return RunHandle(process)


if __name__ == "__main__":
    runtime = Runtime()
    handle = runtime.start()
    print("[主程序] 拿到句柄，开始读消息")

    for number, message in enumerate(handle.events(), start=1):
        print(message)
        if "--cancel" in sys.argv and number == 2:
            # break 只能让父进程退出读消息的循环。要让子进程也停下来，还需调用 cancel()。
            print("[主程序] 收到第二条消息，调用 handle.cancel()")
            handle.cancel()
            break

    # 两条路径在这里汇合。正常执行时先读完管道，取消时则在发出终止请求后等待退出。
    code = handle.wait()
    print(f"[主程序] handle.wait() 返回退出码 {code}")
