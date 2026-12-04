import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
# ↑ 仅为让 `python dbdb/tests/test_physical.py` 直接运行时能 import dbdb

import pytest

from dbdb.physical import Storage


class TestStorage(object):

    def setup_method(self):
        # Windows 上 NamedTemporaryFile 以独占方式打开，按文件名再 open 一次会
        # PermissionError，所以这里用 mkstemp 造个名字再自己打开。
        fd, self.temp_name = tempfile.mkstemp()
        os.close(fd)
        self.f = open(self.temp_name, 'r+b')
        self.p = Storage(self.f)

    def teardown_method(self):
        try:
            self.p.close()
        except Exception:
            self.f.close()
        os.remove(self.temp_name)

    def _get_superblock_and_data(self, value):
        superblock = value[:Storage.SUPERBLOCK_SIZE]
        data = value[Storage.SUPERBLOCK_SIZE:]
        return superblock, data

    def _get_f_contents(self):
        # Storage.write() 会持锁（事务语义）。Windows 的 msvcrt 字节区间锁
        # 不允许用另一个句柄读取被锁的区间，会 PermissionError，所以先解锁
        # 再按文件名重新打开读取（Linux 的 fcntl 锁没有这个限制）。
        self.p.unlock()
        self.f.flush()
        with open(self.f.name, 'rb') as f:
            return f.read()

    def test_init_ensures_superblock(self):
        EMPTY_SUPERBLOCK = (b'\x00' * Storage.SUPERBLOCK_SIZE)
        self.f.seek(0, os.SEEK_END)
        value = self._get_f_contents()
        assert value == EMPTY_SUPERBLOCK

    def test_write(self):
        self.p.write(b'ABCDE')
        value = self._get_f_contents()
        superblock, data = self._get_superblock_and_data(value)
        assert data == b'\x00\x00\x00\x00\x00\x00\x00\x05ABCDE'

    def test_read(self):
        self.f.seek(Storage.SUPERBLOCK_SIZE)
        self.f.write(b'\x00\x00\x00\x00\x00\x00\x00\x0801234567')
        value = self.p.read(Storage.SUPERBLOCK_SIZE)
        assert value == b'01234567'

    def test_commit_root_address(self):
        self.p.commit_root_address(257)
        root_bytes = self._get_f_contents()[:8]
        assert root_bytes == b'\x00\x00\x00\x00\x00\x00\x01\x01'

    def test_get_root_address(self):
        self.f.seek(0)
        self.f.write(b'\x00\x00\x00\x00\x00\x00\x02\x02')
        root_address = self.p.get_root_address()
        assert root_address == 514

    def test_workflow(self):
        a1 = self.p.write(b'one')
        a2 = self.p.write(b'two')
        self.p.commit_root_address(a2)
        a3 = self.p.write(b'three')
        assert self.p.get_root_address() == a2
        a4 = self.p.write(b'four')
        self.p.commit_root_address(a4)
        assert self.p.read(a1) == b'one'
        assert self.p.read(a2) == b'two'
        assert self.p.read(a3) == b'three'
        assert self.p.read(a4) == b'four'
        assert self.p.get_root_address() == a4


if __name__ == '__main__':
    sys.exit(pytest.main([os.path.abspath(__file__), '-v']))
