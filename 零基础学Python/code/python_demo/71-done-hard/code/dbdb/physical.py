# This started as a very thin wrapper around a file object, with intent to
# provide an object address on write() and a superblock. But as I was writing
# it, I realised that the user really wouldn't want to deal with the lengths of
# the writen chunks (and Pickle won't do it for you), so this module would have
# to abstract the file object into it's own degenerate key/value store.
# (Degenerate because you can't pick the keys, and it never releases storage,
# even when it becomes unreachable!)

"""物理存储：文件头保存根地址，文件尾追加带长度前缀的二进制记录。

文件布局：前 4096 字节为超级块（前 8 字节为根地址），之后每条记录
按「8 字节内容长度 + 内容」存储；地址是记录长度前缀的文件偏移。
"""

import os
import struct

import portalocker


class Storage(object):
    """只管理字节、地址和文件锁，不理解树节点或业务键值。"""

    SUPERBLOCK_SIZE = 4096
    # ! 表示网络字节序（大端），Q 表示 8 字节无符号整数。
    INTEGER_FORMAT = "!Q"
    INTEGER_LENGTH = 8

    def __init__(self, f):
        """初始化物理存储，并确保文件开头留有超级块。

        f 是已打开的二进制文件对象，需要支持读写和 seek（移动文件指针）。
        本类只处理 bytes，不负责把树节点或业务对象序列化。
        locked 记录当前 Storage 是否持有写锁，不代表其他进程的锁状态。"""
        self._f = f
        self.locked = False
        self._ensure_superblock()

    def _ensure_superblock(self):
        """确保文件至少有 4096 字节，为数据库元信息预留空间。

        超级块就是文件开头的一段保留区域，当前只用前 8 字节存根地址。
        新文件用零补齐，因此初始根地址为 0，表示还没有树根。
        已有文件只补足缺少的字节，不覆盖原内容；操作结束后释放锁。"""
        # 初始化短文件时补零；根地址为 0 表示空数据库。
        self.lock()
        self._seek_end()
        end_address = self._f.tell()
        if end_address < self.SUPERBLOCK_SIZE:
            self._f.write(b'\x00' * (self.SUPERBLOCK_SIZE - end_address))
        self.unlock()

    def lock(self):
        """获取排他写锁；本次新获得锁返回 True，已经持锁则返回 False。

        排他锁用于让配合使用文件锁的写入者依次修改数据库。
        同一 Storage 重复调用不会再次申请底层锁，也不会累计加锁次数。
        上层利用返回值判断是否需要在刚获得锁后重新读取最新根地址。
        Windows 的锁操作与文件位置有关，所以加锁前先刷新缓冲并定位到 0。
        锁会一直保留到 unlock()，通常由提交或关闭操作释放。"""
        # 返回 True 表示本次新获得锁，False 表示当前 Storage 已持锁。
        if not self.locked:
            # 注意：Windows 上 portalocker 用 msvcrt.locking 加锁，加/解锁的
            # 区间是相对「当前文件指针」的。缓冲文件对象的 tell() 和真实 OS
            # 指针可能不一致（写的 4KB 超级块还在缓冲区里时尤其明显），
            # 那样 lock() 和 unlock() 会锁到不同区间，留下一个解不掉的锁，
            # 下一次加锁会卡 10 秒后抛 "Resource deadlock avoided"。
            # 所以先 flush 让两者同步，再统一从文件开头加锁。
            self._f.flush()
            self._f.seek(0)
            portalocker.lock(self._f, portalocker.LOCK_EX)
            self.locked = True
            return True
        else:
            return False

    def unlock(self):
        """刷新写入缓冲并释放当前 Storage 持有的文件锁。

        未持锁时不做任何操作。定位到文件开头是为了与加锁位置一致。
        flush() 把 Python 缓冲交给操作系统，不等同于 fsync() 强制落盘。"""
        # 与加锁保持相同的文件位置；flush 使缓冲区内容先交给操作系统。
        if self.locked:
            self._f.flush()
            self._f.seek(0)
            portalocker.unlock(self._f)
            self.locked = False

    def _seek_end(self):
        """把文件指针移动到文件末尾，为追加新记录做准备。

        seek(0, os.SEEK_END) 表示相对文件末尾偏移 0 字节。
        后续 tell() 返回末尾位置，write() 则从这个位置写入。"""
        self._f.seek(0, os.SEEK_END)

    def _seek_superblock(self):
        """把文件指针移动到超级块开头，也就是文件偏移 0。

        根地址固定存放在这里的前 8 字节，读取和提交根地址前都会调用它。"""
        self._f.seek(0)

    def _bytes_to_integer(self, integer_bytes):
        """把恰好 8 字节的二进制数据还原为一个无符号整数。

        !Q 指定大端字节序和 8 字节整数，保证读写采用同一种格式。
        unpack() 返回元组，例如 (4096,)，所以取 [0] 得到整数本身。
        字节数不符合格式要求时，struct.unpack() 会抛出异常。"""
        return struct.unpack(self.INTEGER_FORMAT, integer_bytes)[0]

    def _integer_to_bytes(self, integer):
        """把非负整数编码成固定 8 字节，用来存长度或文件地址。

        例如整数 3 编码后的最后一个字节为 03，其余 7 字节为 00。
        !Q 支持的范围是 0 到 2**64 - 1，超出范围会由 struct.pack() 报错。"""
        return struct.pack(self.INTEGER_FORMAT, integer)

    def _read_integer(self):
        """从当前文件指针处读 8 字节，并转换成整数。

        调用者需要先定位到长度字段或根地址字段；本函数不负责定位。
        读取成功后，文件指针向后移动 8 字节；不足 8 字节时解码会报错。"""
        return self._bytes_to_integer(self._f.read(self.INTEGER_LENGTH))

    def _write_integer(self, integer):
        """确保持有写锁，然后在当前文件位置写入一个 8 字节整数。

        可用于写记录长度或根地址；写完不释放锁，也不主动 flush。
        注意：首次获取锁时 lock() 会把指针移到 0；调用者应先加锁，
        再定位到目标位置。本文件中的调用均遵循这一顺序。"""
        self.lock()
        self._f.write(self._integer_to_bytes(integer))

    def write(self, data):
        """在文件末尾追加一条字节记录，返回它的起始地址（整数偏移）。

        data 应为 bytes 等可写入二进制文件的字节数据。
        记录格式是“8 字节内容长度 + 内容”，地址指向长度字段。
        例如第一条内容为 b'abc'：地址为 4096，长度占 8 字节，内容占 3 字节，
        下一条记录就从 4107 开始。read(4096) 可以取回 b'abc'。
        本函数只追加记录，不更新根地址；保留写锁供后续提交使用。"""
        # 只追加，不覆盖旧对象；旧版本和删除后的不可达记录不会自动回收。
        self.lock()
        self._seek_end()
        object_address = self._f.tell()
        self._write_integer(len(data))
        self._f.write(data)
        return object_address

    def read(self, address):
        """根据 write() 返回的记录地址，读取并返回原始字节内容。

        先定位到记录开头，读取 8 字节长度，再按该长度读取实际内容。
        不在这里获取写锁；对象反序列化由上层负责。
        这里没有完整性校验：长度头不足会报错，内容不足可能返回较短数据。"""
        # 先读固定长度的记录头，再按头中记载的长度读取对象内容。
        self._f.seek(address)
        length = self._read_integer()
        data = self._f.read(length)
        return data

    def commit_root_address(self, root_address):
        """把新的树根地址写入文件头，使后续读取可以找到新版本的树。

        root_address 是根节点记录的文件偏移；0 表示空树。
        上层应先保存根节点及其引用的数据，再调用此函数发布根地址。
        顺序是：获取锁 → 刷新数据 → 写根地址 → 再刷新 → 释放锁。
        追加数据本身不会让它成为当前版本，文件头的根地址才是读取入口。
        此实现未使用 fsync，也没有故障恢复协议，不保证断电时的原子提交。"""
        # 数据先 flush，再更新文件头的根地址，最后 flush 并释放写锁。
        # flush 不等于 fsync；此教学实现不保证断电持久性或根指针原子更新。
        self.lock()
        self._f.flush()
        self._seek_superblock()
        self._write_integer(root_address)
        self._f.flush()
        self.unlock()

    def get_root_address(self):
        """读取文件头的根地址，返回上一次发布的树根记录偏移。

        返回 0 表示空树。本函数只返回地址，不读取或构建树节点。
        每次都从文件头读取；其他写入者提交后，上层可以用它刷新树入口。"""
        self._seek_superblock()
        root_address = self._read_integer()
        return root_address

    def close(self):
        """释放当前持有的锁，并关闭底层文件。

        关闭会刷新文件缓冲，但不会代替 commit_root_address() 发布新根。
        因此，“字节写进文件”和“修改已经提交”是两个不同的步骤。"""
        self.unlock()
        self._f.close()

    @property
    def closed(self):
        """以只读属性的形式返回底层文件是否已关闭。

        使用 storage.closed 访问即可，不需要写成 storage.closed()。
        返回值直接来自文件对象的 closed 属性。"""
        return self._f.closed
