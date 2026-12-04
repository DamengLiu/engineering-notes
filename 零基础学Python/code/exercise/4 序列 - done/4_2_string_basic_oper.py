# 练习二 字符串基本操作
# 定义两个字符串分别为 xyz 、abc
# 对两个字符串进行连接
# 取出xyz字符串的第二个和第三个元素
# 对abc输出10次
# 判断a字符（串）在 xyz 和 abc 两个字符串中是否存在，并进行输出

s1 = ('xyz');
s2 = ('abc');
s3 = s1+s2;
print(s3)

print(s1[1], s1[2])

print(s2*10)

print('a' in s1)
print("b" in s2)

