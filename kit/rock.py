"""掇山摆石：几处共用的摆法。石头本身在 kit/stone.py，这里只管挑哪一块、转到哪边、旁边带几块小的。

boulder 一块卧石、立石或山脚余脉，按长短高低从石头库里挑；scatter 草里几块半埋的点石；shrub 石边一丛灌木，用来挡视线。
parse、quantize 是湖石山的骨架用的：读图样、把占位变成整块半砖楼梯。
"""

import math
from pathlib import Path

import numpy as np

from core.rand import rng as rand
from kit import plant, stone

DATA = Path(__file__).parent / "data"
ST = {"n": "north_bottom", "s": "south_bottom", "w": "west_bottom", "e": "east_bottom", "^": "north_bottom", "v": "south_bottom", "<": "west_bottom", ">": "east_bottom",
      "N": "north_top", "S": "south_top", "W": "west_top", "E": "east_top"}
SHAPE = {"#": "full", "_": "slab_bottom", "=": "slab_top", **{k: "st_" + v for k, v in ST.items()}}


def parse(layers):
    return {(x, y, z): SHAPE[c] for y, L in enumerate(layers) for z, row in enumerate(L) for x, c in enumerate(row) if c != "."}


def _state(m, t):
    if t == "full":
        return m
    kind, *rest = t.split("_")
    return f"{m}_slab[type={rest[0]}]" if kind == "slab" else f"{m}_stairs[facing={rest[0]},half={rest[1]}]"


def quantize(m):
    """2×2×2 占位 → 整块 / 半砖 / 楼梯"""
    X, Y, Z = (n // 2 for n in m.shape)
    out = {}
    for x, y, z in np.argwhere(m.reshape(X, 2, Y, 2, Z, 2).any(axis=(1, 3, 5))):
        c = m[2 * x:2 * x + 2, 2 * y:2 * y + 2, 2 * z:2 * z + 2]
        lo, hi = c[:, 0], c[:, 1]
        k = int(c.sum())
        key = (int(x), int(y), int(z))
        if k >= 7:
            out[key] = "full"
        elif lo.sum() >= 3 and hi.sum() >= 1:
            side = {"west": hi[0].sum(), "east": hi[1].sum(), "north": hi[:, 0].sum(), "south": hi[:, 1].sum()}
            d = max(side, key=side.get)
            out[key] = f"st_{d}_bottom" if side[d] == 2 or hi.sum() == 1 else "full"
        elif lo.sum() >= 2:
            out[key] = "slab_bottom"
    return out


LONE = ("矶二", "卧", "云", "蹲", "鞍", "尖", "立", "平")                      # 单独摆得出去的几种


def boulder(w, x, y, z, rx=2.2, ry=1.6, rz=1.8, seed=0, moss=.3, mix=stone.GREY):
    """一块卧石、立石或山脚余脉：按长短高低从石头库里挑一种，转到合适的朝向，脚边带一两块小的。(x, z) 是中心那格，y 是脚落的那层"""
    r = rand("卧石", x, z, seed)
    want, best = np.array((rx, 1.2 * ry, rz)), None
    for kind in LONE:
        a, b, c = stone.extent(kind)
        for turn, d in ((0, (a, b, c)), (90, (c, b, a))):
            s = want / d
            cost = np.log(s.max() / s.min()) + .7 * max(0, np.log(s).mean()) + .12 * r.random()       # 三边拉得要匀，整块也别放大太多：石片跟着变粗，和旁边的就不像一种石
            if best is None or cost < best[0]:
                best = cost, kind, turn, s
    _, kind, turn, s = best
    m = float(np.exp(np.log(s).mean()))
    s = m * np.clip(s / m, .86, 1.16)                                          # 稍稍拉一拉，不拉到走样
    if turn:
        s = s[::-1]
    yaw, flip = turn + 180 * int(r.integers(2)) + r.uniform(-14, 14), bool(r.integers(2))
    st = stone.lay(w, kind, x + .5, y - .06, z + .5, yaw, tuple(s), flip, mix, seed * 7 + x, None, moss)
    for k in range(int(rx > 1.2) + int(rx > 1.7)):                             # 一大带几小
        a = math.radians(yaw + (25, 200)[k] + r.uniform(-25, 25))
        d = 1.02 * (rx if abs(math.cos(a)) > .7 else (rx + rz) / 2) + .1
        u, v = x + .5 + d * math.cos(a), z + .5 + d * math.sin(a)
        if w.is_air(math.floor(u), y, math.floor(v)) and not w.is_air(math.floor(u), y - 1, math.floor(v)):
            stone.lay(w, ("子", "子二", "扁")[int(r.integers(3))], u, y - .04, v, yaw + r.uniform(-12, 12), r.uniform(.75, 1.05), flip, mix, seed + k, None, moss)
    return st


def scatter(w, spots, ground, seed=0, mix=stone.GREY):
    """点石：几块半埋的平矮石头，一处的石纹同向，大小错开"""
    r = rand("点石", seed, len(spots))
    yaw, n = r.uniform(0, 360), 0
    for i, (x, z) in enumerate(spots):
        g = ground(x, z)
        if g is not None and w.is_air(x, g + 1, z):
            kind = ("子", "扁", "子二", "砾")[(i + int(r.integers(2))) % 4]
            stone.lay(w, kind, x + r.uniform(.35, .65), g + .97, z + r.uniform(.35, .65), yaw + 180 * int(r.integers(2)) + r.uniform(-15, 15),
            r.uniform(.7, 1.05) * (1.5 if kind == "砾" else 1), False, mix, seed + i, None, .35)
            n += 1
    return n


def shrub(w, cells, mix=(("azalea_leaves", 1.),), seed=0, n=4):
    """石边一丛灌木。整格的叶只当芯，挡得住视线，用深色的，退在里头像树丛的暗处；露在外头的面上披薄叶片（kit/plant.py 的 shingle），看不出直边直角。
    mix 里有带花的叶就是开着的杜鹃：芯还是青叶，花一朵一朵另开在外头。cells 是 (x, y, z)；返回种下的格子"""
    r = rand("灌木", seed, len(cells))
    have = [c for c in sorted(cells) if w.set(*c, plant.leaf("oak_leaves"))]
    plant.shingle(w, r, have, n)
    if any(k == "flowering_azalea_leaves" for k, _ in mix):
        plant.flowered(w, r, have, len(have) * 2, "红")
    return have
