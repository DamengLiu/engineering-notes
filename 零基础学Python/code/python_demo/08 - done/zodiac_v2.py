# ============================================================
# 08 笔记：元组比较  zodiac_days[zd_num] >= (int_month, int_day)
# ============================================================
# 这行比较的不是数值，而是两个 (月, 日) 形式的元组，
# 规则是"字典序"：从第 1 个元素开始逐个比较，一旦分出大小就立即定胜负，
# 后面的元素不再比较；所有元素都相等时，>= 的结果为 True。
#
# 实测验证：
# (1, 20) >= (1, 25)    # False  月份相同 → 再比日期：20 < 25
# (2, 19) >= (1, 25)    # True   第 1 个元素 2 > 1，立即定胜负，不看日期
# (1, 20) >= (2, 25)    # False  第 1 个元素 1 < 2，立即 False
# (12, 23) >= (12, 23)  # True   完全相等
#
# 套用到星座判断：
# 若输入日期不晚于 zodiac_days[zd_num]，就属于 zodiac_name[zd_num]，
# 于是循环找到第一个满足条件的 zd_num，打印对应星座并 break。

zodiac_name = ('摩羯座', '水瓶座', '双鱼座', '白羊座', '金牛座', '双子座',
           '巨蟹座', '狮子座', '处女座', '天秤座', '天蝎座', '射手座')
zodiac_days = ((1, 20), (2, 19), (3, 21), (4, 21), (5, 21), (6, 22),
              (7, 23), (8, 23), (9, 23), (10, 23), (11, 23), (12, 23))


# 用户输入月份和日期
int_month = int(input('请输入月份：'))
int_day = int(input('请输入日期：'))

for zd_num in range(len(zodiac_days)):
    if zodiac_days[zd_num] >= (int_month, int_day):
        # 元组比较，int_month相等，继续比较int_day；不相等，直接返回true或false
        print(zodiac_name[zd_num])
        break
    elif int_month == 12 and int_day > 23:
        print(zodiac_name[0])
        break

n = 0
while zodiac_days[n] < (int_month,int_day):
    if int_month == 12 and int_day >23:
        break
    n += 1

print(zodiac_name[n])



print(type(int_month))

zodiac_day = filter(lambda  x: x<=(int_month, int_day), zodiac_days)
# print(zodiac_day)

zodac_len = len(list(zodiac_day)) % 12
print(zodiac_name[zodac_len])
