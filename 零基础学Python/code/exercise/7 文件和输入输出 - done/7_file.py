# 练习一 文件的创建和使用
#
# 创建一个文件，并写入当前日期
# 再次打开这个文件，读取文件的前4个字符后退出
# 将小说的主要人物记录在文件中
# # 1. 创建一个文件，并写入当前日期
# import datetime
# print(type(datetime))
#
# now = datetime.datetime.now()
# with open('c.txt', 'w') as f:
#     # 注意write( )方法写入的内容是字符串类型
#     f.write(str(now))
#
# # 2. 再次打开这个文件，读取文件的前4个字符后退出
# with open('c.txt', 'r') as f:
#     text_4 = f.read(4)
#     print(text_4)



from datetime import datetime
print(type(datetime))
text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

# ② 啰嗦：手动关，异常会漏
f = open("date.txt", "w", encoding="utf-8")
try:
    f.write(text)
finally:
    f.close()
print("写入完成")

# # ③ 推荐：with 自动管，是 Python 的上下文管理器语法，
# 作用一句话：进入代码块时做准备，离开代码块时自动做清理——即使中途出错也保证清理。
# 对文件来说，清理就是 f.close()。
# with open("date.txt", "w", encoding="utf-8") as f:
#     f.write(text)
with open("date.txt", "r", encoding="utf-8") as f:
    print(f.read(4))
print("读取完成")