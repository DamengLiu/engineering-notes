from bs4 import BeautifulSoup
import requests
import os
import shutil

headers = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.8",
    "Connection": "close",
    "Cookie": "_gauges_unique_hour=1; _gauges_unique_day=1; _gauges_unique_month=1; _gauges_unique_year=1; _gauges_unique=1",
    "Referer": "http://www.infoq.com",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": "Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/57.0.2987.98 Safari/537.36 LBBROWSER"
}

url = 'https://www.infoq.com/presentations'

# 下载图片
# Requests 库封装复杂的接口，提供更人性化的 HTTP 客户端，但不直接提供下载文件的函数。
# 需要通过为请求设置特殊参数 stream 来实现。当 stream 设为 True 时，
# 上述请求只下载HTTP响应头，并保持连接处于打开状态，
# 直到访问 Response.content 属性时才开始下载响应主体内容

def download_jpg(image_url, image_localpath):
    # 最多尝试 3 次，失败后记录原因，继续下载其他图片。
    for attempt in range(1, 4):
        try:
            with requests.get(
                image_url,
                headers=headers,
                timeout=(5, 20)
            ) as response:
                response.raise_for_status()
                image_data = response.content

        except requests.RequestException as exc:
            print('第 %d/3 次下载失败：%s' % (attempt, exc))

            if attempt < 3:
                time.sleep(attempt * 2)
                continue

            print('跳过下载失败的图片：%s' % image_url)
            return False

        # 图片完整接收后才写入，避免网络中断留下不完整的图片。
        with open(image_localpath, 'wb') as f:
            f.write(image_data)

        print('下载完成：%s' % image_localpath)
        return True


# 取得演讲图片
def craw3(url):
    # 图片统一保存到脚本旁的 images 文件夹，不受运行位置影响。
    image_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'images')
    os.makedirs(image_dir, exist_ok=True)
    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, 'lxml')
    for pic_href in soup.find_all('div', class_='items__content'):
        for pic in pic_href.find_all('img'):
            imgurl = pic.get('src')
            if not imgurl:
                continue
            filename = os.path.basename(imgurl)
            imgpath = os.path.join(image_dir, filename)
            print('开始下载 %s' % imgurl)
            download_jpg(imgurl, imgpath)


# craw3(url)

# 翻页：直接运行脚本时才下载，导入函数时不执行。
if __name__ == '__main__':
    j = 0
    for i in range(12, 37, 12):
        url = 'https://www.infoq.com/presentations/' + str(i)
        j += 1
        print('第 %d 页' % j)
        craw3(url)
