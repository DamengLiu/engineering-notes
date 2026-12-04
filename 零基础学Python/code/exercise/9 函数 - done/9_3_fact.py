def factorial(n):
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise ValueError("n 必须是非负整数")

    result = 1
    for i in range(2, n + 1):
        result *= i
    return result


print(factorial(5))  # 120
print(factorial(0))  # 1