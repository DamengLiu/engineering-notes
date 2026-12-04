"""本机多线程聊天室（仅使用 Python 标准库）。

运行方式：
    python 12_2_3_chat_room_V2.py --demo    自动演示，无需手动输入
    python 12_2_3_chat_room_V2.py           启动服务端
    python 12_2_3_chat_room_V2.py --client  另开终端启动客户端，可启动多个

（整段 docstring 会作为 --help 的说明文字显示，见 main() 里的 description=__doc__。）

===============================================================================
一、架构
===============================================================================
    服务端（一个进程）
        主线程  serve_forever() ──accept──┬─ 线程1：ChatHandler(A)
                                          ├─ 线程2：ChatHandler(B)
                                          └─ 线程N：……
        ChatServer 持有一个共享的 ChatRoom：管理在线名单，决定消息发给谁。
        每个 ChatHandler 管理一条连接：解析命令，通过 send() 写回该连接。

    终端客户端 ChatClient（每个用户一个进程）
        主线程    input() 读键盘 ──sendall──▶
        后台线程  reader 逐行读  ──print──▶ 屏幕
        共同信号  stopped（一个 threading.Event）

    TCP 是字节流，没有"消息边界"——一次 recv() 可能只拿到半条，也可能粘着好几条，
    所以协议约定"一条消息一行"：写 sendall(message + "\n")，读按行迭代，统一 UTF-8。

===============================================================================
二、多线程模型（本文件的核心）
===============================================================================
    服务端：thread-per-connection —— 每接受一个连接就起一个线程。
        · 有人卡在等待输入时，其他用户照常聊天，互不影响——这是每连接一线程的直接收益；
        · 线程数随连接数伸缩，等待输入用户名的连接也占一个线程；
        · 一个连接要活整个会话，还要持有 name / send_lock / rfile 等连接级状态，
          用"一个线程钉住一个连接"来管理最自然；
        · socketserver 每个连接 new 一个 handler 实例，所以实例属性天然互相隔离。

    客户端：固定两个线程 —— 因为 input() 和 readline() 都是阻塞的，
        一个线程等不了两件事：主线程专职发，后台线程专职收。

    服务端用两类锁保护共享数据和写入操作：
        · ChatRoom 的在线表   →  _users_lock（保护查重、登记、移除和查询）
        · 对某个连接写 socket  →  该连接的 send_lock（多个线程可能同时给你发消息）
        handler 的 self.name / rfile 由自己的线程管理，其他线程通过 send() 写入。

===============================================================================
三、两条必须遵守的纪律
===============================================================================
    1. 从不同时持有两把锁。
       ChatRoom 在名单锁内选好接收者，放锁之后才调用对方的 send()。
       好处：锁从不嵌套获取，不可能 ABBA 死锁；某个客户端卡死或网络阻塞时，
       也不会把所有人的在线状态一起冻住。
    2. 清理只在自己的线程里做。
       断线由该连接的 finally 注销并广播"离开"。
       向已断开的连接发送时，群聊略过该连接，私聊给发送者提示，注销交给对方线程。

===============================================================================
四、主要函数设计与阅读顺序
===============================================================================
    ChatServer.__init__      创建共享的 ChatRoom，再让基类 bind+listen
    ChatRoom.join / leave    在名单锁内登记与注销，注销时核对连接身份
    ChatRoom.online_names    取在线名单的有序快照
    ChatRoom.broadcast       锁内拍快照，锁外群发，跳过发送者（终端已有本地回显）
    ChatRoom.whisper         锁内查接收者，锁外调用对方的 send()
    ChatHandler.setup        每个连接初始化 self.name 与 self.send_lock
    ChatHandler.send         加锁 + sendall，避免多个线程向同一连接写入时交错
    ChatHandler.login        循环收用户名，校验格式并请房间登记
    ChatHandler.dispatch     按命令分派：w 查在线 / @用户名 私聊 / 其余群聊
    ChatHandler.handle       每个连接的主循环：登录 → 逐行收消息 → finally 清理
    ChatClient.run_client    主线程读键盘 + 后台线程按行接收 + Event 协作退出
    run_demo                 端口 0 起服务端，两个真实客户端，用断言逐步验证协议
    main                     argparse 三选一分派：--demo / --client / 默认服务端

    建议阅读顺序：
        main() → ChatServer → ChatHandler.handle() → login() / dispatch()
        遇到登记、查名单或发消息，再跟进 ChatRoom 的对应方法。
        服务端流程读完后，再看 ChatClient.run_client() 的两个线程如何配合。
        run_demo() 可以最后看：它只是自动扮演两个用户、用断言检查响应，
        服务端逻辑完全复用上面这一套，没有第二份实现。

===============================================================================
五、关键流程
===============================================================================
    连接生命周期（服务端，每个连接一个线程）：
        setup() → handle()
            ├─ 登录段 login()       未登录时只收用户名，可重试，quit 退出
            ├─ 聊天段 for line…     dispatch() 分派 w / 私聊 / 群聊
            └─ 清理段 finally       有用户名才请房间注销，注销成功后广播"离开"
                                    （连上了但没登录成功，名单里没有这一条）

    客户端关闭顺序：
        receiver 读到 EOF 或出错 → stopped.set()
        主线程 quit 或发现 stopped → conn.shutdown(SHUT_RDWR)
            （Python 无法从外部打断正在阻塞的线程，只能让那次 I/O 自己返回 EOF）
        → receiver.join(timeout=2) → daemon=True 作为最后兜底
        ⚠ 卡在 input() 里的主线程不会被 Event 叫醒，只能等你敲一次回车让它返回，
          所以断线时客户端会提示"若仍在等待输入，按回车结束"。

    为什么 demo 全程不需要 sleep()：
        演示预先安排好输入顺序。每一步用 expect() 从对应连接读取并断言预期消息，
        包括登录响应和发给另一条连接的通知，然后才继续下一步。
"""
import argparse
from contextlib import ExitStack
import socket
import socketserver
import threading
from time import strftime


# ==================== 一、服务端：监听端口并接入连接 ====================
class ChatServer(socketserver.ThreadingTCPServer):
    # 停止后端口可能还留在 TIME_WAIT，设 SO_REUSEADDR 才能立刻重启而不报端口占用。
    allow_reuse_address = True
    # 客户端线程设为 daemon 且不被 server_close() 等待，有连接挂着服务端也能退出。
    daemon_threads = True

    def __init__(self, address):
        self.room = ChatRoom()
        # 基类会建 socket → bind → listen（端口此刻生效），并记住 ChatHandler 作为
        # "每来一个连接就实例化一个"的处理类；各连接通过 self.server.room 共享同一个房间。
        super().__init__(address, ChatHandler)


# ==================== 二、聊天室：管理在线名单和消息投递 ====================
class ChatRoom:
    def __init__(self):
        self._users = {}  # 用户名 -> 对应连接的 ChatHandler
        self._users_lock = threading.Lock()

    def join(self, name, user):
        """查重和登记用同一把锁，防止两个连接同时抢到同一个名字。"""
        with self._users_lock:
            if name in self._users:
                return False
            self._users[name] = user
            return True

    def leave(self, name, user):
        """只移除该连接自己的登记，避免旧连接清理时删掉同名的新连接。"""
        with self._users_lock:
            if self._users.get(name) is not user:
                return False
            del self._users[name]
            return True

    def online_names(self):
        with self._users_lock:
            return sorted(self._users)

    def broadcast(self, message, sender):
        """先复制在线连接，再发送；避免发送时一直占用用户表的锁。"""
        with self._users_lock:
            recipients = list(self._users.values())
        for user in recipients:
            if user is not sender:
                try:
                    user.send(message)
                except OSError:
                    pass  # 对方断线，由其处理线程负责清理在线记录。

    def whisper(self, name, message):
        """找到接收者后在锁外发送；查无此人返回 False，断线时由调用方处理。"""
        with self._users_lock:
            recipient = self._users.get(name)
        if recipient is None:
            return False
        recipient.send(message)
        return True


# ==================== 三、服务端会话：登录 → 聊天 → 清理 ====================
class ChatHandler(socketserver.StreamRequestHandler):
    def setup(self):
        super().setup()
        self.room = self.server.room
        self.name = None
        self.send_lock = threading.Lock()

    def send(self, message):
        """按行发送 UTF-8 消息；防止多个线程同时向同一用户写入。"""
        with self.send_lock:
            self.request.sendall((message + "\n").encode("utf-8"))

    def show_online(self):
        self.send("在线用户：" + ", ".join(self.room.online_names()))

    # 登录：校验用户名格式，再交给房间查重和登记。
    def login(self):
        self.send("欢迎来到聊天室！请输入用户名（不含空格；quit 退出）：")
        for line in self.rfile:
            name = line.decode("utf-8").strip()
            if name == "quit":
                return False
            if not name or any(char.isspace() for char in name):
                self.send("用户名不能为空或包含空格，请重新输入：")
                continue
            if self.room.join(name, self):
                self.name = name  # 先记下登记结果，后面发送失败时 finally 也能注销。
                self.send(f"你好，{name}！群聊：直接输入；私聊：@用户名 内容；在线：w；退出：quit")
                self.show_online()
                self.room.broadcast(f"[系统] {name} 加入聊天室", sender=self)
                print(f"[上线] {name}", flush=True)
                return True
            self.send("用户名已被使用，请换一个：")
        return False  # 读到 EOF，说明客户端已经关闭。

    # 聊天：解析命令和消息，再交给房间投递。
    def dispatch(self, message):
        if message.lower() == "w":
            self.show_online()
        elif message.startswith("@"):
            parts = message[1:].split(maxsplit=1)
            # 最多切两段：len==1 是 "@Bob" 缺内容，len==0 是只有 "@"，都算格式错。
            if len(parts) != 2:
                self.send("私聊格式：@用户名 消息内容")
                return
            # 序列解包：上一行已保证恰好两段；maxsplit=1 让正文里的空格完整保留。
            name, content = parts
            private_message = f"[私聊 {self.name} {strftime('%H:%M:%S')}] {content}"
            try:
                delivered = self.room.whisper(name, private_message)
            except OSError:
                self.send(f"用户 {name} 已断开连接")
            else:
                if not delivered:
                    self.send(f"用户 {name} 不在线")
        else:
            self.room.broadcast(f"[群聊 {self.name} {strftime('%H:%M:%S')}] {message}", sender=self)

    def handle(self):
        """每个客户端独立执行：登录 -> 逐行收消息 -> 退出清理。"""
        try:
            if not self.login():
                return
            for line in self.rfile:
                message = line.decode("utf-8").strip()
                if message == "quit":
                    self.send("已退出聊天室")
                    break
                if message:
                    self.dispatch(message)
        except (OSError, UnicodeError):
            pass  # 正常退出、强制关闭、网络断开，都会进入 finally 清理。
        finally:
            if self.name is not None and self.room.leave(self.name, self):
                self.room.broadcast(f"[系统] {self.name} 离开聊天室", sender=self)
                print(f"[下线] {self.name}", flush=True)


# ==================== 四、客户端：输入和接收同时进行 ====================
class ChatClient:
    def __init__(self, host="127.0.0.1", port=8000):
        self.address = (host, port)

    def run_client(self):
        """主线程读取键盘，后台线程按行接收服务器消息。"""
        with socket.create_connection(self.address) as conn:
            stopped = threading.Event()
            receiver = threading.Thread(target=self._receive, args=(conn, stopped), daemon=True)
            receiver.start()
            try:
                while not stopped.is_set():
                    message = input()
                    if stopped.is_set():
                        break
                    conn.sendall((message + "\n").encode("utf-8"))
                    if message.strip() == "quit":
                        receiver.join(timeout=2)
                        break
            except (EOFError, KeyboardInterrupt):
                print("\n已关闭客户端")
            finally:
                # 解除后台线程的阻塞读取，也让服务端立即感知客户端退出。
                try:
                    conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                receiver.join(timeout=2)

    @staticmethod
    def _receive(conn, stopped):
        try:
            # 按行读取，避免 TCP 拆包把中文字符或消息截成两半。
            with conn.makefile("r", encoding="utf-8") as reader:
                for line in reader:
                    print(line, end="", flush=True)
        except (OSError, UnicodeError):
            pass
        finally:
            stopped.set()
            print("[连接已关闭；若仍在等待输入，按回车结束]", flush=True)


# ==================== 五、自动演示：本机真实连接，无需外部服务 ====================
def run_demo():
    """两名用户连接同一服务端，用断言检查响应；不使用延时猜测执行顺序。"""
    # 端口 0 让系统分配空闲端口，避免与手动启动的聊天室冲突。
    with ChatServer(("127.0.0.1", 0)) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with ExitStack() as stack:
                def connect():
                    conn = stack.enter_context(socket.create_connection(server.server_address, timeout=3))
                    reader = stack.enter_context(conn.makefile("r", encoding="utf-8"))
                    # 同一连接拆成两个对象：conn 写（sendall），reader 按行读（readline），
                    # 都登记在 ExitStack 里，退出时逆序自动关闭。
                    return conn, reader

                def send(client, message):
                    print(f"\n>>> 发送：{message}", flush=True)
                    client[0].sendall((message + "\n").encode("utf-8"))

                # 断言助手：从该客户端读一行，不含期望片段就抛 AssertionError。
                # 用 in 而非 ==，只校验关键片段，不受时间戳和前缀影响。
                def expect(client, text):
                    message = client[1].readline().strip()
                    if text not in message:
                        # !r 等价 repr()：给字符串加引号，空串和多余空格一眼可见。
                        raise AssertionError(f"预期包含 {text!r}，实际收到 {message!r}")
                    print(f"<<< {message}", flush=True)

                alice = connect()
                expect(alice, "请输入用户名")
                send(alice, "Alice")
                expect(alice, "你好，Alice")
                expect(alice, "在线用户：Alice")

                bob = connect()
                expect(bob, "请输入用户名")
                send(bob, "bad name")
                expect(bob, "用户名不能为空或包含空格")
                send(bob, "Alice")
                expect(bob, "用户名已被使用")
                send(bob, "Bob")
                expect(bob, "你好，Bob")
                expect(bob, "在线用户：Alice, Bob")
                expect(alice, "Bob 加入聊天室")

                send(alice, "大家好！")
                expect(bob, "] 大家好！")
                send(bob, "@Alice 你好，这是私聊")
                expect(alice, "] 你好，这是私聊")
                send(alice, "w")
                expect(alice, "在线用户：Alice, Bob")
                send(alice, "@Bob")
                expect(alice, "私聊格式")

                send(bob, "quit")
                expect(bob, "已退出聊天室")
                expect(alice, "Bob 离开聊天室")
                send(alice, "@Bob 还在吗？")
                expect(alice, "用户 Bob 不在线")
                send(alice, "w")
                expect(alice, "在线用户：Alice")
                send(alice, "quit")
                expect(alice, "已退出聊天室")
            print("\n演示通过：登录校验、多人在线、群聊、私聊、在线查询、退出及离线提示。")
        finally:
            # shutdown 必须由 serve_forever 所在线程之外的线程调用。
            server.shutdown()
            worker.join()


def main():
    # description 取模块 docstring，--help 内容与文件开头的说明自动同步。
    parser = argparse.ArgumentParser(description=__doc__)
    # 互斥组：--client 与 --demo 最多给一个，同时给会报错；都不给则默认起服务端。
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--client", action="store_true", help="启动客户端，默认启动服务端")
    mode.add_argument("--demo", action="store_true", help="自动演示，使用随机空闲端口，无需输入")
    parser.add_argument("--port", type=int, default=8000, help="端口号，默认 8000")
    args = parser.parse_args()
    try:
        if args.demo:
            run_demo()
        elif args.client:
            ChatClient(port=args.port).run_client()
        else:
            with ChatServer(("127.0.0.1", args.port)) as server:
                print(f"聊天室已启动：127.0.0.1:{args.port}（仅限本机）", flush=True)
                print("另开两个终端，加 --client 启动客户端；Ctrl+C 停止服务端。", flush=True)
                server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务端已停止")
    except OSError as error:
        print(f"无法启动或连接：{error}")
        print("请确认服务端已启动、端口一致，且没有重复启动服务端。")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
