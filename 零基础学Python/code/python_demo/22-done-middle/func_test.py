# print('abc',end='\n')
# print('abc')

# def func (a, b, c):
#     print('a= %s' %a)
#     print('b= %s' %b)
#     print('c= %s' %c)
#
#
# func(1, c=3, b=2)



# # 取得参数的个数
# def  howlong(first, *other):
#     print( 1 + len(other))
#
# howlong(2, 3, 6)


# var1 = 123
# def func():
#     # global var1
#     var1 = 456
#     print(var1)
#
# func()
# print(var1)

# iter() next()

# list1 =[1, 2, 3]
# it = iter(list1)
# print( next(it))
# print( next(it))
# print( next(it))
# print( next(it)) # except

# for i in range(10,20, 1):
#     print(i)
#
# def frange(start, stop, step):
#     x = start
#     while x < stop:
#         yield x
#         x += step
#
# for i in frange(10,20,0.5):
#     print(i)
#
# def true():return True
# lambda : True
#
# def add(x,y):
#     return x+y
#
# def add(x,y): return x+y
# # lambda  x,y: x+y
#
# print(add(3,5))
# # 8

# lambda  x:x<= (month, day)

# def func1(x):
#     return  x<= (month, day)

# month = 6
# day = 15
#
# func1 = lambda x: x <= (month, day)
#
# print(func1((5, 20)))   # True，5月20日 <= 6月15日
# print(func1((6, 15)))   # True，相等
# print(func1((6, 16)))   # False，6月16日 晚于 6月15日
# print(func1((7, 1)))    # False，7月1日 晚于 6月15日

# lambda item: item[1]
#
# def func2(item):
#         return item[1]
#
# print(func2((1, 2, 3, 4, 5)))


# filter() map() reduce() zip()

# a=[1, 2, 3, 4, 5, 6, 7]
# res = list(filter(lambda x:x>2 , a))
#
# # help(filter)
# print(res)

# a = [1, 2, 3, 4, 5, 6, 7]
# res = list(map(lambda x:x>2 , a))
# # [3, 4, 5, 6, 7]
# help(map)
# print(res)


# a = [1, 2, 3]
# # res = map(lambda x:x , a)
# # print(a)
#
# # list(map(lambda x:x ,a))
# # # [1, 2, 3]
# res = list(map(lambda x:x+1, a))
# print(res)
#
# a = [1, 2, 3, 4]
# b = [10, 20]
# print(list(map(lambda x, y: x + y, a, b)))   # [11, 22]，3、4 被丢弃
#
# b = [4,5,6]
# res = list(map(lambda x,y : x+y, a, b))
# print(res)


# map 函数
# 1. 配合内置函数，代码极短
# map 的第一参数可以直接用现成函数，省掉 lambda.
# words = ["hello", "world"]
# print(list(map(str.upper, words)))   # ['HELLO', 'WORLD']
# print(list(map(pow, [2, 3, 4], [2, 2, 2])))  # [4, 9, 16]  ← pow 是二元函数
# 2. 数据清洗：字符串列表 → 数字列表（真实场景）
# raw = ["  12 ", "34", "  56", "78 "]
# clean = list(map(lambda s: int(s.strip()), raw))
# print(clean)          # [12, 34, 56, 78]
# print(sum(clean))     # 180
# 3. 管道式组合：map + filter + zip
# keys = ["a", "b", "c"]
# vals = [1, 2, 3]
# d = dict(map(lambda kv: kv, zip(keys, vals)))
# print(d)   # {'a': 1, 'b': 2, 'c': 3}
# 4. 坑 A：map 对象只能消费一次
# m = map(int, ["1", "2", "3"])
# print(list(m))   # [1, 2, 3]
# print(list(m))   # []   ← 空了！
# 注意：map 是惰性管道，链式组合时中间不产生列表，只有最外层 list()/dict() 才驱动计算。
# m = map(int, ["1", "2", "3"])
# print(list(m))   # [1, 2, 3]
# print(list(m))   # []   ← 空了！

# reduce 专题讲解
# from functools import reduce
# help(reduce)
# res = reduce(lambda x, y: x+y, [2, 3, 4, 5], 1)
# print(res)

# # 例子 1：求和（最基础，理解折叠过程）
# from functools import reduce
# nums = [1, 2, 3, 4, 5]
# # 不传 initial
# print(reduce(lambda x, y: x + y, nums))        # 15
# # # 计算过程：((((1+2)+3)+4)+5)
# # # 传 initial=10
# print(reduce(lambda x, y: x + y, nums, 10))    # 25
# # 计算过程：((((10+1)+2)+3)+4)+5

# # 例子 2：连乘（reduce 真正有优势的场景）
# # sum 能替代加法，但连乘没有内置函数，这正是 reduce 的用武之地：
# from functools import reduce
# nums = [1, 2, 3, 4]
# print(reduce(lambda x, y: x * y, nums))       # 24   即 1*2*3*4
# # 传 initial=2，相当于 2*1*2*3*4
# print(reduce(lambda x, y: x * y, nums, 2))    # 48

# help(zip)
# for i in zip((1,2,3),(4,5,6)):
#      print(i)
#
# # zip：把多个可迭代对象按索引位置"拉链式"配对成元组、以最短的为准、返回惰性迭代器。
# # 1. 转 list，长度不齐：以最短为准
# list(zip([1, 2, 3], ['a', 'b']))    # [(1, 'a'), (2, 'b')]  ← 3 被丢弃
# list(zip([1], [10, 20, 30]))        # [(1, 10)]             ← 20、30 被丢弃
# list(zip([], [1, 2]))               # []                    ← 一个空就整体空
#
# # 2. 最经典的实战：两个列表 → 字典
# keys = ['name', 'age', 'city']
# vals = ['Alice', 20, 'NY']
#
# d = dict(zip(keys, vals))
# print(d)   # {'name': 'Alice', 'age': 20, 'city': 'NY'}





################  阶段2  ################
def func():
   a = 1
   b = 2
   return a+b

print(func())

def sum(a):
    def add(b):
      return  a+b

    return add

# print(sum(1))

# add 函数名称或函数的引用
# add() 函数的调用

num1 =  func()

num2 =  sum(2)
print( num2(4))

print(type(num1))
print(type(num2))





