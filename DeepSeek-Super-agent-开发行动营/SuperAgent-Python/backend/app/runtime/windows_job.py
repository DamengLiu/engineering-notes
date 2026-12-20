"""Windows 本地 CLI 的进程组。只有 Windows 环境会导入 pywin32。"""

import sys
from uuid import uuid4

import win32api
import win32con
import win32job

# 先启动只等待一个字节的引导进程，加入 Job 后再放行，避免 CLI 抢先创建未受控的子进程。
# os.read 精确消费放行字节，后面的标准输入完整交给 CLI；命令参数始终独立传入。
_GATE = """
import os, subprocess, sys
if os.read(0, 1) != b"!":
    sys.exit(1)
sys.exit(subprocess.call(sys.argv[1:], stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr))
"""


def gated(argv):
    """使用隔离模式运行固定的引导程序，用户目标只经 stdin 发送。"""
    return (sys.executable, "-I", "-c", _GATE, *argv)


class WindowsJob:
    """一个任务对应一个 Job，系统在最后一个句柄关闭时清除组内残留进程。"""

    def __init__(self, pid: int):
        self.handle = win32job.CreateJobObject(None, uuid4().hex)
        info_class = win32job.JobObjectExtendedLimitInformation
        info = win32job.QueryInformationJobObject(self.handle, info_class)
        info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(self.handle, info_class, info)
        rights = win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE
        process = win32api.OpenProcess(rights, False, pid)
        try:
            win32job.AssignProcessToJobObject(self.handle, process)
        finally:
            process.Close()

    def stop(self):
        win32job.TerminateJobObject(self.handle, 1)

    def active(self):
        info = win32job.QueryInformationJobObject(
            self.handle, win32job.JobObjectBasicAccountingInformation
        )
        return info["ActiveProcesses"]

    def close(self):
        self.handle.Close()
