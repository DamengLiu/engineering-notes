"""逻辑公共层：引用的延迟加载、序列化，以及写入到提交的协调。"""


class ValueRef(object):
    """对象的间接引用：既可持有内存对象，也可只持有它的文件偏移地址。"""

    def prepare_to_store(self, storage):
        # 普通字符串没有子引用；节点引用会重写此钩子，先保存其依赖对象。
        pass

    @staticmethod
    def referent_to_string(referent):
        # 普通值按 UTF-8 保存，因此持久化的 value 必须支持字符串编码。
        return referent.encode('utf-8')

    @staticmethod
    def string_to_referent(string):
        return string.decode('utf-8')

    def __init__(self, referent=None, address=0):
        # address=0 表示没有磁盘对象；referent=None 时可能为空，也可能尚未加载。
        self._referent = referent
        self._address = address

    @property
    def address(self):
        return self._address

    def get(self, storage):
        # 仅首次访问时从文件读取，之后复用缓存；不需要一次加载整棵树。
        if self._referent is None and self._address:
            self._referent = self.string_to_referent(storage.read(self._address))
        return self._referent

    def store(self, storage):
        # 已有地址的对象直接复用；仅把新建、尚未落盘的对象追加到文件。
        if self._referent is not None and not self._address:
            self.prepare_to_store(storage)
            self._address = storage.write(self.referent_to_string(self._referent))


class LogicalBase(object):
    """管理当前根引用和写锁；查找、插入、删除算法由具体树实现。"""
    node_ref_class = None
    value_ref_class = ValueRef

    def __init__(self, storage):
        self._storage = storage
        self._refresh_tree_ref()

    def commit(self):
        # 先递归保存新对象，再发布根地址；根地址决定重新打开后能看到哪棵树。
        self._tree_ref.store(self._storage)
        self._storage.commit_root_address(self._tree_ref.address)

    def _refresh_tree_ref(self):
        # 只读取已提交的根地址，节点内容稍后按需加载。
        self._tree_ref = self.node_ref_class(
            address=self._storage.get_root_address())

    def get(self, key):
        # 无待提交写入时读取最新根；持有写锁时保留自己的未提交修改。
        if not self._storage.locked:
            self._refresh_tree_ref()
        return self._get(self._follow(self._tree_ref), key)

    def set(self, key, value):
        # 首次获得写锁后重新读取根，防止等待锁期间其他写入者已提交。
        # 后续 set/pop 复用此锁，直到 commit 或 close 才释放。
        if self._storage.lock():
            self._refresh_tree_ref()
        self._tree_ref = self._insert(
            self._follow(self._tree_ref), key, self.value_ref_class(value))

    def pop(self, key):
        # 此处 pop 仅负责删除，没有 dict.pop 那样返回被删除值的语义。
        if self._storage.lock():
            self._refresh_tree_ref()
        self._tree_ref = self._delete(
            self._follow(self._tree_ref), key)

    def _follow(self, ref):
        # 算法通过此处解引用，无须关心对象来自内存还是文件。
        return ref.get(self._storage)

    def __len__(self):
        if not self._storage.locked:
            self._refresh_tree_ref()
        root = self._follow(self._tree_ref)
        if root:
            return root.length
        else:
            return 0
