"""岸：把一格一级的水边做成连着的坡。

先把水面图磨圆，得到一条顺着走的岸线，再算出每一点该有多高：草地、坡、水边、水底，一路连着下去。
方块照这张高程降成半级一级的台阶（人踩的是方块），苔与湿泥的薄片贴着高程一片压一片盖满（人看见的是坡）。
厅堂的台帮是砌的，坡让开它；路、桥头是硬的，坡从它们脚下起。

岸边的零石只有膝盖高，三两块一组半埋在水边；伸进水里的石矶在 rocks.py。
"""

import math

import numpy as np

from config import site_plan as P
from core import states as S
from core.rand import rng as rand
from core.shape import WATER as WET
from core.world import BUILD
from kit import fine as F
from kit import stone

N = 4                                                   # 高程图一格分四份
TOP, FACE, BED = -60.0, -61.11, -63.0                   # 草面、湖面、湖底泥面
BRIM, SILL = -60.11, -61.0                              # 曲水上段：水面与草地平；一格深的渠底
STEEP = 1.50                                            # 从硬地脚下起的坡，一格落这么多（各处再陡缓三成，坡脚才不会跟着路走成直线）
ROCKS = ("石矶", "点石", "溪尾")                         # 这几处的石头底下照样铺坡，石头才像从土里长出来


def disc(x, z, r):
    """以格心 (x, z) 为中心、半径 r 的一片格子"""
    return {(a, b) for a in range(math.floor(x - r), math.ceil(x + r) + 1) for b in range(math.floor(z - r), math.ceil(z + r) + 1) if math.hypot(a - x, b - z) <= r}


def rooted():
    """树、竹、灌木、散石脚下的格子：岸坡让开它们，根脚才不悬空"""
    out = set()
    for x, z, *_ in P.WILLOWS + P.ELMS + P.FLOWER_TREES + P.BACK_TREES:
        out |= disc(round(x), round(z), 1.05)
    for cells in P.GROVES.values():
        out = out.union(*(disc(x, z, 1.5) for x, z in cells))
    for cells, at in P.SCREENS:
        out |= set(cells) | disc(*at, 1.05)
    for kind, x, z, _, size, *_ in sum(P.BOULDERS.values(), []):
        out |= disc(x - .5, z - .5, stone.spread(kind, size) + .3)
    out = out.union(*P.LANDINGS)
    x, z = P.WATER_GATE
    out |= set(P.rect(x - 4, z, x + 4, z + 3))                                                    # 园墙外头是宅子的地，不降
    x, z = P.STREAMS[0][0][-1]                                                                    # 溪尾那一堆石（landscape/rocks.py）
    return out | disc(x - 2, z - 1, 2.2) | disc(x + 1, z - 3, 1.9) | disc(x + 3, z - 1, 1.4) | disc(x - 1, z - 3, 1.6)


def blur(a, sig):
    k = int(math.ceil(sig * 2.5))
    t = np.exp(-(np.arange(-k, k + 1) / sig) ** 2 / 2)
    t /= t.sum()
    for ax in (0, 1):
        p = np.pad(a, [(k, k) if i == ax else (0, 0) for i in (0, 1)], mode="edge")
        a = sum(v * p.take(range(i, i + a.shape[ax]), ax) for i, v in enumerate(t))
    return a


def reach(m, far=4.0):
    """每一小格到 m 的边有多远（格），超过 far 的记 far；m 里面是 0"""
    n, big = m.shape[1], 10 ** 6
    i = np.arange(n)[None, :]
    a = np.maximum.accumulate(np.where(m, i, -big), axis=1)
    b = np.minimum.accumulate(np.where(m, i, big)[:, ::-1], axis=1)[:, ::-1]
    v = np.minimum(np.minimum(i - a, b - i), 10 ** 4).astype(float) ** 2
    k = int(far * N) + 1
    out = v.copy()
    for d in range(1, min(k, m.shape[0] - 1) + 1):
        out[d:] = np.minimum(out[d:], v[:-d] + d * d)
        out[:-d] = np.minimum(out[:-d], v[d:] + d * d)
    return np.where(m, 0., np.minimum(np.maximum(np.sqrt(out) / N - .5 / N, 0), far))


def wave(seed, shape, cell):
    from landscape.terrain import noise
    return noise(("岸坡", seed), shape, cell * N)


def big(m):
    """一格一值 → 高程图的细格"""
    return np.repeat(np.repeat(m, N, 0), N, 1)


class Slope:
    """水岸的高程图 H。land.water 是湖与溪；hard 是不许降的格子，其中 loose {格子: N×N 小格} 只有一部分真是硬的"""

    def __init__(self, land, hard=(), loose=None, box=P.GARDEN):
        self.land, self.box, self.loose = land, box, loose or {}
        x0, z0, x1, z1 = box
        self.n = (x1 - x0 + 1, z1 - z0 + 1)
        i0, j0 = x0 - land.o[0], z0 - land.o[1]
        self.cut = (slice(i0, i0 + self.n[0]), slice(j0, j0 + self.n[1]))
        shape = (self.n[0] * N, self.n[1] * N)
        wet = land.water[self.cut]
        self.X, self.Z = np.meshgrid(x0 + (np.arange(shape[0]) + .5) / N, z0 + (np.arange(shape[1]) + .5) / N, indexing="ij")
        run_ = np.zeros(wet.shape, bool)                                                          # 溪渠另有准确的岸线，不用磨
        for c in land.courses:
            for x, z in c.cells:
                if x0 <= x <= x1 and z0 <= z <= z1:
                    run_[x - x0, z - z0] = True
        head = np.zeros(wet.shape, bool)                                                          # 溪尾伸进石眉底下的三格：太窄，磨圆的时候会给抹掉
        for x, z in P.STREAM_HEADS:
            head[x - x0, z - z0] = x0 <= x <= x1 and z0 <= z <= z1
        w = (blur(big(wet & ~run_).astype(float), .55 * N) > .5) | (blur(big(head).astype(float), .30 * N) > .42)
        s = blur(np.where(w, -reach(~w), reach(w)), .9)                                          # 离岸线多远：陆上为正，水里为负
        self.roof = np.full(shape, 9.)                                                            # 窄溪里坡皮最多盖到哪：坡再长也不许把一线水盖没了
        for c in land.courses:
            d, half = c.near(self.X, self.Z)
            s = np.minimum(s, d)
            k = np.maximum(half * .42, .2)
            cap = FACE + .03 + np.where(d > -k, (TOP - FACE) * (1 + d / k), 1.6 * (d + k))
            self.roof = np.where((d < 0) & (half < 1.7), np.minimum(self.roof, cap), self.roof)
        d = np.where(big(head), reach(~big(head), 1.), 0)                                          # 溪尾伸进石缝的几格：两边陡陡落下去，水面是敞的
        self.roof = np.where(d > 0, np.minimum(self.roof, FACE + (TOP - FACE) * np.maximum(1 - d / .30, 0) - .5 * np.maximum(d - .30, 0)), self.roof)
        self.s = s
        self.steep = STEEP * (1 + .34 * wave("陡", shape, 2.4))
        run = 1.75 + .55 * wave("宽", shape, 6)                                                   # 坡有宽有窄
        bow = .5 + .5 * wave("弓", shape, 5)                                                      # 有的地方是滩，有的地方是坎
        t = np.clip(s / run, 0, 1)
        lift = (1 - bow) * t ** 1.35 + bow * (1 - (1 - t) ** 1.5)
        self.flow = np.where(s >= 0, FACE + (TOP - FACE) * lift, np.maximum(BED, FACE + .10 + s))
        g = land.g[self.cut]
        firm = np.zeros(wet.shape, bool)
        for x, z in hard:
            if x0 <= x <= x1 and z0 <= z <= z1:
                firm[x - x0, z - z0] = True
        firm = (firm | (g != -61)) & ~wet
        top = np.where(firm, g + 1., np.nan)
        H = self.drape(self.trim(big(top)))
        low = H.reshape(self.n[0], N, self.n[1], N).min(axis=(1, 3))
        nature = ~wet & ~firm
        self.half = nature & (low < TOP - .07) & (low >= TOP - .57)
        self.low = nature & (low < TOP - .57)
        self.soak = self.low & (low < FACE + .13)                                                  # 一角已经斜进水里的格子
        self.H = H

    def trim(self, top):
        """路面没盖住的那几小格不算硬地，坡从路沿起"""
        for (x, z), m in self.loose.items():
            i, j = (x - self.box[0]) * N, (z - self.box[1]) * N
            if 0 <= i < top.shape[0] and 0 <= j < top.shape[1] and top[i, j] == TOP:
                top[i:i + N, j:j + N][~m] = np.nan
        return top

    def drape(self, top):
        """高程不能低于底下的方块：top 是方块的顶面（nan 不管），从硬地的边起放坡下来，再磨一磨"""
        H, hem = self.flow, np.full(self.flow.shape, -99.)
        for t in np.unique(top[~np.isnan(top)]):
            d = reach(top == t, 3.2)
            H = np.where(d < 3.2, np.maximum(H, t - self.steep * d), H)
            hem = np.maximum(hem, np.where(d < .8, t - .02 - 2.0 * d, -99.))                       # 磨圆以后格边会塌下去一截，方块的棱就戳出来了：贴着格边留一道折边
        return np.maximum(blur(np.minimum(H, self.roof), 1.0), np.minimum(hem, self.roof))

    def settle(self, w, roads):
        """都建完了，照实际的方块再算一遍。built：砌出来的台帮、码头，坡不上去"""
        land = self.land
        x0, z0, x1, z1 = self.box
        top, self.built = np.full(self.n, np.nan), np.zeros(self.n, bool)
        kind, part = [k == BUILD for k in w.kind], w.parts
        made = lambda x, y, z: (lambda o: kind[o] and part[o] not in ROCKS)(w.own[w.at_idx(x, y, z)]) and not w.is_air(x, y, z) and w.name(x, y, z) not in ("barrier", "water")
        road, self.rill, self.wet = np.zeros(self.n, bool), np.zeros(self.n, bool), land.water[self.cut]      # 路；曲水上段；湖与溪
        for x, z in [*land.brook, *P.RILL_LIP]:
            self.rill[x - x0, z - z0] = True
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                i, j = x - x0, z - z0
                if (x, z) in land.sill:
                    self.built[i, j] = (x, z) in P.RILL_LIP                                      # 过水的口子留给跌水；石坎的两头照样盖苔
                    top[i, j] = np.nan if self.built[i, j] else TOP
                    continue
                if land.wet(x, z):
                    if z == P.WATER_GATE[1] and abs(x - P.WATER_GATE[0]) < 2 or made(x, -62, z) or made(x, -61, z):                                       # 台帮，或是桥面底下
                        self.built[i, j] = True                                                  # 水窦的洞里也算
                    else:
                        top[i, j] = BED if w.name(x, -63, z) in WET else -62.
                    continue
                g = land.ground(x, z)
                if g is None:                                                                    # 曲水上段：当平地看
                    top[i, j] = TOP
                elif (x, z) in roads:
                    road[i, j] = True
                    top[i, j] = g + 1.
                elif made(x, -61, z) or made(x, -60, z) and S.is_full(w.get(x, -60, z)):
                    self.built[i, j] = True
                elif not self.soak[i, j]:
                    top[i, j] = TOP - .5 if self.half[i, j] else g + 1.
        firm = self.trim(big(top))
        self.H = self.drape(firm)
        mean = self.H.reshape(self.n[0], N, self.n[1], N).mean(axis=(1, 3))
        for t in (TOP, TOP - .5):                                                                # 磨圆以后坎沿露着一条平直的棱：出了坎沿先平着盖过去，再往下落
            d = reach(firm == t, 1.)
            self.H = np.where((d > 0) & (d < 1), np.maximum(self.H, np.minimum(t - 2.0 * np.maximum(d - .13, 0), self.roof)), self.H)
        self.road, self.edge = big(road), set()                                                   # 路面（小格）；路沿上一半悬在坡上的格子
        for (x, z), m in self.loose.items():
            i, j = x - x0, z - z0
            if 0 <= i < self.n[0] and 0 <= j < self.n[1] and road[i, j] and top[i, j] == TOP and not m.all():
                q = (slice(i * N, i * N + N), slice(j * N, j * N + N))
                if self.H[q][~m].min() < TOP - .08:
                    self.road[q] = m
                    self.edge.add((x, z))
        self.shelf = self.wet & ~self.built & (mean > FACE + .20)                                 # 图上是水、实际盖在坡皮底下的格子
        return self

    def at(self, x, z, f=None):
        """高程（双线性插值），可以一次给一组点"""
        f = self.H if f is None else f
        u, v = (np.asarray(x, float) - self.box[0]) * N - .5, (np.asarray(z, float) - self.box[1]) * N - .5
        i, j = np.clip(np.floor(u).astype(int), 0, f.shape[0] - 2), np.clip(np.floor(v).astype(int), 0, f.shape[1] - 2)
        a, b = np.clip(u - i, 0, 1), np.clip(v - j, 0, 1)
        return (f[i, j] * (1 - a) + f[i + 1, j] * a) * (1 - b) + (f[i, j + 1] * (1 - a) + f[i + 1, j + 1] * a) * b

    def cell(self, m, x, z):
        """一格一值（或一小格一值）的图在 (x, z) 处的值；图外算 False"""
        k, (a, b) = m.shape[0] // self.n[0], m.shape
        i, j = np.floor((np.asarray(x, float) - self.box[0]) * k).astype(int), np.floor((np.asarray(z, float) - self.box[1]) * k).astype(int)
        ok = (i >= 0) & (i < a) & (j >= 0) & (j < b)
        return np.where(ok, m[np.clip(i, 0, a - 1), np.clip(j, 0, b - 1)], False)


# ─────────────────────────── 坡皮 ───────────────────────────

def lay(H, x, z, shut, mix, r, long=1.22, deep=.92, lift=.03, flat=.12, cap=TOP + .012, sag=.10, dip=9., steep=1.):
    """在这些点上各裁一片，片子顺着 H(x, z) 的坡。shut(x, z)：不许盖到的地方；mix(x, z, 上沿的高, r)：用什么料（None 不贴）；
    cap：片子最高到哪，再高就在草面上翘出一道边（None：不高过它自己盖着的那一块坡）；sag：片子最多高出坡面多少，dip：最多低多少，再多就裁小。

    返回 [(面心, 半长, 半宽, 料)]，交给 place 去铺
    """
    n, e, out = len(x), .3, []
    if not n:
        return out
    gx, gz = (H(x + e, z) - H(x - e, z)) / (2 * e), (H(x, z + e) - H(x, z - e)) / (2 * e)
    g = np.hypot(gx, gz)
    cliff = np.clip((g - .85) / .5, 0, 1)                                                         # 陡过四十来度的地方，片子裁小（steep 倍），也不再歪着贴：大片斜搭着像木板
    turn = np.where(g > flat, np.arctan2(gx, -gz), r.uniform(0, 3.14, n)) + r.normal(0, .12, n) * (1 - .8 * cliff)     # 长边顺着等高线
    long, deep = long * (1 - (1 - steep) * cliff), deep * (1 - (1 - steep) * cliff)
    tx, tz = np.cos(turn), np.sin(turn)
    ln, wd = long * r.uniform(.84, 1.18, n) / 2, deep * r.uniform(.88, 1.12, n) / 2 / np.sqrt(1 + np.minimum(g, 1.4) ** 2) * 1.12
    U, V = (v.ravel()[None, :] for v in np.meshgrid((-1, 0, 1), (-1, 0, 1), indexing="ij"))
    for turn_ in range(5):                                                                        # 弯得厉害、碰着台帮的地方，片子缩小
        px, pz = x[:, None] + (tx * ln)[:, None] * U - (tz * wd)[:, None] * V, z[:, None] + (tz * ln)[:, None] * U + (tx * wd)[:, None] * V
        v = H(px, pz)
        c, ca, cb = v.mean(1), (v * U).sum(1) / 6, (v * V).sum(1) / 6
        up = (c[:, None] + ca[:, None] * U + cb[:, None] * V - v).max(1)                           # 片子最多高出坡面多少
        hit = shut(px, pz).any(1)
        y = c - np.maximum(up - .03, 0) * .8
        y -= np.maximum(y + abs(ca) + abs(cb) - (v.max(1) + .012 if cap is None else cap), 0)
        low = (v - y[:, None] - ca[:, None] * U - cb[:, None] * V).max(1)
        bad = (up > sag) | (low > dip) | hit
        if not bad.any() or turn_ == 4:
            break
        ln, wd = np.where(bad, ln * .76, ln), np.where(bad, wd * .80, wd)
    cap = v.max(1) + .012 if cap is None else np.full(n, cap)
    for i in np.flatnonzero(~hit):
        y = c[i] - max(up[i] - .03, 0) * .8 + r.uniform(lift * .6, lift)
        y -= max(y + abs(ca[i]) + abs(cb[i]) - cap[i] - r.uniform(-.006, .006), 0)
        state = mix(x[i], z[i], y + .8 * (abs(ca[i]) + abs(cb[i])), r)
        if not state:
            continue
        out.append((np.array((x[i], y, z[i])), np.array((tx[i] * ln[i], ca[i], tz[i] * ln[i])), np.array((-tz[i] * wd[i], cb[i], tx[i] * wd[i])), state))
    return out


def place(w, plates, thick=.17, under=None):
    """铺片子。一片压一片，压在底下一点也露不出来的先拣掉。under(x, z)：底下方块的顶；给了就让侧面竖直往下切，一片多厚看它离底下多远：贴着地的薄，悬着的一直垂到土上，不漏黑洞"""
    if not plates:
        return 0
    C, A, B = (np.array([p[i] for p in plates]) for i in range(3))
    U, V = (v.ravel() for v in np.meshgrid((-.94, -.5, 0, .5, .94), (-.94, -.5, 0, .5, .94), indexing="ij"))
    det = A[:, 0] * B[:, 2] - A[:, 2] * B[:, 0]
    size, keep, bins = np.hypot(A[:, 0], A[:, 2]) + np.hypot(B[:, 0], B[:, 2]), np.ones(len(C), bool), {}
    for i, (x, _, z) in enumerate(C):
        bins.setdefault((math.floor(x), math.floor(z)), []).append(i)
    for i in np.argsort(C[:, 1]):
        a, b = math.floor(C[i, 0]), math.floor(C[i, 2])
        q = np.array([j for u in (-2, -1, 0, 1, 2) for v in (-2, -1, 0, 1, 2) for j in bins.get((a + u, b + v), ()) if j != i and keep[j]], int)
        q = q[np.hypot(C[q, 0] - C[i, 0], C[q, 2] - C[i, 2]) < size[q] + size[i]]
        if not len(q):
            continue
        p = C[i] + U[:, None] * A[i] + V[:, None] * B[i]
        dx, dz = p[:, 0][:, None] - C[q, 0], p[:, 2][:, None] - C[q, 2]
        s, t = (dx * B[q, 2] - dz * B[q, 0]) / det[q], (dz * A[q, 0] - dx * A[q, 2]) / det[q]
        over = (np.abs(s) < 1) & (np.abs(t) < 1) & (C[q, 1] + s * A[q, 1] + t * B[q, 1] > p[:, 1][:, None] + .003)
        keep[i] = not over.any(1).all()
    for i in np.flatnonzero(keep):
        if under:
            p = C[i] + U[:, None] * A[i] + V[:, None] * B[i]
            drop = np.array((0, np.clip((p[:, 1] - under(p[:, 0], p[:, 2])).max() + .02, .04, .8), 0))
        else:
            m = np.cross(B[i], A[i])
            m = m / np.linalg.norm(m)
            drop = m * math.copysign(thick * min(max((abs(m[1]) - .50) / .34, .30), 1), m[1])      # 越陡越薄，侧边不翘出一道厚棱
        F.affine(w, C[i] - A[i] - B[i], 2 * A[i], -drop, 2 * B[i], plates[i][3], anchor=C[i] + (0, .45, 0))
    return int(keep.sum())


def spread(box, gap, r):
    """错行的一片点，各自抖一抖"""
    x0, z0, x1, z1 = box
    a, b = np.meshgrid(np.arange(x0 + gap / 2, x1 + 1, gap), np.arange(z0 + gap / 2, z1 + 1, gap * .9), indexing="ij")
    a = a + (np.arange(a.shape[1]) % 2)[None, :] * gap / 2
    return tuple(v.ravel() + r.uniform(-.22, .22, v.size) * gap for v in (a, b))


DOTS = 10                                               # 补漏时一格看几点


def dots(slope):
    """一格 DOTS×DOTS 点，铺满全图"""
    (x0, z0, *_), m = slope.box, DOTS
    return np.meshgrid(x0 + (np.arange(slope.n[0] * m) + .5) / m, z0 + (np.arange(slope.n[1] * m) + .5) / m, indexing="ij")


def mend(w, slope, plates, shut, mix, r):
    """湖岸溪岸的补漏：坡面该盖住的地方，底下是哪一格方块的顶"""
    m, (x0, z0, *_) = DOTS, slope.box
    X, Z = dots(slope)
    H = slope.at(X, Z)
    want = (H > FACE + .04) & (H < TOP - .004) & ~shut(X, Z) & ~slope.cell(slope.road, X, Z)
    seen = np.full(slope.n, -62.)                                                                 # 每格方块的顶
    for i, j in np.argwhere(want.reshape(slope.n[0], m, slope.n[1], m).any((1, 3))):
        for y in (-60, -61, -62):
            s = w.get(x0 + int(i), y, z0 + int(j))
            if S.is_full(s) or "type=bottom" in s or "stairs" in s:
                seen[i, j] = y + (1. if S.is_full(s) else .5)
                break
    return darn(slope, plates, want, np.repeat(np.repeat(seen, m, 0), m, 1), shut, mix, r)


def darn(slope, plates, want, seen, shut, mix, r, cap=TOP + .012, sag=.10, dip=9.):
    """补漏：从天上往下看，坡面上还有哪里露着底下矮一截的方块或水，就补一小片，片子一遍比一遍小。want：该盖住的点；seen：每一点底下方块的顶；sag：低多少算漏。

    漏的多半是两处：平地与坡相接的那道缝，墙脚石根边上放不下大片的窄条
    """
    m, (x0, z0, *_) = DOTS, slope.box
    X, Z = dots(slope)
    H = slope.at(X, Z)

    def shade(new):
        for c, a, b, _ in new:
            e = np.abs(a[[0, 2]]) + np.abs(b[[0, 2]])
            i, j = (slice(max(int((c[k] - o - q) * m), 0), int((c[k] - o + q) * m) + 2) for k, o, q in ((0, x0, e[0]), (2, z0, e[1])))
            dx, dz, det = X[i, j] - c[0], Z[i, j] - c[2], a[0] * b[2] - a[2] * b[0]
            s, t = (dx * b[2] - dz * b[0]) / det, (dz * a[0] - dx * a[2]) / det
            seen[i, j] = np.where((np.abs(s) < 1) & (np.abs(t) < 1), np.maximum(seen[i, j], c[1] + s * a[1] + t * b[1]), seen[i, j])
    shade(plates)
    out, free = [], lambda p, q: np.zeros(np.shape(p), bool)                                       # 最小的一档只看面心：边上压进石头里两指，正好合缝
    for size, gap, stop in ((.62, .34, shut), (.44, .24, shut), (.32, .16, free)):
        bare = np.argwhere(want & (seen < H - sag - .01))
        bare = bare[r.permutation(len(bare))]
        at, near, e = [], np.zeros(H.shape, bool), math.ceil(gap * m) - 1
        for a, b in bare.tolist():                                                                # 点子隔开一点，一处窄缝只补一两片
            if not near[a, b]:
                at.append((a, b))
                near[max(a - e, 0):a + e + 1, max(b - e, 0):b + e + 1] = True
        if at:
            i, j = np.array(at).T
            new = lay(slope.at, X[i, j], Z[i, j], stop, mix, r, size, size * .8, lift=.012, cap=cap, sag=sag, dip=dip)
            shade(new)
            out += new
    return out


def brow(slope, near, side, r):
    """坡顶那道棱：平地伸出坎沿一掌，坡再往下落。留给补漏的碎片去填，一米里要挤十几片，花纹比坡面细一半，还一片一道黑边。
    所以先铺两排大的：一排从棱上挂下来，贴着坡；一排平着盖过坎沿，前口正好压在棱上"""
    X, Z, at, gap = slope.X, slope.Z, slope.at, .62
    gx, gz = at(X - .4, Z) - at(X + .4, Z), at(X, Z - .4) - at(X, Z + .4)
    g = np.hypot(gx, gz)
    ok = (slope.H > TOP - .02) & (g > .2) & ~side(X, Z)
    e = np.stack([gx[ok], gz[ok]], 1) / g[ok][:, None]                                             # 往坡下的方向
    step = np.arange(0, .5, .02)
    p = np.stack([X[ok], Z[ok]], 1)[:, None] + e[:, None] * step[None, :, None]
    fell = at(p[..., 0], p[..., 1]) < TOP - .03                                                    # 顺着走，从哪里开始落
    out, taken = [], np.zeros((0, 2))
    for i in r.permutation(np.flatnonzero(fell.any(1))).tolist():
        q, a = p[i, fell[i].argmax()], math.atan2(e[i, 1], e[i, 0]) + float(r.normal(0, .06))
        if len(taken) and np.hypot(*(taken - q).T).min() < gap:
            continue
        taken, d, t, down = np.vstack([taken, q]), np.array((math.cos(a), math.sin(a))), np.array((-math.sin(a), math.cos(a))), .5
        q = q + d * float(r.uniform(-.04, .03))                                                    # 前后错开一点，棱才不是一条直线
        for _ in range(3):
            k = float(TOP - at(*(q + d * down))) / down                                            # 这一片盖住的一截有多陡
            down = .92 / math.sqrt(1 + k * k)
        if k < .5:
            continue
        n = len(taken) % 4
        for long in (1.22, .96, .74):
            c = q[None, None] + t * np.array((-.5, 0, .5))[:, None, None] * long + d * (np.array((0, .5, 1.)) * down)[None, :, None]
            if (TOP - k * down * np.array((0, .5, 1.)) - at(c[..., 0], c[..., 1])).max() < .15 and not near(c[..., 0], c[..., 1]).any():
                m = q + d * down / 2
                out.append((np.array((m[0], TOP - k * down / 2 + .003 + .003 * n, m[1])), np.array((t[0], 0, t[1])) * long / 2, np.array((d[0], -k, d[1])) * down / 2, "moss_block"))
                break
        for long, deep in ((1.22, .80), (.96, .66), (.74, .52)):
            c = q[None, None] + t * np.array((-.5, 0, .5))[:, None, None] * long - d * (np.array((0, .5, 1.)) * deep)[None, :, None]
            if at(c[..., 0], c[..., 1]).min() > TOP - .09 and not side(c[..., 0], c[..., 1]).any():
                m = q - d * (deep / 2 - .01)
                out.append((np.array((m[0], TOP + .003 + .002 * n, m[1])), np.array((t[0], 0, t[1])) * long / 2, np.array((d[0], 0, d[1])) * deep / 2, "moss_block"))
                break
    return out


def skin(w, slope, seed=0):
    """湖与溪的坡皮：上半截是苔，水线上下一带是湿泥，水下全是泥"""
    r = rand("坡皮", seed)
    beach = wave("滩", slope.H.shape, 4.5)
    near = lambda p, q: slope.cell(slope.built | slope.rill, p, q)
    side = lambda p, q: near(p, q) | slope.cell(slope.road, p, q)

    def mix(x, z, y, r):
        """上沿露出水面的都是苔，全在水下的才是泥；平缓的滩上，湿泥往上爬一掌。岸一陡，泥片翘出水面就是一块黑瓦片"""
        h, b = y - FACE, float(slope.at(x, z, beach))
        lean = max(abs(float(slope.at(x + .35, z) - slope.at(x - .35, z))), abs(float(slope.at(x, z + .35) - slope.at(x, z - .35)))) / .7
        return "mud" if h < (.22 * max(b - .2, 0) - .01 if lean < .34 else -.045) else "moss_block"

    out = brow(slope, near, side, rand("坡顶", seed))
    # 陡处点子隔得远，补一遍；水线一带用小片，岸脚才是软的；台帮、路边的窄缝再补小片。再深看不见，不铺
    for gap, size, only in ((.70, 1.0, "干"), (.40, .92, "陡"), (.45, .62, "水线"), (.39, .54, "边")):
        x, z = spread(slope.box, gap, r)
        h = slope.at(x, z)
        dip = np.minimum.reduce([slope.at(x + p, z + q) for p, q in ((.3, 0), (-.3, 0), (0, .3), (0, -.3))])
        ok = (h > BED + .05) & (dip < TOP - .02) & (h < TOP - .012) & ~side(x, z)
        if only == "干":
            ok &= h > FACE + .10
        elif only == "陡":
            fall = np.maximum(abs(slope.at(x + .3, z) - slope.at(x - .3, z)), abs(slope.at(x, z + .3) - slope.at(x, z - .3))) / .6
            ok &= (h > FACE - .05) & (fall > 1.0)
        elif only == "水线":
            ok &= (h <= FACE + .22) & (h >= FACE - .66)
        else:
            ok &= np.logical_or.reduce([side(x + p, z + q) for p, q in ((.6, 0), (-.6, 0), (0, .6), (0, -.6))])
        x, z = x[ok], z[ok]
        out += lay(slope.at, x, z, near, mix, r, 1.22 * size, .92 * size, steep=.62)
    return place(w, out + mend(w, slope, out, near, mix, r))


def tuck(w, at, cells):
    """垫在坡皮底下的半砖是石头的，拐角处总有几块伸出一角，草坡里冒出一点灰：外头再套一层苔。cells：(x, 半砖的顶, z)；at：坡面的高"""
    rim = np.array([(a, b) for a in np.linspace(0, 1, 5) for b in np.linspace(0, 1, 5) if {a, b} & {0, 1}])
    for x, y, z in cells:
        if (at(*(rim + (x, z)).T) < y + .03).any():
            F.box(F._World(w), "moss_block", (x + .5, y - .25, z + .5), (1.012, .512, 1.012), anchor=(x + .5, y + .3, z + .5))


def lip(w, slope, shut, seed=0):
    """曲水上段：水面与草地平。水边一圈苔，薄薄翻进水里，把方格的渠口盖成一条弯岸；渠底斜下去，是湿泥和石子"""
    run = slope.land.spring
    if run is None:
        return 0
    r, wob = rand("渠边", seed), wave("渠边", slope.H.shape, 1.6)

    def off(x, z):
        return run.off(x, z) + .10 * slope.at(x, z, wob)

    def H(x, z):
        s = off(x, z)
        up = BRIM + .135 * np.clip(s / .28, 0, 1) - .06 * np.clip((s - .42) / .35, 0, 1)              # 先高出草面两分，再斜进草里
        return np.where(s > 0, up, np.maximum(BRIM + 1.05 * s, SILL + .03))

    def mix(x, z, y, r):
        if float(off(x, z)) < -.14 and y < BRIM - .045:                                          # 片子一斜，角就翘出水面：上沿全在水下的才用泥
            return None if r.random() < .12 else "mud"
        return "moss_block"

    lo, hi, brook = run.line[:, :2].min(0) - 3, run.line[:, :2].max(0) + 4, set(slope.land.brook)
    wet = lambda x, z: np.array([(math.floor(p), math.floor(q)) in brook for p, q in zip(x, z)], bool)         # 岸线弯，渠是方格：格子的角伸到岸线外头，露着方方的水洞，也盖上
    out = []
    for gap, size, a, b in ((.44, .66, -.80, .62), (.24, .38, -.28, .30)):
        x, z = spread((lo[0], lo[1], hi[0], hi[1]), gap, r)
        s = off(x, z)
        ok = (s > a) & ((s < b) | (s < 1.25) & wet(x, z)) & ~shut(x, z)
        out += lay(H, x[ok], z[ok], shut, mix, r, 1.22 * size, .92 * size, lift=.012, flat=.05, cap=TOP + .03)
    return place(w, out, thick=.10)


def shoulder(w, slope, roads):
    """石板路临坡的一边培一道土：坡从路沿就往下落，立砖要露出半截，垫底方块的角也戳在外面；草从坡上斜着长到砖跟前，只让砖露个头。

    roads：[(中线 K.Trace, 立砖的外皮离中线多远)]
    """
    r, out, far = rand("路肩"), [], reach(slope.road)
    for T, hw in roads:
        past = lambda x, z: np.sqrt(((np.stack([x, z], -1)[..., None, :] - T.q) ** 2).sum(-1)).min(-1) - hw      # 出了砖外皮多远
        H = lambda x, z: np.maximum(slope.at(x, z), TOP + .01 - 1.5 * np.clip(np.minimum(past(x, z), slope.at(x, z, far)), 0, None))
        shut = lambda x, z: (past(x, z) < -.05) | slope.cell(slope.built | slope.rill, x, z)
        for side in (1, -1):
            for d in (.09, .26, .43, .60):
                p = np.array([(lambda c, t, n: c + n * side * (hw + d))(*T.at(s + r.uniform(-.08, .08))) for s in np.arange(.1, T.n, .30)])
                x, z = p[:, 0], p[:, 1]
                ok = (slope.at(x, z) < H(x, z) - .02) & ~shut(x, z)
                out += lay(H, x[ok], z[ok], shut, lambda *_: "moss_block", r, .80, .48, lift=.012)
    return place(w, out)


# ─────────────────────────── 岸边零石 ───────────────────────────

# 零石借石头库里的小块（kit/stone.py），和石矶、湖石是同一种石：(哪一种, 横高深各缩到多少, 石心比原点高多少)
KINDS = {"扁": ("扁", (.60, .75, .60), -.03), "片": ("扁", (.70, .48, .62), -.03), "长": ("扁", (.86, .80, .56), -.03), "小": ("子", (.62, .60, .60), .14),
         "方": ("平", (.50, .52, .48), 0), "墩": ("平", (.58, .68, .56), 0), "尖": ("尖", (.46, .40, .44), .50)}


def rock(w, x, y, z, kind="扁", yaw=0., scale=1., seed=0, face=FACE, moss=.3):
    """一块零石：(x, y, z) 是石心的世界坐标。水线（face）上下一掌宽颜色发深，朝上的面偶尔披苔"""
    r = rand("零石", seed, round(x, 2), round(z, 2))
    name, size, up = KINDS[kind]
    size = np.array(size) * scale
    stone.lay(w, name, x, y - up * size[1], z, yaw + r.normal(0, 4), size, bool(r.integers(2)), seed=int(r.integers(97)), wet=face, moss=moss, low=face, core=False)
