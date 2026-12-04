# 1、创建一个函数，传入n个整数，返回其中最大的数和最小的数

def compare():
    # 输入一行数字，用空格隔开，例如 6.4 5.0 4.9
    list = input("请输入数字，用空格隔开：")

    # split() 按空格拆开，float() 把每项转成数字，再存入列表
    numbers = [float(item) for item in list.split()]

    print("最大：", max(numbers))
    print("最小：", min(numbers))

compare()