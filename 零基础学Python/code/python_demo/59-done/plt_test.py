# import matplotlib.pyplot as plt
#
# #绘制简单的曲线
# plt.plot([1, 3, 5], [4, 8, 10])
# plt.show()

# import numpy as np

# x= np.linspace(-np.pi,np.pi,100) # x轴的定义域为 -3.14~3.14，中间间隔100个元素
# plt.plot(x, np.sin(x))
# #显示所画的图
# plt.show()
#
# x = np.linspace(-np.pi * 2, np.pi * 2, 100)  # 定义域为： -2pi 到 2pi
# plt.figure(1, dpi=50)  # 创建图表1
# for i in range(1, 5):  # 画四条线
#         plt.plot(x, np.sin(x / i))
# plt.show()

# plt.figure(1, dpi=50)  # 创建图表1，dpi代表图片精细度，dpi越大文件越大，杂志要300以上
# data = [1, 1, 1, 2, 2, 2, 3, 3, 4, 5, 5, 6, 4]
# plt.hist(data)  # 只要传入数据，直方图就会统计数据出现的次数
# plt.show()

# x = np.arange(1, 10)
# y = x
# # fig = plt.figure()
# plt.scatter(x,y,c = 'r', marker = 'o')  #c = 'r'表示散点的颜色为红色，marker 表示指定三点多形状为圆形
# plt.show()


# import matplotlib.pyplot as plt
# import numpy as np
# import pandas as pd
#
# iris = pd.read_csv("./iris_training.csv").head(5)
# print (iris.head() )
#
# #绘制散点图
# iris.plot(kind="scatter", x="120", y="4")
#
# # 没啥用，只是让pandas 的plot() 方法在pyCharm上显示
# plt.show()

# import matplotlib.pyplot as plt
# import numpy as np
# import pandas as pd
# import seaborn as sns
#
# iris = pd.read_csv("./iris_training.csv")
# #设置样式
# sns.set(style="dark", color_codes=True)
# # 设置绘制格式为散点图
# sns.jointplot(x="120", y="4", data=iris, height=5)
# # # displot 绘制分布曲线（distplot 在 seaborn 0.13 起已弃用）
# sns.displot(iris['120'], kde=True)
# # # 没啥用，只是让pandas 的plot() 方法在pyCharm上显示
# plt.show()


import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

import warnings

warnings.filterwarnings("ignore")
iris = pd.read_csv("./iris_training.csv")
sns.set(style="white", color_codes=True)

# FacetGrid 一般绘图函数
# hue 彩色显示分类0/1/2
# plt.scatter 绘制散点图
# add_legend() 显示分类的描述信息
# sns.FacetGrid(iris, hue="virginica", size=5).map(plt.scatter, "120", "4").add_legend()

# 注意：seaborn 0.11 起 size 参数改名为 height，0.13 已彻底移除 size
sns.FacetGrid(iris, hue="virginica", height=5).map(plt.scatter, "setosa", "versicolor").add_legend()
plt.show()
# 散点图怎么读
#   横坐标（x）→ setosa 列的值
#   纵坐标（y）→ versicolor 列的值
#   点的颜色   → virginica 列的类别值（同一类别用同一种颜色）
#   每行数据对应一个散点。
#
# 绘图代码拆解
#
# 1. 创建子图，设置高度为 5 英寸，并按 virginica 列分组着色。
#    grid = sns.FacetGrid(iris, hue="virginica", height=5)
#
# 2. 对每组调用 plt.scatter，把散点画在同一个坐标轴上。
#    grid.map(plt.scatter, "setosa", "versicolor")
#
# 3. 添加图例，标明每种颜色对应的类别值。
#    grid.add_legend()
#
# 4. 显示散点图。
#    plt.show()