from urllib import parse
from urllib import request

data = bytes(parse.urlencode({'word':'hello'}),encoding='utf8')
print(data)
# # 输出如下：
# # b'word=hello'
# #
# # "=" 来自 urlencode()，不是 bytes()、也不是 print 加的。
# #   {'word':'hello'}                 -> 字典
# #   parse.urlencode(...) -> 'word=hello'  -> 生成 "键=值" 格式，多个用 & 连接
# #   bytes(..., 'utf8')   -> b'word=hello' -> 只是 str 转 bytes
# # print 打的是 bytes 的 repr（b'...'）；要纯文本用 data.decode('utf-8')。
# # 只要 str 的话可以直接 data = parse.urlencode({'word':'hello'})。

# response = request.urlopen('http://httpbin.org/post', data=data)
# print(response.read().decode('utf-8'))
# # 这两行是用 POST 方式把数据发给服务器，再把服务器返回的内容打印出来。

# response2 = request.urlopen('http://httpbin.org/get', timeout=1)
# print(response2.read().decode('utf-8'))
#
#
# response3 = request.urlopen('http://httpbin.org/get', timeout=0.1)
# # print(response3.read().decode('utf-8'))

import urllib
import urllib.error

# try:
#     response3 = urllib.request.urlopen('http://httpbin.org/get', timeout=0.1)
#     print(response3.read().decode('utf-8'))
# except urllib.error.URLError as e:      # 发请求阶段失败，原因在 e.reason
#     print('请求失败：', e.reason)
# except TimeoutError:                    # 等响应头超时，urllib 没包装
#     print('TIME OUT（等待响应超时）')

try:
    response3 = urllib.request.urlopen('http://httpbin.org/get', timeout=0.1)
    print(response3.read().decode('utf-8'))
except OSError as e:                      # URLError 和 TimeoutError 都是 OSError
    print('TIME OUT / 请求失败：', e)