from urllib import request

url ='http://www.baidu.com'
response = request.urlopen(url,timeout=1)
print (url)
# print (response.read())  # 不能跟下面的print同时执行
print (response.read().decode('utf-8'))

# ---------------------------------------------------------------
# 解开注释，两个print同时执行，无预期的同时打印出网页内容的效果，为什么？
# 要点备忘
# 1. response 是"一次性"的流，内部有读取位置指针。
#    read() 从指针读到结尾，且读完后指针停在末尾；
#    HTTP 响应没有 seek(0)，倒不回去。
#    所以第二次 read() 只能拿到 b''（空 bytes，不是报错）。
#    => 内容只读一次，存进变量，之后反复用变量。
#
# 2. print(b'...') 打印的是 bytes 的 repr，不是文本：
#    里面真正的换行 \n 被转义成 "\"" + "n" 两个字符，
#    所以整页 HTML 会挤成一行。
#    => 想看到正常多行，先 .decode('utf-8') 变成 str 再 print。
#
# 3. print 默认结尾已经换行，end='\n' 可省；
#    想多空一行用 end='\n\n'。
# ---------------------------------------------------------------