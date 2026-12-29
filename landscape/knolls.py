"""园里的土山：把一级一级的土坎抹成连着的坡。

和水岸一个做法（bank.py）：人踩的是方块，看见的是盖在上头的苔皮。坎脚下先搁半砖，一格高的坎分成两步，走上去不用跳；
再照建完的样子算一张高程图，从每一级的边上放坡下来，磨圆，铺满。台基、墙、踏步、路面是硬的，坡到它们脚边收住：砌出来的石头隔断土，
坡绕着它走，不从底下穿过去，墙脚才不会堆起一垄草。坡面比底下的方块高出一截的，再垫一层，人踩上去不陷到膝盖。
长在坡上的花草跟着坡面抬高，不埋在苔里。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core import states as S
from core.rand import rng as rand
from core.world import BUILD, GROUND, SOFT
from kit import bloom, stone
from kit import fine as F
from kit import path as K
from landscape import bank as B
from landscape import ways

N, TOP = B.N, B.TOP
ROCKS = (*B.ROCKS, "太湖石组", "障景")                   # 石头底下照样铺坡，石头才像从土里长出来
EASE, SHEER = .62, 1.6                                  # 坡最缓、最陡，一格落多少
CUT = 1.3                                               # 路边、铺地边上切出来的坎，一格落这么多
BARE, PEEP = .24, .30                                   # 坎沿上露出这么多就另挂苔片；垫的半砖最多许高出坡皮这么多，再多不垫
TWIST, BEND = .03, .08                                  # 半米见方的坡皮，四角、当中离坡面超过这么多就再一裁四
HALF = "mossy_cobblestone_slab[type=bottom]"            # 垫在坡皮底下的半砖


class Knolls(B.Slope):
    """园里高出平地的坡。H 是坡面的高程；foot 是底下那层土的顶，top 是垫过以后踩得到的顶，step 是上头搁着半砖的格子；level 是路、铺地、台基这些硬地的面；
    stop 是坡不许盖到的地方，wall 是砌出来的、土过不去的地方，sill 是压面石的面（这三样一小格一记）；dike 是两旁靠土坡收住的路"""

    def __init__(self, g):
        w, land, shore = g.w, g.land, g.land.slope
        self.land, self.box, self.n = land, shore.box, shore.n
        x0, z0, x1, z1 = self.box
        shape = tuple(v * N for v in self.n)
        roads, paved, neat = set().union(*g.routes.values()), K.laid(P.PATHS, g.routes), {(x, z) for x, _, z in ways.climbs(g, "flag") | ways.stoops(w)}
        self.foot = np.full(self.n, np.nan)
        self.level, self.soil, self.road, wet, hard = (np.full(self.n, v) for v in (np.nan, False, False, False, False))
        self.stop, self.step, self.pulled = np.zeros(shape, bool), np.zeros(self.n, bool), []
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                i, j, y = x - x0, z - z0, land.ground(x, z)
                q = (slice(i * N, i * N + N), slice(j * N, j * N + N))
                if y is None or land.low[x - land.o[0], z - land.o[1]] or land.half[x - land.o[0], z - land.o[1]]:
                    wet[i, j] = True
                    continue
                at, up = w.at_idx(x, y, z), w.at_idx(x, y + 1, z)
                on = lambda k: w.kind[w.own[k]] == BUILD and w.parts[w.own[k]] not in ROCKS and w.g[k] != 0
                self.foot[i, j] = y + 1.
                if (x, z) in roads:
                    self.road[i, j], self.level[i, j], hard[i, j] = True, y + (1.75 if "stairs" in w.get(x, y + 1, z) else 1.), (x, z) in neat      # 垂带石外头是砌出来的，土不往上堆
                    self.stop[q] = paved.get((x, z), True) if self.level[i, j] == y + 1 else True
                elif on(at) or on(up) and not S.name_of(w.pal[w.g[up]]).endswith(("barrier", "_fence", "_wall", "chain")) or w.clear_by[up]:
                    self.level[i, j], self.stop[q], hard[i, j] = rest(w, x, y, z), True, True
                else:
                    self.soil[i, j] = True
        sill = np.full(shape, np.nan)
        for (x, z), sides in w.kerb.items():                                                              # 花台靠山一面的压面石：露半格，坡皮从石头后面起
            for dx, dz in sides:
                a, b = np.meshgrid(*(slice_(x - x0, dx), slice_(z - z0, dz)), indexing="ij")
                self.stop[a, b], sill[a, b] = True, self.foot[x - x0, z - z0]
        self.wall, self.dike = B.big(hard) | ~np.isnan(sill), self.road & ~hard
        self.foot[~self.soil & ~self.road] = np.nan
        has = ~np.isnan(self.foot)
        flat = lambda m, s: B.blur(B.big(m).astype(float), s * N)
        low = flat(np.where(has, self.foot, 0), 1.3) / np.maximum(flat(has, 1.3), 1e-6)                  # 磨平了的大势，看这一带有多陡
        self.steep = np.clip(1.25 * np.hypot(*np.gradient(low, 1 / N)), EASE, SHEER) * (1 + .22 * B.wave("山坡陡", shape, 2.6))
        self.flow, self.lid = np.full(shape, -99.), np.where(B.big(wet), shore.H, 9.)                     # 水边另有坡皮，不高过它
        for m, cut in ((B.big(self.level), CUT), (sill, CUT / 2)):
            for t in np.unique(m[~np.isnan(m)]):
                d = B.reach(m == t, 2.)
                self.lid = np.where(d < 2, np.minimum(self.lid, t + .02 + cut * d), self.lid)
        self.top = self.foot.copy()
        self.ledge(w)
        self.top[self.road] = self.level[self.road]
        self.stretch()
        self.pad(w)
        self.ledge(w)                                                                                     # 垫高了的，旁边的又成了坎脚
        self.stretch()
        self.under = np.where(wet, TOP, np.where(np.isnan(self.top), 9., self.top))                       # 每一格方块的顶；坡皮只铺在高过它的地方

    def stretch(self):
        """照各格的顶绷一张布：从每一级的边上放坡下来，抬到坎顶、磨圆，来回四十遍，得到坡面 H；roof 是它最高许到哪"""
        soil, top = self.soil, self.top
        own, fall = np.where(self.wall, -99., B.big(np.where(np.isnan(top), -99., top))), self.spill()
        near, lid = B.reach(self.wall, 2.), self.lid
        for t in np.unique(top[self.step]):                                                               # 半砖有一角伸到路拐弯处的：坡皮从它沿上陡陡地落下去，把棱角埋住
            d = B.reach(B.big(self.step & (top == t)), 1.)
            lid = np.where(d < 1, np.maximum(lid, t + .09 - 1.6 * d), lid)
        self.roof = np.where(B.big(soil), np.maximum(lid, B.big(np.where(soil, top, 0)) + .10), lid)      # 坎就贴着路边的，坡皮照样盖到坎沿
        self.roof = np.where((near < 2) & ~self.wall, np.minimum(self.roof, np.maximum(fall, own) + .03 + .45 * near), self.roof)      # 墙脚：只有绕得过来的土
        self.H, floor = np.where(self.wall, self.drape(B.big(top)), fall), B.big(np.where(np.isnan(top), -99., top))
        firm = B.big(np.where(np.isnan(self.level), -99., self.level))
        floor = np.where(floor > -99, floor, np.minimum(firm, self.H))                                    # 铺地、台基撑着它那一头，磨的时候坡不往那边塌
        floor = np.maximum(floor, np.minimum(self.brim(floor), self.roof))
        # 一级一级的磨成一张绷紧的布：先大处磨圆，再细细地磨，坎沿下头才是一顺的坡，不是一道立着的边
        for sig in (1.7,) * 10 + (.8,) * 30:
            self.H = np.minimum(np.maximum(B.blur(self.H, sig), floor), self.roof)
        self.H = np.maximum(self.H, floor)

    def brim(self, floor):
        """坎沿盖不严，坡上就是一道道平直的暗线。沿里头的一小格高出几公分，外头的一小格与沿齐平，坡皮从沿上顺着过去再往下落；半砖是石头的，多盖一点。
        路比两旁的土高，坡也从路沿起，路边不露一截生方块；踏步两旁砌着石头，不用"""
        top = B.big(np.where(self.soil, self.top, np.where(self.dike, self.level, np.where(np.isnan(self.level), TOP, np.nan))))      # 水边降下去的格子当平地算
        near = lambda f, v: f([np.roll(np.where(np.isnan(top), v, top), (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1)], 0)
        high, low = near(np.max, -99.), near(np.min, 99.)
        return np.where(self.stop | self.wall, floor, np.where(high > floor + .2, high - .01, floor + (.05 + .03 * B.big(self.step)) * (low < floor - .2)))

    def spill(self):
        """各处的土从自己的顶上往外淌，一格落 steep 那么多，碰着墙绕过去：每一小格最高能堆到多高"""
        own = np.where(self.wall | np.isnan(B.big(self.top)), -99., B.big(self.top))
        H, drop = own, self.steep / N
        for _ in range(3 * N):
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    if a or b:
                        H = np.where(self.wall, -99., np.maximum(H, np.roll(H, (a, b), (0, 1)) - drop * math.hypot(a, b)))
        return np.where(H > own + 1e-6, H + drop / 2, own)                                                # 坎沿在两小格当中，头一步只走了半步

    def pad(self, w):
        """坡皮比底下的方块高出一大截的地方，人踩下去要没到膝盖：再垫半格、一格，都藏在坡皮底下。长着竹子的也垫，竹子从垫的土里长出来；空着这一格，就是个跳不出来的坑"""
        x0, z0, *_ = self.box
        cell = lambda f: f.reshape(self.n[0], N, self.n[1], N)
        mid, low, lid, shut = cell(self.H).mean((1, 3)), cell(self.H).min((1, 3)), cell(self.lid).min((1, 3)) + PEEP, cell(self.stop).any((1, 3))
        up = np.floor(2 * (np.minimum(np.minimum(mid - .12, low + .16), lid) - np.where(self.soil, self.foot, 9.)) + 1e-6) / 2
        with w.part("山坡", GROUND):
            for i, j in np.argwhere(self.soil & ~shut & (up > .5 * self.step)):
                y, x, z, k = int(self.foot[i, j]), x0 + int(i), z0 + int(j), min(float(up[i, j]), 1.5)
                cane = w.name(x, y, z) == "bamboo"
                if not self.step[i, j] and not cane:
                    self.pull(w, x, y, z)
                if cane and k < 1 or not (cane or self.step[i, j] or w.is_air(x, y, z)) or k > 1 and not w.is_air(x, y + 1, z):
                    continue
                for h, st in ((0, "moss_block" if k >= 1 else HALF), (1, HALF if k > 1 and not cane else None)):
                    if st:
                        w.set(x, y + h, z, st)
                self.step[i, j], self.top[i, j] = k != 1 and not cane, self.foot[i, j] + (1 if cane else k)

    def pull(self, w, x, y, z):
        """拔掉这一格的草，记下来，铺完坡再种回去"""
        s = w.get(x, y, z)
        K.weed(w, x, y, z)
        if w.is_air(x, y, z) and s not in S.AIRS and "half=upper" not in s:
            self.pulled.append((x, y, z, s))

    def beside(self, i, j):
        """四面相邻的格子，不出园"""
        return [(i + a, j + b) for a, b in S.DIRS.values() if 0 <= i + a < self.n[0] and 0 <= j + b < self.n[1]]

    def room(self, i, j):
        """贴着路、铺地的，坡得从它们边上起：坡皮在这一格最低的一角许到多高，这一格就最多垫到多高"""
        return self.lid[i * N:i * N + N, j * N:j * N + N].min() + PEEP

    def ledge(self, w):
        """坎脚下的格子搁半砖；坡皮盖不住的不搁，让坡从坎沿一直落到路边"""
        x0, z0, *_ = self.box
        with w.part("山坡", GROUND):
            for i, j in np.argwhere(self.soil & (self.top == self.foot)):
                y, x, z = int(self.foot[i, j]), x0 + int(i), z0 + int(j)
                if not any(self.top[q] >= y + 1 for q in self.beside(i, j)) or self.room(i, j) < y + .5:
                    continue
                self.pull(w, x, y, z)
                if w.is_air(x, y, z) and w.is_air(x, y + 1, z):
                    w.set(x, y, z, HALF)
                    self.step[i, j], self.top[i, j] = True, y + .5

    def rise(self, x, z):
        """坡面在这一点比底下的土高多少；不在坡上是 0"""
        up = self.at(x, z) - self.cell(self.foot, x, z)
        return np.where(np.isnan(up) | self.cell(self.stop, x, z), 0., np.maximum(up, 0.))


def slice_(i, d):
    """第 i 格里挨着 d 那一侧的两小格；d 是 0 就整格"""
    return np.arange(i * N + (N - 2) * (d > 0), (i + 1) * N - (N - 2) * (d < 0))


def rest(w, x, y, z):
    """从 y 往上，连着的实心方块到哪为止"""
    while w.inside(x, y + 1, z) and (S.is_full(s := w.get(x, y + 1, z)) or "type=bottom" in s or "stairs" in s):
        y += 1
    s = w.get(x, y, z)
    return y + (.5 if "type=bottom" in s else 1.)


def build(g):
    w, k = g.w, Knolls(g)
    g.knolls = k
    r = rand("山坡")
    with w.part("山坡皮", SOFT):
        skin(w, k, r)
        B.tuck(w, k.at, [(k.box[0] + int(i), float(k.top[i, j]), k.box[1] + int(j)) for i, j in np.argwhere(k.step)])
        k.hung = hem(w, k)
    with w.part("卧石", polite=True):                                      # 不算花木：石心的屏障要压得过坡上垫的半砖，否则石头是虚的，人从当中穿过去
        perch(w, k, g.perch)
    lift(w, k)
    with w.part("地被", SOFT):
        for x, y, z, s in k.pulled:
            bloom.grow(w, x, y + float(k.rise(x + .5, z + .5)), z, s)
        undergrowth(w, k, r)
    w.rise = k.rise


def skin(w, k, r):
    """坡皮：一张随形的方格网，格子的四角都落在坡面上，邻片共着一条边，接茬处不翘角，也没有一道道暗缝。半米一片，弯得厉害的、路边、墙脚再裁小；
    花纹转着用。山头平的地方也铺，草的粗细才一样。侧面竖直往下垂到土上，不漏黑洞。坡脚化进草地的那条边顺着格子走，是一排锯齿，上头随手斜搭一圈薄片，把它破开"""
    (x0, z0, *_), win, out = k.box, np.lib.stride_tricks.sliding_window_view, []
    H = k.at(*np.meshgrid(*(o + np.arange(n * N * 2 + 1) / (N * 2) for o, n in zip((x0, z0), k.n)), indexing="ij"))
    under = B.big(k.under)
    free = (under < 9) & ~k.stop
    bare = (win(H, (3, 3))[::2, ::2].max((2, 3)) > under + .02) & free | B.big(k.soil & (k.foot > TOP)) & free      # 哪几小格要盖：坡面高出方块的，还有山上
    todo, laid = np.argwhere(bare.reshape(bare.shape[0] // 2, 2, -1, 2).any((1, 3))) * 2, np.zeros(bare.shape, bool)
    for n in (2, 1):
        i, j = todo.T
        q, u = win(H, (2 * n + 1,) * 2)[2 * i, 2 * j], np.linspace(-1, 1, 2 * n + 1)
        p = q[:, ::2 * n, ::2 * n]
        if n == 1:                                                           # 台帮、踏步旁边的一小格，隔壁的高坎把一角拉上去，立起来像一片尖瓦：四角高低最多差半格
            p = np.minimum(p, p.min((1, 2), keepdims=True) + .5)
        y, a, b = p.mean((1, 2)), (p[:, 1] - p[:, 0]).sum(1) / 4, (p[:, :, 1] - p[:, :, 0]).sum(1) / 4
        off = np.abs(q - (y[:, None, None] + a[:, None, None] * u[:, None] + b[:, None, None] * u))
        some, whole = win(bare, (n, n))[i, j].any((1, 2)), win(free, (n, n))[i, j].all((1, 2))
        half = n / N / 2
        ok = some & whole & ((off[:, ::2 * n, ::2 * n].max((1, 2)) < TWIST) & (off.max((1, 2)) < BEND) | (n == 1))
        for m in np.flatnonzero(ok):
            A, C = np.array((half + .003, a[m], 0)), np.array((0, b[m], half + .003))
            for _ in range(int(r.integers(4))):
                A, C = C, -A
            out.append((np.array((x0 + i[m] / N + half, y[m] + float(r.uniform(.009, .013)), z0 + j[m] / N + half)), A, C, "moss_block"))
            laid[i[m]:i[m] + n, j[m]:j[m] + n] = True
        todo = (todo[some & ~ok][:, None] + ((0, 0), (0, 1), (1, 0), (1, 1))).reshape(-1, 2)
    toe = np.argwhere(laid & (B.reach(free & ~laid, 1.) < .3) & (r.random(laid.shape) < .45))
    x, z = x0 + (toe[:, 0] + r.uniform(-.5, 1.5, len(toe))) / N, z0 + (toe[:, 1] + r.uniform(-.5, 1.5, len(toe))) / N
    out += B.lay(k.at, x, z, lambda x, z: k.cell(k.stop, x, z), lambda *_: "moss_block", r, .74, .52, lift=.006, cap=None)
    return B.place(w, out, under=lambda x, z: k.cell(k.under, x, z))


def hem(w, k):
    """坡皮的边。铺到路沿、铺地、水边就断了，断口是齐的，站在路上看像一张裁过的毯子：沿断口搭一圈又薄又碎的小苔片，上头压着坡皮，下头落在石面上。
    坎角斜着碰上路的几处，坡皮够不到坎沿，就一排一排从坡脚叠到坎顶。返回盖了的坎 (低的一格, 高的一格)"""
    r, (x0, z0, *_), hung = rand("坡边苔"), k.box, set()
    top, level = B.big(k.top), B.big(k.level)
    inside = B.big(k.soil) & ~k.stop
    high = np.where(inside, np.maximum(k.H, top), np.nan)
    low = np.where(inside, k.H, np.where(k.stop, level, np.where(B.big(np.isnan(k.level)), k.land.slope.H, np.nan)))
    slope = np.stack(np.gradient(B.blur(inside.astype(float), 1.4)), -1)                                  # 坡皮的边磨圆以后朝哪
    for a, b in S.DIRS.values():
        gap = high - np.roll(low, (-a, -b), (0, 1))
        for u, v in np.argwhere(gap > np.where(np.roll(inside, (-a, -b), (0, 1)), BARE, .05)):
            p, q = (int(u) // N, int(v) // N), (int(u + a) // N, int(v + b) // N)
            if (a, b) in w.kerb.get((x0 + p[0], z0 + p[1]), ()):                                          # 坎面砌着条石
                continue
            h, base = float(gap[u, v]), float(high[u, v] - gap[u, v])
            if p != q and h > BARE:
                hung.add((q, p))
            out = -slope[u, v] / max(float(np.hypot(*slope[u, v])), 1e-6)
            out = out if out @ (a, b) > .3 else np.array((a, b), float)
            side, rows = np.array((-out[1], out[0])), max(math.ceil((h - .12) / .30), 1)
            edge = np.array((x0 + (u + .5 + a / 2) / N, z0 + (v + .5 + b / 2) / N))
            for n in range(rows):
                lo, hi = base + h * n / rows - .05 * (n > 0), base + h * (n + 1) / rows
                last = n == rows - 1
                c = edge + side * float(r.normal(0, .035))
                foot = c + out * (float(r.uniform(.03, .10)) if not n else .055)
                head = c - out * float(r.uniform(.08, .17)) if last else c + out * .02
                y0, y1 = lo + .006 + float(r.uniform(0, .006)), float(k.at(*head)) + float(r.uniform(.010, .022)) if last else hi
                half, turn = float(r.uniform(.11, .20)), float(r.normal(0, .22))
                A = np.array((side[0] + out[0] * turn, float(r.normal(0, .06)), side[1] + out[1] * turn)) * half
                C = np.array((head[0] - foot[0], max(y1, y0 + .01) - y0, head[1] - foot[1])) / 2
                m = np.array(((foot[0] + head[0]) / 2, (y0 + max(y1, y0 + .01)) / 2, (foot[1] + head[1]) / 2))
                up = np.cross(C, A)
                up *= .020 / np.linalg.norm(up) * (1 if up[1] > 0 else -1)
                F.affine(w, m - A - C - up / 2, 2 * A, up, 2 * C, "moss_block", anchor=m + (out[0] * .3, .25, out[1] * .3))
    return hung


def perch(w, k, spots):
    """花坡上的卧石：一大一两小，半埋在坡里，石脚漫着苔"""
    r = rand("卧石")
    for n, (x, z) in enumerate(spots):
        yaw = float(r.uniform(0, 180))
        for i in range(int(r.integers(2, 4))):
            kind, s = (("平", 1.05), ("扁", 1.15), ("子二", 1.35))[int(r.integers(3))] if not i else (("子", .84), ("子二", .72), ("砾", 1.3))[int(r.integers(3))]
            t, far = math.radians(yaw + 137 * i + 40 * float(r.random())), (i > 0) * float(r.uniform(.62, 1.05))
            a, b = x + .5 + far * math.cos(t), z + .5 + far * math.sin(t)
            if k.cell(k.stop, a, b) or not k.cell(k.soil, a, b):
                continue
            y = float(k.at(a, b))
            s *= float(r.uniform(.9, 1.1))
            stone.lay(w, kind, a, y - stone.extent(kind)[1] * s * float(r.uniform(.22, .36)), b, yaw + float(r.normal(0, 25)), s, bool(r.integers(2)), seed=n * 5 + i, moss=.5, core=not i)


def undergrowth(w, k, r):
    """坡上的草：书带草和蕨，一片密一片疏。山脚、竹下最多"""
    thick, (x0, z0, *_) = noise.point("坡草", 3.2), k.box
    for i, j in np.argwhere(k.soil):
        x, z = x0 + int(i), z0 + int(j)
        if float(k.rise(x + .5, z + .5)) < .10:
            continue
        for _ in range(3):
            a, b = x + float(r.random()), z + float(r.random())
            if r.random() > .62 * thick(a, b) - .10 or k.cell(k.stop, a, b) or not w.is_air(x, int(k.foot[i, j]) + 1, z):
                continue
            y = float(k.at(a, b)) - .015
            if r.random() < .22:
                bloom.fern(w, a, y, b, r, s=float(r.uniform(.42, .74)))
            else:
                bloom.sedge(w, a, y, b, r, h=float(r.uniform(.12, .34)))


def lift(w, k):
    """已经种下的花草跟着坡面抬高：一丛草的每一片叶都锚在它的根上，根抬多少，整丛抬多少"""
    x0, z0, x1, z1 = k.box
    ds = [d for d in w.displays if d["part"] == "地被" and x0 <= d["pos"][0] <= x1 + 1 and z0 <= d["pos"][2] <= z1 + 1]
    x, _, z = np.array([d["pos"] for d in ds]).reshape(-1, 3).T
    up = k.rise(x, z)
    for d, u in zip(ds, up):
        if u > .01:
            d["pos"][1] = round(d["pos"][1] + float(u), 4)
