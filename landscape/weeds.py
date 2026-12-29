"""水草与水边的草：水底的草甸、湾角石旁的菖蒲芦苇、三三两两的浮叶。季节是三月：新叶刚过膝，去年的枯秆还立着几枝。

「忌荷葉滿池，不見水色」（《長物志·廣池》）：草只长在近岸和湾里，湖心留白。原文没有写到水草，这一篇都是补建。
"""

import math

import numpy as np

from config import site_plan as P
from core.rand import pick
from core.rand import rng as rand
from core.world import SOFT, WATER
from kit import fine as F
from landscape import bank as B
from landscape.terrain import BASE, SURFACE

FACE = B.FACE
FRESH = (("green_concrete_powder", .46), ("moss_block", .34), ("green_terracotta", .20))      # 新叶：嫩的、匀的、背阴的
STRAW = (("birch_planks", .55), ("stripped_oak_wood[axis=x]", .45))                             # 去年的枯秆


def build(g, slope):
    with g.w.part("水草", WATER):
        meadow(g, slope)
    with g.w.part("菖蒲芦苇", SOFT):
        for i, (x, z, kind, n) in enumerate(P.REEDS):
            if not stand(g.w, slope, x + .5, z + .5, kind, n, seed=i):
                g.unsown.append(f"水草 {kind} {x, z}")
    with g.w.part("浮叶", SOFT):
        for i, (x, z, n) in enumerate(P.LOTUS):
            if pads(g, x + .5, z + .5, n, seed=i) < n:
                g.unsown.append(f"荷 {x, z}")


def meadow(g, slope):
    """水底的草：成片，近岸和桥下多、湖心少。锦鲤游的那几圈、浮叶底下、潭心留清水。

    矮草的叶尖离水面还有一拃，隔着水是一团一团的暗绿；高草的梢会露出水面一点，只夹在菖蒲芦苇丛边上和桥下
    """
    w, land, r = g.w, g.land, rand("水草")
    x0, z0, x1, z1 = slope.box
    f, h = B.wave("草甸", slope.H.shape, 3.4), B.wave("草稀", slope.H.shape, 1.5)
    koi = lambda x, z: any(math.hypot(x - a, z - b) < 2.6 for a, b, _ in P.KOI)
    pads_ = lambda x, z: any(math.hypot(x - a, z - b) < 1.6 for a, b, _ in P.LOTUS) or math.hypot(x - P.RILL_LIP[0][0], z - P.RILL_LIP[0][1]) < 5      # 跌水底下水急，也不长
    tufts = [(x + .5, z + .5) for x, z, *_ in P.REEDS]
    n = [0, 0]
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if not land.wet(x, z) or w.name(x, SURFACE, z) != "water" or koi(x, z) or pads_(x, z):
                continue
            d = -float(slope.at(x + .5, z + .5, slope.s))                                       # 离岸
            v = float(slope.at(x + .5, z + .5, f)) + .42 * float(slope.at(x + .5, z + .5, h))
            roof = not w.is_air(x, BASE, z)                                                       # 桥下、台下背阴，草也长
            cut = (.10 if d < 2.2 else .20 if d < 3.6 else .54 if d < 5 else .96) - .12 * roof
            if v < cut or r.random() < .40:
                continue
            deep = w.name(x, SURFACE - 1, z) == "water"
            foot = w.get(x, SURFACE - 1 - deep, z)
            if not B.S.is_full(foot):
                continue
            if deep and r.random() < .7 and (roof or min(math.hypot(x + .5 - a, z + .5 - b) for a, b in tufts) < 2.7):
                n[1] += 1
                w.set(x, SURFACE - 1, z, "seagrass")                                              # 两格高的那种，梢头比水面高一两个像素，断成一粒粒浮着的绿方块
            else:
                n[0] += 1
                w.set(x, SURFACE - deep, z, "seagrass")
    return n


def blade(w, r, p, lean, turn, ln, wide, m, bend=.5):
    """一片剑叶：两节，下半截挺，上半截往外弯。lean 度，turn 是往哪边倒"""
    u = np.array((math.cos(turn), 0, math.sin(turn)))
    side = (-u[2], 0, u[0])
    a, b = math.radians(lean), math.radians(lean + 26 * bend + r.uniform(0, 12))
    q = p + (u * math.sin(a) + (0, math.cos(a), 0)) * ln * .58
    e = q + (u * math.sin(b) + (0, math.cos(b), 0)) * ln * .42
    air = np.array((q[0], max(q[1], FACE + .25), q[2]))
    F.bar(w, p, q, wide, .012, m, up=side, anchor=air, ext=.004)
    F.bar(w, q, e, wide * .62, .010, m, up=side, anchor=air)


def stand(w, slope, x, z, kind, n, seed=0):
    """一丛水边的草。(x, z) 附近找水线，顺着岸散成 n 簇：蒲 菖蒲，芦 芦苇（新芽夹枯秆），香 香蒲（去年的蒲棒）"""
    r = rand("蒲芦", seed)
    a, b = np.meshgrid(np.arange(-1.8, 1.81, .2), np.arange(-1.8, 1.81, .2), indexing="ij")
    X, Z = x + a.ravel(), z + b.ravel()
    run = slope.land.spring
    up = run is not None and float(run.off(x, z)) < 2                                            # 曲水上段的水面高一格，另有自己的岸线
    s = run.off(X, Z) if up else slope.at(X, Z, slope.s)
    face = B.BRIM if up else FACE
    free = ~slope.cell(slope.built, X, Z) & ~slope.cell(slope.road, X, Z)
    ok = np.flatnonzero((s > -.62) & (s < .16) & free)
    if not len(ok):
        return 0
    put = []
    for i in sorted(ok, key=lambda i: math.hypot(X[i] - x, Z[i] - z) + r.uniform(0, .7)):
        if len(put) == n:
            break
        if all(math.hypot(X[i] - p, Z[i] - q) > .46 for p, q in put):
            put.append((X[i], Z[i]))
    for k, (p, q) in enumerate(put):
        y, big = B.BRIM - .30 if up else float(slope.at(p, q)) - .03, r.uniform(.84, 1.16) * (1.08 if k == 0 else .92)
        for i in range(int(r.integers(8, 12)) if kind == "蒲" else int(r.integers(6, 9))):
            t, d = r.uniform(0, 6.283), abs(r.normal(0, .10))
            foot = np.array((p + d * math.cos(t), y, q + d * math.sin(t)))
            if kind == "蒲":
                blade(w, r, foot, 4 + 95 * d + r.uniform(0, 7), t, (r.uniform(.62, .98) - d) * big + max(face - y, 0) * .7, r.uniform(.034, .052), pick(r, FRESH))
            elif kind == "香":
                blade(w, r, foot, 3 + 55 * d + r.uniform(0, 5), t, r.uniform(.95, 1.35) * big + max(face - y, 0) * .7, r.uniform(.024, .034), pick(r, FRESH), .25)
            else:
                blade(w, r, foot, 3 + 60 * d + r.uniform(0, 6), t, r.uniform(.55, 1.0) * big + max(face - y, 0) * .7, r.uniform(.020, .030), pick(r, FRESH), .8)
        old = {"蒲": 0, "香": int(r.integers(1, 3)), "芦": int(r.integers(2, 5))}[kind]
        for _ in range(old):                                                                       # 去年的：香蒲棒、芦秆
            t, lean = r.uniform(0, 6.283), math.radians(r.uniform(1, 9))
            u = np.array((math.sin(lean) * math.cos(t), math.cos(lean), math.sin(lean) * math.sin(t)))
            foot = np.array((p + r.normal(0, .09), y, q + r.normal(0, .09)))
            ln = r.uniform(1.15, 1.6) * big
            e, air = foot + u * ln, foot + u * max(ln * .6, .5)
            F.bar(w, foot, e, .018, .018, pick(r, STRAW), anchor=air)
            if kind == "香":
                F.bar(w, e - u * .20, e - u * .03, .052, .052, "brown_terracotta", anchor=air)
            else:                                                                                  # 芦花已经飞得差不多，剩几根枝
                for i in range(3):
                    v = u * .16 + np.array((math.cos(t + i * 1.9), .35, math.sin(t + i * 1.9))) * r.uniform(.05, .09)
                    F.bar(w, e - u * (.02 + .07 * i), e - u * (.02 + .07 * i) + v, .022, .012, "birch_planks", anchor=air)
    return len(put)


def pads(g, x, z, n, seed=0):
    """一簇浮叶：大不过两尺，小的才展开，挤在一头，另一头散开。贴着水面，不用原版一格大的荷叶"""
    w, r, put = g.w, rand("浮叶", seed), []
    for _ in range(n * 14):
        if len(put) == n:
            break
        s = float(np.clip(r.normal(.30, .08), .17, .46))
        d, t = abs(r.normal(0, .30 + .11 * len(put))), r.uniform(0, 6.283)
        p, q = x + d * math.cos(t) * 1.25, z + d * math.sin(t)
        c = (math.floor(p), math.floor(q))
        if not g.land.wet(*c) or w.name(c[0], SURFACE, c[1]) not in B.WET or not w.is_air(c[0], BASE, c[1]) or any(math.hypot(p - a, q - b) < (s + e) * .47 for a, b, e in put):
            continue
        put.append((p, q, s))
        yaw, m = r.uniform(0, 90), pick(r, (("green_concrete_powder", .42), ("moss_block", .30), ("green_terracotta", .20), ("brown_terracotta", .08)))
        for i in range(3):                                                                        # 三片方的各错 30 度，凑成圆的
            F.slab(w, (p, FACE + .012 + .0021 * i + .0007 * (len(put) % 3), q), (s * .77, .010, s * .77), m, yaw + 30 * i, anchor=(p, FACE + .5, q))
    return len(put)
