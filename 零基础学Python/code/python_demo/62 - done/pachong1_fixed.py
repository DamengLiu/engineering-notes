from urllib import request

url = 'http://www.baidu.com'

with request.urlopen(url, timeout=10) as response:   # 用 with 自动关闭连接
    raw = response.read()                            # 关键：整份内容只读一次
    charset = response.headers.get_content_charset() or 'utf-8'

    # 下面这条只是为了复现你原来的 bug：流已经被读空，再读只能拿到 b''
    second_read = response.read()

print('[演示] 第二次调用 read() 拿到的东西：', repr(second_read))
print()

# —— 第 1 次输出：bytes 的 repr，里面的 \n 是转义后的两个字符，所以是一整行 ——
print('[1] 原始 bytes（repr 形式，会挤成一行）：')
print(raw, end='\n')

print()   # 明确补一个空行，把两次输出隔开

# —— 第 2 次输出：解码成 str，里面的换行是真正的换行，所以是多行 ——
print('[2] 解码后的文本（真正的换行，会正常分多行）：')
print(raw.decode(charset, errors='replace'))
