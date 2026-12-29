"""原版的光照，离线算一遍：每一格的方块光与天光（0–15）。

细件的位置放在它自己底下当中（core/mount.py），不一定是该取光的那一格，亮度就在这里算好、逐件写死。
规则照 1.21.4：每走一格至少减一级，实心块挡死，水和树叶减一级，半砖与楼梯按朝着的那一面挡；露天的天光直下不减。
"""

from functools import lru_cache

import numpy as np
from numba import njit

from core import states as S

CLEAR = {"barrier", "light", "glass", "structure_void"}                          # 整块但完全透光
STEP = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}
FACES = list(STEP)


@lru_cache(None)
def dims(state):
    """这种方块让光减几级：0、1，或 15（挡死）"""
    n, p = S.parse(state)
    if n in S.AIRS or n in CLEAR or n.endswith(("_stained_glass", "_grate")):
        return 0
    if S.has_tag(n, "leaves") or n in ("ice", "slime_block", "mangrove_roots", "cobweb"):
        return 1
    if S.is_full(state):
        return 15
    return int(S.is_source(state) or n in ("water", "lava"))


@lru_cache(None)
def glows(state):
    n, p = S.parse(state)
    if n == "light":
        return int(p.get("level", 15))
    if n.endswith("candle"):
        return 3 * int(p.get("candles", 1)) if p.get("lit") == "true" else 0
    if n in ("lantern", "shroomlight", "glowstone", "sea_lantern", "jack_o_lantern") or n.endswith("froglight"):
        return 15
    return {"soul_lantern": 10, "torch": 14, "wall_torch": 14, "glow_lichen": 7}.get(n, 0)


@lru_cache(None)
def shuts(state):
    """六个面各挡住哪几角（四位二进制）。只有半砖和楼梯这类按形状挡光，别的都算不挡（实心块另由 dims 挡死）"""
    n, p = S.parse(state)
    solid = np.zeros((2, 2, 2), bool)                                            # 八角哪几角是实的 [x, y, z]
    if S.has_tag(n, "slabs") and p["type"] != "double":
        solid[:, int(p["type"] == "top"), :] = True
    elif S.has_tag(n, "stairs"):
        solid[:, int(p["half"] == "top"), :] = True
        dx, dz = S.DIRS[p["facing"]]
        bend, _, hand = p["shape"].partition("_")
        a, b = S.DIRS[S.RING[(S.RING.index(p["facing"]) + (1 if hand == "right" else -1)) % 4]]
        for x in (0, 1):
            for z in (0, 1):
                back, side = (2 * x - 1) * dx + (2 * z - 1) * dz > 0, (2 * x - 1) * a + (2 * z - 1) * b > 0
                if {"straight": back, "outer": back and side, "inner": back or side}[bend]:
                    solid[x, int(p["half"] != "top"), z] = True
    elif n in ("dirt_path", "farmland"):
        solid[:, 0, :] = True
        return tuple(15 if f == "down" else 0 for f in FACES)
    out = []
    for f in FACES:
        ax = next(i for i, v in enumerate(STEP[f]) if v)
        face = np.take(solid, int(sum(STEP[f]) > 0), axis=ax).ravel()
        out.append(int(sum(1 << i for i, v in enumerate(face) if v)))
    return tuple(out)


def levels(w):
    """(方块光, 天光)，与 w.g 同形"""
    dim = np.array([dims(p) for p in w.pal], np.uint8)[w.g]
    shut = np.array([shuts(p) for p in w.pal], np.uint8)
    glow = np.array([glows(p) for p in w.pal], np.uint8)[w.g]
    d = np.array([STEP[f] for f in FACES], np.int64)
    sky = np.zeros_like(glow)
    _pour(dim, shut, w.g, sky)
    _spread(dim, shut, w.g, glow, d)
    _spread(dim, shut, w.g, sky, d)
    return glow, sky


@njit(cache=True)
def _pour(dim, shut, g, sky):
    """露天的天光从上往下直照，碰到挡光的为止"""
    X, Y, Z = g.shape
    for x in range(X):
        for z in range(Z):
            above = 0                                                             # 上面那格朝下的一面挡住几角
            for y in range(Y - 1, -1, -1):
                v = g[x, y, z]
                if dim[x, y, z] or (above | shut[v, 1]) == 15:
                    break
                sky[x, y, z] = 15
                above = shut[v, 0]


@njit(cache=True)
def _spread(dim, shut, g, lv, d):
    """从亮的往暗的漫。边界以外的不管"""
    X, Y, Z = g.shape
    todo = [[(0, 0, 0)] for _ in range(16)]
    for x in range(X):
        for y in range(Y):
            for z in range(Z):
                if lv[x, y, z]:
                    todo[lv[x, y, z]].append((x, y, z))
    for k in range(16):
        todo[k].pop(0)
    for n in range(15, 1, -1):
        q = todo[n]
        i = 0
        while i < len(q):
            x, y, z = q[i]
            i += 1
            if lv[x, y, z] != n:
                continue
            for f in range(6):
                a, b, c = x + d[f, 0], y + d[f, 1], z + d[f, 2]
                if not (0 <= a < X and 0 <= b < Y and 0 <= c < Z):
                    continue
                t = n - max(1, dim[a, b, c])
                if t > lv[a, b, c] and (shut[g[x, y, z], f] | shut[g[a, b, c], f ^ 1]) != 15:
                    lv[a, b, c] = t
                    todo[t].append((a, b, c))
