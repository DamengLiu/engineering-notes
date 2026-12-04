# 练习三 列表的基本操作

# 定义一个含有5个数字的列表
# 为列表增加一个元素 100
# 使用remove()删除一个元素后观察列表的变化
# 使用切片操作分别取出列表的前三个元素，取出列表的最后一个元素

list = [1, 2, 3, 4, 5]
print(type(list))
list.append(100)
print(list)
list.remove(5)
print(list)
print('-------------------')
print(list[2])
print(list[:3])
print(list[::3])
print(list[-1])