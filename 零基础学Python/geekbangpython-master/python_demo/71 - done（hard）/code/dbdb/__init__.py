"""包入口：打开数据库文件，向调用者提供字典式 DBDB 对象。"""

import os

from dbdb.interface import DBDB


__all__ = ['DBDB', 'connect']


def connect(dbname):
    # 已有文件使用二进制读写模式打开，不能用 w 模式，否则会清空数据库。
    try:
        f = open(dbname, 'r+b')
    except IOError:
        # 文件不存在时创建；不使用 O_TRUNC，避免截断已经存在的文件。
        fd = os.open(dbname, os.O_RDWR | os.O_CREAT)
        f = os.fdopen(fd, 'r+b')
    return DBDB(f)
