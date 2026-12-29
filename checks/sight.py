"""看得见吗：从人眼往外打直线，数湖面露出几成、某一处望不望得到。

「先藏后见」「石后独梅」「隔湖望亭」这些关系，都靠这里逐格验。
"""

import math

import numpy as np
from numba import njit

from core import states as S
from core.seen import model
from core.shape import WATER
from core.turn import affine, corners
from core.world import BUILD

EYE = 1.62


def _dense(state):
    """这种方块挡不挡视线：整块、半砖、楼梯、树叶算挡；栅栏、藤、花草、花格不算"""
    n = S.name_of(state)
    if n in S.AIRS or n in ("water", "barrier", "light"):
        return False
    return S.is_full(state) or S.has_tag(n, "leaves") or S.has_tag(n, "slabs") or S.has_tag(n, "stairs")


@njit(cache=True)
def _clear(m, ax, ay, az, bx, by, bz):
    """两点之间有没有被挡住（不算两头所在的格子）"""
    dx, dy, dz = bx - ax, by - ay, bz - az
    n = math.sqrt(dx * dx + dy * dy + dz * dz)
    if n < 1e-9:
        return True
    dx, dy, dz = dx / n, dy / n, dz / n
    x, y, z = int(math.floor(ax)), int(math.floor(ay)), int(math.floor(az))
    ex, ey, ez = int(math.floor(bx)), int(math.floor(by)), int(math.floor(bz))
    big = 1e30
    sx, sy, sz = (1 if dx > 0 else -1), (1 if dy > 0 else -1), (1 if dz > 0 else -1)
    tx = ((x + (sx > 0)) - ax) / dx if dx != 0 else big
    ty = ((y + (sy > 0)) - ay) / dy if dy != 0 else big
    tz = ((z + (sz > 0)) - az) / dz if dz != 0 else big
    qx, qy, qz = (abs(1 / dx) if dx != 0 else big), (abs(1 / dy) if dy != 0 else big), (abs(1 / dz) if dz != 0 else big)
    X, Y, Z = m.shape
    while True:
        if tx < ty and tx < tz:
            t = tx; x += sx; tx += qx
        elif ty < tz:
            t = ty; y += sy; ty += qy
        else:
            t = tz; z += sz; tz += qz
        if t >= n or (x == ex and y == ey and z == ez):
            return True
        if not (0 <= x < X and 0 <= y < Y and 0 <= z < Z):
            return True
        if m[x, y, z]:
            return False


@njit(cache=True)
def _count(m, a, targets):
    n = 0
    for i in range(targets.shape[0]):
        n += _clear(m, a[0], a[1], a[2], targets[i, 0], targets[i, 1], targets[i, 2])
    return n


@njit(cache=True)
def _fill(m, a, t, drop):
    """看得见的水平小片（一格见方，比眼睛低 drop）合起来张多大的立体角"""
    s = 0.0
    for i in range(t.shape[0]):
        if _clear(m, a[0], a[1], a[2], t[i, 0], t[i, 1], t[i, 2]):
            s += drop / ((t[i, 0] - a[0]) ** 2 + drop ** 2 + (t[i, 2] - a[2]) ** 2) ** 1.5
    return s


# 一幅画面（竖直视野 70 度、16:9）张的立体角：湖面占眼前多少，就拿它作分母
SCREEN = 4 * math.asin(math.sin(math.radians(35)) * math.sin(math.atan(math.tan(math.radians(35)) * 16 / 9)))


class Sight:
    def __init__(self, w):
        self.w, self.o = w, np.array(w.o, float)
        self.m = np.array([_dense(p) for p in w.pal])[w.g]

    def seen(self, eye, cells):
        """从 eye（世界坐标）能看见 cells（世界格子，取格心）里的几成"""
        t = np.array(cells, float).reshape(-1, 3) + .5 - self.o
        return _count(self.m, np.array(eye, float) - self.o, t) / max(len(t), 1)

    def sees(self, eye, points):
        """从 eye 能看见这些点（世界连续坐标）里的几成"""
        t = np.array(points, float).reshape(-1, 3) - self.o
        return _count(self.m, np.array(eye, float) - self.o, t) / max(len(t), 1)

    def pieces_of(self, part):
        """某个部件名下的细件：每件取中心、上沿和两头。封土、碑、刻字这些没有方块的东西，要这样量才量得着"""
        out = []
        for d in self.w.displays:
            if d["part"] == part:
                t, M = body(d)
                out += [tuple(t + M @ p) for p in ((.5, .5, .5), (.5, .98, .5), (.05, .5, .5), (.95, .5, .5))]
        return out

    def fills(self, eye, cells):
        """站在 eye，这些水面格（看的是水面上沿）占去一幅画面的几成。远处的水斜得只剩一线，按格数算会虚高"""
        t = np.array(cells, float) + (.5, .9, .5) - self.o
        a = np.array(eye, float) - self.o
        return _fill(self.m, a, t, a[1] - t[0, 1]) / SCREEN if len(t) else 0.0

    def cells_of(self, part, pred=None):
        """某个部件名下的全部格子（可再按方块名筛）；掏空的那些格也记在它名下，不算"""
        w = self.w
        if part not in w._part_idx:
            return []
        own = (w.own == w._part_idx[part]) & (w.g > 0)
        if pred:
            own &= np.array([pred(S.name_of(p)) for p in w.pal])[w.g]
        return [tuple(int(v) for v in np.array(c) + w.o) for c in np.argwhere(own)]


def body(d):
    """细件的一角和三条棱（世界坐标）：单位立方体里的点 p 落在 t + M @ p"""
    M, t = affine([d])
    return t[0], M[0]


# 枝叶、花草、藤和布幔，人可以拨开走过去。竹竿 bamboo 的模型只有两三个像素粗，下面量的是整格的盒子，量了也不作数，一并放行
LOOSE = WATER | {"pink_petals", "azalea", "flowering_azalea", "vine", "cave_vines", "cave_vines_plant", "short_grass", "tall_grass", "fern", "large_fern", "dead_bush", "bamboo"}


def loose(state):
    n = S.name_of(state)
    return n in LOOSE or S.has_tag(n, "leaves") or n.endswith(("_wool", "_carpet"))


@njit(cache=True)
def _leave(inv, t, foot, near, rise, r):
    """near 里的每一对 (第几格, 第几件)：从 foot 直起 rise 高的一根线，走到几成处才出了那一件；碰不着的是 -1。往四面挪开 r 各再试一次"""
    out = np.full(len(near), -1.)
    for n in range(len(near)):
        i, j = near[n]
        for dx, dz in ((0., 0.), (r, 0.), (-r, 0.), (0., r), (0., -r)):
            a, b = 0., 1.
            for k in range(3):                                                    # 换到那一件自己的单位立方体里，三对面各夹出一段
                p = inv[j, k, 0] * (foot[i, 0] + dx - t[j, 0]) + inv[j, k, 1] * (foot[i, 1] - t[j, 1]) + inv[j, k, 2] * (foot[i, 2] + dz - t[j, 2])
                v = inv[j, k, 1] * rise
                if v != 0:
                    a, b = max(a, min(-p / v, (1 - p) / v)), min(b, max(-p / v, (1 - p) / v))
                elif p < 0 or p > 1:
                    b = -1.
            if a <= b:
                out[n] = max(out[n], b)
    return out


def pierce(ds, at, lo, hi, r=0.):
    """站在 at 这些格子里（x, z, 脚底高×16），身子从脚底以上 lo 到 hi 的一截扎进了哪几件（往四面各探出 r）：[(第几格, 第几件, 高到脚底以上多少)]"""
    M, t = affine(ds)
    c, col = corners(ds), {}
    a, b = c.min(1) - (r, 0, r), c.max(1) + (r, 0, r)
    foot = np.array([(x + .5, h / 16 + lo, z + .5) for x, z, h in at])
    for i, (x, z, _) in enumerate(at):
        col.setdefault((x, z), []).append(i)
    (x0, _, z0), (x1, _, z1) = np.ceil(a - .5).astype(int).T, np.floor(b - .5).astype(int).T      # 罩得住哪几格的正中
    near = np.array([(i, j) for j in np.flatnonzero((x0 <= x1) & (z0 <= z1)) for x in range(x0[j], x1[j] + 1) for z in range(z0[j], z1[j] + 1) for i in col.get((x, z), ())
                     if a[j, 1] <= foot[i, 1] + hi - lo and foot[i, 1] <= b[j, 1]], int).reshape(-1, 2)
    out = _leave(np.linalg.inv(M), t, foot, near, float(hi - lo), float(r))
    return [(i, j, lo + f * (hi - lo)) for (i, j), f in zip(near.tolist(), out.tolist()) if f >= 0]


def hits(w, at, lo, hi, r, want):
    """站在 at 这些格子里，脚底以上 lo 到 hi 的身子扎进哪件硬的细件。want(细件, 三条边从小到大) 说哪些才算。
    返回 [(格子, 料, 部件, 高到脚底以上多少)]，一格里碰着几件的报最高的那件"""
    ds = [d for d in w.displays if want(d, sorted(map(abs, d["scale"]))) and not loose(d["state"])]
    at, out = sorted(at), {}
    if ds and at:
        for i, j, y in sorted(pierce(ds, at, lo, hi, r), key=lambda q: (q[0], -q[2], q[1])):
            out.setdefault(at[i], (S.name_of(ds[j]["state"]), ds[j]["part"], round(y, 2)))
    return [(q, *v) for q, v in out.items()]


def bumps(w, dist):
    """人站得到的地方，眼睛会不会正落在一件硬的细件里（吊灯当脸、走进石头肚子）"""
    return hits(w, dist, EYE, EYE, .2, lambda d, e: e[0] >= .06)


def snags(w, way):
    """路上有没有石头、木头挡过膝盖（走路一步迈得上 .6，再高就该绕）：格子空着，走过去身子却从它当中穿过"""
    return hits(w, way, .6, 1.5, .2, lambda d, e: e[0] >= .03)


ROCK = {"stone", "andesite", "tuff", "cobblestone", "mossy_cobblestone", "cobbled_deepslate", "smooth_basalt", "moss_block", "pale_moss_block"}


def ghosts(w, dist):
    """桌案床榻这些大件（板面长过两尺、宽过一尺，一尺 .32 米）挡不挡得住人：细件没有碰撞，忘了放屏障，人就从桌子当中穿过去。湖石的皮不算"""
    kind = dict(zip(w.parts, w.kind))
    rock = lambda d: S.name_of(d["state"]).removesuffix("_slab").removesuffix("_wall") in ROCK
    return hits(w, dist, .4, 1.2, 0, lambda d, e: e[1] > .33 and e[2] > .65 and kind[d["part"]] == BUILD and not rock(d))


def rocks(w, dist, most=.4):
    """石头挡不挡得住人：走得到的一格里，迈不上去的石头（比脚底高出 .62 格）占了四成，人就是从石头当中走过去的。石皮零零碎碎，一件一件量看不出来，
    所以每格竖一百根线，数有几根在膝盖以上碰着石头。坡上的苔皮不算：坡面本来就从脚边斜着上去。返回 [((x, z, 脚下多高), 占几成)]"""
    ds, feet = [d for d in w.displays if S.name_of(d["state"]).removesuffix("_slab").removesuffix("_wall") in ROCK and "坡皮" not in d["part"]], {}
    for x, z, h in dist:
        feet.setdefault((x, z), []).append(h / 16)
    if not ds:
        return []
    c, (M, t), box = corners(ds), affine(ds), np.array([model(d["state"])[0] for d in ds], float)
    lo, hi, near = c.min(1), c.max(1), {}
    for i, (a, b, y0, y1) in enumerate(zip(np.floor(lo).astype(int).tolist(), np.floor(hi).astype(int).tolist(), lo[:, 1].tolist(), hi[:, 1].tolist())):
        for q in ((x, z) for x in range(a[0], b[0] + 1) for z in range(a[2], b[2] + 1)):
            if any(y0 < y + 1.2 and y1 > y + .62 for y in feet.get(q, ())):
                near.setdefault(q, []).append(i)
    inv, g, out = np.linalg.inv(M), (np.stack(np.meshgrid(range(10), range(10)), -1).reshape(-1, 2) + .5) / 10, []
    for (x, z), i in sorted(near.items()):
        p = np.stack([x + g[:, 0], 0 * g[:, 0], z + g[:, 1]], -1)[None] - t[i][:, None]
        o, v = np.einsum("nij,nkj->nki", inv[i], p), inv[i][:, None, :, 1]                               # 竖线上高 y 的一点，在这件自己的盒子里是 o + v·y
        with np.errstate(divide="ignore", invalid="ignore"):
            a, b = (box[i][:, None, :3] - o) / v, (box[i][:, None, 3:] - o) / v
        low, top = np.fmin(a, b).max(-1), np.fmax(a, b).min(-1)
        for y in feet[x, z]:
            share = float(((low < top) & (low < y + 1.2) & (top > y + .62)).any(0).mean())
            if share >= most:
                out.append(((x, z, round(y * 16)), round(share, 2)))
    return out


def eye(x, z, stand):
    return x + .5, stand + EYE, z + .5


GUARD = {"太湖石组"}                                                         # 假山平台边上的石肩只有细件，踩上去就漏下去：有意拦着


def glass(w, dist, wide=.95):
    """看不见的墙：人走到跟前，一步迈不上去的高度往上什么也没有，却被屏障顶住。细件没有碰撞，挡人全靠屏障，所以立了屏障的地方，一定要看得见栏杆、窗扇或石头。

    从屏障底下一尺看起，看到头顶；比坐槛还矮的不算。wide 是一格里空着多宽才算：整格空着才报；量栏杆这种该做满的，收窄了用。
    返回 [((x, y, z), 从哪一格走来, 空着多宽)]，y 是屏障起头的那一层
    """
    blank, todo = {"barrier", "light", *S.AIRS}, {}
    for x, z, h in dist:
        y0, y1 = math.floor(h / 16 + .6), math.floor(h / 16 + 1.79)                                      # 从一步迈不上去的那一层，到头顶
        for dx, dz in S.DIRS.values():
            col = [w.name(x + dx, y, z + dz) for y in range(y0, y1 + 1)]
            if "barrier" in col and blank.issuperset(col) and w.parts[w.own[w.at_idx(x + dx, y := y0 + col.index("barrier"), z + dz)]] not in GUARD:
                todo.setdefault((x + dx, z + dz), []).append((y, h / 16, dx, dz))
    near, ds = {c: [np.zeros((0, 3))] for c in todo}, w.displays                                         # 那几格 → 附近细件上的点
    if todo and ds:
        c, (M, t) = corners(ds), affine(ds)
        for i, (a, b) in enumerate(zip(np.floor(c.min(1) - .4).astype(int).tolist(), np.floor(c.max(1) + .4).astype(int).tolist())):
            if at := [q for x in range(a[0], b[0] + 1) for z in range(a[2], b[2] + 1) if (q := (x, z)) in near]:
                g = np.stack(np.meshgrid(*[np.linspace(0, 1, max(2, math.ceil(v / .08) + 1)) for v in np.linalg.norm(M[i], axis=0)]), -1).reshape(-1, 3)
                for q in at:
                    near[q].append(t[i] + g @ M[i].T)
    out = []
    for (x, z), ways in todo.items():
        p = np.concatenate(near[x, z]) - (x + .5, 0, z + .5)
        for y, foot, dx, dz in ways:
            deep, side = p[:, 0] * dx + p[:, 2] * dz, p[:, 0] * dz + p[:, 2] * dx                        # 往里多深、偏左偏右多少，都从格心量
            here = side[(p[:, 1] > max(foot, y - .7) + .35) & (p[:, 1] < foot + 1.8) & (deep > -.85) & (deep < .7) & (abs(side) < .5)]
            gap = float(np.diff(np.sort([-.5, *here, .5])).max())
            if gap >= wide:
                out.append(((x, y, z), (x - dx, z - dz), round(gap, 2)))
    return out


def pits(g, deep=.30, n=10):
    """平地路边的深坑：路踩着的格子和挨着的一圈，方块换成了看不见的（坡从路沿起，见 waterside.build），上头就该有路面或坡皮。十公分看一点，
    从上往下望，头一样看得见的东西比那一处该有的地面低过 deep，就是坑：人踩不下去，眼睛会掉进去。返回 [(x, z, 低多少)]，一格报最深的一点"""
    from config import site_plan as P
    w, slope, at = g.w, g.land.slope, set()
    for x, z in set().union(*g.routes.values()):
        if g.ground(x, z) == P.GRASS:
            at |= {(x + a, z + b) for a in (-1, 0, 1) for b in (-1, 0, 1)}
    at = sorted(c for c in at if g.ground(*c) == P.GRASS and w.name(c[0], P.GRASS, c[1]) in ("barrier", *S.AIRS) and w.is_air(c[0], P.GRASS + 1, c[1]))
    u = (np.arange(n) + .5) / n
    p = np.array([(x + a, z + b) for x, z in at for a in u for b in u]).reshape(-1, 2)
    under = lambda x, z: next((y + (1. if S.is_full(w.get(x, y, z)) else .5) for y in range(P.GRASS - 1, P.YMIN, -1) if w.name(x, y, z) not in ("barrier", *S.AIRS)), P.YMIN)
    top, of = np.repeat([float(under(*c)) for c in at], n * n), {c: i for i, c in enumerate(at)}
    M, t = affine(w.displays)
    c = corners(w.displays)
    lo, hi = c.min(1), c.max(1)
    for i in np.flatnonzero((hi[:, 1] > P.GRASS - .2) & (lo[:, 1] < P.GRASS + 1.3)):               # 看的是地面：树冠、屋檐不算
        for q in {(x, z) for x in range(math.floor(lo[i, 0]), math.floor(hi[i, 0]) + 1) for z in range(math.floor(lo[i, 2]), math.floor(hi[i, 2]) + 1)} & of.keys():
            k = slice(of[q] * n * n, (of[q] + 1) * n * n)
            inv = np.linalg.inv(M[i])
            e, v = (np.c_[p[k, 0], np.zeros(n * n), p[k, 1]] - t[i]) @ inv.T, inv[:, 1]               # 换到它自己的单位立方体里，三对面各夹出一段
            v = np.where(abs(v) < 1e-9, 1e-9, v)
            y0, y1 = np.minimum(-e / v, (1 - e) / v).max(1), np.maximum(-e / v, (1 - e) / v).min(1)
            top[k] = np.where((y0 <= y1) & (y0 < P.GRASS + 1.3), np.maximum(top[k], y1), top[k])
    want = np.minimum(slope.at(p[:, 0], p[:, 1]), P.GRASS + 1)
    low = (want - top).reshape(-1, n * n)
    return [(round(float(p[i * n * n + j, 0]), 2), round(float(p[i * n * n + j, 1]), 2), round(float(low[i, j]), 2)) for i, j in enumerate(low.argmax(1)) if low[i, j] > deep]


def lake(g):
    """湖面的格子：不含溪尾与深潭，也不含园门内那一湾南溪（「這一灣流水」本来就该先看见）"""
    from config import site_plan as P
    from landscape.terrain import closed, fill
    m = fill(closed(P.LAKE), *g.land.o, g.land.shape) & g.land.water
    x0, z0, x1, z1 = P.SOUTH_ARM
    all_ = ((int(i) + g.land.o[0], P.WATER, int(j) + g.land.o[1]) for i, j in np.argwhere(m))
    return [(x, y, z) for x, y, z in all_ if not (x0 <= x <= x1 and z0 <= z <= z1)]
