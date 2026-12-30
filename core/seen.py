"""人站在一处，每件细件露出来多大。

细件不设上限，可每画一件都要花时间（真客户端开着光影，一件每帧约两万条指令），原版又不管前面有没有东西挡着，只认「离多远就不画」。
量过：站在一处，大小够得上看的有十来万件，没被墙、被山、被别的细件挡住的不到三万。所以这里离线算好，游戏里照着放（core/mount.py）：
把人能到的地方分成一片一片（zones）。先从每一片往四面八方撒一遍线，记下望得到哪些格子（glance）；
落在这些格子里的细件，再逐件从这一片里挑几双眼睛，朝它放线，算它平均露出几个像素（worth）。
"""

import math
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

import numpy as np
from numba import njit

from core import states as S
from core.turn import affine

SCALE = 1080 / 2 / math.tan(math.radians(35))                                     # 一米长的东西在一米外占多少像素（1080p，七十度视角）
PIXELS = 3                                                                        # 门槛：平均露出来几个像素见方，才值得画
THIN = 2                                                                          # 窄的那一头不到几个像素，就算细得若有若无
LEAST, FAR = 3, 160                                                               # 再小的东西，走到三格以内也够门槛；最远从园子这头望到那头
APART, STEPS, BLOCK = 3.5, 2, 12                                                  # 地上两片的当中至少隔几格；每片替人多看几步，走到下一片之前就放好了；十二格见方的几片合成一块
SKY = 16, 10                                                                      # 天上每片几格见方、几格高。量过十二到二十格见方的，看得见却没放的一样多，都是位子不够，不是片子太大
POND = 8, 5                                                                       # 贴着水面的那一层单铺，片小一半：檐下的椽子、坐槛栏杆，高一点低一点看见的就不一样。
                                                                                  # 从前这一层漏了，在池上划船、泅水、低低地飞，照的是头顶十格高处的单子，檐下的椽子缺一两成
AFOOT, AFLOAT = 4, 6.2                                                            # 离地上哪一片的当中这么近，就算站在那一片里；没有，离水面上哪一片这么近，就算在水面上；再没有就是飞起来了
TALL, HIGHER = 1.62, 2.7                                                          # 人眼离脚底多高；跳起来、镜头跟在身后时有多高
FEW, MANY, MORE = 8, 64, 512                                                      # 一件从一片里看，最少最多放几条线；近处的大件常常只露出一道边，一条都没通的，再多试到这么多条
SIZE, WIDE = 3.2, 16 / 3                                                          # 枝叶隔远了，几格见方的一小方并成一件替身（kit/afar.py）；摆的时候几格见方归一组（core/mount.py）。
                                                                                  # 都是十六的整分，一组不会跨在两个区块上
RAYS, SLACK = 1_000_000, .6                                                       # 每一片往四面八方撒几条线；细件占的格子放宽多少再对
ALL, LOW, HIGH = 1, 2, 3                                                          # 一格里挡不挡视线：整格、下半格、上半格


def walls(w):
    """每格挡住视线的部分：整块的挡一格，半砖和楼梯只算那实心的一半，叶子、玻璃、栅栏都算透的"""
    def of(p):
        n, q = S.parse(p)
        if S.is_full(p):
            return 0 if S.has_tag(n, "leaves") or "glass" in n or n in ("barrier", "light") else ALL
        if S.has_tag(n, "slabs"):
            return {"double": ALL, "top": HIGH}.get(q.get("type"), LOW)
        if S.has_tag(n, "stairs"):
            return HIGH if q.get("half") == "top" else LOW
        return 0
    return np.array([of(p) for p in w.pal], np.uint8)[w.g]


def model(state):
    """方块模型占一格里的哪一块 (x0,y0,z0,x1,y1,z1)，挡不挡视线。只认细件常用的几类，其余当作整格、不挡"""
    n, p = S.parse(state)
    if S.has_tag(n, "slabs"):
        a, b = {"double": (0, 1), "top": (.5, 1)}.get(p.get("type"), (0, .5))
        return (0, a, 0, 1, b, 1), True
    if S.has_tag(n, "walls") and all(p.get(k, "none") == "none" for k in ("north", "south", "east", "west")):
        return (.25, 0, .25, .75, 1, .75), True
    if S.has_tag(n, "fences") and all(p.get(k, "false") == "false" for k in ("north", "south", "east", "west")):
        return (.375, 0, .375, .625, 1, .625), True
    if S.has_tag(n, "trapdoors") and p.get("open") == "false":
        a = 0 if p.get("half") == "bottom" else .8125
        return (0, a, 0, 1, a + .1875, 1), False
    if n.endswith("_carpet"):
        return (0, 0, 0, 1, .0625, 1), False
    return (0, 0, 0, 1, 1, 1), S.is_full(state) and not S.has_tag(n, "leaves") and "glass" not in n


@njit(cache=True)
def _air(m):
    """从天上漫得进来的空格：封死的空腔不算"""
    X, Y, Z = m.shape
    out = np.zeros(m.shape, np.bool_)
    todo = [(x, Y - 1, z) for x in range(X) for z in range(Z) if not m[x, Y - 1, z]]
    for x, y, z in todo:
        out[x, y, z] = True
    while todo:
        x, y, z = todo.pop()
        for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            a, b, c = x + dx, y + dy, z + dz
            if 0 <= a < X and 0 <= b < Y and 0 <= c < Z and not m[a, b, c] and not out[a, b, c]:
                out[a, b, c] = True
                todo.append((a, b, c))
    return out


@njit(cache=True)
def _index(mid, ext, half, N, solid, shape):
    """每格里有哪些挡视线的细件：(每格的起点, 件号…)。斜放的盒子用它自己的三个面再筛一遍，不把外接方框里的空格也算上"""
    X, Y, Z = shape
    head = np.zeros(X * Y * Z + 1, np.int64)
    items, put = np.empty(0, np.int64), np.empty(0, np.int64)
    for go in range(2):
        if go:
            for i in range(X * Y * Z):
                head[i + 1] += head[i]
            items, put = np.empty(head[-1], np.int64), head[:-1].copy()
        for i in range(len(mid)):
            if not solid[i]:
                continue
            a0, a1, a2 = mid[i]
            for x in range(max(int(math.floor(a0 - ext[i, 0])), 0), min(int(math.floor(a0 + ext[i, 0])), X - 1) + 1):
                for y in range(max(int(math.floor(a1 - ext[i, 1])), 0), min(int(math.floor(a1 + ext[i, 1])), Y - 1) + 1):
                    for z in range(max(int(math.floor(a2 - ext[i, 2])), 0), min(int(math.floor(a2 + ext[i, 2])), Z - 1) + 1):
                        for k in range(3):
                            u, v, w = N[i, k]
                            if abs(u * (x + .5 - a0) + v * (y + .5 - a1) + w * (z + .5 - a2)) > (abs(u) + abs(v) + abs(w)) * .5 + half[i, k] + 1e-9:
                                break
                        else:
                            q = (x * Y + y) * Z + z
                            if go:
                                items[put[q]] = i
                                put[q] += 1
                            else:
                                head[q + 1] += 1
    return head, items


@njit(cache=True, nogil=True)
def _off(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


@njit(cache=True, nogil=True)
def _fits(q, heart):
    """站在 heart 这一片里，这一件是不是该用的那一档"""
    return q[3] == 0 or (_off(q, heart) <= abs(q[3])) == (q[3] > 0)


@njit(cache=True, nogil=True)
def _hidden(m, head, items, ball, Fi, t, lo, hi, mid, upto, swap, at, me, ax, ay, az, bx, by, bz):
    """从 a（细件 me 上的一点）往 b（人眼）走：0 通，1 被方块挡住，2 被别的细件挡住（那一件要在它自己画得到的远近以内才算；
    分远近两档的，还要是站在 at 这一片时用的那一档：石皮的两档贴着同一张面，不分开就互相挡）"""
    dx, dy, dz = bx - ax, by - ay, bz - az
    big = 1e30
    X, Y, Z = m.shape
    x, y, z = int(math.floor(ax)), int(math.floor(ay)), int(math.floor(az))
    sx, sy, sz = (1 if dx > 0 else -1), (1 if dy > 0 else -1), (1 if dz > 0 else -1)
    tx = ((x + (sx > 0)) - ax) / dx if abs(dx) > 1e-12 else big
    ty = ((y + (sy > 0)) - ay) / dy if abs(dy) > 1e-12 else big
    tz = ((z + (sz > 0)) - az) / dz if abs(dz) > 1e-12 else big
    qx, qy, qz = (abs(1 / dx) if abs(dx) > 1e-12 else big), (abs(1 / dy) if abs(dy) > 1e-12 else big), (abs(1 / dz) if abs(dz) > 1e-12 else big)
    n = 1 / math.sqrt(dx * dx + dy * dy + dz * dz)
    ux, uy, uz, s = dx * n, dy * n, dz * n, 0.
    while s < 1:
        e = min(tx, ty, tz, 1.)
        if 0 <= x < X and 0 <= y < Y and 0 <= z < Z:
            v = m[x, y, z]
            if v == ALL:
                return 1
            if v:
                p, q = ay + dy * s - y, ay + dy * e - y
                if (min(p, q) < .4999 if v == LOW else max(p, q) > .5001):
                    return 1
            c = (x * Y + y) * Z + z
            for k in range(head[c], head[c + 1]):
                gx, gy, gz = ball[k, 0] - ax, ball[k, 1] - ay, ball[k, 2] - az
                if gx * gx + gy * gy + gz * gz - (gx * ux + gy * uy + gz * uz) ** 2 > ball[k, 3]:      # 一条线要碰一百多件，绝大多数连外接球都没沾着
                    continue
                i = items[k]
                if i == me:
                    continue
                M, a0, a1 = Fi[i], 1e-9, 1.
                px, py, pz = ax - t[i, 0], ay - t[i, 1], az - t[i, 2]
                ok = True
                for r in range(3):
                    o = M[r, 0] * px + M[r, 1] * py + M[r, 2] * pz
                    d = M[r, 0] * dx + M[r, 1] * dy + M[r, 2] * dz
                    l, h = lo[i, r], hi[i, r]
                    if abs(d) < 1e-12:
                        if o < l or o > h:
                            ok = False
                            break
                        continue
                    u, g = (l - o) / d, (h - o) / d
                    if u > g:
                        u, g = g, u
                    a0, a1 = max(a0, u), min(a1, g)
                    if a0 >= a1:
                        ok = False
                        break
                if ok and (upto[i] > 1e8 or (mid[i, 0] - bx) ** 2 + (mid[i, 1] - by) ** 2 + (mid[i, 2] - bz) ** 2 <= upto[i] ** 2) and _fits(swap[i], at):
                    return 2
        s = e
        if tx <= ty and tx <= tz:
            x += sx
            tx += qx
        elif ty <= tz:
            y += sy
            ty += qy
        else:
            z += sz
            tz += qz
    return 0


@njit(cache=True)
def _next(r):
    """一串不重样的数（xorshift），次次运行都一样"""
    r ^= r << np.uint64(13)
    r ^= r >> np.uint64(7)
    return r ^ (r << np.uint64(17))


@njit(cache=True)
def _frac(r):
    return float(r >> np.uint64(11)) * 1.1102230246251565e-16


@njit(cache=True)
def _spot(r, A, v0, v1, v2):
    """在一件朝着 v 那边的面上随手取一点，露出多的面多取：(随机数, 点在模型盒子里的比例 u0 u1 u2, 朝着那边露出的面积 × v 的长度)"""
    f0, f1, f2 = A[0, 0] * v0 + A[0, 1] * v1 + A[0, 2] * v2, A[1, 0] * v0 + A[1, 1] * v1 + A[1, 2] * v2, A[2, 0] * v0 + A[2, 1] * v1 + A[2, 2] * v2
    f = abs(f0) + abs(f1) + abs(f2)
    r = _next(r)
    u0 = _frac(r)
    r = _next(r)
    u1 = _frac(r)
    r = _next(r)
    u2 = _frac(r)
    r = _next(r)
    w = _frac(r) * f
    if w < abs(f0):
        u0 = 1. if f0 > 0 else 0.
    elif w < abs(f0) + abs(f1):
        u1 = 1. if f1 > 0 else 0.
    else:
        u2 = 1. if f2 > 0 else 0.
    return r, u0, u1, u2, f


@njit(cache=True)
def _thin(F, lo, hi, v0, v1, v2, l, f):
    """细条远了只剩一线，若有若无：窄的那一头不到 THIN 个像素的，看得见的分量照宽窄的平方打折"""
    long = 1e-12
    for r in range(3):
        k = hi[r] - lo[r]
        a, b, c = F[0, r] * k, F[1, r] * k, F[2, r] * k
        long = max(long, a * a + b * b + c * c - ((a * v0 + b * v1 + c * v2) / l) ** 2)
    return min(1., (f / l / math.sqrt(long) * SCALE / l / THIN) ** 2)


@njit(cache=True)
def _on(F, t, lo, hi, u0, u1, u2):
    """模型盒子里的比例坐标落在世界的哪一点"""
    u0, u1, u2 = lo[0] + u0 * (hi[0] - lo[0]), lo[1] + u1 * (hi[1] - lo[1]), lo[2] + u2 * (hi[2] - lo[2])
    return F[0, 0] * u0 + F[0, 1] * u1 + F[0, 2] * u2 + t[0], F[1, 0] * u0 + F[1, 1] * u1 + F[1, 2] * u2 + t[1], F[2, 0] * u0 + F[2, 1] * u1 + F[2, 2] * u2 + t[2]


class Heap(NamedTuple):
    """整园的细件，算视线用：方块哪里挡视线、每格里有哪些细件，各件的矩阵、逆矩阵、平移、模型占的盒子、中心、三对面的面积向量，
    最远画到几格外（upto，石皮中间那一档写明了），远近两档怎么换（从哪一点量起 x y z，几格：正的是近的一档，负的是远的一档，0 不分），
    items 里各件的外接球（球心、半径的平方）：放线时先拿它粗筛"""
    m: np.ndarray
    head: np.ndarray
    items: np.ndarray
    F: np.ndarray
    Fi: np.ndarray
    t: np.ndarray
    lo: np.ndarray
    hi: np.ndarray
    mid: np.ndarray
    A: np.ndarray
    upto: np.ndarray
    swap: np.ndarray
    ball: np.ndarray


def heap(w, ds):
    F, t = affine(ds)
    kinds = {s: model(s) for s in {d["state"] for d in ds}}
    box, solid = np.array([kinds[d["state"]][0] for d in ds], float), np.array([kinds[d["state"]][1] for d in ds])
    lo, hi = box[:, :3].copy(), box[:, 3:].copy()
    m, t = walls(w), t - np.array(w.o, float)
    mid, half = np.einsum("nij,nj->ni", F, (lo + hi) / 2) + t, (hi - lo) / 2
    N = np.stack([np.cross(F[:, :, (k + 1) % 3], F[:, :, (k + 2) % 3]) for k in range(3)], 1)                     # 三对面的法线，长度是整格时的面积
    A = N * np.stack([(hi - lo)[:, (k + 1) % 3] * (hi - lo)[:, (k + 2) % 3] for k in range(3)], 1)[:, :, None]
    A *= np.sign(np.einsum("nkj,njk->nk", A, F))[:, :, None]                      # 都朝着正的那一头
    head, items = _index(mid, np.einsum("nij,nj->ni", np.abs(F), half), np.abs(np.einsum("nkj,njk->nk", N, F)) * half, N, solid, m.shape)
    e = F * ((hi - lo) / 2)[:, None, :]                                           # 三条半边
    r = np.sqrt(np.max([((e[:, :, 0] + p * e[:, :, 1] + q * e[:, :, 2]) ** 2).sum(1) for p in (1, -1) for q in (1, -1)], 0))
    ball = np.column_stack([mid, (r + 1e-3) ** 2])[items].astype(np.float32)              # 放宽一毫米，粗筛只许多放、不许错筛
    return Heap(m, head, items, F, np.linalg.inv(F), t, lo, hi, mid, A, np.array([d.get("upto", 1e9) for d in ds], float),
                np.array([trade(d) if "swap" in d else (0, 0, 0, 0) for d in ds], float) - (*w.o, 0), ball)


def trade(d):
    """分远近两档的，照哪一点量、几格以内用它（负的是几格以外用它）。整朵的花照自己那一点；枝叶、石皮照它落在的那一大方的当中，一组才换得齐。
    大方里的叶子离当中能偏得更远，换档的远近就放宽一小方，免得贴着眼睛的那几片早早换成了替身"""
    *c, r = d["swap"]
    if "one" in d:
        return *c, r
    return *((math.floor(v / WIDE) + .5) * WIDE for v in c), r + math.copysign(SIZE, r)


class Zones(NamedTuple):
    """人能到的地方，一片一片：各片的当中（脚底）；各片的眼睛，首尾相接；各片的眼睛从第几双起；各块从第几片起；地上的有几片；各片的眼睛离当中最远几格；
    地上的连同贴着水面的一共几片，再往后都是天上的"""
    heart: np.ndarray
    eyes: np.ndarray
    start: np.ndarray
    block: np.ndarray
    low: int
    rim: np.ndarray
    wet: int = 0

    def at(self, eye):
        """人眼在这里，算在哪一片：AFOOT 格以内有地上的，就是它；没有，AFLOAT 格以内有贴着水面的，就是它；再没有，就是天上离得最近的。
        游戏里照同一条规矩认（core/mount.py 的 near/find）"""
        d, a = np.linalg.norm(self.heart + (0, TALL, 0) - eye, axis=1), 0
        for b, most in ((self.low, AFOOT), (self.wet, AFLOAT), (len(d), np.inf)):
            if b > a and (b == len(d) or d[a:b].min() <= most):
                return a + d[a:b].argmin()
            a = max(a, b)


def zones(w, m, dist):
    """地上的：走得到的每一格都归离得最近的那个当中；每片再往外多走 STEPS 步，好提前放出来。
    贴着水面的：离地上各片都远的地方，铺矮矮一层（POND）。天上的：从那一层的顶上一层一层往上铺。这两样的眼睛在那一方里随手挑。
    屋檐那么高的地方也要有：从地上望不见的瓦面，飞起来头一眼就看见。都是数组坐标"""
    o, cells = np.array(w.o, float), sorted(dist)
    spots = np.array([(x + .5, h / 16, z + .5) for x, z, h in cells]) - o
    heart = spots[:1]
    for p in spots:
        if ((heart - p) ** 2).sum(1).min() >= APART ** 2:
            heart = np.vstack([heart, p])
    own, at, near = np.array([((heart - p) ** 2).sum(1).argmin() for p in spots]), {}, {}
    for i, (x, z, h) in enumerate(cells):
        at.setdefault((x, z), []).append((i, h))
    for i, (x, z, h) in enumerate(cells):
        near[i] = [j for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)) for j, k in at.get((x + dx, z + dz), ()) if abs(k - h) <= 20]
    air, all_, inside = _air(m), [], lambda p: all(0 <= v < n for v, n in zip(p, m.shape)) and air[tuple(p.astype(int))]
    for z, c in enumerate(heart):
        got = edge = set(np.flatnonzero(own == z).tolist())
        for _ in range(STEPS):
            edge = {j for i in edge for j in near[i]} - got
            got = got | edge
        here = spots[sorted(got)]
        eyes = np.vstack([here + (0, TALL, 0), *(p for p in here[::2] + (0, HIGHER, 0) if inside(p))])
        all_.append(((0, *np.floor(c / BLOCK).astype(int)), c, eyes))
    foot, r = int(np.median(spots[:, 1])), np.random.default_rng(0)
    off = lambda p: np.linalg.norm(heart + (0, TALL, 0) - p, axis=1).min() > AFOOT - 1                                                        # 离岸近的，照地上的片算
    for kind, (wide, tall), layers, ok in ((1, POND, (foot,), off), (2, SKY, range(foot + POND[1], m.shape[1] - SKY[1] // 2, SKY[1]), lambda p: True)):
        lo, hi, size = spots.min(0) - wide, spots.max(0) + wide, np.array([wide, tall, wide])
        for x, z in np.ndindex(*np.ceil((hi - lo) / wide).astype(int)[[0, 2]]):
            for y in layers:
                a = np.array([lo[0] + x * wide, y, lo[2] + z * wide])
                eyes = [p for p in a + r.uniform(-1, size + 1, (96, 3)) if inside(p) and ok(p)][:48]
                if len(eyes) > 8:                                                 # 整个埋在山里、树里的不要
                    all_.append(((kind, x // 2, y, z // 2), a + size / 2 - (0, TALL, 0), np.array(eyes)))
    all_.sort(key=lambda q: q[0])
    return Zones(np.array([q[1] for q in all_]), np.vstack([q[2] for q in all_]), np.cumsum([0] + [len(q[2]) for q in all_]),
                 np.array([0] + [k for k in range(1, len(all_)) if all_[k][0] != all_[k - 1][0]] + [len(all_)]), len(heart),
                 np.array([np.linalg.norm(e - c - (0, TALL, 0), axis=1).max() for _, c, e in all_]), sum(q[0][0] < 2 for q in all_))


def glance(h, z, rays=RAYS):
    """从每一片望得到哪些细件，(片, 件) 的表，八件压成一个字节。只拿整块方块当墙，撒的线又密，宁可多算不漏：窗洞、门洞里露出一角的也在里头"""
    ext = np.einsum("nij,nj->ni", np.abs(h.F), (h.hi - h.lo) / 2) + SLACK
    a, b = (np.clip(np.floor(v), 0, np.array(h.m.shape) - 1).astype(np.int32) for v in (h.mid - ext, h.mid + ext))
    with ThreadPoolExecutor() as pool:
        return np.array(list(pool.map(lambda k: np.packbits(_glance(h.m, z.eyes, z.start[k], z.start[k + 1], rays, a, b)), range(len(z.heart)))))


@njit(cache=True, nogil=True)
def _glance(m, eyes, e0, e1, rays, a, b):
    """这一片的眼睛一共放 rays 条线，匀着撒满四面八方；线走过的格子、撞上的那一格都记下来。返回每一件沾没沾着"""
    X, Y, Z = m.shape
    seen, out = np.zeros(m.shape, np.bool_), np.zeros(len(a), np.bool_)
    big, r = 1e30, _next(np.uint64(e0 * 7919 + 88172645463325252))
    for k in range(rays):
        r = _next(r)
        e, dy, turn = e0 + int(_frac(r) * (e1 - e0)), 1 - (2 * k + 1) / rays, k * 2.399963229728653
        flat = math.sqrt(1 - dy * dy)
        dx, dz = flat * math.cos(turn), flat * math.sin(turn)
        px, py, pz = eyes[e, 0], eyes[e, 1], eyes[e, 2]
        x, y, z = int(math.floor(px)), int(math.floor(py)), int(math.floor(pz))
        sx, sy, sz = (1 if dx > 0 else -1), (1 if dy > 0 else -1), (1 if dz > 0 else -1)
        qx, qy, qz = (abs(1 / dx) if dx else big), (abs(1 / dy) if dy else big), (abs(1 / dz) if dz else big)
        tx, ty, tz = (x + 1 - px if dx > 0 else px - x) * qx, (y + 1 - py if dy > 0 else py - y) * qy, (z + 1 - pz if dz > 0 else pz - z) * qz
        while 0 <= x < X and 0 <= y < Y and 0 <= z < Z:
            seen[x, y, z] = True
            if m[x, y, z] == ALL or min(tx, ty, tz) > FAR:
                break
            if tx <= ty and tx <= tz:
                x += sx
                tx += qx
            elif ty <= tz:
                y += sy
                ty += qy
            else:
                z += sz
                tz += qz
    for i in range(len(a)):
        out[i] = seen[a[i, 0]:b[i, 0] + 1, a[i, 1]:b[i, 1] + 1, a[i, 2]:b[i, 2] + 1].any()
    return out


def worth(h, z, ids, sure=None, can=None):
    """(件, 片) 的表：站在这一片里，ids 里的这一件平均露出几个门槛那么大。sure：这么近以内的，再小也算够得上看。can：glance 的表，一格一格分开算的时候先算好传进来"""
    out, mid = np.zeros((len(ids), len(z.heart)), np.float32), z.heart + (0, TALL, 0)
    _worth(*h, np.asarray(ids), out, z.eyes, z.start, mid, z.rim, np.zeros(len(h.F)) if sure is None else sure, glance(h, z) if can is None else can)
    return out


@njit(cache=True, nogil=True)
def _worth(m, head, items, F, Fi, t, lo, hi, mid, A, upto, swap, ball, ids, out, eyes, start, heart, rim, sure, can):
    small = PIXELS * PIXELS
    for g in range(len(ids)):
        i = ids[g]
        whole = math.sqrt((A[i] ** 2).sum())                                      # 正对着人最大能露多少
        for z in range(len(heart)):
            if not (can[z, i >> 3] >> (7 - (i & 7))) & 1:
                continue
            close = _off(mid[i], heart[z]) - rim[z]
            full = whole * (SCALE / max(close, 2.)) ** 2 / small
            if close <= min(FAR, upto[i]) and (full >= 1 or close <= max(sure[i], LEAST)) and _fits(swap[i], heart[z]):
                tries = MANY if sure[i] > 0 else int(min(max(full, FEW), MANY))
                more = int(min(max(full, tries), MORE))
                out[g, z] = _look(m, head, items, ball, Fi, t, lo, hi, F, mid, A, upto, swap, heart[z], i, eyes, start[z], start[z + 1], tries, more, sure[i], small) / small


@njit(cache=True, nogil=True)
def _look(m, head, items, ball, Fi, t, lo, hi, F, mid, A, upto, swap, at, i, eyes, e0, e1, tries, more, sure, small):
    """从 e0 到 e1 这些眼睛里随手挑，放 tries 条线，一件平均露出几个像素（面积）；明摆着露得很多，就不必放满；一条都没通，接着放到 more 条"""
    r, got = _next(np.uint64(i * 7919 + e0 * 104729 + 88172645463325252)), 0.
    for k in range(more):
        if k >= tries and got > 0 or k == FEW and got > 20 * small * k:
            return got / k
        r = _next(r)
        e = e0 + int(_frac(r) * (e1 - e0))
        p0, p1, p2 = eyes[e, 0], eyes[e, 1], eyes[e, 2]
        v0, v1, v2 = p0 - mid[i, 0], p1 - mid[i, 1], p2 - mid[i, 2]
        l = math.sqrt(v0 * v0 + v1 * v1 + v2 * v2) + 1e-9
        if l > upto[i]:
            continue
        r, u0, u1, u2, f = _spot(r, A[i], v0, v1, v2)
        a0, a1, a2 = _on(F[i], t[i], lo[i], hi[i], u0, u1, u2)
        if _hidden(m, head, items, ball, Fi, t, lo, hi, mid, upto, swap, at, i, a0 + v0 / l * 2e-4, a1 + v1 / l * 2e-4, a2 + v2 / l * 2e-4, p0, p1, p2) == 0:
            got += max(f / l * (SCALE / l) ** 2 * _thin(F[i], lo[i], hi[i], v0, v1, v2, l, f), small * 16 if l < sure else small if l < LEAST else 0.)
    return got / more


def shown(h, eye, lines=16, at=None):
    """从一处看过去，每件露出来几个像素（面积）。at：这一片当中的人眼，远近两档照它分；不给就照 eye。检查用"""
    out = np.zeros(len(h.F))
    _shown(*h, out, np.array(eye, float), np.array(eye if at is None else at, float), lines)
    return out


@njit(cache=True, nogil=True)
def _shown(m, head, items, F, Fi, t, lo, hi, mid, A, upto, swap, ball, out, eye, at, lines):
    for i in range(len(out)):
        v0, v1, v2 = eye[0] - mid[i, 0], eye[1] - mid[i, 1], eye[2] - mid[i, 2]
        l = math.sqrt(v0 * v0 + v1 * v1 + v2 * v2) + 1e-9
        r, clear, f = _next(np.uint64(i * 7919 + 2463534242)), 0, 0.
        for _ in range(lines):
            r, u0, u1, u2, f = _spot(r, A[i], v0, v1, v2)
            if l > upto[i] or f / l * (SCALE / l) ** 2 < 1:
                break
            a0, a1, a2 = _on(F[i], t[i], lo[i], hi[i], u0, u1, u2)
            clear += _hidden(m, head, items, ball, Fi, t, lo, hi, mid, upto, swap, at, i, a0 + v0 / l * 2e-4, a1 + v1 / l * 2e-4, a2 + v2 / l * 2e-4, eye[0], eye[1], eye[2]) == 0
        if clear:
            out[i] = f / l * (SCALE / l) ** 2 * clear / lines * _thin(F[i], lo[i], hi[i], v0, v1, v2, l, f)
