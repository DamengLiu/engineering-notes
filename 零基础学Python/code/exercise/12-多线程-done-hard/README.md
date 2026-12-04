# 练习一 多线程文件名称查找
1. 对某一文件夹启动10个线程查找文件包含abc三个字符的文件名，并显示该文件所在的路径
2. 尽量使用面向对象编程方式实现



# 练习二 扩展练习：使用多线程编写一个简单的聊天室
1. 接收用户的网络连接可以使用socketserver库
2. 用户首次登陆输入自己的名字和当前在线的用户，支持多人同时登陆
3. 用户默认发的消息全部人可以收到，用户使用@某一用户可以进行私聊

## 文件与运行入口

以下命令在本目录下运行。

| 文件 | 用途 | 快速运行 |
| --- | --- | --- |
| [12_1_filename_search.py](12_1_filename_search.py) | 练习一，10 个线程用共享队列查找文件名 | `python .\12_1_filename_search.py` |
| [12_2_1_chat_room.py](12_2_1_chat_room.py) | 练习二，原始参考服务端 | `python .\12_2_1_chat_room.py` |
| [12_2_2_chat_room_V1.py](12_2_2_chat_room_V1.py) | 第一版本机聊天室，含服务端、终端客户端和自动演示 | `python .\12_2_2_chat_room_V1.py --demo` |
| [12_2_3_chat_room_V2.py](12_2_3_chat_room_V2.py) | 当前版，独立的 `ChatRoom` 和 `ChatClient` | `python .\12_2_3_chat_room_V2.py --demo` |

### 文件名查找

当前示例按大小写匹配 `READ`，搜索目录由脚本末尾的 `FileSearcher(...)` 配置。要复现原题，将 `keyword` 改为 `"abc"`，并把 `folder` 指向要搜索的目录。

### 手动运行聊天室

先运行服务端命令，再在另外两个终端分别运行客户端命令。测试 V1 时使用下面对应的一组命令。

```powershell
# V2
python .\12_2_3_chat_room_V2.py
python .\12_2_3_chat_room_V2.py --client

# V1
python .\12_2_2_chat_room_V1.py
python .\12_2_2_chat_room_V1.py --client
```

V1 和 V2 默认使用 `127.0.0.1:8000`。如果同时对照运行，可以给其中一组的服务端和客户端都加上 `--port 8001`。两版的 `--demo` 都会单独申请空闲端口。

原始参考服务端也使用 8000 端口。启动后，在装有 Netcat 的另一个终端执行 `nc -v 127.0.0.1 8000`。原题和参考实现见 [answer/README.md](answer/README.md)，当前版的职责划分和关键流程见 [chat-room-design.md](chat-room-design.md)。


