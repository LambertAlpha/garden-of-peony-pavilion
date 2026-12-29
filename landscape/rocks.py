"""散在各处的石：溪尾藏源、湖岸石矶、回廊天井的单峰、谷口与路边的点石、竹林空地上的石几。水边的零石随岸坡摆（landscape/waterside.py），湖石山和各处自己的石头不在这里。

石头都从 kit/stone.py 的石头库里挑，和湖石山是同一种石。哪一处摆哪几块，写在总平面的 SHORE_ROCKS、BOULDERS、STREAM_ROCKS。
"""

import math

import numpy as np

from config import site_plan as P
from core import states as S
from core.rand import rng as rand
from core.world import SOFT, Frame
from kit import rock, stone
from kit import things as H

FEET = P.GRASS + 1
LEVEL = P.WATER + .89                                                       # 水面的高度


def build(g):
    w, gy = g.w, g.ground
    with w.part("溪尾", polite=True):
        group(g, P.STREAM_ROCKS, 1, moss=.55, wet=True)
        for x, y, z in list(zip(*np.nonzero((w.own == w.cur) & np.isin(w.g, [i for i, s in enumerate(w.pal) if S.name_of(s) == "tuff_slab"])))):
            w.set(*(int(v) + o for v, o in zip((x, y, z), w.o)), "barrier")                     # 石心的半砖从水口边的土里露出一个方角，换成看不见的
        x, z, size = P.STREAM_PEAK
        stone.peak(w, x - .5, (gy(int(x), int(z)) or P.GRASS) + 1, z - .5, "朵云", "south", True, size, sink=.3, moss=.35, seed=533)
    with w.part("天井峰石", polite=True):
        a, b = P.YARD_ROCK
        stone.peak(w, a, FEET, b, "郭诩", "south", scale=1.12, sink=.1, mix=stone.PALE)
        group(g, [("平", a + 2.0, b + .7, 10, .72), ("子", a - .7, b + 1.6, -4, .9), ("砾", a + 1.3, b + 1.7, 14, 1.4)], 4)
    with w.part("石矶", polite=True):
        steps(w)
        for i, stones in enumerate(P.SHORE_ROCKS.values()):
            group(g, stones, 20 + i, wet=True)
    with w.part("点石", polite=True):
        for i, stones in enumerate(P.BOULDERS.values()):
            group(g, stones, 40 + i, moss=.38)
    with w.part("石屏", SOFT):                                             # 灌木，跟石头一起挡住梅冠
        for i, spots in enumerate(P.THICKETS.values()):
            rock.shrub(w, [(x, FEET + k, z) for (x, z), (lo, hi) in spots.items() for k in range(lo, hi)], seed=i)
        for (x, z), k in P.NO_STEP.items():
            w.set(x, FEET + k, z, "barrier")
    with w.part("竹里石几"):
        x, z = P.GLADE
        H.stone_table(Frame(w, x, P.GRASS, z), 0, 0, stools=3)
        w.keep_clear(x - 2, FEET, z - 2, x + 2, FEET + 2, z + 2)
    w.later.append(lambda: litter(w))


def group(g, stones, seed, moss=.3, wet=False):
    """摆一组石头。脚落在当地的地面；水里的、石矶，落在水面上，小的底下再垫一块扁石沉在水里，不然从岸上看下去是漂着的"""
    for i, (kind, x, z, yaw, size, *more) in enumerate(stones):
        gy = g.ground(math.floor(x), math.floor(z))
        y = LEVEL if gy is None or kind in ("矶", "矶二") and wet else gy + .95
        dy, flip = (more + [0, False])[:2]
        stone.lay(g.w, kind, x, y + dy, z, yaw, size, flip, seed=seed * 11 + i, wet=LEVEL if wet else None, moss=moss,
                  low=max(y, P.GRASS if wet else y))
        if wet and gy is None and stone.extent(kind)[1] < .8:
            stone.lay(g.w, "扁", x, LEVEL - .56, z, yaw + 34, max(.8, 1.1 * size), seed=seed * 13 + i, wet=LEVEL, moss=0, low=P.GRASS, core=False)


def steps(w):
    """水阁南边下水的几级踏石：水阁的第二条路。踩得上去的是一格楼梯，外头的毛石踏面收尾时贴（landscape/waterside.pave），两旁各倚一块卧石，挡住楼梯的侧面"""
    x, z = P.STEPS
    w.box(x, P.YMIN + 1, z, x, P.GRASS, z + 1, "andesite")
    w.set(x, FEET, z, "andesite_stairs[facing=north]")
    for kind, a, b, yaw, size in (("子", -.10, .55, 80, (.72, .62, .9)), ("子二", 1.14, .50, 100, (.66, .74, .9)), ("砾", 1.22, 1.18, 30, 1.1)):
        stone.lay(w, kind, x + a, FEET - .08, z + b, yaw, size, seed=len(kind) * 7 + yaw, core=False)
    w.box(x + 1, P.YMIN + 1, z, x + 1, P.WATER, z, "tuff")
    w.set(x + 1, P.GRASS, z, "andesite_slab")


def litter(w):
    """竹丛里散着的半砖：一半换成琢过的卵石，一半换成苔。竹配石，得是同一种石"""
    if "竹" not in w._part_idx:
        return
    r = rand("竹里零石", 1)
    slabs = np.isin(w.g, [i for i, s in enumerate(w.pal) if S.name_of(s).endswith("_slab")])
    with w.part("竹", SOFT):
        for q in np.argwhere(slabs & (w.own == w._part_idx["竹"])):
            x, y, z = (int(v) + o for v, o in zip(q, w.o))
            w.set(x, y, z, "air")
            if r.random() < .5:
                kind, size = [("砾", 1.6), ("子二", .8)][int(r.integers(2))]
                stone.lay(w, kind, x + .5, y - .04, z + .5, r.uniform(0, 360), size * r.uniform(.85, 1.1), seed=x * 7 + z, moss=.42, core=False)
            else:
                w.set(x, y, z, "moss_carpet")
