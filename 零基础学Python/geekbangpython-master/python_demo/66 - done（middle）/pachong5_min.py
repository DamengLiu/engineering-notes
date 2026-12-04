import requests
import re


content = requests.get('https://books.toscrape.com/').text
# print(content)

# 【模块1：获取网页】
# requests.get(...)：向指定网址发送 GET 请求，获取服务器响应。
# .text：读取响应中的文本内容，这里是网页的 HTML 源代码。
# content：保存获取到的 HTML 字符串。
# 取消 print(content) 前面的注释，可以查看网页源代码。
pattern = re.compile(r'<a href="([^"]*)" title="([^"]*)"')

# 【模块2：定义提取规则】
# re.compile(...)：将正则表达式编译成可重复使用的匹配规则。
# r：表示原始字符串，避免 Python 提前处理字符串中的反斜杠。
#
# 这个规则匹配类似下面的 HTML：
# <a href="catalogue/example_1/index.html" title="Example Book">
#
# 两处 ([^"]*) 分别提取 href 中的链接和 title 中的书名：
# [^"]：匹配任意一个非双引号字符。
# *：前面的内容重复零次或多次。
# (...)：捕获括号内匹配到的内容，供后续提取。
#
# 注意：这个规则要求 href 和 title 按指定顺序、间距出现。
results = re.findall(pattern, content)
print(results)

# 【模块3：提取并打印结果】
# re.findall(pattern, content)：在网页 HTML 中查找所有符合规则的内容。
# 因为规则中有两个捕获组，每条结果都是一个包含“链接、书名”的元组。
# 所有元组放在一个列表中，保存到 results。
#
# 示例结果（仅用于说明结构）：
# [('catalogue/example_1/index.html', 'Example Book')]
#
# print(results)：一次性打印整个结果列表。
# 如果没有找到匹配内容，results 就是空列表 []。

for result in results:
    url, name = result
    print(url, re.sub('\s', '', name))
# 【模块4：逐条处理结果】
# 上面的循环目前被注释，不会执行；取消每行开头的 # 后即可运行。
# for result in results：每次从列表中取出一个元组。
# url, name = result：将元组中的链接和书名分别赋给 url、name。
# re.sub(r'\s', '', name)：把书名中的所有空白字符替换为空字符串。
# \s：匹配空格、制表符、换行符等空白字符。
#
# 例如：Example Book 会变成 ExampleBook。
# 如果只想去掉书名前后的空白，可以改为 name.strip()。
# url 可能是相对路径，不能直接当作完整网址使用。