"""对外接口层：把 Python 字典操作转交给树，并管理文件生命周期。"""

from dbdb.binary_tree import BinaryTree
from dbdb.physical import Storage


class DBDB(object):
    """支持 db[key]、del、in、len；修改需要显式 commit 才会持久化。"""

    def __init__(self, f):
        # Storage 负责文件字节，BinaryTree 负责键值关系，接口层将两者组装起来。
        self._storage = Storage(f)
        self._tree = BinaryTree(self._storage)

    def _assert_not_closed(self):
        if self._storage.closed:
            raise ValueError('Database closed.')

    def close(self):
        # 关闭只释放锁和文件，不会自动提交尚在内存中的树修改。
        self._storage.close()

    def commit(self):
        self._assert_not_closed()
        self._tree.commit()

    def __getitem__(self, key):
        # Python 会把 db[key] 转换为这个特殊方法的调用。
        self._assert_not_closed()
        return self._tree.get(key)

    def __setitem__(self, key, value):
        self._assert_not_closed()
        return self._tree.set(key, value)

    def __delitem__(self, key):
        self._assert_not_closed()
        return self._tree.pop(key)

    def __contains__(self, key):
        try:
            self[key]
        except KeyError:
            return False
        else:
            return True

    def __len__(self):
        return len(self._tree)
