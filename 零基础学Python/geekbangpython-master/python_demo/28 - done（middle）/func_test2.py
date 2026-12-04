def counter(FIRST=0):
    cnt = [FIRST]

    def add_one():
        cnt[0] += 1
        return cnt[0]

    return add_one


num5 = counter(5)
num10 = counter(10)

print(num5())
print(num5())
print(num5())
print(num10())
print(num10())

# 关键点总结
# - counter 返回的是内部函数 add_one。add_one 形成了一个闭包，记住了外部变量 cnt。
# - 每次调用 counter(...) 都会创建一个新的 cnt，所以不同计数器互不影响。
# - 使用列表 cnt = [FIRST] 是为了让内部函数可以修改其中的元素。
# - FIRST=0 是默认参数，如果不传参数，例如：num = counter()
# - print(num())  # 1，从 0 开始计数
