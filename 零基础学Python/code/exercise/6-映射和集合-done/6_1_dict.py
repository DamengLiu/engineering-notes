# 练习一 字典的使用
#
# 定义一个字典，分别使用a、b、c、d作为字典的关键字，值为任意内容
# 为该字典增加一个元素‘c':'cake'后，将字典输出到屏幕
# 取出字典中关键字为d的值
# tuple = (('a', 1), ('b', 2), ('c', 3), ('d', 4))
#
# print(tuple)
# print(type(tuple))

dict = {'a': 1, 'b': 2, 'c': 3, 'd': 4}
dict['c'] = 'cake'
print(dict)
print(dict['d'])