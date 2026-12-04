# 将小说的主要人物记录在文件中
file1 = open('name.txt','w')
file1.write('诸葛亮')
file1.close()
#
#
file2 = open('name.txt')
print(file2.read())

file2.close()
#
file3 = open('name.txt','a')
file3.write('刘备')
file3.close()
#
file4 = open('name.txt')
print (file4.readline())
#
file5 = open('name.txt')
for line in file5.readlines():
    print(line)
    print('=====')


# file6 = open('name.txt', encoding='utf-8')
# print('当前文件指针的位置 %s' %file6.tell())
# print ( '当前读取到了一个字符，字符的内容是 %s' %file6.read(1))
# print('当前文件指针的位置 %s' %file6.tell())
# # 第一个参数代表偏移位置，第二个参数  0 表示从文件开头偏移  1表示从当前位置偏移，   2 从文件结尾
# file6.seek(6,0)
# print('我们进行了seek操作')
# print('当前文件指针的位置 %s' %file6.tell())
# print ( '当前读取到了一个字符，字符的内容是 %s' %file6.read(1))
# print('当前文件指针的位置 %s' %file6.tell())
# file6.close()
#
# print('--------------------------------')              # 葛
#
#
# file6 = open('name.txt', encoding='utf-8')
# print(file6.tell())               # 0
# print(file6.read(1))              # 诸
# pos = file6.tell()                # 3（字节位置）
# print(pos)
#
# print(file6.read(1))              # 葛
# file6.seek(pos)                   # 回到 "葛" 前，安全
# print(file6.read(1))              # 葛
# file6.seek(0)                     # 或直接回开头，也安全
#
