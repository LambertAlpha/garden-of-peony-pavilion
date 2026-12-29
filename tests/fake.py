"""测试用的假 Minecraft：说真的 RCON 协议，存真的 region 文件，只懂造园用得着的那几句命令。回话照 1.21.4 真服务器抄下来。

Save 是一个存档；Server 开着这个存档，听命令、放方块、存盘。trouble 里写着听到哪一句就出什么岔子：
    "drop" 没听见，断开连接　　"lost" 照办了，回话没送到　　"hang" 不回话　　别的字就照原样回　　写成一串，就一回一个，None 是这一回不出岔子
"""

import gzip
import re
import socket
import struct
import threading
import zlib
from contextlib import suppress

import numpy as np

from core import states as S
from core.steps import PARTS

CHANGED, SAME = "Modified storage peony:state", "Nothing changed. The specified properties already have these values"
FILL = re.compile(r"(fill|setblock) (-?\d+) (-?\d+) (-?\d+)(?: (-?\d+) (-?\d+) (-?\d+))? ([^\s{]+)")
LOW = -64


# ─────────────────────────── NBT ───────────────────────────
def _text(s):
    b = s.encode()
    return struct.pack(">H", len(b)) + b


def tag(v):
    """Python 的值 → (类型号, 字节)"""
    if isinstance(v, dict):
        return 10, b"".join(bytes([t]) + _text(k) + raw for k, x in v.items() for t, raw in [tag(x)]) + b"\0"
    if isinstance(v, bool):
        return 1, bytes([v])
    if isinstance(v, int):
        return 3, struct.pack(">i", v)
    if isinstance(v, float):
        return 6, struct.pack(">d", v)
    if isinstance(v, str):
        return 8, _text(v)
    if isinstance(v, np.ndarray):
        return 12, struct.pack(">i", len(v)) + v.astype(">u8").tobytes()
    raws = [tag(x) for x in v]
    return 9, struct.pack(">bi", raws[0][0] if raws else 0, len(raws)) + b"".join(r for _, r in raws)


def nbt(d):
    return b"\x0a\0\0" + tag(d)[1]


# ─────────────────────────── 存档 ───────────────────────────
class Save:
    """一个小小的超平坦世界：x、z 从 -16 到 31，底下一层基岩、两层泥、一层草，草皮在 y=-61"""

    def __init__(self, folder, kind="flat", top=-61, version=4189):
        self.dir, self.kind, self.version = folder, kind, version
        self.o, self.n = (-16, LOW, -16), (48, 384, 48)
        self.pal, self.g = ["air", "bedrock", "dirt", "grass_block"], np.zeros(self.n, np.uint16)
        self.g[:, 0], self.g[:, 1:top - LOW], self.g[:, top - LOW] = 1, 2, 3
        self.boxes, self.beings, self.state, self.biome = [], [], {}, "minecraft:plains"
        self.big = set()                                              # 哪几个区块装得太满，要另存一个文件
        folder.mkdir(parents=True)
        self.save()

    def set(self, x, y, z, state, x2=None, y2=None, z2=None):
        s = S.canon(state)
        if s not in self.pal:
            self.pal.append(s)
        a = [v - o for v, o in zip((x, y, z), self.o)]
        b = [v - o + 1 for v, o in zip((x2, y2, z2) if x2 is not None else (x, y, z), self.o)]
        self.g[a[0]:b[0], a[1]:b[1], a[2]:b[2]] = self.pal.index(s)

    def being(self, kind, x, y, z, **nbt):
        self.beings.append({"id": f"minecraft:{kind}", "Pos": [float(x), float(y), float(z)], **nbt})

    def save(self):
        data = {"DataVersion": self.version, "Version": {"Name": "1.21.4" if self.version == 4189 else "1.20.1"},
                "WorldGenSettings": {"dimensions": {"minecraft:overworld": {"generator": {"type": f"minecraft:{self.kind}"}}}}}
        (self.dir / "level.dat").write_bytes(gzip.compress(nbt({"Data": data}), mtime=0))
        (self.dir / "data").mkdir(exist_ok=True)
        (self.dir / "data/command_storage_peony.dat").write_bytes(gzip.compress(nbt({"data": {"contents": {"state": self.state} if self.state else {}}}), mtime=0))
        at = [(cx, cz) for cx in range(-1, 2) for cz in range(-1, 2)]
        self._region("region", {(cx, cz): {"sections": [self._section(cx, cz, k) for k in range(24)], "block_entities": [
            b for b in self.boxes if (b["x"] >> 4, b["z"] >> 4) == (cx, cz)]} for cx, cz in at})
        self._region("entities", {(cx, cz): {"Entities": [e for e in self.beings if (int(e["Pos"][0] // 16), int(e["Pos"][2] // 16)) == (cx, cz)]} for cx, cz in at})

    def _section(self, cx, cz, k):
        x, z = cx * 16 - self.o[0], cz * 16 - self.o[2]
        ids, at = np.unique(self.g[x:x + 16, k * 16:k * 16 + 16, z:z + 16].transpose(1, 2, 0).ravel(), return_inverse=True)
        pal = [{"Name": f"minecraft:{n}", **({"Properties": p} if p else {})} for n, p in (S.parse(self.pal[i]) for i in ids)]
        bits = max(4, (len(ids) - 1).bit_length())
        per = 64 // bits
        long = np.zeros(-(-4096 // per), np.uint64)
        for i in range(per):
            v = at[i::per].astype(np.uint64) << np.uint64(bits * i)
            long[:len(v)] |= v
        return {"Y": k + LOW // 16, "block_states": {"palette": pal, **({"data": long} if len(pal) > 1 else {})}, "biomes": {"palette": [self.biome]}}

    def _region(self, folder, chunks):
        files = {}
        (self.dir / folder).mkdir(exist_ok=True)
        for (cx, cz), c in chunks.items():
            head, body = files.setdefault((cx >> 5, cz >> 5), (bytearray(8192), bytearray()))
            raw, how = zlib.compress(nbt(c), 1), 2
            if (cx, cz) in self.big:                                  # 压缩以后还超过一兆的：内容另存，这里只留个空壳，压缩号加 128
                (self.dir / folder / f"c.{cx}.{cz}.mcc").write_bytes(raw)
                raw, how = b"", how | 128
            i, n = 4 * ((cx & 31) + (cz & 31) * 32), 2 + len(body) // 4096
            body += struct.pack(">iB", len(raw) + 1, how) + raw
            body += bytes(-len(body) % 4096)
            head[i:i + 4] = n.to_bytes(3, "big") + bytes([2 + len(body) // 4096 - n])
        for (rx, rz), (head, body) in files.items():
            (self.dir / folder / f"r.{rx}.{rz}.mca").write_bytes(head + body)


# ─────────────────────────── 服务器 ───────────────────────────
class Server:
    """home 是服务器目录。用法：with Server(home) as s: …；s.heard 是它听到过的每一句"""

    def __init__(self, home, save=None, players=0, trouble=None, registered=False, frozen=False):
        self.home, self.save, self.players, self.trouble = home, save or Save(home / "world"), players, dict(trouble or {})
        self.heard, self.autosave, self.frozen, self.registered, self.on, self.at = [], True, frozen, registered, [], None
        self.off, self.short = set(), False                           # 收着的数据包；造园那一大半新旧两份一齐在内存里，装不下，少装了几个函数
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.lines = {"enable-rcon": "true", "rcon.port": self.sock.getsockname()[1], "rcon.password": "只在测试里用", "level-name": "world"}
        self.write()

    def write(self, **more):
        self.lines |= more
        (self.home / "server.properties").write_text("#Minecraft server properties\n" + "".join(f"{k}={v}\n" for k, v in self.lines.items()), encoding="utf-8")

    def __enter__(self):
        threading.Thread(target=self._listen, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.sock.close()

    def said(self, start):
        return [c for c in self.heard if c.startswith(start)]

    def _listen(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            threading.Thread(target=self._talk, args=(c,), daemon=True).start()

    def _talk(self, c):
        def read(n):
            b = b""
            while len(b) < n and (part := c.recv(n - len(b))):
                b += part
            return b

        def send(i, kind, text):
            b = text.encode()
            c.sendall(struct.pack("<iii", len(b) + 10, i, kind) + b + b"\0\0")
        with c, suppress(ConnectionError):                            # 那头先挂断了，就不谈了
            while head := read(4):
                raw = read(struct.unpack("<i", head)[0])
                i, kind = struct.unpack("<ii", raw[:8])
                text = raw[8:-2].decode()
                if kind == 3:
                    send(i if text == self.lines["rcon.password"] else -1, 2, "")
                elif kind != 2:
                    send(i, 0, f"Unknown request {kind:x}")
                else:
                    self.heard.append(text)
                    bad = next((k for k in self.trouble if text.startswith(k)), None)
                    r = None if bad is None else self.trouble[bad]
                    if isinstance(r, list):
                        r = r.pop(0) if r else None
                    out = self.do(text) if r in (None, "lost") else r
                    if r in ("drop", "lost"):
                        return
                    if r == "hang":
                        threading.Event().wait(3)
                        return
                    for a in range(0, max(len(out), 1), 4096):
                        send(i, 0, out[a:a + 4096])

    @property
    def pack(self):
        return next((p for p in (self.save.dir / "datapacks").glob("*") if (p / "data/peony/function/build.mcfunction").exists()), None)

    def read(self, on):
        """照 on 这几个重读一遍"""
        here = self.save.dir / "datapacks"
        self.short = PARTS in self.on and PARTS in on
        self.on = [n for n in on if (here / n).is_dir()]

    @property
    def parts(self):
        return self.save.dir / "datapacks" / PARTS / "data/peony/function"

    def toggle(self, on, n):
        if not (self.save.dir / "datapacks" / n).is_dir():
            return f"Unknown data pack 'file/{n}'"
        if on == (n in self.on):
            return f"Pack 'file/{n}' is {'already' if on else 'not'} enabled!"
        (self.off.discard if on else self.off.add)(n)
        self.read([*self.on, n] if on else [k for k in self.on if k != n])
        return f"{'Enabling' if on else 'Disabling'} data pack [file/{n} (world)]"

    def do(self, c):
        s, q = self.save, c.split(" ")
        if m := re.match(r"data modify storage peony:state (\w+) set value (\S+)", c):
            new = int(m[2].rstrip("b")) if not m[2].endswith("b") else bool(int(m[2][:-1]))
            old, s.state[m[1]] = s.state.get(m[1]), new
            return SAME if old == new else CHANGED
        if m := re.match(r"data remove storage peony:state (\w+)", c):
            return CHANGED if s.state.pop(m[1], None) is not None else SAME
        if c == "data get storage peony:state":
            if self.step():
                return ""                                             # 正在换数据包的那一两秒，问什么都回空话
            return "Storage peony:state has the following contents: {" + ", ".join(f"{k}: {int(v)}{'b' if isinstance(v, bool) else ''}" for k, v in s.state.items()) + "}"
        if c == "save-all flush":
            s.save()
            return "Saving the game (this may take a moment!)Saved the game"
        if c in ("save-off", "save-on"):
            old, self.autosave = self.autosave, c == "save-on"
            word = "on" if self.autosave else "off"
            return f"Saving is already turned {word}" if old == self.autosave else f"Automatic saving is now {'enabled' if self.autosave else 'disabled'}"
        if c == "tick query":
            return ("The game is frozen" if self.frozen else "The game is running normally") + "Target tick rate: 20.0 per second."
        if c in ("tick freeze", "tick unfreeze"):
            self.frozen = c == "tick freeze"
            return "The game is frozen" if self.frozen else "The game is running normally"
        if c == "tick sprint 1":
            return "The game is sprinting"
        if c == "reload":
            here = self.save.dir / "datapacks"
            self.read(self.on + sorted(p.name for p in here.iterdir() if p.name not in {*self.on, *self.off}) if here.exists() else [])               # 没见过的就开着
            return "Reloading!"
        if m := re.match(r'datapack (disable|enable) "file/(.+)"$', c):
            return self.toggle(m[1] == "enable", m[2])
        if c == "datapack list enabled":
            return "There are 2 data pack(s) enabled: [vanilla (built-in)]" + "".join(f", [file/{n} (world)]" for n in self.on)
        if c.startswith("execute if biome"):
            return "That position is not loaded" if self.registered else "Can't find element 'garden:spring' of type 'minecraft:worldgen/biome'"
        if c == "function peony:whole":
            fn = self.pack / "data/peony/function"
            need = re.findall(r"schedule function peony:(\S+) 999999s", (fn / "whole.mcfunction").read_text(encoding="utf-8"))
            can = lambda f: f.exists() and not re.search(r"(?m)^\$", f.read_text(encoding="utf-8"))                                 # 带参数的函数排不上：Can't schedule a macro
            homes = [fn, *([self.parts] if PARTS in self.on else [])]
            s.state["whole"] = self.pack.name in self.on and not self.short and len(need) > 5 and all(any(can(h / f"{n}.mcfunction") for h in homes) for n in need)
            return "Running function peony:whole"
        if c == "function peony:build":
            self.at, s.state["step"] = 0, 0
            return "Running function peony:build"
        if c == "function peony:stop":
            self.at = None
            self.toggle(False, PARTS)
            for k in ("step", "yes", "keep", "fast"):
                s.state.pop(k, None)
            return "Running function peony:stop"
        if q[0] == "list":
            return f"There are {self.players} of a max of 5 players online: "
        return "Unknown or incomplete command, see below for error" + c + "<--[HERE]"

    def step(self):
        """问一句，就往下放一份。造完收包的那一下返回真"""
        s = self.save
        if self.at is None:
            return
        parts = sorted((self.parts / "p").iterdir())
        if self.at == len(parts):
            self.at = None
            for k in ("step", "yes", "keep", "fast"):
                s.state.pop(k, None)
            s.state |= {"done": True, "tint": self.registered}
            self.toggle(False, PARTS)                                 # 造完就把那一大半收起来
            s.biome = "garden:spring" if self.registered else s.biome
            return True
        if self.at == 0:
            s.boxes, s.beings, s.state["done"] = [], [], False
        for line in parts[self.at].read_text(encoding="utf-8").splitlines():
            if m := FILL.match(line):
                a, b = [int(v) for v in m.group(2, 3, 4)], [int(v) for v in m.group(5, 6, 7)] if m[5] else ()
                s.set(*a, m[8], *b)
            elif m := re.match(r"summon (marker) (\S+) (\S+) (\S+)", line):
                s.being(m[1], *(float(v) for v in m.group(2, 3, 4)), Tags=["peony"])
        self.at += 1
        s.state["step"] = self.at
