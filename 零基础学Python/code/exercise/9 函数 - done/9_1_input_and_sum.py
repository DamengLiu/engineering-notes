# 1、创建一个函数，用于接收用户输入的数字，并计算用户输入数字的和

def add():
    # 输入一行数字，用空格隔开，例如 6.4 5.0 4.9
    list = input("请输入数字，用空格隔开：")

    # split() 按空格拆开，float() 把每项转成数字，再存入列表
    numbers = [float(item) for item in list.split()]

    # 逐个取出数字，加到总和里
    total = 0
    for number in numbers:
        total += number

    print("存下的列表：", numbers)
    print("总和：", total)
    return list

add()