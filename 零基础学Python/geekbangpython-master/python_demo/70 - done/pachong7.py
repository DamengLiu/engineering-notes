# -*- coding: utf-8 -*-
"""通过 InfoQ 中文站接口分页获取新闻标题。"""
import requests

API_URL = 'https://www.infoq.cn/public/v1/article/get_news_list'
ARTICLE_URL = 'https://www.infoq.cn/article/%s'

HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Content-Type": "application/json;charset=UTF-8",
    "Origin": "https://www.infoq.cn",
    "Referer": "https://www.infoq.cn/news",
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
}


def make_session():
    """创建忽略环境代理的会话，复用请求头和连接。"""
    session = requests.Session()
    session.trust_env = False          # 忽略 HTTP_PROXY / HTTPS_PROXY / .netrc
    session.headers.update(HEADERS)
    return session


def fetch_page(session, offset, size=20):
    """获取第 offset+1 页；请求失败或接口报错时直接抛出异常。"""
    response = session.post(API_URL,
                            json={'size': size, 'offset': offset},
                            timeout=15)
    response.raise_for_status()
    payload = response.json()
    if payload.get('code') != 0:
        raise RuntimeError('InfoQ 接口请求失败：%s' % payload)
    return payload['data']['list']


# 取得新闻标题
def craw2(session, pages=3, size=20):
    for offset in range(pages):
        items = fetch_page(session, offset, size)
        if not items:
            print('第 %d 页没有数据，停止翻页。' % (offset + 1))
            break
        print('===== 第 %d 页（共 %d 条）=====' % (offset + 1, len(items)))
        for item in items:
            title = (item.get('article_title') or '').strip()
            if not title:
                continue
            print('%s  %s' % (title, ARTICLE_URL % item.get('uuid', '')))
            # # 获取文章的 UUID
            # item.get('uuid', '')
            # item 是一条新闻对应的字典。`.get('uuid', '') 表示：
            # - 有 uuid 这个键，就取它的值。
            # - 没有这个键，就用空字符串''，避免直接取值时报KeyError。


if __name__ == '__main__':
    with make_session() as sess:
        # 请求 3 页，每页最多 20 条
        craw2(sess, pages=1, size=3)
