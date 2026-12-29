"""读存档：从 1.21 的 region 文件里抽出一个长方体范围的方块，和内存里的园子逐格对照。"""

import gzip
import struct
import zlib
from pathlib import Path

import numpy as np

from core import states as S

NUMS = {1: "b", 2: "h", 3: "i", 4: "q", 5: "f", 6: "d"}
ARRS = {7: "u1", 11: ">i4", 12: ">u8"}
PACKED = {1: gzip.decompress, 2: zlib.decompress, 3: bytes}                 # 区块的压缩号：gzip、zlib、没有压缩


def nbt(b):
    """解开一份 NBT：复合标签成字典，列表成列表，数组成 numpy"""
    p, names = 0, {}

    def take(fmt):
        nonlocal p
        v = struct.unpack_from(fmt, b, p)
        p += struct.calcsize(fmt)
        return v

    def text():
        nonlocal p
        n = b[p] << 8 | b[p + 1]
        raw = b[p + 2:p + 2 + n]
        p += 2 + n
        return raw

    def val(t):
        nonlocal p
        if t == 10:
            d = {}
            while k := b[p]:
                p += 1
                raw = text()
                name = names.get(raw)
                if name is None:
                    name = names[raw] = raw.decode("utf-8", "replace")
                d[name] = val(k)
            p += 1
            return d
        if t == 8:
            return text().decode("utf-8", "replace")
        if t in NUMS:
            return take(">" + NUMS[t])[0]
        if t == 9:
            k, n = take(">bi")
            return list(take(f">{n}{NUMS[k]}")) if k in NUMS else [val(k) for _ in range(n)]
        if t in ARRS:
            a = np.frombuffer(b, ARRS[t], take(">i")[0], p)
            p += a.nbytes
            return a
        raise ValueError(f"未知的 NBT 类型 {t}")
    t = b[p]
    p += 1
    text()
    return val(t)


def chunks(folder, x0, z0, x1, z1):
    """逐个区块读出 NBT：(区块 x, 区块 z, 根标签)"""
    files = {}
    for cx in range(x0 >> 4, (x1 >> 4) + 1):
        for cz in range(z0 >> 4, (z1 >> 4) + 1):
            f = folder / f"r.{cx >> 5}.{cz >> 5}.mca"
            if f not in files:
                files[f] = f.read_bytes() if f.exists() else b""
            b = files[f]
            if not b:
                continue
            i = 4 * ((cx & 31) + (cz & 31) * 32)
            at = int.from_bytes(b[i:i + 3], "big") * 4096
            if not at:
                continue
            n, how = struct.unpack(">iB", b[at:at + 5])
            yield cx, cz, nbt(_unpack(folder / f"c.{cx}.{cz}.mcc", how, b[at + 5:at + 4 + n], f"区块 x {cx * 16}..{cx * 16 + 15}、z {cz * 16}..{cz * 16 + 15}"))


def _unpack(big, how, raw, name):
    """解开一个区块。压缩以后还超过一兆的，游戏另存成 big 那个文件，region 里只留个空壳，压缩号加 128：细件的记号和放出来的细件挤在一起时就有"""
    if how & 128:
        if not big.exists():
            raise SystemExit(f"存档里缺了一个文件：{big}\n{name} 的东西都在里头，没有它就读不出那一块")
        raw = big.read_bytes()
    if how & 127 not in PACKED:
        raise SystemExit(f"{name} 读不出来：存档是用别的办法压缩的（{how & 127} 号，多半是 server.properties 里写了 region-file-compression=lz4）。\n"
                         "请把那一行改成 region-file-compression=deflate，在开服务器的那句命令末尾加上 --recreateRegionFiles 开一次，它会把存档重写一遍")
    return PACKED[how & 127](raw)


def read(world, x0, y0, z0, x1, y1, z1, more=None):
    """存档目录 → (格子数组, 状态表, 读到了没有)。more 给一个空表，就把范围里箱子、告示牌这类带东西的方块（block entity）也收进去"""
    pal, idx = ["air"], {"air": 0}
    g = np.zeros((x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1), np.uint16)
    seen = np.zeros((x1 - x0 + 1, z1 - z0 + 1), bool)
    for cx, cz, c in chunks(Path(world) / "region", x0, z0, x1, z1):
        ax, bx, az, bz = max(cx * 16, x0), min(cx * 16 + 15, x1), max(cz * 16, z0), min(cz * 16 + 15, z1)
        seen[ax - x0:bx - x0 + 1, az - z0:bz - z0 + 1] = True
        if more is not None:
            more += [b for b in c.get("block_entities", []) if ax <= b["x"] <= bx and y0 <= b["y"] <= y1 and az <= b["z"] <= bz]
        for sec in c.get("sections", []):
            sy = sec["Y"] * 16
            if sy > y1 or sy + 15 < y0 or "block_states" not in sec:
                continue
            bs = sec["block_states"]
            ids = []
            for p in bs["palette"]:
                props = p.get("Properties", {})
                name = p["Name"].removeprefix("minecraft:")
                s = S.join(name, props) if props else name
                if s not in idx:
                    idx[s] = len(pal)
                    pal.append(s)
                ids.append(idx[s])
            if "data" in bs:
                bits = max(4, (len(ids) - 1).bit_length())
                per = 64 // bits
                v = np.asarray(bs["data"], ">u8").astype(np.uint64)
                k = np.arange(4096)
                raw = (v[k // per] >> (np.uint64(bits) * (k % per).astype(np.uint64))) & np.uint64((1 << bits) - 1)
                cells = np.array(ids, np.uint16)[raw.astype(int)]
            else:
                cells = np.full(4096, ids[0], np.uint16)
            cells = cells.reshape(16, 16, 16)                              # y, z, x
            ay, by = max(sy, y0), min(sy + 15, y1)
            g[ax - x0:bx - x0 + 1, ay - y0:by - y0 + 1, az - z0:bz - z0 + 1] = cells[ay - sy:by - sy + 1, az - cz * 16:bz - cz * 16 + 1, ax - cx * 16:bx - cx * 16 + 1].transpose(2, 0, 1)
    return g, pal, seen


def entities(world, x0, z0, x1, z1, kinds=("marker",), tag=None):
    """存档里落在这个范围内的实体：{种类: 个数}。细件自己看得见才现身，来来去去，不数它；数的是细件的记号。tag：只数贴着这个标签的，别人的记号不算"""
    out = dict.fromkeys(kinds, 0)
    for e in beings(world, x0, z0, x1, z1):
        k = e["id"].removeprefix("minecraft:")
        if k in out and (tag is None or tag in e.get("Tags", ())):
            out[k] += 1
    return out


def beings(world, x0, z0, x1, z1):
    """存档里落在这个范围内的实体，连骑着的一起，逐个给出 NBT"""
    for *_, c in chunks(Path(world) / "entities", x0, z0, x1, z1):
        todo = list(c.get("Entities", []))
        while todo:
            e = todo.pop()
            todo += e.get("Passengers", [])
            if x0 <= e["Pos"][0] < x1 + 1 and z0 <= e["Pos"][2] < z1 + 1:
                yield e


def biomes(world, x0, y0, z0, x1, y1, z1):
    """范围里每四格一小块是什么群系：{名字: 块数}"""
    out = {}
    for cx, cz, c in chunks(Path(world) / "region", x0, z0, x1, z1):
        for sec in c.get("sections", []):
            if "biomes" not in sec or sec["Y"] * 16 > y1 or sec["Y"] * 16 + 15 < y0:
                continue
            pal, data = sec["biomes"]["palette"], sec["biomes"].get("data")
            for i in range(64):
                y, z, x = sec["Y"] * 16 + i // 16 * 4, cz * 16 + i // 4 % 4 * 4, cx * 16 + i % 4 * 4
                if x0 <= x + 3 and x <= x1 and y0 <= y + 3 and y <= y1 and z0 <= z + 3 and z <= z1:
                    bits = (len(pal) - 1).bit_length()
                    k = pal[int(data[i // (64 // bits)]) >> bits * (i % (64 // bits)) & (1 << bits) - 1] if data is not None else pal[0]
                    out[k] = out.get(k, 0) + 1
    return out


def level(world):
    """level.dat 里的 Data：版本、出生点、这个世界是怎么生成的"""
    return nbt(gzip.decompress((Path(world) / "level.dat").read_bytes()))["Data"]


def storage(world, space="peony"):
    """命令存下的数据（/data … storage）：{名字: 内容}，没有就是空的"""
    f = Path(world) / "data" / f"command_storage_{space}.dat"
    return nbt(gzip.decompress(f.read_bytes()))["data"]["contents"] if f.exists() else {}


IGNORE = {"distance"}                                                       # 树叶到原木的距离由游戏自己算


def compare(w, world):
    """内存里的园子与存档逐格对照 → (总格数, 不同的格子 [(x, y, z, 应该是, 实际是)], 没读到的列数)"""
    g, pal, seen = read(world, *w.o, *w.end)

    def norm(s):
        n, p = S.parse(S.canon(s))
        return n, tuple(sorted((k, v) for k, v in p.items() if k not in IGNORE))
    ids = {}
    a = np.array([ids.setdefault(norm(s), len(ids)) for s in w.pal])[w.g]
    b = np.array([ids.setdefault(norm(s), len(ids)) for s in pal])[g]
    bad = [(int(i) + w.o[0], int(j) + w.o[1], int(k) + w.o[2], w.pal[w.g[i, j, k]], pal[g[i, j, k]]) for i, j, k in np.argwhere(a != b)]
    return a.size, bad, int((~seen).sum())
