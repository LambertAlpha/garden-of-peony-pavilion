"""内存里的园子：先在这里建完、查完、看完，再一次性送进 Minecraft。

每一格除了方块状态，还记着「谁放的」。权限由此而来：
  地形、水   可以互相覆盖，永远先铺
  建筑       可以压在地形和水上；压到别的建筑会记一笔冲突，验收时必须清零
  花木山石   只能放进空气里，碰到建筑或预留净空就自动让开
旧版的 288 处「柳树穿屋顶、驳岸啃台基」就是因为没有这一层。

坐标与游戏一致：x 向东，y 向上，z 向南。
"""

from collections import Counter, defaultdict
from contextlib import contextmanager

import numpy as np

from core import states as S

AIR = 0
GROUND, WATER, BUILD, SOFT = "地形", "水", "建筑", "花木"


def spot(p):
    """一个地点写进命令里的样子。x、z 一定要带小数点：写成整数，游戏会自己往东、往南挪半格（y 不挪）"""
    return " ".join(f"{v:.3f}" for v in p)


def level(x, z):
    """没铺坡皮的地方：坡面就是方块的顶，一点也不高出来"""
    return 0.


class Later(list):
    """押后的活。记着是哪个部件派下来的，做的时候还算在它名下"""

    def __init__(self, w):
        super().__init__()
        self.w = w

    def append(self, job):
        super().append((self.w.cur, job))

    def __iadd__(self, jobs):
        for j in jobs:
            self.append(j)
        return self


class World:
    def __init__(self, x0, y0, z0, x1, y1, z1):
        self.o = (x0, y0, z0)
        self.end = (x1, y1, z1)
        shape = (x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1)
        self.g = np.zeros(shape, np.uint16)
        self.own = np.zeros(shape, np.uint16)
        self.clear_by = np.zeros(shape, np.uint16)  # 预留净空：由哪个部件要求保持空着
        self.pal = ["air"]
        self._idx = {"air": 0}
        self.parts = ["—"]
        self.kind = [GROUND]
        self._part_idx = {"—": 0}
        self.cur = 0
        self.joins = set()          # 当前部件允许咬合的其他部件
        self.polite = False         # 当前部件遇到别的建筑就让开（廊子接进房檐时用）
        self.clashes = defaultdict(list)   # (后来者, 原主) -> [(x,y,z,旧,新)]
        self.blocked = defaultdict(list)   # (后来者, 要求净空者) -> [(x,y,z)]
        self.skipped = Counter()    # 花木主动让开的次数
        self.displays = []          # 方块展示实体：圆门框、窗棂等不受方格限制的细件
        self.lop = set()            # 要给支起的窗扇之类让开的格子：树的细件伸进来就剪掉（garden.prune）
        self.afar = []              # 其中柳丝、碎叶远看的替身，见 kit/afar.py
        self.dear = {}              # 戏里的正主：{部件名: 排队时一件顶几件}，一处要的细件太多，先放它们（core/mount.py）
        self.beasts = []                                # 池里的鱼：[(种类, (x, y, z), 附加数据)]
        self.later = Later(self)    # 各处都建完才做的活：瓦垄要等屋顶掏完洞、做完旧再铺
        self.caps = {}              # 哪些墙头要做瓦帽：(x, z, 墙是否南北走) → (墙顶高度, 旧到几成)
        self.sown = set()           # 花木种上过哪几样：(部件, 方块名)；skipped 也照这一对记
        self.rise = level           # 坡皮比底下的方块高多少，铺完山坡才有数（landscape/knolls.py）
        self.kerb = {}              # 花台靠山一面压着条石的土格子：(x, z) → 朝哪几面（kit/things.terrace）
        self.finished = False

    # ───────── 部件 ─────────
    @contextmanager
    def part(self, name, kind=BUILD, joins=(), polite=False):
        """接下来放的方块都算在 name 名下。polite=True：碰到已有的别的建筑就让开，不覆盖"""
        if name not in self._part_idx:
            self._part_idx[name] = len(self.parts)
            self.parts.append(name)
            self.kind.append(kind)
        prev = (self.cur, self.joins, self.polite)
        self.cur, self.joins, self.polite = self._part_idx[name], set(joins), polite
        try:
            yield self
        finally:
            self.cur, self.joins, self.polite = prev

    # ───────── 读 ─────────
    def at_idx(self, x, y, z):
        return x - self.o[0], y - self.o[1], z - self.o[2]

    def inside(self, x, y, z):
        return all(self.o[i] <= v <= self.end[i] for i, v in enumerate((x, y, z)))

    def get(self, x, y, z):
        return self.pal[self.g[self.at_idx(x, y, z)]] if self.inside(x, y, z) else "air"

    def name(self, x, y, z):
        return S.name_of(self.get(x, y, z))

    def is_air(self, x, y, z):
        return self.inside(x, y, z) and self.g[self.at_idx(x, y, z)] == AIR

    def top(self, x, z, y_from=None, y_to=None):
        """这一列最高的非空气方块的 y；没有则返回 None"""
        i, _, k = self.at_idx(x, self.o[1], z)
        a = 0 if y_to is None else y_to - self.o[1]
        b = self.g.shape[1] if y_from is None else y_from - self.o[1] + 1
        col = np.nonzero(self.g[i, a:b, k])[0]
        return None if len(col) == 0 else int(col[-1]) + a + self.o[1]

    # ───────── 写 ─────────
    def pid(self, state):
        state = S.canon(state)
        if state not in self._idx:
            self._idx[state] = len(self.pal)
            self.pal.append(state)
        return self._idx[state]

    def set(self, x, y, z, state):
        """写一格；规则与 box 相同，只是不走数组"""
        i, j, k = x - self.o[0], y - self.o[1], z - self.o[2]
        if not (0 <= i < self.g.shape[0] and 0 <= j < self.g.shape[1] and 0 <= k < self.g.shape[2]):
            return 0
        v, cur, kind = self.pid(state), self.cur, self.kind[self.cur]
        old, who, shut = int(self.g[i, j, k]), int(self.own[i, j, k]), int(self.clear_by[i, j, k])
        if kind == SOFT:
            if v == AIR:
                if who != cur:
                    return 0
                self.g[i, j, k] = self.own[i, j, k] = 0
                return 1
            what = self.parts[cur], S.name_of(self.pal[v])
            if old != AIR or shut not in (0, cur):
                self.skipped[what] += 1
                return 0
            self.sown.add(what)
        elif kind == BUILD:
            other = who != cur and old not in (AIR, v) and self.kind[who] == BUILD
            barred = v != AIR and shut not in (0, cur)
            if self.polite:
                if other or barred:
                    return 0
            else:
                if other and self.parts[who] not in self.joins:
                    self.clashes[(self.parts[cur], self.parts[who])].append((x, y, z, self.pal[old], self.pal[v]))
                if barred and self.parts[shut] not in self.joins:
                    self.blocked[(self.parts[cur], self.parts[shut])].append((x, y, z))
        self.g[i, j, k], self.own[i, j, k] = v, cur
        return 1

    def box(self, x1, y1, z1, x2, y2, z2, state):
        """填满一个长方体；返回实际写入的格数"""
        lo = [max(min(a, b), self.o[i]) for i, (a, b) in enumerate(((x1, x2), (y1, y2), (z1, z2)))]
        hi = [min(max(a, b), self.end[i]) for i, (a, b) in enumerate(((x1, x2), (y1, y2), (z1, z2)))]
        if any(a > b for a, b in zip(lo, hi)):
            return 0
        sl = tuple(slice(a - self.o[i], b - self.o[i] + 1) for i, (a, b) in enumerate(zip(lo, hi)))
        return self._write(sl, lo, self.pid(state))

    def _write(self, sl, lo, v):
        kind = self.kind[self.cur]
        g, own, clr = self.g[sl], self.own[sl], self.clear_by[sl]
        if kind == SOFT:
            ok = (g == AIR) & ((clr == 0) | (clr == self.cur))
            n = int(ok.sum())
            if v != AIR:
                what = self.parts[self.cur], S.name_of(self.pal[v])
                self.skipped[what] += int(ok.size - n)
                if n:
                    self.sown.add(what)
                g[ok], own[ok] = v, self.cur
                return n
            mine = own == self.cur  # 花木只能清掉自己
            g[mine], own[mine] = AIR, 0
            return int(mine.sum())
        if kind == BUILD:
            kinds = np.array([k == BUILD for k in self.kind])
            other = kinds[own] & (own != self.cur) & (g != AIR) & (g != v)
            if self.polite:
                ok = ~other & ((clr == 0) | (clr == self.cur) | (v == AIR))
                g[ok], own[ok] = v, self.cur
                return int(ok.sum())
            if other.any():
                for i, j, k in zip(*np.nonzero(other)):
                    host = self.parts[own[i, j, k]]
                    if host not in self.joins:
                        self.clashes[(self.parts[self.cur], host)].append(
                            (lo[0] + int(i), lo[1] + int(j), lo[2] + int(k), self.pal[g[i, j, k]], self.pal[v]))
            if v != AIR:
                shut = (clr != 0) & (clr != self.cur)
                if shut.any():
                    for i, j, k in zip(*np.nonzero(shut)):
                        host = self.parts[clr[i, j, k]]
                        if host not in self.joins:
                            self.blocked[(self.parts[self.cur], host)].append(
                                (lo[0] + int(i), lo[1] + int(j), lo[2] + int(k)))
        g[...] = v
        own[...] = self.cur
        return g.size

    def soil(self, x, y, z, state):
        """花木换土：只允许替换地形，不碰建筑"""
        if not self.inside(x, y, z):
            return False
        i = self.at_idx(x, y, z)
        if self.kind[self.own[i]] in (GROUND,) and self.g[i] != AIR:
            self.g[i] = self.pid(state)
            return True
        return False

    def repaint(self, x, y, z, state):
        """旧化：只换料，不换主人，也不算冲突；空气与花木不动"""
        if not self.inside(x, y, z):
            return False
        i = self.at_idx(x, y, z)
        if self.g[i] == AIR or self.kind[self.own[i]] == SOFT:
            return False
        self.g[i] = self.pid(state)
        return True

    def keep_clear(self, x1, y1, z1, x2, y2, z2):
        """预留净空：之后别的部件往这里放方块会被拦下（花木）或记账（建筑）"""
        lo = [max(min(a, b), self.o[i]) for i, (a, b) in enumerate(((x1, x2), (y1, y2), (z1, z2)))]
        hi = [min(max(a, b), self.end[i]) for i, (a, b) in enumerate(((x1, x2), (y1, y2), (z1, z2)))]
        if any(a > b for a, b in zip(lo, hi)):
            return
        sl = tuple(slice(a - self.o[i], b - self.o[i] + 1) for i, (a, b) in enumerate(zip(lo, hi)))
        c = self.clear_by[sl]
        c[c == 0] = self.cur

    def tall(self, x, y, z, plant):
        """双格高的花草要两半都放，只放下半截就没有花头"""
        if not (self.is_air(x, y, z) and self.is_air(x, y + 1, z)):
            return False
        if self.clear_by[self.at_idx(x, y + 1, z)] not in (0, self.cur):
            return False
        return bool(self.set(x, y, z, f"{plant}[half=lower]") and self.set(x, y + 1, z, f"{plant}[half=upper]"))

    def barren(self):
        """花木碰到不空的格子会静静让开；某一样要是一格也没种上，多半是位置算错了。返回 [(部件, 方块名, 让了几格)]"""
        return [(*what, n) for what, n in self.skipped.items() if n and what not in self.sown]

    # ───────── 收尾 ─────────
    def finish(self):
        """按原版规则算出楼梯转角、栅栏与墙的连接，并把被盖住的草方块换成泥土"""
        self.finished = True
        names = [S.name_of(p) for p in self.pal]
        full = np.array([S.is_full(p) and not S.has_tag(S.name_of(p), "leaves") for p in self.pal])
        grass = self._idx.get("grass_block[snowy=false]")
        if grass:
            dead = (self.g[:, :-1] == grass) & full[self.g[:, 1:]]
            self.g[:, :-1][dead] = self.pid("dirt")

        def run(pred, top_down=False):
            want = np.array([pred(n) for n in names] + [pred(S.name_of(p)) for p in self.pal[len(names):]])
            cells = np.argwhere(want[self.g])
            if top_down:
                cells = cells[np.argsort(-cells[:, 1], kind="stable")]
            for i, j, k in cells:
                self._join(int(i), int(j), int(k))

        run(lambda n: S.has_tag(n, "stairs"))
        run(lambda n: S.has_tag(n, "fence_gates"))
        run(lambda n: S.has_tag(n, "fences") or S._is_pane(n))
        run(lambda n: S.has_tag(n, "walls"), top_down=True)
        run(lambda n: S.has_tag(n, "fences") or S._is_pane(n))
        for i, s in enumerate(list(self.pal)):                         # 蘑菇柄（返潮的墙根）：相贴的两面没有皮
            if S.name_of(s) == "mushroom_stem":
                at = self.g == i
                for a, b, c in np.argwhere(at):
                    near = {d: self.pal[self.g[a + dx, b + dy, c + dz]] for d, (dx, dy, dz) in S.SIX.items()
                            if 0 <= a + dx < self.g.shape[0] and 0 <= b + dy < self.g.shape[1] and 0 <= c + dz < self.g.shape[2]}
                    self.g[a, b, c] = self.pid(S.join("mushroom_stem", {d: str(S.name_of(near.get(d, "air")) != "mushroom_stem").lower() for d in S.SIX}))
        while self._soak():
            pass
        return self

    def _soak(self):
        """水边的半砖、楼梯会自己进水，进了水又成水源，要反复到没有变化为止。返回这一遍泡了几格"""
        src = np.array([S.is_source(p) for p in self.pal])[self.g]
        dry = np.array([S.props_of(p).get("waterlogged") == "false" for p in self.pal])[self.g]
        near = np.zeros(self.g.shape, np.uint8)
        near[1:] += src[:-1]
        near[:-1] += src[1:]
        near[..., 1:] += src[..., :-1]
        near[..., :-1] += src[..., 1:]
        X, _, Z = self.g.shape
        wet = []
        for i, j, k in np.argwhere(dry & (near >= 2)):
            at = {d: self.pal[self.g[i + dx, j, k + dz]] for d, (dx, dz) in S.DIRS.items() if 0 <= i + dx < X and 0 <= k + dz < Z}
            if j and S.soaks(self.pal[self.g[i, j, k]], at, self.pal[self.g[i, j - 1, k]]):
                wet.append((i, j, k))
        for q in wet:
            self.g[q] = self.pid(S.with_props(self.pal[self.g[q]], waterlogged="true"))
        return len(wet)

    def _join(self, i, j, k):
        g, pal = self.g, self.pal
        X, Y, Z = g.shape
        nb = lambda a, b, c: pal[g[a, b, c]] if 0 <= a < X and 0 <= b < Y and 0 <= c < Z else "air"
        old = pal[g[i, j, k]]
        new = S.joined(old, nb(i, j, k - 1), nb(i + 1, j, k), nb(i, j, k + 1), nb(i - 1, j, k), nb(i, j + 1, k))
        if new != old:
            if new not in self._idx:
                self._idx[new] = len(pal)
                pal.append(new)
            g[i, j, k] = self._idx[new]


class Frame:
    """局部坐标系：原点在建筑平面中心，正面朝 +z；y=0 是室内地面那一层方块，人站在 y=1。

    facing 决定正面朝向世界的哪个方向，方块状态随之旋转。构件库只写「朝南」的版本就够了。
    """

    def __init__(self, w: World, cx, y, cz, facing="south", mirror=False):
        self.w, self.cx, self.y, self.cz = w, cx, y, cz
        self.turn = (S.RING.index(facing) - S.RING.index("south")) % 4
        self.facing = facing
        self.mirror = mirror

    def xyz(self, x, y, z):
        if self.mirror:
            x = -x
        for _ in range(self.turn):
            x, z = -z, x
        return self.cx + x, self.y + y, self.cz + z

    def pt(self, x, y, z):
        """连续坐标（格 i 占 [i, i+1)）→ 世界连续坐标；细件用"""
        x, z = x - .5, z - .5
        if self.mirror:
            x = -x
        for _ in range(self.turn):
            x, z = -z, x
        return self.cx + x + .5, self.y + y, self.cz + z + .5

    def state(self, s):
        s = S.canon(s)
        if self.mirror:
            s = _mirror(s)
        return S.rotate(s, self.turn)

    def set(self, x, y, z, s):
        return self.w.set(*self.xyz(x, y, z), self.state(s))

    def box(self, x1, y1, z1, x2, y2, z2, s):
        return self.w.box(*self.xyz(x1, y1, z1), *self.xyz(x2, y2, z2), self.state(s))

    def get(self, x, y, z):
        return self.w.get(*self.xyz(x, y, z))

    def is_air(self, x, y, z):
        return self.w.is_air(*self.xyz(x, y, z))

    def keep_clear(self, x1, y1, z1, x2, y2, z2):
        self.w.keep_clear(*self.xyz(x1, y1, z1), *self.xyz(x2, y2, z2))

    def side(self, d):
        """局部方向 → 世界方向"""
        if self.mirror and d in ("east", "west"):
            d = S.OPP[d]
        return S.RING[(S.RING.index(d) + self.turn) % 4] if d in S.RING else d


def _mirror(s):
    """左右镜像（x → −x）"""
    name, p = S.parse(s)
    q = dict(p)
    if p.get("facing") in ("east", "west"):
        q["facing"] = S.OPP[p["facing"]]
    if "east" in p and "west" in p:
        q["east"], q["west"] = p["west"], p["east"]
    if "hinge" in p:
        q["hinge"] = "left" if p["hinge"] == "right" else "right"
    if "rotation" in p:
        q["rotation"] = str((16 - int(p["rotation"])) % 16)
    if "shape" in p and p["shape"].endswith(("_left", "_right")):
        a, b = p["shape"].rsplit("_", 1)
        q["shape"] = f"{a}_{'left' if b == 'right' else 'right'}"
    return S.join(name, q)
