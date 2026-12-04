# 练习四 元组的基本操作
#
# 定义一个任意元组，对元组使用append() 查看错误信息
# 访问元组中的倒数第二个元素
# 定义一个新的元组，和 1. 的元组连接成一个新的元组
# 计算元组元素个数
t1 = (1, 2, 3)
print(type(t1))
# t.append(100)
# print(t1)
# print(t1[-2])
# print(len(t1))

t2 = (1, )
print(type(t2))
t3 = t1 + t2
print(t3)
print(len(t3))
print(t3.__len__())
print(t3.__len__())