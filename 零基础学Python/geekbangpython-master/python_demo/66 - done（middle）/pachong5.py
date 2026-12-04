import requests
import re

content = requests.get('https://books.toscrape.com/').text
# print(content)

# < div class ="grid-item work-thumbnail" >
# < a href="(.*?)".*?title">(.*?)</div>
# < div class ="author" > LynnWei < / div >

# pattern = re.compile(r'<a href="(.*?)".*?title">(.*?)</div>', re.S)
# 【正则表达式说明】
# 第一个 (.*?)：捕获 href 中的链接，尽可能少地匹配字符。
# 中间的 .*?：跳过链接与 title"> 之间的内容。
# 第二个 (.*?)：捕获 title"> 与 </div> 之间的内容。
# .*? 表示跳过中间内容，尽可能少地匹配字符；括号表示提取这部分内容。
# re.S 让 . 也能匹配换行符，因此可以跨行匹配 HTML。
#
# 【可以匹配的 HTML 示例】
# <a href="作品链接">
#     <div class="title">作品名称</div>
# </a>
#
# 匹配结果：('作品链接', '作品名称')
# 注意：正则中的 title"> 匹配的是 class="title"> 的末尾。
#
# 【无法匹配的 HTML 示例】
# <a href="图书链接" title="书名">书名</a>
#
# 这里是 title="书名">，没有正则要求的 title">，
# 后面也没有 </div>，因此无法匹配这种结构。
# 如果网页中没有其他符合规则的内容，findall 就会返回空列表 []。
#
# 【提取上面图书链接的写法】
# pattern = re.compile(r'<a href="([^"]*)" title="([^"]*)"')
# 两个 ([^"]*) 分别提取双引号内的链接和书名。
pattern = re.compile(r'<a href="([^"]*)" title="([^"]*)"')
results = re.findall(pattern, content)
print(results)

# for result in results:
#     url, name = result
#     print(url, re.sub('\s', '', name))