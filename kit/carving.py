"""琢石的刀法。琢石离线做，结果存在 kit/data；造园时 kit/stone.py 和荒坟还借这里的 Rock、solid、ripple、even_out 和 GRAIN。

  石形  一个距离函数（石里为负）：几团卵形、几根石骨相融，剜出一个挨一个的涡窝，再穿几个孔；
  石面  照石形铺一张随形的方格网：石面上每一点先定走向、再定格点，都跟四邻对齐，格子就顺着石纹走，绕着孔、贴着窝沿自己拐弯。一格一片，
        四个角都落在石面上，邻片共着一条边，接茬处不翘；弯得急的再裁小。近看才是一整块水磨圆的石头，不像碎瓦片堆起来的；
  窝深  每一片的前方被石头自己挡住几成。细件没有方块之间的那种暗角，窝里靠挑深色的料才显得深；
  石心  石头占住的地方，按八分之一格记成一张表，造园时查它来放挡人的格子。
"""

import base64
import math

import numpy as np
from numba import njit, prange

from core.rand import rng as rand
from kit import fine as F

GRAIN = 8                                              # 石心一格分几份。琢的时候照它写表，造园时照它查表：改了要重算 kit/data 里的 stones.json 和 tai_hu.json


# ─────────────────────────── 石形 ───────────────────────────

def lump(c, r, turn=(0, 0, 0), e=2.2, k=.16, cut=False):
    """一团卵形：中心 c、半径 r、(转, 俯, 侧) 度；e 越大越方；k 是跟别的石料相融的圆滑程度"""
    return [0, cut, k, *c, *r, *F._rot(*turn).ravel(), e, 0]


def rod(a, b, ra, rb=None, k=.16, cut=False):
    """一根石骨（cut 时是一个穿孔）：从 a 到 b，粗 ra 渐变到 rb"""
    return [1, cut, k, *a, *b, *np.zeros(9), ra, ra if rb is None else rb]


def bones(nodes, edges, k=.2, thin=1.):
    """一副石骨：nodes 是 {名: (x, y, z, 粗)}，edges 是 'a-b b-c'。连成圈的地方就是孔"""
    return [rod(nodes[p][:3], nodes[q][:3], nodes[p][3] * thin, nodes[q][3] * thin, k) for p, q in (e.split("-") for e in edges.split())]


def dent(cell, amp, dip=0., soft=.10, turn=12):
    """一遍涡窝：窝的大小（三个方向）、深浅、纹理的倾角"""
    return [*cell, amp, soft, *F._rot(turn, 0, dip).ravel()]


class Rock:
    """一块石头的石形。grid 是另给的一张距离表（太湖石山由方块骨架来）：(值, 原点, 格距)"""

    def __init__(self, parts, dents=(), wave=((1.3, .06), (.5, .018)), seed=0, grid=None):
        self.parts, self.dents = np.array(parts, float).reshape(-1, 20), np.array(dents, float).reshape(-1, 14)
        self.wave, self.table = np.array(wave, float).reshape(-1, 2), rand("石", seed).random(4096)
        g = grid or (np.zeros((0, 0, 0)), (0, 0, 0), 1.)
        self.grid, self.go, self.gs = np.asarray(g[0], float), np.array(g[1], float), float(g[2])

    def __call__(self, X):
        X = np.asarray(X, float)
        return _field(X.reshape(-1, 3), *self.args).reshape(X.shape[:-1])

    @property
    def args(self):
        return self.parts, self.dents, self.wave, self.table, self.grid, self.go, self.gs


@njit(cache=True, fastmath=True)
def _mix(i, j, k, t):
    h = (i * 73856093 ^ j * 19349663 ^ k * 83492791) & 0x7fffffff
    h = (h ^ (h >> 13)) * 1274126177 & 0x7fffffff
    return t[(h ^ h >> 3) % 4096], t[(h ^ h >> 9) % 4096], t[(h ^ h >> 15) % 4096]


@njit(cache=True, fastmath=True)
def _wave(x, y, z, cell, t):
    """平滑噪声，-1..1。算法同 core/noise.py，琢一块石头要问几百万回，所以另编译一份"""
    x, y, z = x / cell + 1000.37, y / cell + 1000.37, z / cell + 1000.37
    i, j, k = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
    u, v, w = x - i, y - j, z - k
    u, v, w = u * u * (3 - 2 * u), v * v * (3 - 2 * v), w * w * (3 - 2 * w)
    s = 0.
    for a in range(2):
        for b in range(2):
            for c in range(2):
                s += _mix(i + a, j + b, k + c, t)[0] * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return 2 * s - 1


@njit(cache=True, fastmath=True)
def _waves(X, a, b, c, off, t):
    r = np.empty(len(X))
    for i in range(len(X)):
        r[i] = _wave(X[i, 0] / a + off, X[i, 1] / b + off, X[i, 2] / c - off, 1., t)
    return r


def ripple(X, cell, table, k=0):
    """一串点上的平滑噪声，-1..1；cell 可以三个方向各给一个数，k 换一张"""
    return _waves(np.asarray(X, float).reshape(-1, 3), *(float(v) for v in np.broadcast_to(cell, 3)), 17.3 * k, table).reshape(np.shape(X)[:-1])


@njit(cache=True, fastmath=True)
def _pit(x, y, z, soft, t):
    """离最近一个窝心多近：窝心 1，窝与窝之间的棱约 0"""
    x, y, z = x + 1000., y + 1000., z + 1000.
    i, j, k, acc = int(math.floor(x)), int(math.floor(y)), int(math.floor(z)), 1e-12
    for a in range(-1, 2):
        for b in range(-1, 2):
            for c in range(-1, 2):
                p, q, r = _mix(i + a, j + b, k + c, t)
                acc += math.exp(-((i + a + .15 + .7 * p - x) ** 2 + (j + b + .15 + .7 * q - y) ** 2 + (k + c + .15 + .7 * r - z) ** 2) / soft)
    return min(1., max(-.6, 1 - max(-soft * math.log(acc), 0.) / .42))


@njit(cache=True, fastmath=True)
def _fuse(a, b, k):
    h = min(1., max(0., .5 + .5 * (b - a) / k))
    return b * (1 - h) + a * h - k * h * (1 - h)


@njit(cache=True, fastmath=True)
def _one(x, y, z, P):
    """一件石料的距离"""
    if P[0] == 0:
        a, b, c, e = x - P[3], y - P[4], z - P[5], P[18]
        u = abs(a * P[9] + b * P[12] + c * P[15]) / P[6]
        v = abs(a * P[10] + b * P[13] + c * P[16]) / P[7]
        w = abs(a * P[11] + b * P[14] + c * P[17]) / P[8]
        s = u ** e + v ** e + w ** e + 1e-12
        k = s ** (1 / e)
        g = math.sqrt((u ** (e - 1) / P[6]) ** 2 + (v ** (e - 1) / P[7]) ** 2 + (w ** (e - 1) / P[8]) ** 2) * k ** (1 - e)
        return (k - 1) / max(g, 1e-6)
    a, b, c = P[6] - P[3], P[7] - P[4], P[8] - P[5]
    t = min(1., max(0., ((x - P[3]) * a + (y - P[4]) * b + (z - P[5]) * c) / (a * a + b * b + c * c + 1e-12)))
    return math.sqrt((x - P[3] - t * a) ** 2 + (y - P[4] - t * b) ** 2 + (z - P[5] - t * c) ** 2) - (P[18] + t * (P[19] - P[18]))


@njit(cache=True, fastmath=True)
def _table(x, y, z, G, o, s):
    """距离表里取一点，三个方向线性插"""
    x, y, z = (x - o[0]) / s, (y - o[1]) / s, (z - o[2]) / s
    x, y, z = min(max(x, 0.), G.shape[0] - 1.001), min(max(y, 0.), G.shape[1] - 1.001), min(max(z, 0.), G.shape[2] - 1.001)
    i, j, k = int(x), int(y), int(z)
    u, v, w, r = x - i, y - j, z - k, 0.
    for a in range(2):
        for b in range(2):
            for c in range(2):
                r += G[i + a, j + b, k + c] * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return r


@njit(cache=True, fastmath=True)
def _at(x, y, z, parts, dents, wave, t, G, o, s):
    d = _table(x, y, z, G, o, s) if G.size else 9.
    for n in range(len(parts)):
        if not parts[n, 1]:
            q = _one(x, y, z, parts[n])
            d = q if d >= 9 else _fuse(q, d, parts[n, 2])
    if d > 1.6 or d < -1.6:                                         # 离石面远，不必细算
        return d
    if len(wave):
        d += wave[0, 1] * _wave(x, y, z, wave[0, 0], t)
    for n in range(len(dents)):
        D = dents[n]
        u, v, w = x * D[5] + y * D[8] + z * D[11], x * D[6] + y * D[9] + z * D[12], x * D[7] + y * D[10] + z * D[13]
        d += D[3] * (_pit(u / D[0], v / D[1], w / D[2], D[4], t) - .22)
    for n in range(len(parts)):
        if parts[n, 1]:
            d = -_fuse(-d, _one(x, y, z, parts[n]), parts[n, 2])
    for n in range(1, len(wave)):
        d += wave[n, 1] * _wave(x, y, z, wave[n, 0], t)
    return d


@njit(cache=True, parallel=True, fastmath=True)
def _field(X, parts, dents, wave, t, G, o, s):
    r = np.empty(len(X))
    for i in prange(len(X)):
        r[i] = _at(X[i, 0], X[i, 1], X[i, 2], parts, dents, wave, t, G, o, s)
    return r


@njit(cache=True, parallel=True, fastmath=True)
def _slope(X, parts, dents, wave, t, G, o, s):
    """距离函数的梯度：朝外"""
    r, e = np.empty((len(X), 3)), .02
    for i in prange(len(X)):
        x, y, z = X[i, 0], X[i, 1], X[i, 2]
        r[i, 0] = _at(x + e, y, z, parts, dents, wave, t, G, o, s) - _at(x - e, y, z, parts, dents, wave, t, G, o, s)
        r[i, 1] = _at(x, y + e, z, parts, dents, wave, t, G, o, s) - _at(x, y - e, z, parts, dents, wave, t, G, o, s)
        r[i, 2] = _at(x, y, z + e, parts, dents, wave, t, G, o, s) - _at(x, y, z - e, parts, dents, wave, t, G, o, s)
    return r / (2 * e)


def bounds(f, pad=.35):
    """石料占的范围"""
    lo, hi = [], []
    for p in f.parts[f.parts[:, 1] == 0]:
        r = np.abs(p[9:18].reshape(3, 3)) @ p[6:9]
        lo += [p[3:6] - r] if p[0] == 0 else [p[3:6] - p[18], p[6:9] - p[19]]
        hi += [p[3:6] + r] if p[0] == 0 else [p[3:6] + p[18], p[6:9] + p[19]]
    return np.min(lo, 0) - pad, np.max(hi, 0) + pad


def worn(f, lo, hi, r=.09, cell=.08):
    """水磨：把石形整个揉一遍，棱和窝沿都带上半径约 r 的圆角。太湖石是水冲出来的，没有刀口一样的边"""
    lo = np.array(lo, float) - .3
    n = np.ceil((np.array(hi, float) + .3 - lo) / cell).astype(int) + 1
    G = np.clip(f(np.stack(np.meshgrid(*(lo[k] + np.arange(n[k]) * cell for k in range(3)), indexing="ij"), -1)), -.6, .6)
    m = int(math.ceil(2.5 * r / cell))
    w = np.exp(-.5 * (np.arange(-m, m + 1) * cell / r) ** 2)
    for k in range(3):
        G = np.apply_along_axis(np.convolve, k, np.pad(G, [(m, m) if i == k else (0, 0) for i in range(3)], mode="edge"), w / w.sum(), "valid")
    return Rock([], [], [], 0, (whole(G), lo, cell))


def whole(G):
    """只留最大的一整块：剜窝、穿孔时掉下来的碎渣悬在半空，不要"""
    lab = _label(G < 0)
    n = np.bincount(lab.ravel())
    n[0] = 0
    return np.where((G < 0) & (lab != n.argmax()), .15, G)


@njit(cache=True)
def _label(m):
    out, n, X, Y, Z = np.zeros(m.shape, np.int32), 0, *m.shape
    stack = np.empty((m.size, 3), np.int32)
    for i in range(X):
        for j in range(Y):
            for k in range(Z):
                if not m[i, j, k] or out[i, j, k]:
                    continue
                n += 1
                out[i, j, k], top = n, 1
                stack[0] = i, j, k
                while top:
                    top -= 1
                    a, b, c = stack[top]
                    for d, e, g in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                        u, v, w = a + d, b + e, c + g
                        if 0 <= u < X and 0 <= v < Y and 0 <= w < Z and m[u, v, w] and not out[u, v, w]:
                            out[u, v, w] = n
                            stack[top] = u, v, w
                            top += 1
    return out


def slope(f, X):
    return _slope(X.reshape(-1, 3), *f.args).reshape(X.shape)


def normal(f, X):
    g = slope(f, X)
    return g / (np.linalg.norm(g, axis=-1, keepdims=True) + 1e-9)


def stick(f, P, steps=2, cap=.12, pull=1.):
    """把点贴回石面"""
    for _ in range(steps):
        g = slope(f, P)
        P = P - np.clip(f(P)[..., None] * g / ((g * g).sum(-1, keepdims=True) + .05), -cap, cap) * pull
    return P


# ─────────────────────────── 石面 ───────────────────────────

def net(f, lo, hi, step, turn=(31, 17, 23)):
    """石面上的四边形网：(顶点, 四边形)。格子斜着放，石面上才看不出横平竖直的纹路"""
    lo, hi, R = np.array(lo, float), np.array(hi, float), F._rot(*turn)
    c = (lo + hi) / 2
    q = (np.array(list(np.ndindex(2, 2, 2))) * (hi - lo) + lo - c) @ R
    a, b = q.min(0) - step, q.max(0) + step
    n = np.ceil((b - a) / step).astype(int) + 1
    G = np.stack(np.meshgrid(*(a[k] + np.arange(n[k]) * step for k in range(3)), indexing="ij"), -1)
    X = G @ R.T + c
    v = np.where(((X > lo) & (X < hi)).all(-1), f(X), 9.)
    acc, cnt, quads, cross = np.zeros((*(n - 1), 3)), np.zeros(n - 1), [], []
    for ax in range(3):
        A, B = ([slice(None)] * 3 for _ in range(2))
        A[ax], B[ax] = slice(None, -1), slice(1, None)
        va, vb = v[tuple(A)], v[tuple(B)]
        hit = (va < 0) != (vb < 0)
        t = np.where(hit, va / np.where(hit, va - vb, 1), 0)
        p = G[tuple(A)] + np.eye(3)[ax] * step * t[..., None]
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        for i, j in np.ndindex(2, 2):
            s = [slice(None)] * 3
            s[o1], s[o2] = slice(i, n[o1] - 1 + i), slice(j, n[o2] - 1 + j)
            acc += np.where(hit[tuple(s)][..., None], p[tuple(s)], 0)
            cnt += hit[tuple(s)]
        cross.append((o1, o2, hit, va < 0))
    has = cnt > 0
    idx = np.full(has.shape, -1)
    idx[has] = np.arange(has.sum())
    V = acc[has] / cnt[has][:, None] @ R.T + c
    for o1, o2, hit, inside in cross:
        e1, e2 = np.eye(3, dtype=int)[o1], np.eye(3, dtype=int)[o2]
        for q in np.argwhere(hit):
            if q[o1] and q[o2] and q[o1] < n[o1] - 1 and q[o2] < n[o2] - 1:
                k = [idx[tuple(q - e1 - e2)], idx[tuple(q - e2)], idx[tuple(q)], idx[tuple(q - e1)]]
                quads.append(k if inside[tuple(q)] else k[::-1])
    return V, np.array(quads)


@njit(cache=True, parallel=True, fastmath=True)
def _shade(C, N, rays, reach, parts, dents, wave, t, G, o, s):
    out = np.zeros(len(C))
    for i in prange(len(C)):
        nx, ny, nz = N[i]
        ux, uy, uz = (nz, 0., -nx) if abs(ny) < .9 else (0., nz, -ny)              # 与法线垂直的一个方向
        l = math.sqrt(ux * ux + uy * uy + uz * uz)
        ux, uy, uz = ux / l, uy / l, uz / l
        wx, wy, wz = ny * uz - nz * uy, nz * ux - nx * uz, nx * uy - ny * ux
        for k in range(rays):
            z, a, stop = math.sqrt(1 - (k + .5) / rays), k * 2.399963, 0.
            r = math.sqrt(1 - z * z)
            ca, sa = r * math.cos(a), r * math.sin(a)
            dx, dy, dz = nx * z + ux * ca + wx * sa, ny * z + uy * ca + wy * sa, nz * z + uz * ca + wz * sa
            q = .10
            while q < reach:
                v = _at(C[i, 0] + nx * .04 + dx * q, C[i, 1] + ny * .04 + dy * q, C[i, 2] + nz * .04 + dz * q, parts, dents, wave, t, G, o, s)
                if v < 0:
                    stop = 1 - .55 * q / reach
                    break
                q += max(.09, .7 * v)
            out[i] += stop
    return out / rays


@njit(cache=True, fastmath=True)
def even_out(C, N, H, r):
    """每一片的数（窝深、苔）跟左邻右舍匀一匀：料才会成片地变，不会冷不丁冒出一块黑的"""
    out = np.empty(len(H))
    for i in range(len(H)):
        s, n = 0., 0.
        for j in range(len(H)):
            d = (C[i, 0] - C[j, 0]) ** 2 + (C[i, 1] - C[j, 1]) ** 2 + (C[i, 2] - C[j, 2]) ** 2
            if d < 4 * r * r and N[i, 0] * N[j, 0] + N[i, 1] * N[j, 1] + N[i, 2] * N[j, 2] > -.2:
                k = math.exp(-d / (r * r))
                s, n = s + k * H[j], n + k
        out[i] = .35 * H[i] + .65 * s / n
    return out


# 三种铺法。rho 片多大；up、low 一片当中许高出、低于石面多少，再弯就裁开；level 最多裁几回；tol 离石面多远还算盖住
FINE = dict(rho=.24, up=.020, low=.030, level=1, tol=.10)                    # 走到跟前看的
PLAIN = dict(rho=.36, up=.040, low=.060, level=1, tol=.14)                   # 两三米外看的，和缩小了的石头
UNDER = dict(rho=.50, up=.040, low=.120, level=0, tol=.20)                   # 沉下去一掌垫在细皮底下，二十几格外只看它


def cover(f, lo, hi, rho, up, low, level, tol, floor=-9., keep=None):
    """铺一张石面。片从一张随形的方格网上来：格子顺着石纹走，四个角都落在石面上，邻片共着一条边，接茬处才没有翘角；弯得厉害的裁开，新的角再贴回石面。
    网上接不圆的窟窿，换小一半的格子补，补两遍。

    返回 (n, 11) 的整数表（毫米）：中心、横边、竖边、厚、窝深（百分之几）。floor 以下的不铺；keep(点, 朝向) 为真的地方才铺
    """
    v, q = net(f, lo, hi, .10)
    at = [(k + .5) / math.ceil(.45 / rho) for k in range(math.ceil(.45 / rho))]
    P = np.concatenate([np.tensordot(((1 - s) * (1 - t), s * (1 - t), s * t, (1 - s) * t), v[q], (0, 1)) for s in at for t in at])      # 石面上撒满点，点都盖住了石面就铺满了
    P = stick(f, P, 2)
    P = P[(np.abs(f(P)) < .02) & (P[:, 1] > floor)]
    if keep is not None:
        P = P[keep(P, normal(f, P))]
    P, box = _sort(P)
    N, bare, got = normal(f, P), np.ones(len(P), bool), []
    for n in range(3):
        r, at = rho / 2 ** n, bare if not n else _round(P, box, bare, .8 * rho / 2 ** n)
        if at.sum() < 6:
            break
        Q = P[at] if n < 2 else stick(f, np.concatenate([P[at] + d for d in np.random.default_rng(1).uniform(-.05, .05, (7, 1, 3))]), 3)      # 最小的一档点不够密，四周再添几个
        K = _quads(f, *_mesh(f, Q, r))
        C, U, W, D = _plates(f, _halve(f, K[f(K.mean(1)) < .2 * r], up, low, max(level - n, 0), .18 * r), up)      # 横在孔口上的不要
        own = _owner(P, N, box, C, U, W, D, tol, 0.)
        k = np.bincount(own[bare & (own >= 0)], minlength=len(C)) > (n > 0)      # 只留真盖着石面的，补的要真补上了
        C, U, W, D = C[k], U[k], W[k], D[k]
        got.append((C, U, W, D))
        bare &= _owner(P, N, box, C, U, W, D, tol, .02) < 0
    C, U, W, D = (np.ascontiguousarray(np.concatenate(v)) for v in zip(*got))
    on = stick(f, C, 3)                                                    # 窝深在石面上量：片心凹在里头，在片心量全是黑的
    H = even_out(C, D, _shade(on, normal(f, on), 40, 1.15, *f.args), .34)
    T = np.full(len(C), .04)
    for _ in range(4):                                                     # 薄的地方片也薄，不从背面戳出来
        T = np.where((T < .12) & (f(C - D * (T + .05)[:, None]) < -.01), T + .02, T)
    return np.rint(np.concatenate([C * 1000, U * 1000, W * 1000, T[:, None] * 1000, H[:, None] * 100], 1)).astype(int)


BIN = .5                                               # 点按这么大的格子排，找近旁的点只翻几格


def _sort(P):
    """把点按格子排好：(点, (下角, 各格从第几个点起))"""
    lo = P.min(0) - 1e-6
    q = ((P - lo) / BIN).astype(int)
    n = q.max(0) + 1
    k = np.ravel_multi_index(q.T, n)
    order = np.argsort(k, kind="stable")
    return np.ascontiguousarray(P[order]), (lo, np.searchsorted(k[order], np.arange(n.prod())).reshape(n), len(P))


@njit(cache=True, fastmath=True)
def _near(P, box, x, y, z, r, out):
    """(x, y, z) 四周 r 以内的点，编号写进 out，返回几个"""
    lo, first, total = box
    X, Y, Z = first.shape
    n, flat = 0, first.ravel()
    for i in range(max(int((x - r - lo[0]) / BIN), 0), min(int((x + r - lo[0]) / BIN) + 1, X)):
        for j in range(max(int((y - r - lo[1]) / BIN), 0), min(int((y + r - lo[1]) / BIN) + 1, Y)):
            a, b = max(int((z - r - lo[2]) / BIN), 0), min(int((z + r - lo[2]) / BIN) + 1, Z)
            if a < b:
                k = (i * Y + j) * Z
                for q in range(flat[k + a], flat[k + b] if k + b < len(flat) else total):
                    if (P[q, 0] - x) ** 2 + (P[q, 1] - y) ** 2 + (P[q, 2] - z) ** 2 < r * r and n < len(out):
                        out[n] = q
                        n += 1
    return n


@njit(cache=True)
def _sparse(P, box, r, order):
    """隔 r 取一个点"""
    left, got, tmp = np.ones(len(P), np.bool_), [], np.empty(4096, np.int64)
    for i in order:
        if left[i]:
            got.append(i)
            left[tmp[:_near(P, box, P[i, 0], P[i, 1], P[i, 2], r, tmp)]] = False
    return np.array(got)


@njit(cache=True, fastmath=True)
def _round(P, box, m, r):
    """m 里的点和它们四周 r 以内的点"""
    out, tmp = m.copy(), np.empty(4096, np.int64)
    for i in np.flatnonzero(m):
        out[tmp[:_near(P, box, P[i, 0], P[i, 1], P[i, 2], r, tmp)]] = True
    return out


@njit(cache=True, fastmath=True)
def _owner(P, N, box, C, U, W, D, tol, grow):
    """每个石面点认一片：离得最近、朝向最合的那片"""
    own, best, tmp = np.full(len(P), -1), np.full(len(P), 1e9), np.empty(4096, np.int64)
    for i in range(len(C)):
        a, b = np.cross(W[i], D[i]), np.cross(D[i], U[i])
        k, lu, lv = (U[i] * a).sum(), math.sqrt((U[i] ** 2).sum()), math.sqrt((W[i] ** 2).sum())
        for q in range(_near(P, box, C[i, 0], C[i, 1], C[i, 2], .5 * (lu + lv) + grow, tmp)):
            j = tmp[q]
            v = P[j] - C[i]
            s, t = (v * a).sum() / k * lu, (v * b).sum() / k * lv
            h, c = (v * D[i]).sum(), (N[j] * D[i]).sum()
            if abs(s) < .5 * lu + grow and abs(t) < .5 * lv + grow and abs(h) < tol and c > .4:
                e = (h / tol) ** 2 + 6 * (1 - c) + 1.5 * (s * s + t * t)
                if e < best[j]:
                    best[j], own[j] = e, i
    return own


# ── 随形的方格网。先给石面上每一点定一个走向，跟四邻对齐；再给每一点定一个格点，跟四邻对上；格点连起来就是大小匀称的四边形，绕着孔、贴着窝沿自己拐弯。
#    做法取自 Instant Field-Aligned Meshes（Jakob 等，2015）

@njit(cache=True, fastmath=True)
def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


@njit(cache=True, fastmath=True)
def _cross(a, b):
    return np.array((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))


@njit(cache=True, fastmath=True)
def _links(P, N, box, r):
    """每一点有哪些近邻（朝着同一边的）：第 i 点的在 start[i] 到 start[i+1]"""
    start, out, tmp = np.zeros(len(P) + 1, np.int64), [np.int64(0) for _ in range(0)], np.empty(4096, np.int64)
    for i in range(len(P)):
        for q in range(_near(P, box, P[i, 0], P[i, 1], P[i, 2], r, tmp)):
            if tmp[q] != i and _dot(N[i], N[tmp[q]]) > .1:
                out.append(tmp[q])
        start[i + 1] = len(out)
    return start, np.array(out, dtype=np.int64)


@njit(cache=True, fastmath=True)
def _alike(n0, q0, n1, q1):
    """两点的走向各转几个直角才最合，返回转好的一对：格子转九十度还是同一张格子"""
    t0, t1, best, a, b = _cross(n0, q0), _cross(n1, q1), -1., q0, q1
    for u in (q0, t0):
        for v in (q1, t1):
            d = _dot(u, v)
            if abs(d) > best:
                best, a, b = abs(d), u, v if d >= 0 else -v
    return a, b


@njit(cache=True, fastmath=True)
def _comb(N, start, nb, Q, times):
    """把走向 Q 梳顺：每一点取四邻的平均，来回梳几遍"""
    for _ in range(times):
        for i in range(len(N)):
            s, w = Q[i].copy(), 0.
            for k in range(start[i], start[i + 1]):
                a, b = _alike(N[i], s, N[nb[k]], Q[nb[k]])
                s, w = a * w + b, w + 1
                s = s - N[i] * _dot(N[i], s)
                s /= math.sqrt(_dot(s, s)) + 1e-12
            Q[i] = s


@njit(cache=True, fastmath=True)
def _pair(p0, n0, q0, o0, p1, n1, q1, o1, s):
    """两点各有一张格子（过 o、顺着 q、格距 s），在两点当中各挑一个格点，挑离得最近的一对：(这边的, 那边的, 隔多远的平方)"""
    a, b, c, d, e = _dot(n0, p0), _dot(n0, p1), _dot(n1, p0), _dot(n1, p1), _dot(n0, n1)
    k = 1 / (1 - e * e + 1e-4)
    m = .5 * (p0 + p1) - .5 * k * (n0 * (b - a - e * (c - d)) + n1 * (c - d - e * (b - a)))              # 两点的切面都过的当中一点
    t0, t1, best, x, y = _cross(n0, q0), _cross(n1, q1), 1e30, o0, o1
    u0, v0, u1, v1 = math.floor(_dot(q0, m - o0) / s), math.floor(_dot(t0, m - o0) / s), math.floor(_dot(q1, m - o1) / s), math.floor(_dot(t1, m - o1) / s)
    for i in range(4):
        g = o0 + (q0 * (u0 + (i & 1)) + t0 * (v0 + (i >> 1))) * s
        for j in range(4):
            h = o1 + (q1 * (u1 + (j & 1)) + t1 * (v1 + (j >> 1))) * s
            far = _dot(g - h, g - h)
            if far < best:
                best, x, y = far, g, h
    return x, y, best


@njit(cache=True, fastmath=True)
def _knot(P, N, start, nb, Q, O, s, times):
    """把格点 O 对上：每一点的格子挪到跟四邻的格子最合，再认离自己最近的那个格点"""
    for _ in range(times):
        for i in range(len(P)):
            c, w = O[i].copy(), 0.
            for k in range(start[i], start[i + 1]):
                j = nb[k]
                a, b = _alike(N[i], Q[i], N[j], Q[j])
                x, y, _d = _pair(P[i], N[i], a, c, P[j], N[j], b, O[j], s)
                c, w = (x * w + y) / (w + 1), w + 1
                c = c - N[i] * _dot(N[i], c - P[i])
            t, d = _cross(N[i], Q[i]), P[i] - c
            O[i] = c + Q[i] * (round(_dot(Q[i], d) / s) * s) + t * (round(_dot(t, d) / s) * s)


@njit(cache=True, fastmath=True)
def _apart(P, N, start, nb, Q, O, s):
    """每一对近邻认的格点差几格：0 是同一个，1 隔一格，9 是别的；和两张格子对不上多少"""
    kind, err = np.full(len(nb), 9), np.zeros(len(nb))
    for i in range(len(P)):
        for k in range(start[i], start[i + 1]):
            j = nb[k]
            if j > i:
                a, b = _alike(N[i], Q[i], N[j], Q[j])
                x, y, err[k] = _pair(P[i], N[i], a, O[i], P[j], N[j], b, O[j], s)
                x, y, t0, t1 = (x - O[i]) / s, (y - O[j]) / s, _cross(N[i], a), _cross(N[j], b)
                n = abs(round(_dot(x, a)) - round(_dot(y, b))) + abs(round(_dot(x, t0)) - round(_dot(y, t1)))
                kind[k] = n if n < 2 else 9
    return kind, err


@njit(cache=True)
def _gather(n, a, b):
    """a[k]、b[k] 是一伙：返回每一点归哪一伙"""
    up = np.arange(n)
    for k in range(len(a)):
        i, j = a[k], b[k]
        while up[i] != i:
            i = up[i]
        while up[j] != j:
            j = up[j]
        up[j] = i
    for i in range(n):
        while up[i] != up[up[i]]:
            up[i] = up[up[i]]
    return up


@njit(cache=True, fastmath=True)
def _nearest(P, N, p, n, far):
    """每一点认一个最近的、朝向也合的旧点"""
    out = np.zeros(len(P), np.int64)
    for i in range(len(P)):
        best = 1e30
        for j in range(len(p)):
            d = _dot(P[i] - p[j], P[i] - p[j]) + far * (1 - _dot(N[i], n[j]))
            if d < best:
                best, out[i] = d, j
    return out


def _mesh(f, P, s):
    """石面上的点 P → (格点, 一圈一圈的面)，格距 s"""
    r, unit = np.random.default_rng(3), lambda v: v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9)
    flat = lambda v, n: v - n * (v * n).sum(1, keepdims=True)
    tiers, old = [P], None
    for gap in (.27, .62, 1.3, 2.6):
        p, box = _sort(tiers[-1])
        tiers.append(p[_sparse(p, box, gap * s, r.permutation(len(p)))])
    for gap, p, combs, knots in ((2.6, tiers[4], 30, 40), (1.3, tiers[3], 30, 40), (.62, tiers[2], 30, 40), (.27, tiers[1], 12, 20)):      # 由疏到密，疏的先定大势
        p, box = _sort(p)
        n = normal(f, p)
        start, nb = _links(p, n, box, 1.9 * gap * s)
        side = np.cross((0, 1., 0), n)                                     # 石纹起初都横着走
        side[np.linalg.norm(side, axis=1) < .2] = 1, 0, 0
        q, o = unit(flat(side, n)), p.copy()
        if old:
            j = _nearest(p, n, *old[:2], .3 * s * s)
            v = flat(old[2][j], n)
            ok = np.linalg.norm(v, axis=1) > .2
            q[ok], o = unit(v[ok]), p + flat(old[3][j] - p, n)
        _comb(n, start, nb, q, combs)
        _knot(p, n, start, nb, q, o, s, knots)
        old = p, n, q, o
    kind, err = _apart(p, n, start, nb, q, o, s)
    a, same, next_ = np.repeat(np.arange(len(p)), np.diff(start)), np.flatnonzero((kind == 0) & (err < (.35 * s) ** 2)), np.flatnonzero((kind == 1) & (err < (.45 * s) ** 2))
    same = same[np.argsort(err[same])]
    _, lab, many = np.unique(_gather(len(p), a[same], nb[same]), return_inverse=True, return_counts=True)      # 认了同一个格点的点并成一个角
    w = np.exp(-9 * ((p - o) ** 2).sum(1) / s ** 2)
    X = np.stack([np.bincount(lab, w * o[:, c]) for c in range(3)], 1) / np.bincount(lab, w)[:, None]
    e, votes = np.unique(np.sort(np.stack([lab[a[next_]], lab[nb[next_]]], 1), 1), axis=0, return_counts=True)
    d = np.linalg.norm(X[e[:, 0]] - X[e[:, 1]], axis=1)
    X = stick(f, X, 3)
    return X, _loops(X, normal(f, X), e[(votes > 1) & (d > .4 * s) & (d < 1.7 * s) & (many[e] > .15 * np.median(many)).all(1)].tolist())


def _loops(X, N, E):
    """角 X、朝外 N、边 E → 一圈一圈的面：从每条边出发，到一个角就向左手边最近的一条拐，转回来为止"""
    ring = [[] for _ in X]
    for i, j in E:
        ring[i].append(j)
        ring[j].append(i)
    for i, r in enumerate(ring):
        u = np.cross(N[i], (0, 1., 0) if abs(N[i][1]) < .9 else (1., 0, 0))
        d = X[r] - X[i]
        ring[i] = [r[k] for k in np.argsort(np.arctan2(d @ np.cross(N[i], u), d @ u))]
    seen, out = set(), []
    for i, j in ((i, j) for i, r in enumerate(ring) for j in r):
        loop = []
        while (i, j) not in seen:
            seen.add((i, j))
            loop.append(i)
            i, j = j, ring[j][ring[j].index(i) - 1]
        out += _simple(loop)
    area = lambda v: np.cross(X[v], np.roll(X[v], -1, 0)).sum(0) @ N[v].sum(0)
    return [v for v in out if len(v) < 5 or len(v) < 25 and area(v) > 0]     # 反着转的是一片网的外沿，再大的圈是窟窿


def _simple(v):
    """圈里绕回同一个角的，从那儿拆开：伸进面里的断头、两圈共一个角的"""
    for j, p in enumerate(v):
        if p in v[:j]:
            i = v.index(p)
            return _simple(v[i:j]) + _simple(v[:i] + v[j:])
    return [v] if len(v) > 2 else []


def _quads(f, X, loops):
    """都拆成四边形 (n, 4, 3)：边多的先从边上一块块切下方正的，剩下三角、五角的从当中分"""
    out = []
    for v in loops:
        p = X[v]
        while len(p) > 5:
            p = min((np.roll(p, -i, 0) for i in range(len(p))), key=lambda p: _skew(p[:4]))
            out.append(p[:4])
            p = np.concatenate([p[:1], p[3:]])
        if len(p) == 4:
            out.append(p)
        else:
            m, h = stick(f, p.mean(0)[None], 3)[0], stick(f, (p + np.roll(p, -1, 0)) / 2, 3)
            out += [np.array((p[i], h[i], m, h[i - 1])) for i in range(len(p))]
    return np.array(out).reshape(-1, 4, 3)


def _skew(p):
    """一个四边形有多不方正：四个角离直角多远，新切的那条边长短合不合"""
    e = np.roll(p, -1, 0) - p
    n = np.linalg.norm(e, axis=1) + 1e-9
    return abs((e * np.roll(e, -1, 0)).sum(1) / n / np.roll(n, -1)).sum() + abs(math.log(3 * n[3] / n[:3].sum()))


def _fit(K):
    """四个角 → 最贴的平行四边形：中心、两边、朝向，和四角顺着石面、离开石面各对不上多少"""
    a, b, c, d = (K[:, k] for k in range(4))
    U, W, r = ((b - a) + (c - d)) / 2, ((d - a) + (c - b)) / 2, (a - b + c - d) / 4
    D = np.cross(U, W)
    D /= np.linalg.norm(D, axis=1)[:, None] + 1e-9
    off = (r * D).sum(1)
    return K.mean(1), U, W, D, np.linalg.norm(r - D * off[:, None], axis=1), abs(off)


def _halve(f, K, up, low, level, least):
    """弯得厉害的裁开：往哪边弯就往哪边裁，两边都弯的裁成四片；边短过 least 的不裁。新角贴回石面，只有一边的片肯裁的那条边除外：新角留在直边上，接茬处才不开口"""
    done, bend = [], lambda p: np.maximum(-(v := f(p)) / low, v / up)
    for i in range(level + 1):
        side, m = (K + np.roll(K, -1, 1)) / 2, K.mean(1)                     # 四条边的当中：ab、bc、cd、da
        x, w = bend(side), np.linalg.norm(side - np.roll(side, 2, 1), axis=2)
        both, u, v = np.maximum(bend(m), _fit(K)[5] / (.6 * up)), np.maximum(x[:, 0], x[:, 2]), np.maximum(x[:, 1], x[:, 3])
        u, v = (far & (i < level) & ((p > 1) | (both > 1) & (p >= .5 * q)) for p, q, far in ((u, v, w[:, 1] > 2 * least), (v, u, w[:, 0] > 2 * least)))
        done.append(K[~u & ~v])
        lab = np.unique(np.rint(side.reshape(-1, 3) * 1e5), axis=0, return_inverse=True)[1].ravel()
        cut = np.bincount(lab, np.stack([u, v, u, v], 1).ravel())[lab].reshape(-1, 4) > 1
        side = np.where(cut[..., None], stick(f, side, 3), side)
        (a, b, c, d), (ab, bc, cd, da), m = (np.moveaxis(K, 1, 0)), np.moveaxis(side, 1, 0), stick(f, m, 3)
        K = np.concatenate([np.stack([p[k] for p in q], 1) for k, *qs in (
            (u & ~v, (a, ab, cd, d), (ab, b, c, cd)), (v & ~u, (a, b, bc, da), (da, bc, c, d)),
            (u & v, (a, ab, m, da), (ab, b, bc, m), (m, bc, c, cd), (da, m, cd, d))) for q in qs])
    return np.concatenate(done)


SPAN = -.5, -.25, 0, .25, .5


def _plates(f, K, up, pad=.004):
    """四边形 → 片：正面朝外；四角扭着的往里按一按，边上放宽几毫米，合缝；架在窝口上的按下去，哪儿也不高出石面 up。骑在石脊两边、朝向说不清的不要"""
    C, U, W, D, slip, off = _fit(K)
    s = (D * normal(f, C)).sum(1)
    C, U, W, D, slip, off, s = (v[abs(s) > .5] for v in (C, U, W, D, slip, off, s))
    U, W, D = np.where(s[:, None] < 0, W, U), np.where(s[:, None] < 0, U, W), D * np.sign(s)[:, None]
    g = 2 * np.minimum(pad + slip, 3 * pad)
    U, W = (v * (1 + g / np.linalg.norm(v, axis=1))[:, None] for v in (U, W))
    C = C - D * np.maximum(off - .006, 0)[:, None]
    away = lambda X: f(X) / np.maximum(np.linalg.norm(slope(f, X), axis=1), .25)      # 窝里两面石头挨着，石形的读数偏小，除以它变得多快才是真离多远
    high = np.max([away(C + a * U + b * W) for a in SPAN for b in SPAN], 0)
    return tuple(np.ascontiguousarray(v) for v in (C - D * np.maximum(high - up, 0)[:, None], U, W, D))


# ─────────────────────────── 石心 ───────────────────────────

def body(f, lo, hi):
    """石头占住的地方：{lo, n, bits}，八分之一格一份"""
    a, n = np.floor(np.array(lo)).astype(int), np.ceil(np.array(hi)).astype(int) - np.floor(np.array(lo)).astype(int)
    X = np.stack(np.meshgrid(*(a[k] + (np.arange(n[k] * GRAIN) + .5) / GRAIN for k in range(3)), indexing="ij"), -1)
    return dict(lo=a.tolist(), n=n.tolist(), bits=base64.b64encode(np.packbits(f(X) < 0).tobytes()).decode())


def solid(d):
    """把 body() 存下的表还原成布尔数组"""
    n = np.array(d["n"]) * GRAIN
    return np.unpackbits(np.frombuffer(base64.b64decode(d["bits"]), np.uint8))[:n.prod()].reshape(n).astype(bool)
