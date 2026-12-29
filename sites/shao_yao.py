"""芍药阑：「嵌雕闌芍藥芽兒淺」「轉過這芍藥欄前，緊靠著湖山石邊」。

《長物志》：「用文石為欄，參差數級，以次列種」——路北三级、路南一级，级间界线错开，每级立一道石栏。
时在三月，芍药只抽了短芽。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core.mount import DEAR
from core.rand import pick
from core.rand import rng as rand
from core.turn import affine, matrices
from kit import bloom as B
from kit import fine as F
from kit import plant as G
from kit import things as H
from kit import timber as T


def build(g):
    w, (x0, z0, x1, z1), (cx, cz) = g.w, g.site.rect, g.site.c
    g.soil, w.dear[g.site.name] = [], DEAR                                  # 从秋千望过来，花板的细棂先叫别的挤掉，就剩个空框子
    for i, bed in enumerate((P.rect(x0, z0, x1, cz - 1), P.rect(x0, cz + 3, x1, z1))):      # 路北、路南
        n = len(w.displays)
        g.soil += H.terrace(w, bed, g.ground, P.GRASS, T.STONE, seed=i)
        if i:
            topple(w, n, cx + .5, z1 + .5)
    for x, z in g.soil:
        w.soil(x, g.ground(x, z), z, "soul_soil")                           # 粗泥、土在日头里是亮橙的，上头再铺薄片，隔远了薄片一收又露出来：底料就用黑土


def topple(w, n, x0, line):
    """南圃临草地的一面，阑干倒了两档：一根望柱连根躺在草里，寻杖脱了榫，一头还插在柱上，一头拖到地下；栏板仰在台脚。

    石料还是 T.carved_rail 雕的那几件，只是换了位置，将来栏杆改了样子，倒的也跟着改。看不见的屏障都还在，人不会从缺口走进花台。
    n 是南圃头一件细件的序号，line 是这一面阑干的中线，倒的是离 x0 最近的那根望柱
    """
    mine, w.displays[n:] = w.displays[n:], []
    M, o = affine(mine)
    mid = o + M @ (.5, .5, .5)
    y = float(P.GRASS + 2)                                                  # 台面
    posts = sorted({round(c[0] * 2) / 2 for c in mid if abs(c[2] - line) < .12 and c[1] > y + 1.0})
    k = min(range(1, len(posts) - 1), key=lambda i: abs(posts[i] - x0))
    a, p, b = posts[k - 1], posts[k], posts[k + 1]
    r = rand("倒阑")
    for d, c in zip(mine, mid):
        if abs(c[2] - line) > .16 or not a + .12 < c[0] < b - .12:
            w.displays.append(d)
        elif abs(c[0] - p) < .12:                                           # 望柱：往南倒，横在草里，头朝东南
            _carry(w, d, ((0, 1, 0), -24.), ((1, 0, 0), 87.), (p, y, line), (p + .10, P.GRASS + 1.10, line + .74))
        elif c[0] < p and c[1] > y + .70:                                   # 寻杖：西头还在卯里
            _carry(w, d, ((0, 1, 0), -17.), ((0, 0, 1), -30.), (a, y + .82, line), (a, y + .80, line))
        elif c[0] < p:                                                      # 栏板：往外歪着，还没倒
            _carry(w, d, ((0, 1, 0), 0.), ((1, 0, 0), 19.), ((a + p) / 2, y, line + .08), ((a + p) / 2, y, line + .08))
        elif c[1] > y + .70:                                                # 东边一档的寻杖：断落在草里
            _carry(w, d, ((0, 1, 0), 13.), ((1, 0, 0), 20.), ((p + b) / 2, y + .82, line), ((p + b) / 2 + .35, P.GRASS + 1.05, line + 1.55))
        else:                                                               # 东边一档的栏板：整片仰在台脚
            _carry(w, d, ((0, 1, 0), 7.), ((1, 0, 0), 83.), ((p + b) / 2, y, line), ((p + b) / 2 + .1, P.GRASS + 1.08, line + .72))
    for _ in range(9):                                                      # 碎石
        x, z, s = r.uniform(a, b + .5), line + r.uniform(.65, 1.7), r.uniform(.06, .15)
        F.box(F._World(w), "calcite", (x, P.GRASS + 1 + s * .3, z), (s, s * .7, s * .8), *(float(v) for v in r.uniform(0, 60, 3)), anchor=(x, P.GRASS + 1.4, z))


def _carry(w, d, spin, tip, pivot, to):
    """把一件细件连同它那一组整个搬走：绕 pivot 先按 tip 翻倒，再按 spin 转，支点落到 to"""
    M = np.stack([B.turn(B.turn(e, *tip), *spin) for e in np.eye(3)], 1)
    (A,), (t,) = affine([d])
    o, c = (M @ (p - pivot) + to for p in (t, t + A @ (.5, .5, .5)))
    at = np.array((c[0], max(c[1] + .3, P.GRASS + 1.4), c[2]))
    w.displays.append({**d, "left": F._quat(M @ matrices(d["left"])[0]), "pos": [round(float(v), 4) for v in at], "trans": [round(float(v), 4) for v in o - at]})


def plant(g):
    """「嵌雕闌芍藥芽兒淺」（尋夢）：成行起垄，窠窠有大有小，空着的几处是没出芽的。三年没人锄，垄间有草"""
    w, gy, (x0, z0, x1, z1) = g.w, g.ground, g.site.rect
    soil, grow = set(g.soil), noise.point(("芍药", 5), 2.2)
    r = rand("芍药行")
    rows = {}
    for k in range(2 * z0, 2 * z1 + 2):
        z = k / 2 + .25
        x = x0 + .2 + .33 * (k % 2)
        while x < x1 + 1:
            c = (math.floor(x), math.floor(z))
            if c in soil:
                rows.setdefault((k, gy(*c)), []).append(x)
            x += .66
    for x, z in soil:                                                       # 圃里只有芍药和我们种的细草，方块的花草一概不进来
        w.keep_clear(x, gy(x, z) + 1, z, x, gy(x, z) + 2, z)
    for (k, y), xs in rows.items():
        z, y = k / 2 + .25, y + 1
        for a in np.arange(math.floor(min(xs)), math.ceil(max(xs)), .34):       # 垄：一坨一坨的土，不是一根木条
            if (math.floor(a), math.floor(z)) in soil and (math.floor(a + .33), math.floor(z)) in soil:
                c = a + .17, y + .012 + r.normal(0, .005), z + r.normal(0, .025)
                size = float(r.uniform(.34, .46)), float(r.uniform(.05, .09)), float(r.uniform(.20, .30))
                turn = float(r.normal(0, 14)), float(r.normal(0, 4)), float(r.normal(0, 4))
                F.box(F._World(w), pick(r, B.EARTH), c, size, *turn, anchor=(c[0], y + .4, z))
        for x in xs:
            q = grow(x, z) + r.normal(0, .10)
            if r.random() > .08:                                            # 空着的是没出芽的
                B.paeony(w, x + r.normal(0, .05), y + .05, z + r.normal(0, .035), 3 if G.FULL else 0 if q < .38 else 1 if q < .60 else 2, seed=k)
    for x, z in sorted(soil):
        y = gy(x, z) + 1
        B.loam(w, x + .5, y, z + .5, 1.08, r)
        for _ in range(int(r.integers(1, 4))):                              # 垄沟里的草、枯叶
            a, b = x + r.uniform(0, 1), z + (.5 if r.random() < .6 else 0) + r.normal(0, .05)
            if r.random() < .22:
                B.withered(w, a, y, b, r, h=r.uniform(.22, .38))
            else:
                B.sedge(w, a, y, b, r, h=r.uniform(.12, .22))
        B.litter(w, [(x + r.uniform(0, 1), y + .012, z + r.uniform(0, 1)) for _ in range(3)], r, B.DEAD, (.06, .12), .5)


STOP = (-5, 0, 4, 235, -3)                                  # 导览站在亭下，望阑、望石
VIEWS = [
    (66.5, -58.4, 18.5, 235, -3, 72),                 # 亭下望阑、望石
    (76.5, -58.4, 24, 125, -2, 72),                    # 石边回望
]
