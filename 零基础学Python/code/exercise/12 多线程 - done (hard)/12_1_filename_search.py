"""练习一
1. 对某一文件夹启动10个线程查找文件包含abc三个字符的文件名，并显示该文件所在的路径
2. 尽量使用面向对象编程方式实现

运行：python 12_1_filename_search.py
搜索目录、关键词和大小写选项在文件末尾的运行入口配置。

===============================================================================
一、面对什么问题：搜索一棵目录树
===============================================================================
文件夹像一棵树，每层可以放文件，也可以继续套文件夹。例如：
    根目录包含 A、B；A 包含 A1、A2；B 包含 B1。
    这些目录里各自还放着文件，我们要找出文件名包含 abc 的文件。

一个线程做，就像一个工人依次检查根目录、A、A1、A2、B、B1。
多个线程协作，就让空闲的工人接手一个目录，一起把整棵树检查完。

===============================================================================
二、怎样分工：三个工人，共用一个任务筐
===============================================================================
用 3 个工作线程举例（下面的代码实际启动 10 个）：
    每张任务单只写一个目录，领到它，就检查这个目录的直接内容。
    开始筐里只有“根目录”。第一个工人发现 A、B，就把它们放进筐，
    另外两个工人便能分别接手。检查 A 时又发现 A1、A2，继续放进筐，
    接下来谁先空下来，谁就领取。

任务跟着目录拆，线程跟着空闲分。工人没有固定负责的树枝，
检查完 A，也可能接着去检查 B1。不同深度的目录可以同时有人处理，
整棵目录树随着扫描逐渐展开。

===============================================================================
三、怎样落到代码：领任务、记结果、等收工
===============================================================================
Thread 是工人：每个线程执行同一个 worker()，反复领目录、扫描内容。
Queue 是任务筐：get() 领取目录，put() 放入新发现的子目录，
    task_done() 表示手里的这一项任务已经结清。筐空时，get() 会等待。
matches 是共同的登记本：找到匹配文件就记下来，写入时用 Lock 保护。

记住：筐空了，活可能还在手上。
A1、A2、B1 都被领走时，筐已经空了，三个工人却可能还在检查，
甚至还会发现新的子目录。get() 只是领走任务，task_done() 才结清任务。

主线程用 folders.join() 等全部目录任务结清，再给每个工人放一张
None“下班条”，最后用 thread.join() 等他们真正退出。
发现子目录时先入筐，再结清当前目录，才能把尚未展开的分支一起算进去。
"""

import os
from queue import Queue
from threading import Lock, Thread
from time import perf_counter


class FileSearcher:
    """由 10 个线程分头扫描目录，按文件名查找文件。"""

    def __init__(self, folder: str, keyword: str, ignore_case: bool = False):
        # 统一转成绝对路径，后面拼出来的 entry.path 才都是绝对路径。
        self.folder = os.path.abspath(folder)
        self.keyword = keyword
        self.ignore_case = ignore_case

    def find_files(self) -> list[str]:
        """返回匹配文件的绝对路径列表；不递归进入符号链接目录。"""
        if not os.path.isdir(self.folder):
            raise NotADirectoryError(f"搜索目录不存在或不是文件夹：{self.folder}")

        # ==================== Step 1：准备任务 ====================
        # Queue 是线程安全的任务筐。先放根目录，其余目录扫描时再发现。
        folders = Queue()
        folders.put(self.folder)

        matches = []
        lock = Lock()

        errors = Queue()  # 异常也集中入队，由主线程在扫描结束后检查。

        # 大小写敏感只在这里处理一次，线程里直接用 keyword，避免重复转换。
        keyword = self.keyword.lower() if self.ignore_case else self.keyword

        # ==================== Step 2：领活并扫描 ====================
        def worker():
            while True:
                # 筐空时阻塞等待。先领到任务，再进入 try，保证取出和结清一一对应。
                folder = folders.get()
                try:
                    if folder is None:
                        return

                    # 只扫当前这一层；跳过目录符号链接，避免沿链接绕回祖先目录。
                    with os.scandir(folder) as entries:
                        for entry in entries:
                            if entry.is_dir(follow_symlinks=False):
                                # 子目录入筐，空闲线程可以接手；当前线程继续扫这一层。
                                folders.put(entry.path)
                            elif entry.is_file():
                                name = entry.name.lower() if self.ignore_case else entry.name
                                if keyword in name:
                                    # 锁只保护共享清单的写入；扫描时不用持锁。
                                    with lock:
                                        matches.append(entry.path)
                except OSError as error:
                    # 例如目录没权限：先记下异常，再继续领活，最后由主线程抛出首个异常。
                    errors.put(error)
                finally:
                    # 每次 get() 都要结清，哪怕扫描报错或领到 None 后 return。
                    folders.task_done()

        # ==================== Step 3：启动线程并收尾 ====================
        # 10 个工人执行同一套领活流程，共用上面的任务筐和结果清单。
        threads = [Thread(target=worker) for _ in range(10)]
        for thread in threads:
            thread.start()

        # 筐空只代表任务都被领走了。join() 等所有任务结清，也等中途新入筐的目录。
        folders.join()

        # 活全做完后，每个线程发一张下班条（None），领到就退出。
        for _ in threads:
            folders.put(None)

        # folders.join() 等活干完；thread.join() 等线程真正退出。
        for thread in threads:
            thread.join()

        if not errors.empty():
            raise errors.get()

        # 并发完成的顺序不固定，排序让输出稳定、可复现。
        return sorted(matches)

    def print_results(self) -> None:
        """执行搜索，打印匹配数量和每个匹配路径。"""
        files = self.find_files()
        print(f"\n共找到 {len(files)} 个文件：" if files else "未找到匹配的文件")
        for path in files:
            print(path)


if __name__ == "__main__":
    searcher = FileSearcher(
        folder=r"D:\Develop\Study\Python\geekbangpython-master\exercise",
        keyword="READ",
        ignore_case=False,
    )
    start = perf_counter()
    searcher.print_results()
    print(f"实际耗时用了 {perf_counter() - start:.4f} 秒")


# ==============================================================================
# 附录：线程池版（全部注释，不参与运行）—— 与上面的队列版对照学习
# ==============================================================================
# 队列版：工作线程直接扫目录，发现子目录就放进任务筐。
# 线程池版：主线程用 os.walk 遍历目录，工作线程只筛各目录的文件名。
#
# import os
# from concurrent.futures import ThreadPoolExecutor
# from time import perf_counter
#
#
# class FileSearcher:
#     """os.walk 遍历目录，线程池并行匹配各目录中的文件名。"""
#
#     def __init__(self, folder: str, keyword: str, ignore_case: bool = False):
#         self.folder = os.path.abspath(folder)
#         self.keyword = keyword
#         self.ignore_case = ignore_case
#
#     def _search_directory(self, directory) -> list[str]:
#         """线程任务：查找一个目录中匹配的文件，返回独立的结果列表。"""
#         # os.walk 每次返回：(当前目录路径, 子目录名列表, 文件名列表)。
#         # 子目录由 os.walk 继续遍历，这里用 _ 表示不使用该列表。
#         root, _, files = directory
#         keyword = self.keyword.lower() if self.ignore_case else self.keyword
#
#         results = []
#         for name in files:
#             target = name.lower() if self.ignore_case else name
#             if keyword in target:
#                 results.append(os.path.join(root, name))
#         return results
#
#     def find_files(self) -> list[str]:
#         """分配目录任务，汇总线程返回的匹配路径。"""
#         if not os.path.isdir(self.folder):
#             raise NotADirectoryError(f"搜索目录不存在或不是文件夹：{self.folder}")
#
#         results = []
#         # 最多使用 10 个工作线程；退出 with 时，线程池会等待任务结束并回收线程。
#         with ThreadPoolExecutor(max_workers=10) as pool:
#             # os.walk 顺序遍历；每个目录的数据交给 _search_directory 并行匹配。
#             # map 返回的每一项都是一个目录的匹配列表，顺序与输入目录一致。
#             batches = pool.map(self._search_directory, os.walk(self.folder))
#             for batch in batches:
#                 results.extend(batch)  # 将各目录的结果展开，合并成一个路径列表。
#
#         # 每个线程用自己的列表，只有主线程汇总结果，因此全程不需要加锁；
#         # 结束判定也由 with 自动完成，不需要 task_done / join / 哨兵。
#         return sorted(results)
#
#     def print_results(self) -> None:
#         files = self.find_files()
#         print(f"\n共找到 {len(files)} 个文件：" if files else "未找到匹配的文件")
#         for path in files:
#             print(path)
#
#
# if __name__ == "__main__":
#     searcher = FileSearcher(
#         folder=r"D:\Develop\Study\Python\geekbangpython-master\exercise",
#         keyword="READ",
#         ignore_case=False,
#     )
#     start = perf_counter()
#     searcher.print_results()
#     print(f"实际耗时用了 {perf_counter() - start:.4f} 秒")
