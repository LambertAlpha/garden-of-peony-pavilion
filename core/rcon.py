"""RCON 客户端：只用标准库。

密码不写在代码里。按顺序取：环境变量 PEONY_RCON_PASSWORD；否则读 --server 指向的 server.properties。
服务器一次只肯读一个包，所以问一句、收齐了回话，再问下一句。
"""

import os
import re
import socket
import struct
import time
from pathlib import Path

WAIT = 30                               # 平常一句话最多等多少秒；造园、存盘那几句另外放宽
LONGEST = 1446                          # 服务器一口气只读 1460 字节，去掉包头包尾还剩这么多
PART = 4096                             # 回话超过这么多字就拆成几个包

HOWTO = """用文本编辑器打开 {}，改好这三行（密码自己起一个），存好以后重启服务器：
    enable-rcon=true
    rcon.port=25575
    rcon.password=自己起的密码"""


class NoAnswer(Exception):
    """等到时限也没有回话，或者连接断了。这句话办没办成不知道，不能随手再说一遍"""


class Rcon:
    def __init__(self, host="127.0.0.1", port=25575, password="", timeout=WAIT):
        self.addr, self.pw, self.timeout, self.sock, self.n = (host, int(port)), password, timeout, None, 0

    @classmethod
    def from_env(cls, server=None):
        host, port, pw = (os.environ.get(f"PEONY_RCON_{k}") for k in ("HOST", "PORT", "PASSWORD"))
        if server and (port is None or pw is None):
            f = Path(server).expanduser() / "server.properties"
            if not f.exists():
                raise SystemExit(f"这里没有 server.properties：{f.parent}\n--server 要指向服务器自己的目录，就是放 server.jar 的那一层")
            p = properties(f)
            if port is None and p.get("enable-rcon") != "true":
                raise SystemExit("这台服务器没有开 RCON。" + HOWTO.format(f))
            if not pw and not p.get("rcon.password"):
                raise SystemExit("server.properties 里没有写 rcon.password，服务器不会开 RCON。" + HOWTO.format(f))
            ip = p.get("server-ip", "")
            host, port, pw = host or ("" if ip == "0.0.0.0" else ip), port or p.get("rcon.port"), pw if pw is not None else p["rcon.password"]
        if not pw:
            raise SystemExit("没有 RCON 密码：请设 PEONY_RCON_PASSWORD，或用 --server 指向服务器目录")
        return cls(host or "127.0.0.1", port or 25575, pw)

    def __enter__(self):
        try:
            self._open()
        except OSError as e:
            raise SystemExit("连不上 {}:{} 的 RCON（{}）。服务器开着吗？改过 server.properties 的话，要重启才生效".format(*self.addr, e)) from None
        return self

    def __exit__(self, *_):
        self._close()

    def _open(self):
        self._close()
        self.sock = socket.create_connection(self.addr, self.timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._send(1, 3, self.pw)
        if self._recv()[0] == -1:
            raise SystemExit("RCON 密码不对。刚改过 server.properties 的话，要重启服务器才换成新密码")

    def _close(self):
        if self.sock:
            self.sock.close()
        self.sock = None

    def _send(self, n, kind, body):
        data = body.encode()
        if len(data) > LONGEST:
            raise ValueError(f"这句话太长，RCON 送不过去（{len(data)} 字节）：{body[:60]}…")
        self.sock.sendall(struct.pack("<iii", len(data) + 10, n, kind) + data + b"\0\0")

    def _recv(self):
        raw = self._read(struct.unpack("<i", self._read(4))[0])
        return struct.unpack("<i", raw[:4])[0], raw[8:-2].decode("utf-8", "replace")

    def _read(self, n):
        buf = b""
        while len(buf) < n:
            part = self.sock.recv(n - len(buf))
            if not part:
                raise ConnectionError("连接断了")
            buf += part
        return buf

    def cmd(self, c, wait=None):
        """说一句，拿回服务器的回话。wait 是这一句最多等几秒"""
        try:
            if self.sock is None:
                self._open()
            self.sock.settimeout(self.timeout if wait is None else wait)
            self.n = n = self.n % 30000 + 2
            self._send(n, 2, c)
            text = part = self._recv()[1]
            if len(part.encode("utf-16-le")) // 2 >= PART:           # 这一包正好装满，多半还有下文：再发一个它不认识的包，收到那一句回话才算完
                self._send(n + 1, 100, "")
                while (got := self._recv())[0] != n + 1:
                    text += got[1]
            return text
        except OSError as e:
            self._close()
            why = f"等了 {self.timeout if wait is None else wait} 秒" if isinstance(e, TimeoutError) else "连接断了" if isinstance(e, ConnectionError) else e
            raise NoAnswer(f"服务器没有回话（{why}）：{c[:80]}") from None
        except BaseException:                                         # 等回话的当口按了 Ctrl+C：迟到的那句回话还在路上，留着这条连接，会当成下一句的
            self._close()
            raise

    def ask(self, c, wait=None, tries=5):
        """只是问一问的话（再问一遍也不碍事）：没有回音就重新连上再问"""
        for i in range(tries):
            try:
                return self.cmd(c, wait)
            except NoAnswer:
                if i == tries - 1:
                    raise
                time.sleep(min(2 * i + 1, 5))

    def must(self, c, good, wait=None):
        """非办成不可的话：回话里没有 good 就停下，把回话原样给人看"""
        r = self.cmd(c, wait)
        if not re.search(good, r):
            raise SystemExit(f"服务器没有照办：{c}\n它说：{r.strip() or '（什么也没说）'}")
        return r


def properties(path):
    """读 server.properties，照 Java 的写法：等号、冒号、空格都可以隔开，反斜杠是转义，行尾一个反斜杠是接下一行"""
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    out, lines = {}, iter(re.split(r"\r\n|\r|\n", text))
    for line in lines:
        line = line.lstrip(" \t\f")
        if not line or line[0] in "#!":
            continue
        while re.search(r"(?<!\\)(?:\\\\)*\\$", line):
            line = line[:-1] + next(lines, "").lstrip(" \t\f")
        k, v = re.match(r"((?:\\.|[^\\:=\s])*)[ \t\f]*[:=]?[ \t\f]*(.*)", line, re.S).groups()
        out[_plain(k)] = _plain(v)
    return out


def _plain(s):
    return re.sub(r"\\(u[0-9a-fA-F]{4}|.)", lambda m: chr(int(m[1][1:], 16)) if len(m[1]) == 5 else {"t": "\t", "n": "\n", "r": "\r", "f": "\f"}.get(m[1], m[1]), s, flags=re.S)
