"""错开。两张朝着同一边的面叠在一个平面上，游戏分不出谁在前头，人一走动就抢着闪。

盖的时候各处自己留意，总有漏的：一溜小石外皮一样厚，扶手接成两截，过梁的底和墙身的底一样高。所以全园盖完以后统一过一遍：
哪两件有面叠在一起，大的不动，小的把那一面鼓出来一线（两毫米，看不出来）；几张叠着的，一张比一张多鼓一线，原来谁在前头还是谁在前头。
和方块露着的外皮叠在一起，也是细件鼓出来。藏在里头看不见的面不管。一模一样、摆在一处的几件，只留一件。
"""

import math
from typing import NamedTuple

import numpy as np
from numba import njit

from core import seen, turn
from core import states as S

FAR, NEAR, SMALL = .0018, .00045, .01                                             # 前后至少隔多远：叠着的有一掌见方，隔湖也看得见，两毫米；再小的只在近处看得清，半毫米
SAME = .0003                                                                      # 前后不到这么远，算不得有前后：小的那件在外
LEAST = .001                                                                      # 叠着的不到这么大（平方格），不管
MOST = .016                                                                       # 最多鼓出来这么多
REACH = MOST + FAR                                                                # 所以要顾到前后这么远以内的面
CLEAR = .1                                                                        # 从面上往外这么远都没有东西盖着，才算露在外头
FLAT = 1 - 5e-7                                                                   # 两张面的夹角不到千分之一弧度，才算平行


class Box(NamedTuple):
    """各件是怎样一个盒子：模型盒子的当中和半边，世界里的当中（数组坐标），从当中到三对面的半边（一行一根），三对面的朝向，当中离面多远"""
    heart: np.ndarray
    half: np.ndarray
    mid: np.ndarray
    E: np.ndarray
    N: np.ndarray
    thick: np.ndarray


def boxes(w, ds):
    F, t = turn.affine(ds)
    kinds = {s: seen.model(s)[0] for s in {d["state"] for d in ds}}
    lo, hi = np.array([kinds[d["state"]] for d in ds], float).reshape(-1, 2, 3).transpose(1, 0, 2)
    heart, half = (lo + hi) / 2, (hi - lo) / 2
    mid, E = np.einsum("nij,nj->ni", F, heart) + t - np.array(w.o, float), (F * half[:, None]).transpose(0, 2, 1).copy()
    N = np.stack([np.cross(E[:, (k + 1) % 3], E[:, (k + 2) % 3]) for k in range(3)], 1)      # 有的料是斜切过的，朝向不一定顺着棱
    long = np.linalg.norm(N, axis=2)
    N = np.where(long[:, :, None] > 1e-12, N / np.maximum(long, 1e-12)[:, :, None], 0)
    thick = np.einsum("nkj,nkj->nk", N, E)
    return Box(heart, half, mid, E, N * np.where(thick < 0, -1., 1.)[:, :, None], np.abs(thick))


def build(w):
    """全园过一遍，返回 (去掉几件重样的, 鼓了几件, 鼓得最多的多少, 还有几对没错开)"""
    lost, ds, todo, most, left = same(w), w.displays + w.afar, None, 0., 0
    n = np.zeros(len(ds), bool)
    for _ in range(8 if ds else 0):                                               # 鼓出来以后又碰上别的，把动过的再看一遍。两三遍就没有了
        box = boxes(w, ds)
        big = np.argsort(np.argsort(-np.abs(np.linalg.det(box.E)), kind="stable"), kind="stable")      # 从大到小排第几
        push, left = _settle(big, *beside(w, ds, box, todo))
        push = push.reshape(-1, 3, 2)
        todo = push.any((1, 2))
        if not todo.any():
            break
        for i in np.flatnonzero(todo):
            grow, slide = push[i].sum(1) / 2, (push[i, :, 0] - push[i, :, 1]) / 2
            M = ((box.E[i] + box.N[i] * grow[:, None]) / box.half[i][:, None]).T
            turn.again(ds[i], M, box.mid[i] + slide @ box.N[i] + np.array(w.o) - M @ box.heart[i])
        n, most = n | todo, max(most, float(push.max()))
    return lost, int(n.sum()), most, left


def same(w):
    """去掉重样的：料一样，占的地方也一样，后来的那件不要"""
    ds = w.displays
    if not ds:
        return 0
    box = boxes(w, ds)
    a = np.hstack([box.mid * 2000, (box.E.transpose(0, 2, 1) @ box.E).reshape(-1, 9) * 1e5]).round().astype(np.int64)      # 三根半边谁先谁后、朝正朝反，都算同一个盒子
    met = {}
    for d, k in zip(ds, a):
        met.setdefault((d["state"], d.get("upto"), tuple(d.get("swap", ())), k.tobytes()), d)
    lost = len(ds) - len(met)
    ds[:] = met.values()
    return lost


def clash(w):
    """还叠在一起的面：[(哪一件, 另一件（-1 是方块）, 前后隔多远, 叠着多大)]，验收用"""
    ds = w.displays + w.afar
    if not ds:
        return []
    start, other, gap, area = beside(w, ds, boxes(w, ds))
    mine = np.repeat(np.arange(len(start) - 1), np.diff(start))
    k = np.flatnonzero((np.abs(gap) < need(area) - 1.5e-4) & ((other < 0) | (other > mine)))      # 位置只记到万分之一格，差这一点不算
    return [(int(mine[i]) // 6, int(other[i]) // 6, float(gap[i]), float(area[i])) for i in k]


@njit(cache=True)
def need(area):
    return np.where(area >= SMALL, FAR, NEAR)


def boxy(state):
    """是不是一个方盒子：藤、竹枝、花瓣、树苗都不是"""
    n = S.name_of(state)
    return S.is_full(state) or seen.model(state)[0] != (0, 0, 0, 1, 1, 1) or "mushroom" in n


def beside(w, ds, box, todo=None):
    """每张面前后不远处叠着哪些朝向相同的面：(各张面从第几行起, 另一张面（-1 是方块的皮）, 它在外头多远, 叠着多大)。
    面的编号是 第几件 × 6 + 第几对 × 2 + 反面加一。todo：只看牵涉到这几件的"""
    kinds = {s: (boxy(s), seen.model(s)[1]) for s in {d["state"] for d in ds}}
    solid, thin = np.array([kinds[d["state"]][0] for d in ds]), np.array([not kinds[d["state"]][1] for d in ds])
    head, items = seen._index(box.mid, np.abs(box.E).sum(1) + REACH, box.thick + REACH, box.N, solid, w.g.shape)
    todo, swap = solid if todo is None else solid & todo, np.array([d.get("swap", (0, 0, 0, 0)) for d in ds], float)
    look = seen.walls(w), head, items, box.mid, box.N, box.thick, thin
    a, b = _pairs(todo, box.E, swap, look), _skins(todo, box.E, look)
    mine, other, gap, area = np.vstack([a, a[:, (1, 0, 2, 3)] * (1, 1, -1, 1), b]).T      # 细件和细件的，两头各记一行
    k = np.argsort(mine, kind="stable")
    return np.searchsorted(mine[k], np.arange(6 * len(ds) + 1)), other[k].astype(np.int64), gap[k], area[k]


@njit(cache=True)
def _settle(order, start, other, gap, area):
    """每张面鼓出来多少。叠着的几张排好里外，外头的要比里头的多出一线，从里往外一张推一张，推到没有再要动的。返回 (各面鼓多少, 还有几对没隔开)"""
    push, room, left = np.zeros(len(start) - 1), need(area), 0
    for go in range(100):
        still = True
        for f in range(len(push)):
            for r in range(start[f], start[f + 1]):
                o = other[r]
                if o < 0:                                                         # 方块的皮不会动。皮在外头、又挨得太近的，缩进去一点
                    if gap[r] > SAME:
                        if go == 0:
                            push[f] = min(push[f], gap[r] - room[r])
                        continue
                    v = room[r] + gap[r]
                elif gap[r] < -SAME or (gap[r] <= SAME and order[o // 6] < order[f // 6]):
                    v = push[o] + room[r] + gap[r]
                else:
                    continue
                v = min(v, MOST)
                if v > push[f] + 1e-9:
                    push[f], still = v, False
        if still:
            break
    for f in range(len(push)):
        for r in range(start[f], start[f + 1]):
            o = other[r]
            left += o < f and abs(gap[r] + (push[o] if o >= 0 else 0.) - push[f]) < .85 * room[r]
    return push, left


@njit(cache=True)
def _lap(a, ua, va, b, ub, vb, n):
    """两张平行四边形的面沿 n 看过去叠着多大，叠出来的那块（在头一张上）有几个角、在哪里。各给当中一点和两根半边"""
    p, m = np.empty((16, 3)), 4
    p[0], p[1], p[2], p[3] = a - ua - va, a + ua - va, a + ua + va, a - ua + va
    for u, v in ((ub, vb), (vb, ub)):
        e = np.cross(n, u)                                                        # 在面里、和 u 垂直
        long = math.sqrt((e * e).sum())
        if long < 1e-12:
            return 0., 0, p
        e = e / long
        most = abs((v * e).sum())
        for s in (1., -1.):
            q, k = np.empty((16, 3)), 0
            for i in range(m):
                x, y = p[i], p[(i + 1) % m]
                dx, dy = most - s * ((x - b) * e).sum(), most - s * ((y - b) * e).sum()
                if dx >= 0:
                    q[k] = x
                    k += 1
                if (dx > 0 and dy < 0) or (dx < 0 and dy > 0):
                    q[k] = x + (y - x) * dx / (dx - dy)
                    k += 1
            p, m = q, k
            if m < 3:
                return 0., 0, p
    area = np.zeros(3)
    for i in range(1, m - 1):
        area += np.cross(p[i] - p[0], p[i + 1] - p[0])
    return math.sqrt((area * area).sum()) / 2, m, p


@njit(cache=True)
def _pairs(todo, E, swap, look):
    """细件和细件：朝着同一边、叠着、露在外头、前后隔不到 REACH 的面。同一丛枝叶近看远看的两档不会一齐在场，不算"""
    m, head, items, mid, N, thick, _ = look
    shape, out, n, met = m.shape, np.empty((1 << 16, 4)), 0, np.full(len(mid), -1)
    wide = np.abs(E[:, 0]) + np.abs(E[:, 1]) + np.abs(E[:, 2]) + REACH / 2
    for i in np.flatnonzero(todo):
        a, b = np.floor(mid[i] - wide[i]), np.floor(mid[i] + wide[i])
        for x in range(max(int(a[0]), 0), min(int(b[0]), shape[0] - 1) + 1):
            for y in range(max(int(a[1]), 0), min(int(b[1]), shape[1] - 1) + 1):
                for z in range(max(int(a[2]), 0), min(int(b[2]), shape[2] - 1) + 1):
                    c = (x * shape[1] + y) * shape[2] + z
                    for k in range(head[c], head[c + 1]):
                        j = items[k]
                        if j == i or met[j] == i or (todo[j] and j < i):
                            continue
                        met[j] = i
                        ax, ay, az = mid[j, 0] - mid[i, 0], mid[j, 1] - mid[i, 1], mid[j, 2] - mid[i, 2]
                        if abs(ax) > wide[i, 0] + wide[j, 0] or abs(ay) > wide[i, 1] + wide[j, 1] or abs(az) > wide[i, 2] + wide[j, 2]:
                            continue
                        if swap[i, 3] * swap[j, 3] < 0 and abs(swap[i, 0] - swap[j, 0]) + abs(swap[i, 1] - swap[j, 1]) + abs(swap[i, 2] - swap[j, 2]) < 1e-6:
                            continue
                        for p in range(3):
                            far = ax * N[i, p, 0] + ay * N[i, p, 1] + az * N[i, p, 2]
                            for q in range(3):
                                dot = N[i, p, 0] * N[j, q, 0] + N[i, p, 1] * N[j, q, 1] + N[i, p, 2] * N[j, q, 2]
                                if abs(dot) < FLAT:
                                    continue
                                turn = 1. if dot > 0 else -1.
                                u, v, g, h = E[i, (p + 1) % 3], E[i, (p + 2) % 3], E[j, (q + 1) % 3], E[j, (q + 2) % 3]
                                for s in (1., -1.):
                                    if abs(far + s * (thick[j, q] - thick[i, p])) > REACH + .002:
                                        continue
                                    area, many, P = _lap(mid[i] + s * E[i, p], u, v, mid[j] + s * turn * E[j, q], g, h, N[i, p])
                                    if area < LEAST:
                                        continue
                                    at = np.zeros(3)
                                    for c in range(many):
                                        at += P[c] / many
                                    d = turn * ((mid[j] - at) * N[j, q]).sum() + s * thick[j, q]      # 就在叠着的那一处量，歪一点也准
                                    if abs(d) < REACH and _bare(P[:many], at, s * N[i, p], max(s * d, 0.) + 3e-4, i, j, look):
                                        if n == len(out):
                                            more = np.empty((2 * n, 4))
                                            more[:n] = out
                                            out = more
                                        out[n] = np.array((6 * i + 2 * p + (s < 0), 6 * j + 2 * q + (s * turn < 0), s * d, area))
                                        n += 1
    return out[:n]


@njit(cache=True)
def _solid(m, p):
    x, y, z = int(math.floor(p[0])), int(math.floor(p[1])), int(math.floor(p[2]))
    if not (0 <= x < m.shape[0] and 0 <= y < m.shape[1] and 0 <= z < m.shape[2]):
        return False
    v = m[x, y, z]
    return v == seen.ALL or (v == seen.LOW and p[1] - y < .5) or (v == seen.HIGH and p[1] - y >= .5)


@njit(cache=True)
def _open(x, n, i, j, look):
    """从面上这一点往外看，CLEAR 以内有没有东西盖着。i、j 是这张面自己的两件，不算；透光的也不算"""
    m, head, items, mid, N, thick, thin = look
    last = -1
    for far in (.002, CLEAR / 2, CLEAR):
        q = x + n * far
        if _solid(m, q):
            return False
        a, b, c = int(math.floor(q[0])), int(math.floor(q[1])), int(math.floor(q[2]))
        cell = (a * m.shape[1] + b) * m.shape[2] + c
        if cell == last or not (0 <= a < m.shape[0] and 0 <= b < m.shape[1] and 0 <= c < m.shape[2]):
            continue
        last = cell
        for k in range(head[cell], head[cell + 1]):
            o = items[k]
            if o == i or o == j or thin[o]:
                continue
            lo, hi, p0, p1, p2 = 0., CLEAR, x[0] - mid[o, 0], x[1] - mid[o, 1], x[2] - mid[o, 2]
            for r in range(3):
                g, v, t = p0 * N[o, r, 0] + p1 * N[o, r, 1] + p2 * N[o, r, 2], n[0] * N[o, r, 0] + n[1] * N[o, r, 1] + n[2] * N[o, r, 2], thick[o, r]
                if abs(v) < 1e-9:
                    if abs(g) > t:
                        lo = 1e9
                else:
                    e, f = (-t - g) / v, (t - g) / v
                    lo, hi = max(lo, min(e, f)), min(hi, max(e, f))
                if lo >= hi:
                    break
            if lo < hi:
                return False
    return True


@njit(cache=True)
def _bare(P, at, n, off, i, j, look):
    """叠着的这一块露不露在外头：当中看一眼，再朝各个角走一半、走到九成，各看一眼"""
    if _open(at + n * off, n, i, j, look):
        return True
    for k in range(len(P)):
        for f in (.9, .5):
            if _open(at + (P[k] - at) * f + n * off, n, i, j, look):
                return True
    return False


@njit(cache=True)
def _skins(todo, E, look, dots=5):
    """细件和方块：正着放的面，和方块露在外头的皮（整格的、半格的）叠着的。面上点几个点，数有几个落在皮上"""
    m, mid, N, out, n = look[0], look[3], look[4], np.empty((4096, 4)), 0
    for i in np.flatnonzero(todo):
        for p in range(3):
            k = 0 if abs(N[i, p, 0]) > FLAT else 1 if abs(N[i, p, 1]) > FLAT else 2 if abs(N[i, p, 2]) > FLAT else -1
            if k < 0:
                continue
            u, v = E[i, (p + 1) % 3], E[i, (p + 2) % 3]
            whole = 4 * abs((np.cross(u, v) * N[i, p]).sum())
            for s in (1., -1.):
                c, unit = mid[i] + s * E[i, p], .5 if k == 1 else 1.
                skin = round(c[k] / unit) * unit
                d, out_, hit = (skin - c[k]) * N[i, p, k], math.copysign(.02, s * N[i, p, k]), 0
                if abs(d) >= REACH:
                    continue
                for a in range(dots):
                    for b in range(dots):
                        x = c + u * ((2 * a + 1) / dots - 1) + v * ((2 * b + 1) / dots - 1)
                        x[k] = skin - out_
                        inner = _solid(m, x)
                        x[k] = skin + math.copysign(3e-4, out_) + max(-s * d, 0.) * math.copysign(1., out_)
                        hit += inner and _open(x, s * N[i, p], i, i, look)
                if whole * hit / dots ** 2 >= LEAST:
                    if n == len(out):
                        more = np.empty((2 * n, 4))
                        more[:n] = out
                        out = more
                    out[n] = np.array((6 * i + 2 * p + (s < 0), -1, s * d, whole * hit / dots ** 2))
                    n += 1
    return out[:n]
