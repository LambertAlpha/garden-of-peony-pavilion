"""曲廊亭：名字是借来的——原文只有「迴廊那廂，陳師父來了」（《肅苑》），没有写到这座亭。

东廊从北来，廊桥往南去，亭是转折处的歇脚。形制取八角攒尖、圆宝顶：《止園圖》里池亭顶上就是一个圆球；
《長物志》嫌小六角亭，所以不做六角。廊顶从亭檐底下穿进来，亭子高出一头，照苏州园林廊接亭的常例，没有查到图样，高差是试出来的。
屋面九格宽，出檐只有一格半：西北面紧挨着水阁的翼角，照常例出两格，两边的檐就扎在一起。
南北贯通，东西两面坐槛。亭西一片草坡下到水边，矶石平铺到水面，可以蹲下来看湖。
"""

import math

from config import site_plan as P
from core import states as S
from kit import fine as F
from kit import path as K
from kit import plant as G
from kit import rock, stone
from kit import roof as R
from kit import things as H
from kit import timber as T

POSTS = [(a, b) for a in (-2, 2) for b in (-3, 3)] + [(a, b) for a in (-3, 3) for b in (-2, 2)]      # 七格见方去角
FLOOR = {(a, b) for a in range(-4, 5) for b in range(-4, 5) if abs(a) + abs(b) <= 6}
FEET = P.GRASS + 1
SHELF = {                                                                   # 石矶：键是 z，头一格在亭心往西 18 格。# 平到水面、s 半级踏步；外角削掉，两级的边都不取直
    -2: "  ###ss",
    -1: " #####s",
    0: "#####s ",
    1: " ####ss",
    2: "   #ss ",
}
NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))
#  石面：石头库里挑的几块，(哪一种, 从头一格往东, 从亭心往南, 朝向, (宽, 高, 深) 各放几倍, 顶面离草面下那一层多高)。前六块平在水面，后几块是踏步
LEDGE = [("矶二", 2.2, .45, 8, (1.25, .55, 1.25), .035), ("矶二", 3.7, -.38, -14, (1.12, .52, 1.10), .045), ("矶二", 3.4, 2.0, 12, (.95, .50, .95), .030),
         ("扁", .55, 1.35, 34, (1.05, .90, 1.15), .020), ("扁", 1.15, -1.05, -28, (.95, .85, 1.05), .025), ("子", -.05, -.25, 60, (.95, .75, 1.10), -.030),
         ("平", 6.05, -.67, 80, (.92, 1.0, 1.30), .525), ("平", 5.90, 1.05, 84, (1.32, 1.0, 1.28), .530), ("平", 5.05, 2.45, 6, (1.22, 1.0, 1.15), .520)]


def build(g):
    w, fr = g.w, g.frame()
    x, y, z = fr.xyz(0, 0, 0)
    K.pave(w, {(x + a, z + b) for a, b in FLOOR}, y, "dou", border="polished_andesite", origin=(x - 1, z - 1))
    T.posts(fr, POSTS, 1, 5)
    T.beam_ring(fr, sorted(POSTS, key=lambda c: math.atan2(c[1], c[0])), 6)
    for s in (-3, 3):
        T.beam(fr, s, -1, s, 1, 4)                                          # 南北两面：廊顶顶到这道枋为止，枋上一排横披
        T.long_window(fr, [(s, b) for b in (-1, 0, 1)], 5, 5, "east" if s > 0 else "west", kind="well")
        for t in (-1, 1):                                                   # 细柱与枋、板之间的缝用木条塞严，不漏光
            F.box(fr, "dark_oak_planks", (s + .5, 5, .5 + t * 1.69), (.14, 2, .4), anchor=(s + .5, 3.5, .5 + t))
        p, q = fr.pt(-1.375, 6.03, s + .5), fr.pt(2.375, 6.03, s + .5)      # 东西两面挂落，贴着廊枋的底
        F.frieze(w, (p[0], p[2]), (q[0], q[2]), p[1])
    T.beam(fr, -2, 0, 2, 0, 6)
    T.beam(fr, 0, -2, 0, 2, 6)
    T.bench(fr, 3, 3, 1, T.RED, gaps={(a, b) for a in (-3, 3) for b in (-3, 3)}, sides=("south", "north"))
    sh = R.octagon(fr, 4, 2, 7, tiles=R.Tiles(wear=.05), deep=1.5)
    R.cage8(sh, 1.5, ceil=lambda d: max(.46 * d - .90, 1.17 * d - 3.03))    # 檐步平，望砖搭在桁条上，外头看不见它的边；往里转陡，和瓦面之间处处留得下一层瓦块——细件挡不住雨
    H.lamp4(fr, 0, 5, 0, lit=False)
    fr.keep_clear(-3, 1, -1, 3, 3, 1)
    for a, b in FLOOR - {(1, -4)}:                                          # 亭外散水上不长东西
        w.keep_clear(x + a, y + 1, z + b, x + a, y + 2, z + b)
    w.keep_clear(x - 1, y + 1, z - 5, x - 1, y + 3, z - 4)                  # 东廊朱栏断开一处，出去就是草坡
    for s in (-1, 1):
        w.keep_clear(x + s, y + 1, z + 5, x + s, y + 1, z + 5)              # 廊桥的朱栏从桥头柱子起，不要在柱前多出一截
    shelf(g)


def shelf(g):
    """石矶：几块大矶石平铺到水面，边沿错着咬进水里，靠岸几块矮石当踏步。石面不平，踩的是底下看不见的垫脚；贴着石头的草坎换成苔，不露泥"""
    w, (cx, cz) = g.w, g.site.c
    cells = {(cx - 18 + i, cz + b): c for b, row in SHELF.items() for i, c in enumerate(row) if c != " "}
    for (x, z), c in cells.items():
        w.set(x, P.GRASS - 1, z, "barrier[waterlogged=true]" if c == "#" else "mossy_cobblestone")
        w.set(x, P.GRASS, z, "mossy_cobblestone_slab[type=bottom]" if c == "s" else "air")
        w.keep_clear(x, P.GRASS, z, x, P.GRASS + 3, z)
    ring = {(x + a, z + b) for x, z in cells for a, b in NEAR} - set(cells)
    for x, z in ring:
        w.soil(x, P.GRASS, z, "moss_block")
    w.later.append(lambda: [w.soil(x, P.GRASS, z, "mossy_cobblestone_slab[type=bottom]") for x, z in sorted(ring)      # 四面都比它低的一格土，方方一块墩在水边：也落半格
                            if not any(S.is_full(w.get(x + a, P.GRASS, z + b)) for a, b in NEAR)])
    for i, (kind, a, b, yaw, size, top) in enumerate(LEDGE):
        stone.lay(w, kind, cx - 18 + a, P.GRASS + top - stone.extent(kind)[1] * size[1], cz + b, yaw, size, bool(i % 2), seed=61 + 7 * i, wet=P.WATER + .89, moss=.26, core=False)
    K.walk(w, K.trail([(cx + a, cz + b) for a, b in ((-2, -4), (-4, -3), (-8, -1), (-11, -.5))], 2), g.ground, "flag", ragged=.35)


def plant(g):
    w, gy, (x, z) = g.w, g.ground, g.site.c
    at = lambda *cells: [(x + a, z + b) for a, b in cells]
    G.reeds(w, at((-13, -4), (-12, -4), (-13, -3), (-12, 2), (-11, 2), (-11, 3), (-10, 3)), FEET, seed=4)
    rock.boulder(w, x - 7, FEET, z + 4, 1.3, .8, .9, seed=3)                # 柳根边一块卧石，几块平矮的散在草里，可以坐
    rock.scatter(w, at((-5, 1), (-9, 2), (-10, -3)), gy, seed=6)
    out = {(a + i, b + j) for a, b in FLOOR for i in (-1, 0, 1) for j in (-1, 0, 1)} - FLOOR
    G.edging(w, at(*out), gy, density=.5, seed=1)


STOP = (-10, 0, 15, 215, -4)                                # 导览站在东南水湾边：廊桥架在荷叶上，通到亭子
VIEWS = [
    (92.5, -58.4, 65.5, 215, -4, 66),                   # 东南水湾边：廊桥架在荷叶上，通到亭子
    (86, -58.4, 51, 272, -10, 58),                      # 石矶上来
    (101, -58.4, 52.6, 150, -6, 85, "dusk"),            # 坐在亭里回望残阁
    (72, -46, 58, 238, 18, 55),                         # 俯看屋面接廊
]
