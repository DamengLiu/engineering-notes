import numpy as np

# arr1 = np.array([2,3,4])
# print(arr1)
# print(arr1.dtype)
#
# arr2 = np.array([1.2, 2.3, 3.4])
# print(arr2)
# print(arr2.dtype)
#
# print ( arr1 + arr2)
# print( arr2 * 10 )

# data = [[1,2,3], [4,5,6]]
# arr3 = np.array(data)
# data = [[1,2,3], [4,5,6]]
# arr3 = np.array(data)
# print(arr3)          # [[1 2 3] ... ]  空格分隔、无逗号，说明已是 ndarray
# print(arr3.dtype)    # int64

# ---------------- 小结 ----------------
# data 是"列表的列表"，arr3 是 ndarray：一块同类型、连续的内存
# np.array(data) 内部做了 3 件事：
#   1. 数嵌套层数 -> 定维度：2 层 list => 2 维，shape = (2, 3)
#   2. 看元素类型 -> 定 dtype：全是 int => int64（每元素 8 字节）
#   3. 行优先拷贝 -> 把 1..6 依次写进新内存，得到全新数组
# 关键：这是"复制"不是"包装"，改 data 不影响 arr3（反之亦然）
#       想不复制、共用内存用 np.asarray(data)
# 好处：+ * 变成逐元素运算（list 的 + 是拼接、* 是重复）

# ---------- 构造指定形状的数组：zeros / ones / empty ----------
# print(np.zeros((3, 5)))      # 3 行 5 列，全部写 0，可靠
# print(np.ones((4, 6)))       # 4 行 6 列，全部写 1，可靠
# print(np.empty((2, 3, 2)))   # 3 维：2 块 × 3 行 × 2 个，不写初值

# ---------------- 小结：np.empty((2, 3, 2)) ----------------
# 1. shape 从外到内读：2 个块 × 每块 3 行 × 每行 2 个 = 12 个元素，ndim = 3，
#    dtype 默认 float64，所以 nbytes = 12 × 8 = 96 字节
# 2. empty 不是"空"，是"未初始化"：只申请内存，一个字节都不写
#    -> 内容 = 这块内存上一次被谁用过的残留，每次运行/每台机器可能不同，常见：
#         全 0      系统刚分配的零页
#         全 0/1    复用了刚释放的 zeros/ones 数组（实测这次就是这种）
#         1e-307 等 残留的整数/指针字节被当 float64 解释（次正规数）
#    -> 输出稳定 ≠ 行为有保证，"看起来像 0" 最容易骗人，绝不能依赖
#    -> 也不能直接 np.empty(...).sum() 或 a += 1，结果就是垃圾值
# 3. 对比：zeros 写 0、ones 写 1、full(shape, v) 写指定值，都可依赖；
#    另有 np.empty_like(a)：形状同 a，内容同样不初始化
# 4. 用途：确定马上会覆盖每个元素时省掉初始化；
#    但速度收益并不明显（实测 400MB 两者都在 88ms 左右），别为性能牺牲正确性

# 想亲自验证"值不确定"，依次跑这三行，每次输出都不一样：
# print(np.empty((2, 3, 2)))                        # 先看这块内存残留什么
# np.ones((2, 3, 2));  print(np.empty((2, 3, 2)))   # 刚写过 1 → 大概率全是 1
# np.full((2, 3, 2), 7.0); print(np.empty((2,3,2))) # 大概率全是 7

arr4 = np.arange(10)
arr4[5:8] = 10
print(arr4)

arr_slice = arr4[5:8].copy()
arr_slice[:] = 15
print(arr_slice)
print(arr4)