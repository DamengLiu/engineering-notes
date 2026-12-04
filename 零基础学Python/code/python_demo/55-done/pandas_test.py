from pandas import Series, DataFrame
import pandas as pd

# obj = Series([4, 5, 6, -7])
# print(obj)
# print(obj.index)
# print(obj.values)

# {['a']:1}
# obj2 = Series([4, 7, -5, 3], index=['d', 'b', 'c', 'a'])
# print(obj2)
#
# obj2['c'] = 6
# print(obj2)
# print ('f' in obj2)
# print ('b' in obj2)

# sdata = {
#     'beijing': 35000,
#     'shanghai': 71000,
#     'guangzhou': 16000,
#     'shenzhen': 5000}
# obj3 = Series(sdata)
# print( obj3)
#
# obj3.index = ['bj', 'gz', 'sh', 'sz']
# print( obj3)

# data = {'city': ['shanghai', 'shanghai', 'shanghai', 'beijing', 'beijing'],
#         'year': [2016, 2017, 2018, 2017, 2018],
#         'pop': [1.5, 1.7, 3.6, 2.4, 2.9]}
# frame = DataFrame(data)
# print(frame)
#
# frame2 = DataFrame(data, columns=['year', 'city', 'pop'])
# print(frame2)
#
# print(frame2['city'])
# print(frame2.year)
# frame2['new'] = 100
# print(frame2)
#
# frame2['cap'] = frame2.city == 'beijing'
# print( frame2)

# pop = {'beijing': {2008: 1.5, 2009: 2.0},
#        'shanghai': {2008: 2.0, 2009: 3.6}
#        }
#
# frame3 = DataFrame(pop)
# print(frame3)
# print(frame3.T)

# obj4 = Series([4.5, 7.2, -5.3, 3.6], index=['b', 'd', 'c', 'a'])
# obj5 = obj4.reindex(['a', 'b', 'c', 'd', 'e'], fill_value=0)
# print(obj5)

# obj6 = Series(['blue', 'purple', 'yellow'], index=[0, 2, 4])
# print( obj6.reindex(range(6), method='bfill'))

# from numpy import nan as NA
#
# # data = Series([1, NA, 2])
# # print(data.dropna())
#
# data2 = DataFrame([[1., 6.5, 3], [1., NA, NA], [NA, NA, NA]
#                   ])
# data2[4] = NA
# print(data2)
# ============================================================
# 前提：axis 的含义（最容易记反，先记住）
#   axis=0（或 'index'）  → 沿"行"方向压缩，即"按行检查、删行"
#   axis=1（或 'columns'）→ 沿"列"方向压缩，即"按列检查、删列"
#
# how 的含义：
#   how='any'（默认） → 该行/列只要有 1 个 NaN 就删
#   how='all'         → 该行/列全部是 NaN 才删
# ============================================================
# axis 决定"删谁"：0=删行，1=删列
# how 决定"删多狠"：any=沾边就删，all=全空才删
# ============================================================
# print(data2.dropna(axis=1, how='all'))


# print(data2.fillna(1))
# print(data2.fillna(3, inplace=True))  # 缺失值NaN用3填充，inplace=True 表示在原 data2 上修改，不返回新的 DataFrame，返回None
# print(data2)

import numpy as np

data3 = Series(np.random.randn(10),
               index=[['a', 'a', 'a', 'b', 'b', 'b', 'c', 'c', 'd', 'd'],
                      [1, 2, 3, 1, 2, 3, 1, 2, 2, 3]])
# print( data3 )
print( data3.unstack())

print( data3.unstack().stack() )
# ============================================================
# unstack / stack（配合上面的输出看）
# ============================================================
# data3 是两层索引的 Series，共 10 个值：
#   (a,1)(a,2)(a,3) (b,1)(b,2)(b,3) (c,1)(c,2) (d,2)(d,3)
#   缺 (c,3) 和 (d,1)，所以不是 4×3=12 个
#
# unstack()：内层索引 -> 列，外层索引 -> 行（长表变宽）
#   1,2,3 做列名，a,b,c,d 做行索引；
#   不存在的组合补 NaN，得到 4 行 × 3 列的 DataFrame。
#
# stack()：列 -> 索引最内层（宽表变长）
#   列名 1,2,3 摞回索引内层，每个格子变成一行，行优先：
#   a1,a2,a3, b1,b2,b3, c1,c2,c3, d1,d2,d3
#   默认 dropna=True，NaN 被丢掉，所以 c3、d1 消失，
#   最终回到 10 行的 MultiIndex Series。
#
# 数量关系：
#   10 个值 -> unstack 补 2 个 NaN 变 12 格
#           -> stack 丢掉 2 个 NaN 又回到 10 行
#
# 两个坑（二者不是严格互逆）：
#   坑1 原数据本来有 NaN：往返会被 stack 丢掉，导致少行。
#       想保留可写 stack(dropna=False)；
#       pandas 2.3 新实现可用 stack(future_stack=True)。
#   坑2 顺序会被重排：stack 按“外层分组、行优先”输出，
#       原始若交错（如 a1,b1,a2），往返后变成 a1,a2,b1。
#
# 补充：
#   data3.unstack(fill_value=0) 可把缺失格填 0；
#   data3['b':'c'] 是第一层切片（含两端），取 b、c 两组所有行。
#
# 输出对应：
#   4×3 表格       <- data3.unstack()
#   a~d 的 Series  <- data3.unstack().stack()
# ============================================================

print ( data3['b':'c'])