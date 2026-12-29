"""园外：四面的青山、贴墙的山脚、大门外那片地。

「遍青山啼紅了杜鵑」（驚夢）：山只给园里望，不修路。墙头挡掉下面五格，园里人看见的是山腰往上，所以工夫花在四处：
  山形   一条条脊线定骨架（总平面里的 FAR_RIDGES）：主峰、次峰、鞍部，余脉伸向园子，夹出一道道沟；近墙是矮山，后面才是高脊，中间有谷
  坎沿   高低不照同心圈走，陡处两三格一跌露出岩壁；坎脚长灌木，一级一级的线就断了
  林子   成林的地方树冠相连，林缘疏，坡上空着一片一片给杜鹃；近处阔叶，脊上是松杉
  颜色   一片树一种绿，一面坡一片红，不撒芝麻
大门外没有原文根据，是补建：照府衙后墙外的样子，老树、踩白了的土路、野草。
"""

import math
from itertools import zip_longest

import numpy as np

from config import site_plan as P
from core import states as S
from core.rand import rng as rand
from core.rand import share
from core.world import SOFT
from kit import fine as F
from kit import plant as G
from kit import rock
from kit.path import curve
from landscape import terrain as T

GRASS = P.GRASS


# ─────────────────────────── 山形 ───────────────────────────
def heights(land):
    """园外每一格比平地高几格；园内是 0"""
    n = lambda key, cell: T.noise(("远山", key), land.shape, cell)
    X, Z = land.X.astype(float), land.Z.astype(float)
    U, V = X + 3.4 * n("东西", 12) + 1.4 * n("东西细", 5), Z + 3.4 * n("南北", 12) + 1.4 * n("南北细", 5)      # 坐标先揉一揉，脊线和山脚才不像圆规画的
    h = np.zeros(land.shape)
    for ridge in P.FAR_RIDGES:
        for x, z, top in curve(ridge, 1.2):
            q = np.minimum(np.hypot(U - x, V - z) / (1.22 * top + 4), 1)
            h = np.maximum(h, top * (.55 * (1 - q) + .225 * (1 + np.cos(math.pi * q))))
    h += (1.7 * n("起伏", 7.5) + 1.0 * n("起伏细", 3.4)) * np.clip(h / 7, 0, 1)
    x0, z0, x1, z1 = P.EXTENT
    wob, (cx, cz, rx, rz) = 1.1 * n("脚", 5), P.GATE_YARD
    for cap in ((apart(X, Z) - 3.2 + wob) * 1.0, np.minimum.reduce([X - x0, x1 - X, Z - z0, z1 - Z]) * 1.9,      # 墙外先空几格；到世界边上落回平地
                (off(X, Z, P.PATHS["来路"][0]) - 2.6 + wob) * .72, (off(X, Z, P.GATE_LANE) - 2.2 + wob) * .72,         # 来路从两座山当中下来；墙外的土路是平的
                (np.hypot((X - cx) / rx, (Z - cz) / rz) - 1) * 11):                                                   # 门外一片平地
        h = np.minimum(h, np.maximum(cap, 0))
    q = h / 3                                                                                                      # 岩壁：几处把缓坡收成三格一跌
    cliff = 3 * (np.floor(q) + np.clip((q - np.floor(q) - .5) * 3.2 + .5, 0, 1))
    h += (cliff - h) * np.clip((craggy(land) - .70) / .12, 0, 1)
    g = np.rint(h).astype(int)
    for _ in range(2):                                                                                             # 单独冒尖、单独陷下去的一格抹平
        near = _around(g)
        g = np.where((near < g).all(0), near.max(0), np.where((near > g).all(0), near.min(0), g))
    g[apart(X, Z) == 0] = 0
    return g


def apart(x, z):
    """离园墙多远；园内是 0"""
    x0, z0, x1, z1 = P.GARDEN
    return np.hypot(np.maximum(np.maximum(x0 - x, x - x1), 0), np.maximum(np.maximum(z0 - z, z - z1), 0))


def off(X, Z, pts):
    """离一条折线（修圆了的）多远"""
    return np.min([np.hypot(X - a, Z - b) for a, b in curve(pts, 1.)], axis=0)


def craggy(land):
    """多石的地方：0..1 的名次，越大越多石"""
    f = T.noise(("远山", "岩"), land.shape, 10) + .55 * T.noise(("远山", "岩细"), land.shape, 4)
    return np.argsort(np.argsort(f.ravel())).reshape(f.shape) / f.size


def _around(g):
    p = np.pad(g, 1, mode="edge")
    return np.stack([p[2:, 1:-1], p[:-2, 1:-1], p[1:-1, 2:], p[1:-1, :-2]])


def rise(land):
    """把园外的高低写进地面图。逐格定死，不走平台放坡那一套，陡的地方才陡得起来"""
    rest = T.Land(*land.o, land.o[0] + land.shape[0] - 1, land.o[1] + land.shape[1] - 1)      # 园里的坡顶着墙，墙脚外跟着高起来，不然墙根悬空
    rest.h = np.where((apart(land.X, land.Z) > 0) | (land.X == P.GARDEN[0]) | (land.X == P.GARDEN[2]) | (land.Z == P.GARDEN[1]) | (land.Z == P.GARDEN[3]), 0, land.h)
    h = np.maximum(heights(land), rest.g - GRASS)
    for i, j in np.argwhere(apart(land.X, land.Z) > 0):
        land.level[(int(i) + land.o[0], int(j) + land.o[1])] = int(h[i, j])
    land._g = None


# ─────────────────────────── 铺开 ───────────────────────────
class Slopes:
    """园外的地：每一格的高低、朝向，和还空着没有"""

    def __init__(self, g):
        self.w, self.land = g.w, g.land
        self.o = g.land.o
        self.g = g.land.g
        self.h = self.g - GRASS
        self.away = apart(g.land.X, g.land.Z)
        near = _around(self.g)
        self.drop, self.step = np.maximum(self.g - near.min(0), 0), np.maximum(near.max(0) - self.g, 0)      # 往下一跌几格；背后的坎高几格
        x0, z0, x1, z1 = P.EXTENT
        X, Z = g.land.X, g.land.Z
        self.out = (self.away > .5) & (X > x0) & (X < x1) & (Z > z0) & (Z < z1)
        self.road, self.lane = off(X, Z, P.PATHS["来路"][0]), off(X, Z, P.GATE_LANE)
        cx, cz, rx, rz = P.GATE_YARD
        self.yard = np.hypot((X - cx) / rx, (Z - cz) / rz)
        self.path = np.zeros(self.out.shape, bool)                                              # 园路自己铺，这里不动
        for a, b in g.routes["门前石路"] | g.routes["来路"]:
            self.path[a - self.o[0], b - self.o[1]] = True
        self.free = self.out & ~self.path
        self.crowns = []                                                                        # 每株树冠：(哪种叶, 占了哪些格子)

    def noise(self, key, cell):
        return T.noise(("远山", key), self.land.shape, cell)

    def cells(self, mask):
        return [(int(i), int(j)) for i, j in np.argwhere(mask)]

    def at(self, i, j):
        """格子 → 世界坐标，y 是地面上头那一格"""
        return i + self.o[0], int(self.g[i, j]) + 1, j + self.o[1]

    def bare(self, i, j):
        x, y, z = self.at(i, j)
        return self.w.name(x, y - 1, z) in G.SOILS and self.w.is_air(x, y, z)

    def tree(self, grow, r, i, j, *size, leaf):
        """种一株，记下树冠占了哪些格子：衬着天的那几株要照着修边（feather）"""
        self.crowns.append((leaf, grow(self.w, r, *self.at(i, j), *size, G.leaf(leaf))))


def build(g):
    s = Slopes(g)
    with g.w.part("园外青山", SOFT):
        turf(s)
        gate(s)
        red = azaleas(s)
        woods(s, red)
        scrub(s)
        ramps(s)
        feather(s)
    g.far_trees = s.trees                                                       # 验收要数：约四百株
    return s


ROCK = (("andesite", .36), ("stone", .30), ("tuff", .20), ("mossy_cobblestone", .14))


def turf(s):
    """坡皮：坎上是苔，岩壁是石，沟里露几片土"""
    w, r = s.w, rand("坡皮")
    crag, seam = craggy(s.land), s.noise("石料", 3.2) + .3 * s.noise("石料细", 1.3)
    rank = np.argsort(np.argsort(seam.ravel())).reshape(seam.shape) / seam.size
    rocky = s.out & ((s.drop >= 2) & (crag > .62) | (s.drop >= 1) & (crag > .93) & (s.h > 3))
    soil = s.noise("露土", 4.2)
    for i, j in s.cells(s.out):
        x, y, z = s.at(i, j)
        d = int(s.drop[i, j])
        if rocky[i, j]:
            m = share(rank[i, j], ROCK)
        elif d:
            m = "moss_block"
        elif soil[i, j] > .62 and s.h[i, j] > 0:
            m = "coarse_dirt" if r.random() < .6 else "rooted_dirt"
        else:
            continue
        for k in range(max(d, 1)):
            w.soil(x, y - 1 - k, z, m)
        if rocky[i, j] and r.random() < .30 and w.is_air(x, y, z):                      # 岩头不齐平：搁半块、斜一块
            t = "andesite" if m == "stone" else m
            w.set(x, y, z, f"{t}_slab[type=bottom]" if r.random() < .6 else f"{t}_stairs[facing={('north', 'east', 'south', 'west')[int(r.integers(4))]}]")
    s.free &= ~rocky


def azaleas(s):
    """杜鹃：「遍青山啼紅了杜鵑」。几面坡各红一片，心密边疏，片与片之间是青的"""
    w, r = s.w, rand("青山杜鹃")
    fray, red = s.noise("花边", 3.0), np.zeros(s.out.shape, bool)
    X, Z = s.land.X, s.land.Z
    for x, z, a, b, turn in P.AZALEA_SLOPES:
        t = math.radians(turn)
        u, v = (X - x) * math.cos(t) + (Z - z) * math.sin(t), -(X - x) * math.sin(t) + (Z - z) * math.cos(t)
        d = np.hypot(u / a, v / b) + .28 * fray
        for i, j in s.cells((d < 1.08) & s.free & (s.h > 1)):
            red[i, j] |= d[i, j] < .92
            if r.random() > min(.92, 1.7 * (1.08 - d[i, j])) or not s.bare(i, j):
                continue
            c, q = s.at(i, j), r.random()
            if d[i, j] > .86:
                w.set(*c, "pink_petals[flower_amount=4]" if q < .4 else "flowering_azalea" if q < .8 else "azalea")
            elif q < .60:
                w.tall(*c, "rose_bush")
            else:
                w.set(*c, G.leaf("flowering_azalea_leaves") if q < .84 else "flowering_azalea")
            s.free[i, j] = False
    return red


# ─────────────────────────── 林 ───────────────────────────
def _crown(w, r, x, y, z, R, H, leaf, lobes=4):
    """一顶树冠：底下收、腰上宽、顶上圆，四面鼓出几团小的；边上缺几格，远看是一团一团的，不是方桩顶着平板。y 是冠底，H 是冠高"""
    a0, k = r.uniform(0, 6.28), math.ceil(R + 1)
    balls = [(0., .46 * H, 0., R * .92, H * .54)]
    for i in range(lobes):
        a, t = a0 + 6.28 * i / lobes + r.uniform(-.5, .5), r.uniform(.25, .72)
        m = R * r.uniform(.44, .60)
        balls.append((math.cos(a) * R * .60, t * H, math.sin(a) * R * .60, m, m * r.uniform(.80, 1.05)))
    balls.append((r.uniform(-.3, .3) * R, .80 * H, r.uniform(-.3, .3) * R, R * .50, H * .24))
    out = []
    for b in range(-1, math.ceil(H) + 2):
        for a in range(-k, k + 1):
            for e in range(-k, k + 1):
                if min(((a - p) / m) ** 2 + ((b + .5 - q) / n) ** 2 + ((e - o) / m) ** 2 for p, q, o, m, n in balls) < 1.06 - .22 * r.random() and w.set(x + a, y + b, z + e, leaf):
                    out.append((x + a, y + b, z + e))
    return out


def broad(w, r, x, y, z, h, R, leaf, wood="oak_wood"):
    """远处的阔叶树：冠压得低，干只露一小截"""
    foot = max(round(h * r.uniform(.22, .34)), 1)
    w.box(x, y, z, x, y + foot + round((h - foot) * .55), z, wood)
    return _crown(w, r, x, y + foot, z, R, h - foot, leaf, lobes=4 if R > 2.3 else 3)


def pine(w, r, x, y, z, h, leaf, wood="spruce_wood"):
    """远处的松：干到半腰折一下，三四片平云往两边错开，越往上越小"""
    a, out = r.uniform(0, 6.28), []
    dx, dz, k = round(math.cos(a)), round(math.sin(a)), int(h * r.uniform(.40, .60))
    w.box(x, y, z, x, y + k, z, wood)
    w.box(x + dx, y + k, z + dz, x + dx, y + h - 1, z + dz, wood)
    for i, (t, R) in enumerate(((.50, 2.4), (.74, 2.3), (1.0, 1.7))):
        side = (-1) ** i * r.uniform(.4, 1.3)
        cx, cz, cy = x + dx * (t > .55) + math.cos(a) * side, z + dz * (t > .55) + math.sin(a) * side, y + round(h * t)
        for u in range(-4, 5):
            for v in range(-4, 5):
                d = math.hypot(round(cx) + u - cx, round(cz) + v - cz) + r.uniform(-.35, .25)
                out += [c for c, on in (((round(cx) + u, cy, round(cz) + v), d < R), ((round(cx) + u, cy + 1, round(cz) + v), d < R - 1.0)) if on and w.set(*c, leaf)]
    return out


def fir(w, r, x, y, z, h, leaf, wood="spruce_wood"):
    """杉：尖塔似的一层层"""
    w.box(x, y, z, x, y + h - 1, z, wood)
    out = []
    for k in range(2, h + 1):
        R = (h + 1 - k) * .30 + (.75 if (h - k) % 2 else .05)
        for u in range(-3, 4):
            for v in range(-3, 4):
                if math.hypot(u, v) < min(R, 2.7) + r.uniform(-.1, .1) and w.set(x + u, y + k, z + v, leaf):
                    out.append((x + u, y + k, z + v))
    return out


def woods(s, red):
    """林子：密处树冠连成一片，疏处三三两两，杜鹃坡上不长大树。近墙阔叶，往上松杉渐多"""
    r = rand("远林")
    dense, sort = s.noise("林", 13) + .45 * s.noise("林细", 5), s.noise("树种", 9) + .35 * s.noise("树种细", 4)
    share = np.argsort(np.argsort(dense.ravel())).reshape(dense.shape) / dense.size
    kind = np.argsort(np.argsort(sort.ravel())).reshape(sort.shape) / sort.size
    near_red, x0, z0, x1, z1 = _swell(red, 1), *P.EXTENT
    rim = np.minimum.reduce([s.land.X - x0, x1 - s.land.X, s.land.Z - z0, z1 - s.land.Z])
    ok = s.free & ~near_red & (s.away >= 4.5) & (s.road > 3.6) & (s.lane > 3.4) & (s.yard > 1.12) & (rim > 3)
    spots, trees = s.cells(ok), []
    for q in r.permutation(len(spots)):
        if len(trees) >= P.FAR_TREES:
            break
        i, j = spots[int(q)]
        v = share[i, j] - (.30 if rim[i, j] < 10 else 0)                                  # 背着园子的那面坡疏些
        gap = 3.6 if v > .62 else 5.8 if v > .42 else 10.5
        if trees and (np.hypot(*(np.array(trees) - (i, j)).T) < gap).any() or not s.bare(i, j):
            continue
        t = kind[i, j]
        tall, high = s.away[i, j], s.h[i, j]
        up = min(max((high - 6) / 12, 0), 1)                                             # 越高松杉越多
        c = r.random()
        if c < .10 + .52 * up:
            s.tree(pine, r, i, j, int(r.integers(6, 10)), leaf="spruce_leaves")
        elif c < .14 + .72 * up:
            s.tree(fir, r, i, j, int(r.integers(7, 11)), leaf="spruce_leaves")
        else:
            R = min(r.uniform(1.9, 3.1), max(tall - 2.2, 1.6))
            leaf = "oak_leaves" if t < .40 else "azalea_leaves" if t < .62 else "birch_leaves" if t < .80 else "dark_oak_leaves"
            s.tree(broad, r, i, j, R * 1.9 + r.uniform(1.6, 3.0), R, leaf=leaf)
        trees.append((i, j))
        s.free[i, j] = False
        if c < .14 + .72 * up and up > .3:
            trees += beside(s, r, ok, i, j, int(r.choice(3, p=(.25, .4, .35))))
    s.trees = trees + crest(s, r, ok)
    return s.trees


def beside(s, r, ok, i, j, n):
    """高处的松两三株一伙，一高一矮，树冠相搭；一株一株隔开站着，从园里望是插了一排旗"""
    new, a = [], r.uniform(0, 6.28)
    for _ in range(n):
        a += r.uniform(1.4, 2.6)
        u, v = i + round(math.cos(a) * r.uniform(1.6, 2.8)), j + round(math.sin(a) * r.uniform(1.6, 2.8))
        if 3 < u < ok.shape[0] - 3 and 3 < v < ok.shape[1] - 3 and ok[u, v] and s.free[u, v] and s.bare(u, v):
            s.tree(pine, r, u, v, int(r.integers(4, 7)), leaf="spruce_leaves")
            s.free[u, v] = False
            new.append((u, v))
    return new


def crest(s, r, ok, least=1.6, low=5):
    """补天际：站在几处要紧的地方绕一圈往外望，哪个方向上墙头跟前只剩一线天，就在那个方向的坡上补一株松；

    大门口往外望没有墙挡着，山不到 low 度高的方向望得见世界边上，补一株阔叶树，路从树后头绕过去
    """
    w, new = s.w, []
    height = lambda m, none: np.where(m.any(1), m.shape[1] - m[:, ::-1].argmax(1) + w.o[1], none)                       # 每一柱最高的面
    top = height((w.g > 0) & ~np.array([v.startswith(("barrier", "light")) for v in w.pal])[w.g], -99)
    wall = height((w.g > 0) & np.isin(w.own, [k for k, n in enumerate(w.parts) if n == "外墙"]), -99)
    for (x, y, z), gate in [(e, False) for e in P.FAR_EYES] + [(e, True) for e in P.GATE_EYES]:
        for a in np.radians(np.arange(-88, 90, 2.) if gate else np.arange(0, 360, 2.)):
            d = np.arange(2, 150, .5)
            i, j = np.floor(x - math.sin(a) * d).astype(int) - s.o[0], np.floor(z + math.cos(a) * d).astype(int) - s.o[1]
            m = (i >= 0) & (i < top.shape[0]) & (j >= 0) & (j < top.shape[1])
            i, j, d = i[m], j[m], d[m]
            hill, edge = np.degrees(np.arctan2(top[i, j] - y, d)), np.degrees(np.arctan2(wall[i, j] - y, d))
            m = s.away[i, j] > 1.5
            if not m.any() or hill[m].max() >= (low if gate else edge.max() + least):
                continue
            can = [((s.g[u, v] + 9 - y) / e, u, v) for u, v, e in zip(i[m], j[m], d[m]) if ok[u, v] and s.free[u, v] and s.bare(u, v)]
            if can:
                _, u, v = max(can)
                if gate:
                    s.tree(broad, r, u, v, 7.5, 2.7, leaf="oak_leaves")
                else:
                    s.tree(pine, r, u, v, 8 + int(r.integers(2)), leaf="spruce_leaves")
                s.free[u, v] = False
                new += [(u, v)] + ([] if gate else beside(s, r, ok, u, v, 1))
                top[u - 2:u + 3, v - 2:v + 3] = np.maximum(top[u - 2:u + 3, v - 2:v + 3], s.g[u, v] + 8)
    return new


FACES = {"oak_leaves": (("azalea_leaves", 4), ("birch_leaves", 1)), "dark_oak_leaves": (("azalea_leaves", 3), ("spruce_leaves", 2)),
         "azalea_leaves": (("azalea_leaves", 3), ("birch_leaves", 1)), "birch_leaves": (("birch_leaves", 3), ("azalea_leaves", 1))}      # 面上的叶团深浅掺着来，才一团一团的
EDGE = {"oak_leaves": "azalea_leaves", "dark_oak_leaves": "azalea_leaves"}                        # 细件不吃群系色，修边用不得的换成相近的


def feather(s, most=110, n=20, wide=240, m=14):
    """望得见的山树：整格的叶一级一级是台阶，一株就是一个方墩子。从封面那几张照片（总平面里的 COVERS）和园里望得远的几处（FAR_EYES，四面都看）照着修。

    衬着天的：轮着挑露出天际最长的 most 株，每株只在轮廓上（后头五格都空着的那一圈）骑 n 团歪斜的叶。
    朝着园子的：挑看着最大的 wide 株，望得见的那几面铺 m 团一格多大的叶。隔着六十格，片子大些看不出，件数省得多；背着园子的一面不动"""
    w = s.w
    see = np.array([v.startswith(("air", "barrier", "light")) for v in w.pal])
    faces = [(k, tuple(a + b for a, b in zip(c, d))) for k, (_, cells) in enumerate(s.crowns) for own in [set(cells)] for c in cells for d in G.SIDES[:3] + G.SIDES[4:]
             if tuple(a + b for a, b in zip(c, d)) not in own]
    whose, q = np.array([k for k, _ in faces]), np.array([c for _, c in faces])
    rim, front, ranks, big = [set() for _ in s.crowns], [set() for _ in s.crowns], [], np.zeros(len(s.crowns))
    for x, y, z, yaw, pitch, fov in (*P.COVERS, *((*e, yaw, -6, 60) for e in P.FAR_EYES for yaw in range(0, 360, 90))):
        e, a, b = np.array((x, y, z)), math.radians(yaw), math.radians(pitch)
        ahead, right = np.array((-math.sin(a) * math.cos(b), -math.sin(b), math.cos(a) * math.cos(b))), np.array((-math.cos(a), 0, -math.sin(a)))
        v, half = q + .5 - e, math.tan(math.radians(fov / 2))
        deep = v @ ahead
        i = np.flatnonzero((deep > 1) & (np.abs(v @ right) < deep * half * 16 / 9) & (np.abs(v @ np.cross(right, ahead)) < deep * half))
        u, far = v[i] / np.linalg.norm(v[i], axis=1)[:, None], np.linalg.norm(v[i], axis=1)
        size = np.zeros(len(s.crowns))
        for t in np.arange(1., 190, .6):                                                          # 从眼睛往外走，一路没有东西挡，就是贴着天的那一格
            c = np.floor(e + u * t).astype(int) - w.o
            inside = ((c >= 0) & (c < w.g.shape)).all(1)
            ok = ~inside
            ok[inside] = see[w.g[tuple(c[inside].T)]]
            i, u, far = i[ok], u[ok], far[ok]
            now = (t > far - .9) & (t <= far - .3)                                                # 走到跟前了，还没有东西挡：这一面望得见
            for k in i[now].tolist():
                front[whose[k]].add(tuple(int(m) for m in q[k]))
            if now.any():
                size += np.bincount(whose[i[now]], far[now] ** -2., len(s.crowns))
            for k in i[(t > far + 5) & (t < far + 5.7)].tolist():
                rim[whose[k]].add(tuple(int(m) for m in q[k]))
        long = np.bincount(whose[i], 1 / far, len(s.crowns))
        ranks.append([int(k) for k in np.argsort(-long) if long[k] > 0])
        big = np.maximum(big, size)
    r, n0 = rand("山树修边"), len(w.displays)
    for k in list(dict.fromkeys(k for row in zip_longest(*ranks) for k in row if k is not None))[:most]:
        leaf, cells = s.crowns[k]
        G.fringe(w, r, cells, n, ((EDGE.get(leaf, leaf), 1),), (.70, 1.1), skip=lambda *c, k=k: c not in rim[k])
    F.whole(w.displays[n0:], 130)
    for k in np.argsort(-big)[:wide].tolist():
        if big[k] > 0:
            leaf, cells = s.crowns[k]
            G.fringe(w, r, cells, m, FACES.get(leaf, ((leaf, 1),)), (.90, 1.45), 34, skip=lambda *c, k=k: c not in front[k])


def _swell(m, k):
    for _ in range(k):
        p = np.pad(m, 1)
        m = m | p[2:, 1:-1] | p[:-2, 1:-1] | p[1:-1, 2:] | p[1:-1, :-2]
    return m


def scrub(s):
    """灌木与草。坡上灌木约占四成半；贴墙那一圈平地和两条路的边上疏些，路上不长"""
    way = (s.road > 2.6) & ((s.lane > 2.3) & (s.yard > 1.05) | (s.away < 2.6) & (s.lane > 1.9) & (np.abs(s.land.X - P.SPAWN[0]) > 10))
    hill, flat = s.free & way & (s.h > 0), s.free & way & (s.h == 0)
    used = ~s.free
    clumps(s, hill, used, .45 * (s.out & (s.h > 1)).sum(), "坡上灌木")
    clumps(s, flat, used, .34 * flat.sum(), "墙外灌木")
    weeds(s, (hill | flat) & ~used, "坡草")


def clumps(s, where, used, most, key):
    """灌木一团一团，团顶是平的，横跨两三道坎：坎线走到这里就断了"""
    w, r = s.w, rand(key)
    lump, sort = s.noise("灌木", 5.5), s.noise("灌木种", 7) + .4 * s.noise("灌木种细", 2.5)
    spots, n = s.cells(where), 0
    for q in r.permutation(len(spots)):
        i, j = spots[int(q)]
        if n >= most:
            break
        R = r.uniform(.8, 1.7) + .35 * lump[i, j]
        if used[i, j] or r.random() > .55 + .9 * lump[i, j] + .15 * min(s.step[i, j], 2) or not s.bare(i, j):
            continue
        t, (x, y, z) = sort[i, j] + r.uniform(-.12, .12), s.at(i, j)
        leaf = G.leaf("azalea_leaves" if t < -.08 else "oak_leaves" if t < .26 else "birch_leaves" if t < .44 else "spruce_leaves")
        high = r.random() < .30 + .4 * (R > 1.5)
        for a in range(-2, 3):
            for b in range(-2, 3):
                d, u, v = math.hypot(a, b), i + a, j + b
                if d > R + r.uniform(-.2, .3) or not (0 <= u < used.shape[0] and 0 <= v < used.shape[1]) or not s.free[u, v]:
                    continue
                top, low = y + (high and d < R * .6), int(s.g[u, v]) + 1
                if low <= top and top - low < 4 and s.bare(u, v):
                    w.box(x + a, low, z + b, x + a, top, z + b, leaf)
                    n += not used[u, v]
                    used[u, v] = True


def weeds(s, where, key, thin=-.10, p=.66):
    """野草：一片深一片浅，草、蕨、几丛高的"""
    w, r, grass = s.w, rand(key), s.noise("草", 4)
    for i, j in s.cells(where):
        if grass[i, j] < thin or r.random() > p or not s.bare(i, j):
            continue
        q, c = r.random(), s.at(i, j)
        if q < .10:
            w.tall(*c, "tall_grass" if q < .06 else "large_fern")
        else:
            w.set(*c, "short_grass" if grass[i, j] < .45 else "fern")


def ramps(s, most=900):
    """斜草皮：灌木、石头、草都没遮住的坎，朝着园子、墙头上望得见的，斜搭一片苔皮把直角抹掉，近处一片挨一片就是一面整坡"""
    fr, w, (x0, z0, x1, z1) = F._World(s.w), s.w, P.GARDEN
    spots = []
    for i, j in s.cells(s.free & (s.h >= 4) & (s.step == 1) & (s.away > 7) & (s.away < 32)):
        x, y, z = s.at(i, j)
        home = np.array((min(max(x, x0), x1) - x, min(max(z, z0), z1) - z), float)                # 往园子去的方向
        for (a, b), yaw in (((1, 0), 90), ((-1, 0), -90), ((0, 1), 0), ((0, -1), 180)):
            if s.g[i + a, j + b] == s.g[i, j] + 1 and -(a * home[0] + b * home[1]) > .45 * np.hypot(*home) and w.is_air(x, y, z) and w.is_air(x + a, y + 1, z + b):
                spots.append((s.away[i, j] - s.h[i, j], x, y, z, a, b, yaw))
                break
    for _, x, y, z, a, b, yaw in sorted(spots)[:most]:
        F.box(fr, "moss_block", (x + .5 + .04 * a, y + .475, z + .5 + .04 * b), (1.03, .12, 1.44), yaw, -45, anchor=(x + .5 - .3 * a, y + 1.1, z + .5 - .3 * b))


# ─────────────────────────── 大门外 ───────────────────────────
def gate(s):
    """大门外（补建，原文没有写）：照府衙后墙外的样子。门前踩秃了一片，一条土路贴着墙外走，两道车辙当中长草；

    墙根潮，生苔、长蕨；人不走的地方野草没膝。老树底下一根拴马桩，几块卧石，一株倒了没人收的枯树
    """
    w, r, X, Z = s.w, rand("大门外"), s.land.X, s.land.Z
    wear, fine = s.noise("踩", 4.5), s.noise("踩细", 1.8)
    far = np.hypot(X - P.SPAWN[0], Z - P.SPAWN[2])
    rut = np.exp(-((s.lane - 1.05) / .62) ** 2) * np.clip(1.25 - far / 62, 0, 1)                    # 两道车辙；越远越荒
    door = np.exp(-((X - P.SPAWN[0]) / 7.5) ** 2 - ((Z - P.SPAWN[2] - 3) / 4.2) ** 2)               # 门口
    side = np.exp(-(np.maximum(s.road - 1.2, 0) / 1.3) ** 2)
    trod = np.maximum.reduce([rut, .95 * door, .8 * side]) + .22 * wear + .16 * fine
    damp = np.clip(1.5 - s.away / 2.2, 0, 1) + .35 * wear                                           # 墙根
    here = s.free & (s.h == 0) & ((s.yard < 1.35) | (s.lane < 2.6) | (s.road < 3))
    bald = trod > .80
    bald &= (_around(trod) > .46).all(0) & (_around(here | s.path) > 0).all(0)                      # 踩白了的地方四周先是黑土，再是草：白泥不直接挨着草
    for i, j in s.cells(here):
        x, y, z = s.at(i, j)
        t = trod[i, j]
        if t > .46:
            m = "packed_mud" if bald[i, j] else "coarse_dirt" if t > .60 or fine[i, j] < .1 else "rooted_dirt"
        elif damp[i, j] > .72:
            m = "moss_block"
        else:
            continue
        w.soil(x, y - 1, z, m)
    fray(s, here & (s.yard < 1.35), r)
    relics(s)
    grass = here & (trod < .50)
    tall, r = s.noise("高草", 3.4), rand("门外野草")
    for i, j in s.cells(grass & s.free):
        c, q = s.at(i, j), r.random()
        v = tall[i, j] + .55 * max(damp[i, j] - .5, 0) - .5 * max(trod[i, j], 0)
        if not s.bare(i, j) or q > .30 + .75 * v:
            continue
        k = r.random()
        if damp[i, j] > .72:
            w.tall(*c, "large_fern") if k < .16 else w.set(*c, "fern" if k < .75 else "short_grass")
        elif v > .55 and k < .55:
            w.tall(*c, "tall_grass")
        else:
            w.set(*c, "short_grass")
    G.creeper(w, [(x, P.GARDEN[3]) for x in range(P.GARDEN[0] + 2, P.GARDEN[2] - 1) if abs(x - P.SPAWN[0]) > 9 and s.noise("墙藤", 5)[x - s.o[0], P.GARDEN[3] - s.o[1]] > .25],
              lambda x, z: next((y for y in range(-50, GRASS, -1) if S.is_full(w.get(x, y, z))), GRASS), "south", seed=3, p=.8, lo=1, hi=4)


def fray(s, where, r):
    """泥地和草地的交界：薄薄的泥片、苔片斜搭过去，看不出一格一格的边"""
    fr, name = F._World(s.w), lambda i, j: s.w.name(i + s.o[0], int(s.g[i, j]), j + s.o[1])
    soils = ("packed_mud", "coarse_dirt", "rooted_dirt")
    for i, j in s.cells(where):
        for a, b in ((1, 0), (0, 1)):
            if not where[i + a, j + b] or s.g[i, j] != s.g[i + a, j + b]:
                continue
            m, k = name(i, j), name(i + a, j + b)
            if m == k or "grass_block" == m and k == "moss_block" or m not in soils + ("grass_block", "moss_block") or k not in soils + ("grass_block", "moss_block"):
                continue
            if m not in soils and k not in soils or {m, k} == {"coarse_dirt", "rooted_dirt"} or r.random() < .12:      # 两种黑土本来就分不出界
                continue
            state = m if m in soils and (k not in soils or r.random() < .5) else k                       # 泥往草里伸
            x, y, z = s.at(i, j)
            for n in (0, 1):                                                                         # 一处两片，一大一小，错着转
                e = (r.uniform(.28, .5), .04, r.uniform(.22, .4)) if n else (r.uniform(.55, .95), .04, r.uniform(.34, .60))
                c = x + .5 + a * .5 + r.uniform(-.2, .2) * a + r.uniform(-.34, .34) * b, z + .5 + b * .5 + r.uniform(-.2, .2) * b + r.uniform(-.34, .34) * a
                F.box(fr, state, (c[0], y - .02 + .0022 * (1 + n + 2 * int(r.integers(2))), c[1]), e, (0 if b else 90) + r.uniform(-45, 45), anchor=(c[0], y + .4, c[1]))


def fallen(s, pts):
    """倒了的枯树：根盘翻在外头，干半陷在草里，断了的枝杈还支着，朝上的一面生了苔"""
    w, r, fr = s.w, rand("倒木"), F._World(s.w)
    n = len(pts) - 1
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        t = .64 - .11 * i
        for q in (20, 65):
            F.bar(w, a, b, t, t, "oak_wood[axis=x]", up=(0, math.cos(math.radians(q)), math.sin(math.radians(q))), anchor=(a + b) / 2 + (0, .8, 0), ext=.10)
        for v in np.arange(0, 1.01, .2):
            c = a + (b - a) * v
            w.set(*(math.floor(k) for k in c), "barrier")
            s.free[math.floor(c[0]) - s.o[0], math.floor(c[2]) - s.o[1]] = False
        for v in (.25, .7):                                                         # 苔
            c = a + (b - a) * v + (0, t * .60, 0)
            yaw = -math.degrees(math.atan2((b - a)[2], (b - a)[0])) + r.normal(0, 8)
            F.box(fr, "moss_block", tuple(c + r.normal(0, .04, 3) * (1, 0, 1)), (r.uniform(.6, .95), .06, r.uniform(.24, .4)), yaw, anchor=tuple(c + (0, .5, 0)))
    u = pts[0] - pts[1]
    u, side = u / np.linalg.norm(u), np.array((-u[2], 0, u[0])) / np.hypot(u[0], u[2])
    face = math.degrees(math.atan2(u[0], u[2]))                                    # 根盘：一坨带起来的泥，粗根从泥里四面叉出去，梢上又分细根
    for q, (a, b, t) in enumerate(((1.05, .95, .30), (.80, 1.15, .22), (1.25, .62, .18))):
        c = pts[0] + u * (.10 + .07 * q) + (0, .12, 0)
        F.box(fr, "rooted_dirt" if q != 1 else "coarse_dirt", tuple(c), (a, b, t), face + r.normal(0, 7), -8, 24 * q - 20, anchor=tuple(c + u * .5 + (0, .3, 0)))
    for k in range(9):
        t = 2 * math.pi * k / 9 + r.normal(0, .16)
        d = side * math.cos(t) + np.array((0, 1, 0)) * math.sin(t)
        if math.sin(t) < -.5:
            continue
        a, b = pts[0] + d * .22 + u * .12, pts[0] + d * r.uniform(.62, .82) + u * r.uniform(.12, .30)
        F.bar(w, a, b, .17, .15, "oak_wood[axis=x]", anchor=b + (0, .3, 0))
        for v in (-1, 1):
            e = b + (d + v * .55 * np.cross(d, u) + u * r.uniform(-.1, .5)) * r.uniform(.20, .36)
            F.bar(w, b, e, .075, .06, "oak_wood[axis=x]", anchor=e + (0, .2, 0))
    for v, k, ln in ((.45, 1, 1.0), (.8, -1, .8)):                                  # 断枝
        c = pts[0] + (pts[n] - pts[0]) * v
        d = side * k * .55 - u * .5 + (0, .75, 0)
        F.bar(w, c, c + d / np.linalg.norm(d) * ln, .17, .15, "oak_wood[axis=x]", anchor=c + d + (0, .2, 0))


def relics(s):
    """门外几样旧东西：拴马桩、卧石、倒了的枯树"""
    w, ground = s.w, s.land.ground
    x, z = P.GATE_POST
    y = ground(math.floor(x), math.floor(z)) + 1
    w.set(math.floor(x), y, math.floor(z), "dark_oak_fence")                                       # 藏在石桩当中，碰得到
    c = np.array((math.floor(x) + .5, 0, math.floor(z) + .5))
    fr, up = F._World(w), c + (0, y + 1.6, .6)
    F.box(fr, "andesite", tuple(c + (0, y + .52, 0)), (.30, 1.20, .28), 8, 0, 3, anchor=tuple(up))
    F.box(fr, "andesite", tuple(c + (.03, y + 1.17, 0)), (.37, .10, .35), 8, 0, 3, anchor=tuple(up))
    F.box(fr, "stone", tuple(c + (.04, y + 1.32, 0)), (.25, .22, .24), 30, 0, 3, anchor=tuple(up))
    s.free[s.land.X == math.floor(x), ...] &= s.land.Z[s.land.X == math.floor(x), ...] != math.floor(z)
    for k, (x, z, rx, ry, rz) in enumerate(P.GATE_STONES):
        rock.boulder(w, x, ground(x, z) + 1, z, rx, ry, rz, seed=k)
    fallen(s, [np.array((x, ground(int(x), int(z)) + 1.26 + .06 * k, z)) for k, (x, z) in enumerate(P.GATE_LOG)])
