"""地形与水：先有山水，后有亭台。

地面高度是一张整数图 G[x,z]（地面方块的 y）；水面比岸低一格，岸边叠石才露得出来。
水岸由控制点连成闭合曲线，再加一点噪声：弯处有湾，凸处成矶，不出现直线和直角。
"""

import math

import numpy as np

from config import site_plan
from core.noise import grid
from core.rand import pick, share
from core.rand import rng as rand
from core.world import GROUND, WATER
from kit.path import spline

BASE, SURFACE = site_plan.GRASS, site_plan.WATER       # 平地的地面方块、最高一层水
BEACH = 3                                              # 水边留几格平地，山从后头起


def closed(pts, step=.35):
    """过控制点的闭合平滑曲线"""
    P = [np.array(p, float) for p in pts]
    n, out = len(P), []
    for i in range(n):
        a, b, c, d = P[(i - 1) % n], P[i], P[(i + 1) % n], P[(i + 2) % n]
        m = max(3, int(np.linalg.norm(c - b) / step))
        out += [spline(a, b, c, d, k / m) for k in range(m)]
    return np.array(out)


def fill(poly, x0, z0, shape):
    """闭合折线围住的格子（取格心判断）"""
    X, Z = np.meshgrid(np.arange(shape[0]) + x0, np.arange(shape[1]) + z0, indexing="ij")
    inside = np.zeros(shape, bool)
    a = poly
    b = np.roll(poly, -1, axis=0)
    for (x1, z1), (x2, z2) in zip(a, b):
        if z1 == z2:
            continue
        hit = ((z1 > Z) != (z2 > Z)) & (X < (x2 - x1) * (Z - z1) / (z2 - z1) + x1)
        inside ^= hit
    return inside


def noise(seed, shape, cell):
    """平滑噪声 -1..1"""
    return grid(rand("地噪", seed, cell), shape, cell, -1)


class Course:
    """一条溪：中线，和处处不同的宽。off 给出一点离水边多远，水里为负；near 连那一处的半宽一起给"""

    def __init__(self, line):
        self.line = np.array(line, float)                 # [(x, z, 半宽)]，格心为整数
        self.cells = set()

    def near(self, X, Z):
        X, Z = np.asarray(X, float) - .5, np.asarray(Z, float) - .5
        out, wide = np.full(X.shape, 99.), np.zeros(X.shape)
        for x, z, r in self.line:
            d = np.hypot(X - x, Z - z) - r
            wide = np.where(d < out, r, wide)
            out = np.minimum(out, d)
        return out, wide

    def off(self, X, Z):
        return self.near(X, Z)[0]


class Land:
    """整座园子的地面图与水面图"""

    def __init__(self, x0, z0, x1, z1):
        self.o, self.shape = (x0, z0), (x1 - x0 + 1, z1 - z0 + 1)
        self.h = np.zeros(self.shape, float)          # 比平地高多少格（未取整）
        self.water = np.zeros(self.shape, bool)
        self.level = {}                               # (x,z) → 强制的地面高（台基、平台）
        self.low = np.zeros(self.shape, bool)         # 水边的滩：地面降到与水面平
        self.half = np.zeros(self.shape, bool)        # 坡腰：低半格，搁半砖
        self.soak = np.zeros(self.shape, bool)        # 滩上一角斜进水里的那些格子
        self.brook = {}                               # 曲水上段：水面与草地平 {(x,z): 第几格}
        self.rim = set()                              # 曲水上段的浅边：岸线从格子当中穿过，搁一块浸水的半砖
        self.sill = set()                             # 上段与下段之间的石坎
        self.spring = None                            # 上段的准确岸线
        self.courses = []                             # 溪的准确岸线，岸坡照它走
        self.slope = None                             # 岸的高程图（landscape/bank.py）
        self.X, self.Z = np.meshgrid(np.arange(self.shape[0]) + x0, np.arange(self.shape[1]) + z0, indexing="ij")
        self._g = None

    def hill(self, cx, cz, rx, rz, top, power=1.6, rough=.5, seed=0, turn=0):
        """一座土山：椭圆形，坡脚缓、山腰陡；多座相叠成脉"""
        a = math.radians(turn)
        u = (self.X - cx) * math.cos(a) + (self.Z - cz) * math.sin(a)
        v = -(self.X - cx) * math.sin(a) + (self.Z - cz) * math.cos(a)
        d = np.sqrt((u / rx) ** 2 + (v / rz) ** 2) + noise(("山", seed), self.shape, 6) * .12 * rough
        t = np.clip(1 - d, 0, 1)
        self.h = np.maximum(self.h, top * (1 - (1 - np.minimum(t * 1.35, 1)) ** power) * (t > 0))
        self._g = None

    def flat(self, cells, up):
        """一块平地（建筑基址、平台），直接规定高度"""
        for c in cells:
            self.level[c] = up
        self._g = None

    def lake(self, pts, rough=1.0, seed=0):
        """湖：控制点围成的水面"""
        poly = closed(pts)
        wob = noise(("岸", seed), self.shape, 4) * rough
        c = poly.mean(axis=0)
        m = fill(poly, *self.o, self.shape)
        if rough:                                    # 用距离场让岸线起伏
            d = _signed(m)
            m = d + wob * 1.3 > 0
        self.water |= m
        self._g = None
        return m, c

    def island(self, pts, rough=.6, seed=0):
        m = fill(closed(pts), *self.o, self.shape)
        d = _signed(m) + noise(("岛", seed), self.shape, 3) * rough
        self.water &= ~(d > 0)
        self._g = None

    def stream(self, pts, width=1.6):
        """溪：沿曲线挖一条水道；width 可以是数或 f(t)，t 从 0 到 1"""
        from kit.path import curve
        line = curve(pts, .3)
        cells = set()
        run = Course([(*p[:2], (width(i / max(len(line) - 1, 1)) if callable(width) else p[2] if len(p) > 2 else width) / 2 + .15) for i, p in enumerate(line)])
        self.courses.append(run)
        for i, p in enumerate(line):
            r = run.line[i, 2]
            k = math.ceil(r)
            for a in range(-k, k + 1):
                for b in range(-k, k + 1):
                    x, z = round(p[0]) + a, round(p[1]) + b
                    if math.hypot(x - p[0], z - p[1]) <= r:
                        cells.add((x, z))
        for x, z in cells:
            i, j = x - self.o[0], z - self.o[1]
            if 0 <= i < self.shape[0] and 0 <= j < self.shape[1]:
                self.water[i, j] = True
                run.cells.add((x, z))
        self._g = None
        return cells

    def rill(self, pts, pools=()):
        """曲水上段：水面与草地平，宽窄由控制点定 [(x, z, 宽)]；pools 是几处圆潭 [(x, z, r)]。

        岸线从格子当中穿过的地方搁浸水的半砖（rim），水浅半格，苔皮盖住它露在线外的那一角，岸才不是锯齿
        """
        from kit.path import curve
        line = [np.array(p, float) for p in curve(pts, .25)]
        run = Course([(x, z, w / 2) for x, z, w in line] + [tuple(p) for p in pools])
        self.spring = run
        lo, hi = run.line[:, :2].min(0) - 4, run.line[:, :2].max(0) + 4
        q = (np.arange(5) + .5) / 5
        for x in range(math.floor(lo[0]), math.ceil(hi[0]) + 1):
            for z in range(math.floor(lo[1]), math.ceil(hi[1]) + 1):
                share = float((run.off(*np.meshgrid(x + q, z + q)) < 0).mean())
                if share < .10 or self.wet(x, z):
                    continue
                self.brook[(x, z)] = int(np.argmin([math.hypot(x - p[0], z - p[1]) for p in line]))
                if share < .78:
                    self.rim.add((x, z))
        for c in [c for c in self.brook if any(self.wet(c[0] + a, c[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1))]:      # 与下段之间隔着一道石坎
            del self.brook[c]
            self.rim.discard(c)
            self.sill.add(c)
        return line

    def pit(self, x, z):
        """潭心：四面都还是深水的那几格，再深一格"""
        return all((x + a, z + b) in self.brook and (x + a, z + b) not in self.rim for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))

    def banks(self, hard=(), loose=None):
        """自然岸：照岸坡的高程（bank.Slope）降成半格一级的台阶，人顺着坡下到水边。hard 是不许降的格子（台基、路、桥头）；
        loose {格子: 小格} 是其中只被路面盖住一部分的，坡从路沿起"""
        m = self.water
        p = np.pad(m, 1)
        near = (p[2:, 1:-1] | p[:-2, 1:-1] | p[1:-1, 2:] | p[1:-1, :-2]) & ~m
        from landscape.bank import Slope
        self.low[:], self.half[:], self._g = False, False, None
        beside = {(x + a, z + b) for x, z in self.brook for a in (-1, 0, 1) for b in (-1, 0, 1)}      # 上段的水靠四周的实土兜着
        self.slope = Slope(self, {*hard, *beside}, {c: m for c, m in (loose or {}).items() if c not in beside})
        self.low[self.slope.cut], self.half[self.slope.cut], self.soak[self.slope.cut], self._g = self.slope.low, self.slope.half, self.slope.soak, None
        return near

    def wets(self, cells):
        """这些格子必须是水"""
        for x, z in cells:
            self.water[x - self.o[0], z - self.o[1]] = True
        self._g = None

    def dry(self, cells):
        """这些格子必须是陆地（台基、桥头）"""
        for x, z in cells:
            i, j = x - self.o[0], z - self.o[1]
            if 0 <= i < self.shape[0] and 0 <= j < self.shape[1]:
                self.water[i, j] = False
        self._g = None

    def verge(self, roads):
        """路沿不立土坎：紧挨着路、比路高一格的土放到和路一样平，坎退后一格，坡才有地方从路边起；踏步两边照矮的一头放。
        路拐弯处斜着碰上的坎角也退，不然坡皮够不到它的棱，露出一个方角。规定了高度的（台基、平台）不动"""
        ring = set(roads)
        for around in (((0, 1), (0, -1), (1, 0), (-1, 0)), ((1, 1), (1, -1), (-1, 1), (-1, -1))):
            side, cut = {(x + a, z + b) for x, z in roads for a, b in around} - ring - set(self.level), {}
            for x, z in side:
                n = [v for a, b in around if (x + a, z + b) in roads and (v := self.ground(x + a, z + b)) is not None]
                if n and self.ground(x, z) == min(n) + 1:
                    cut[x, z] = min(n) - BASE
            self.level.update(cut)
            self._g, ring = None, ring | side

    def _solve(self):
        h = np.rint(self.h).astype(int)
        for (x, z), up in self.level.items():
            i, j = x - self.o[0], z - self.o[1]
            if 0 <= i < self.shape[0] and 0 <= j < self.shape[1]:
                h[i, j] = up
        h[self.water] = 0
        # 平台周围放坡：相邻高差不超过 1，免得台边成了悬崖；平台本身不动
        fixed = np.zeros(self.shape, bool)
        for (x, z) in self.level:
            i, j = x - self.o[0], z - self.o[1]
            if 0 <= i < self.shape[0] and 0 <= j < self.shape[1]:
                fixed[i, j] = True

        def round_(a):
            """四邻里最高的、最低的"""
            p = np.pad(a, 1, mode="edge")
            q = [p[2:, 1:-1], p[:-2, 1:-1], p[1:-1, 2:], p[1:-1, :-2]]
            return np.max(q, axis=0), np.min(q, axis=0)
        beach = (_dist(~self.water) <= BEACH) & ~fixed                    # 山脚的土紧贴着水，岸就立成一堵两米高的苔墙，顶上裁得笔直：水边先留几格平地
        most, least = np.where(fixed, h, np.where(beach, 0, 99)), np.where(fixed, h, -99)      # 照平台的高低，这一格最高、最低能到多少：山脚自己退开，台边垫土，都是一格一级
        for _ in range(14):
            most, least = np.minimum(most, round_(most)[1] + 1), np.maximum(least, round_(least)[0] - 1)
        h = np.where(fixed | self.water, h, np.maximum(np.minimum(h, most), least))
        for _ in range(14):
            hi, lo = round_(h)
            new = np.where(fixed | self.water, h, np.clip(h, hi - 1, np.maximum(lo + 1, hi - 1)))
            if (new == h).all():
                break
            h = new
        self._g = h + BASE
        self._g[self.low] = SURFACE

    @property
    def g(self):
        if self._g is None:
            self._solve()
        return self._g

    def ground(self, x, z):
        """地面方块的 y；水面返回 None"""
        i, j = x - self.o[0], z - self.o[1]
        if not (0 <= i < self.shape[0] and 0 <= j < self.shape[1]) or self.water[i, j] or (x, z) in self.brook:
            return None
        return int(self.g[i, j])

    def wet(self, x, z):
        i, j = x - self.o[0], z - self.o[1]
        return 0 <= i < self.shape[0] and 0 <= j < self.shape[1] and bool(self.water[i, j])

    def build(self, w, soil="dirt", top="grass_block"):
        """把地面图写进世界（逐层整片写，地形是第一个进场的，不必逐格查权限）"""
        depth = _dist(self.water)
        i0, k0 = self.o[0] - w.o[0], self.o[1] - w.o[2]
        si, sk = slice(i0, i0 + self.shape[0]), slice(k0, k0 + self.shape[1])
        land, g = ~self.water, self.g
        deep = self.water & (depth > 1.5)
        bed = w.pid("mud")                                # 水底一色的乌泥，水才显深；深浅、料色的分界露出来就是一格格的方块

        def layer(y, m, v):
            j = y - w.o[1]
            sl = w.g[si, j, sk]
            sl[m] = v[m] if isinstance(v, np.ndarray) else v
            w.own[si, j, sk][m] = w.cur

        with w.part("地形", GROUND):
            w.box(w.o[0], -64, w.o[2], w.end[0], -64, w.end[2], "bedrock")
            layer(-64, self.water, bed)
            layer(-63, self.water & ~deep, bed)
            for y in range(-63, int(g[land].max()) + 1):
                layer(y, land & (g > y), w.pid(soil))
                layer(y, land & (g == y), w.pid(top))
            layer(BASE, self.half, w.pid("mossy_cobblestone_slab[type=bottom]"))
            for x, z in self.brook:                       # 渠一格深，潭心再深一格；渠底是石子，潭底是泥
                pit = self.pit(x, z)
                w.set(x, BASE - 1 - pit, z, "mud" if pit else "mossy_cobblestone")
        with w.part("水", WATER):
            layer(SURFACE, self.water, w.pid("water"))
            layer(SURFACE - 1, deep, w.pid("water"))
            for x, z in self.brook:
                if (x, z) in self.rim:
                    w.set(x, BASE, z, "mossy_cobblestone_slab[type=bottom,waterlogged=true]")
                else:
                    w.box(x, BASE - self.pit(x, z), z, x, BASE, z, "water")
        with w.part("坡面", GROUND):
            skin(self, w)
        return self


def _dist(m):
    """到边界的近似距离（格）；m 内为正"""
    d = np.where(m, 1e6, 0.0)
    X, Z = d.shape
    for _ in range(2):
        for i in range(X):
            if i:
                d[i] = np.minimum(d[i], d[i - 1] + 1)
        for i in range(X - 2, -1, -1):
            d[i] = np.minimum(d[i], d[i + 1] + 1)
        for j in range(Z):
            if j:
                d[:, j] = np.minimum(d[:, j], d[:, j - 1] + 1)
        for j in range(Z - 2, -1, -1):
            d[:, j] = np.minimum(d[:, j], d[:, j + 1] + 1)
    return d


def _signed(m):
    return np.where(m, _dist(m) - .5, -(_dist(~m) - .5))


SOAKED = "barrier[waterlogged=true]"               # 看着是水、踩着是实地：坡脚斜进水里的那几格用它，泥块的方角才不会戳出坡外
WETROCK = (("tuff", .42), ("stone", .34), ("mossy_cobblestone", .14), ("cobbled_deepslate", .10))     # 水线以下：青黑


def shore(land, w, near, seed=0):
    """岸壁的料：砌岸、路边立着的一格换成石，坡底下垫泥与苔。坡皮（bank.skin）盖不严的缝里露出来的就是这些料，所以一色到底。

    near 是贴水第一圈（Land.banks 的返回值）
    """
    band = noise(("岸料", seed), land.shape, 2.6) + noise(("岸料细", seed), land.shape, 1.2) * .35
    rank = np.argsort(np.argsort(band.ravel())).reshape(band.shape) / band.size
    r = rand("驳岸", seed)

    def patch(i, j, mix):                              # 石料成片：相邻几格同一种料，不排成棋盘
        return share(min(max(rank[i, j] + r.uniform(-.04, .04), 0), .999), mix)
    at = lambda i, j: (int(i) + land.o[0], int(j) + land.o[1])
    for i, j in np.argwhere(near & ~land.low):         # 路边、台基边：露在水上的岸壁
        x, z = at(i, j)
        for y in (SURFACE - 1, SURFACE):
            w.soil(x, y, z, "mud" if land.half[i, j] else patch(i, j, WETROCK))
        if w.name(x, BASE, z) == "grass_block":
            w.soil(x, BASE, z, "moss_block")
    for i, j in np.argwhere(land.low):
        x, z = at(i, j)
        w.soil(x, SURFACE - 1, z, "mud")
        w.soil(x, SURFACE, z, SOAKED if land.soak[i, j] else "mud" if near[i, j] else "moss_block")
    p = np.pad(land.low | land.half, 1)                # 坡顶那一圈：露出来的侧面不许是褐泥
    back = (p[2:, 1:-1] | p[:-2, 1:-1] | p[1:-1, 2:] | p[1:-1, :-2]) & ~land.low & ~land.half & ~land.water
    for i, j in np.argwhere(back):
        x, z = at(i, j)
        g = land.ground(x, z)
        if g is not None and w.name(x, g, z) in ("grass_block", "dirt"):
            w.soil(x, g, z, "moss_block")
    for x, z in land.sill:                             # 曲水当中的石坎：面上是苔，水口底下是岩
        w.soil(x, BASE, z, "moss_block")
        w.soil(x, SURFACE, z, "tuff")


OUTCROP = (("mossy_cobblestone", .40), ("andesite", .32), ("tuff", .28))


def skin(land, w, seed=0):
    """坡面收拾：一级一级的土坎露着褐泥，换成苔。园外的山远看，石头一簇一簇地露；园里的坡另铺坡皮（knolls.py），底下一色是苔，缝里才不花"""
    r = rand("坡面", seed)
    h = np.where(land.water, SURFACE, land.g)
    p = np.pad(h, 1, mode="edge")
    low = np.minimum.reduce([p[2:, 1:-1], p[:-2, 1:-1], p[1:-1, 2:], p[1:-1, :-2]])
    rocky = noise(("露石", seed), land.shape, 4.5) + noise(("露石细", seed), land.shape, 1.6) * .4
    cut = np.quantile(rocky, .93)
    x0, z0, x1, z1 = site_plan.GARDEN
    for i, j in np.argwhere((h - low > 0) & ~land.water & ~land.low):
        x, z = int(i) + land.o[0], int(j) + land.o[1]
        out = not (x0 < x < x1 and z0 < z < z1)
        for y in range(int(low[i, j]) + 1, int(h[i, j]) + 1):
            if w.name(x, y, z) in ("grass_block", "dirt", "coarse_dirt"):
                w.soil(x, y, z, pick(r, OUTCROP) if out and rocky[i, j] > cut else "moss_block")
