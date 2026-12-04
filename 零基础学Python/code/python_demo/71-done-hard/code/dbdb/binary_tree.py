"""二叉搜索树：左子树键更小、右子树键更大；修改时复制经过的节点。"""

import pickle


from dbdb.logical import LogicalBase, ValueRef


class BinaryNode(object):
    """树节点；length 是以此节点为根的子树节点总数（包含自身）。"""

    @classmethod
    def from_node(cls, node, **kwargs):
        # 创建替代节点，复用未变的引用，避免原地修改旧树。
        # 子树大小的变化向上传递，使 len(db) 无须遍历全树。
        length = node.length
        if 'left_ref' in kwargs:
            length += kwargs['left_ref'].length - node.left_ref.length
        if 'right_ref' in kwargs:
            length += kwargs['right_ref'].length - node.right_ref.length

        return cls(
            left_ref=kwargs.get('left_ref', node.left_ref),
            key=kwargs.get('key', node.key),
            value_ref=kwargs.get('value_ref', node.value_ref),
            right_ref=kwargs.get('right_ref', node.right_ref),
            length=length,
        )

    def __init__(self, left_ref, key, value_ref, right_ref, length):
        self.left_ref = left_ref
        self.key = key
        self.value_ref = value_ref
        self.right_ref = right_ref
        self.length = length

    def store_refs(self, storage):
        # 父节点记录的是子对象地址，所以必须先保存值和左右子树。
        self.value_ref.store(storage)
        self.left_ref.store(storage)
        self.right_ref.store(storage)


class BinaryNodeRef(ValueRef):
    """节点专用引用：继承延迟加载机制，改用 pickle 序列化节点元信息。"""
    def prepare_to_store(self, storage):
        if self._referent:
            self._referent.store_refs(storage)

    @property
    def length(self):
        # 此属性不主动读取文件；需要子树大小时，调用方须先加载节点。
        if self._referent is None and self._address:
            raise RuntimeError('Asking for BinaryNodeRef length of unloaded node')
        if self._referent:
            return self._referent.length
        else:
            return 0

    @staticmethod
    def referent_to_string(referent):
        # 只保存子对象的文件地址，不把整棵子树重复打包进父节点。
        return pickle.dumps({
            'left': referent.left_ref.address,
            'key': referent.key,
            'value': referent.value_ref.address,
            'right': referent.right_ref.address,
            'length': referent.length,
        })

    @staticmethod
    def string_to_referent(string):
        # 子节点仍只是地址引用；后续沿查找路径访问时才读取实际内容。
        # pickle 反序列化可执行代码，因此数据库文件必须来自可信来源。
        d = pickle.loads(string)
        return BinaryNode(
            BinaryNodeRef(address=d['left']),
            d['key'],
            ValueRef(address=d['value']),
            BinaryNodeRef(address=d['right']),
            d['length'],
        )


class BinaryTree(LogicalBase):
    """未做平衡的二叉搜索树；有序插入时可能退化为链表。"""
    node_ref_class = BinaryNodeRef

    def _get(self, node, key):
        # 每次比较排除一侧子树，只沿一条路径查找；键必须可以相互比较。
        while node is not None:
            if key < node.key:
                node = self._follow(node.left_ref)
            elif node.key < key:
                node = self._follow(node.right_ref)
            else:
                return self._follow(node.value_ref)
        raise KeyError

    def _insert(self, node, key, value_ref):
        # 递归返回修改后的子树引用；回溯时复制祖先，最终形成新根。
        # 未经过的子树仍由新旧两棵树共享，这就是路径复制（写时复制）。
        if node is None:
            new_node = BinaryNode(
                self.node_ref_class(), key, value_ref, self.node_ref_class(), 1)
        elif key < node.key:
            new_node = BinaryNode.from_node(
                node,
                left_ref=self._insert(
                    self._follow(node.left_ref), key, value_ref))
        elif node.key < key:
            new_node = BinaryNode.from_node(
                node,
                right_ref=self._insert(
                    self._follow(node.right_ref), key, value_ref))
        else:
            new_node = BinaryNode.from_node(node, value_ref=value_ref)
        return self.node_ref_class(referent=new_node)

    def _delete(self, node, key):
        # 与插入相同，沿路径生成新节点，旧节点及其磁盘内容保持不变。
        if node is None:
            raise KeyError
        elif key < node.key:
            new_node = BinaryNode.from_node(
                node,
                left_ref=self._delete(
                    self._follow(node.left_ref), key))
        elif node.key < key:
            new_node = BinaryNode.from_node(
                node,
                right_ref=self._delete(
                    self._follow(node.right_ref), key))
        else:
            left = self._follow(node.left_ref)
            right = self._follow(node.right_ref)
            if left and right:
                # 两个孩子：用左子树最大键（前驱）替代，再删除其原位置。
                replacement = self._find_max(left)
                left_ref = self._delete(
                    self._follow(node.left_ref), replacement.key)
                new_node = BinaryNode(
                    left_ref,
                    replacement.key,
                    replacement.value_ref,
                    node.right_ref,
                    left_ref.length + node.right_ref.length + 1,
                )
            elif left:
                # 只有左孩子时直接提升左子树，无须创建替代节点。
                return node.left_ref
            else:
                # 只有右孩子时提升右子树；叶子节点返回空的右引用。
                return node.right_ref
        return self.node_ref_class(referent=new_node)

    def _find_max(self, node):
        # 二叉搜索树中，持续向右直到尽头即为当前子树的最大键。
        while True:
            next_node = self._follow(node.right_ref)
            if next_node is None:
                return node
            node = next_node
