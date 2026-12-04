"""使用示例：先验证当前连接可读自己的修改，再关闭重开验证提交结果。

demo.db 使用相对路径，实际文件位置取决于运行时的工作目录。
"""

import dbdb

db = dbdb.connect("demo.db")
try:
    db["name"] = "Alice"
    print(db["name"])  # Alice，当前连接在提交前就能读到
    db.commit()
finally:
    db.close()

db = dbdb.connect("demo.db")
try:
    print(db["name"])  # Alice，重新打开后从数据库文件读取
    print("name" in db)  # True
    print(len(db))  # 数据库中的键数
finally:
    db.close()


# 调用链说明（按上方示例的执行顺序）
# 主线：打开 → 修改内存树 → 读取 → 提交到文件 → 关闭 → 重开验证。
#
# 1. 打开：dbdb.connect("demo.db")
#    __init__.py：connect() 打开或创建文件，返回 DBDB(f)。
#    interface.py：DBDB.__init__() 组装 Storage 和 BinaryTree。
#    physical.py：Storage.__init__() → _ensure_superblock()，预留文件头。
#    logical.py：BinaryTree 继承 LogicalBase.__init__()，通过
#    _refresh_tree_ref() → Storage.get_root_address() 读取已提交根地址。
#    此时只建立根引用，节点内容按需加载；地址 0 表示空树。
#
# 2. 写入：db["name"] = "Alice"
#    interface.py：DBDB.__setitem__()
#    → logical.py：LogicalBase.set()，加写锁，首次获得锁后刷新根引用
#    → binary_tree.py：BinaryTree._insert()，插入或替换，返回新根引用。
#    这里只修改内存树，新值和新节点尚未写入文件。
#
# 3. 读取：db["name"]
#    interface.py：DBDB.__getitem__()
#    → logical.py：LogicalBase.get()
#    → binary_tree.py：BinaryTree._get()，沿树查找匹配的键
#    → logical.py：_follow(value_ref) → ValueRef.get()，取出值。
#    对象在内存中就直接返回；未加载时调用 physical.py 的 Storage.read()。
#    当前连接持有写锁，读取保留内存修改，因此提交前也能读到 Alice。
#
# 4. 提交：db.commit()
#    interface.py：DBDB.commit() → logical.py：LogicalBase.commit()。
#    先调用根引用的 store()（继承自 ValueRef），其中节点引用会通过
#    BinaryNodeRef.prepare_to_store() → BinaryNode.store_refs() 保存依赖：
#    先保存值和子节点，再保存父节点；实际字节由 Storage.write() 追加写入。
#    普通值用 UTF-8 编码；节点用 pickle 保存键、子对象地址和子树数量。
#    最后 Storage.commit_root_address() 更新文件头根地址、刷新缓冲并解锁。
#    先写数据，最后发布新根；重新打开时才能找到这次提交的数据。
#
# 5. 关闭与重开验证
#    db.close() → interface.py：DBDB.close()
#    → physical.py：Storage.close()，释放锁并关闭文件，不会自动提交。
#    finally 确保前面的操作发生异常时，也会尝试关闭文件。
#    再次 connect() 创建新连接，从已提交根地址开始按需读取文件。
#    db["name"]：走第 3 步的读取链路，验证 Alice 已持久化。
#    "name" in db：DBDB.__contains__() → self[key]，找到返回 True，
#                  捕获 KeyError 则返回 False。
#    len(db)：DBDB.__len__() → LogicalBase.__len__() → 根节点.length，
#             返回键数量，不需要遍历整棵树。
#
# 文件职责：interface.py 接操作；logical.py 管引用、锁与提交；
#           binary_tree.py 做树算法；physical.py 读写文件。
# 路径提示：demo.db 是相对路径，位置取决于运行时的工作目录。
