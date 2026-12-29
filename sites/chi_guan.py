"""池馆：「畫廊金粉半零星，池館蒼苔一片青。踏草怕泥新繡襪，惜花疼煞小金鈴」（驚夢）。

原文只说了三样：馆在池边，满地是苔，花上系着小铃。画廊与它对举，并没有说相连，廊尾接进馆里是总平面的安排。房子的样子也是推定的：
三间，进深六格，西头接画廊、东头接爬山廊，人从山墙的门里穿堂而过；南面临水全敞，次间朱栏鹅颈（《長物志》許「亭榭廊廡可用朱欄及鵝頸承坐」），
正中挑出一方石台，低头看鱼；北面粉墙开半窗，窗外是溪尾、山脚和两株海棠。
屋顶是卷棚悬山，不起脊、不翘角：1551 年文徵明《拙政園圖冊》里临水的小屋多是这样平直的檐口，也好和隔水的濯缨水阁（歇山）分开。
荒废只到「苔」：屋架还正，瓦掉得少；水汽从前檐和北墙脚两头往屋里走，方砖先从砖缝里绿起来，走人的一道还露着灰。
陈设照《長物志》卷十「亭榭」：「須得舊漆、方面、粗足、古朴自然者」，一案一椅，椅子倒了；墙上一轴荷下水禽，绳子滑了半截，画斜着。都是补建。
窗心「柳條變人字」（《園冶·戶槅》）。小金鈴是护花铃，红丝系着，吓走来啄花的鸟；这里挂在支起的窗扇下，窗外就是海棠。《長物志》说石上「久生苔，自然古色」。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core.rand import rng as rand
from kit import bloom, floor, rock
from kit import fine as F
from kit import furniture as U
from kit import painting as D
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

OAK, WHITE = "dark_oak_planks", "smooth_quartz"
COLS = (-5, -2, 2, 5)                                                       # 三间：3-4-3
MID = (-1, 0, 1)                                                            # 明间的门洞、两头的门洞都是三格
TILES = R.Tiles(wear=.09, moss=.012)
MOSSY = .40                                                                 # damp 低于这个数，砖就绿了


def damp(a, b, f=noise.point("池馆苔1", 2.6)):
    """返潮的深浅，越小越湿：水汽从前檐和北墙脚往里走，当中走人的一道最干。种子是挑过的，苔都长在两边"""
    return f(a, b) + .10 * min(4 - b, b + 2.4) - .15 - .05 * (abs(a) > 3)


def build(g):
    fr = g.frame()
    stage(g, fr)
    room = {(a, b) for a in range(-5, 6) for b in range(-2, 3) if abs(a) < 5 or abs(b) < 2}
    dry = {c for c in room if damp(*c) >= MOSSY}
    floor.laid(fr, dry, tones=(("andesite", .12), ("stone", .08), ("mossy_stone_bricks", .03)), seed=4)                   # 半米方砖：干着的一半
    floor.laid(fr, room - dry, tones=(("andesite", .26), ("stone", .16), ("mossy_stone_bricks", .22)), seed=5)            # 返潮的一半，颜色深
    moss(fr, eaves(fr))
    T.posts(fr, [(x, 3) for x in (-5, -2, 2, 5)], 1, 4)
    walls(fr)
    T.beams(fr, 5, 3, 5)
    T.bench(fr, 5, 3, 1, T.RED, gaps={(a, 3) for a in MID}, sides=("south",))
    R.gable(fr, 6, 5, 6, code="SFTTS=", tiles=TILES, roll=True, over=1, wall=3).frame((-4, 5, -2, 3.5), cols=(-1.5, 2.5))
    beams(fr)
    T.plaque(fr, "池館", .5, 4.74, 3.62, scale=2.4)
    T.couplet(fr, "畫廊金粉半零星", "池館蒼苔一片青", 2, 3.73, 1.95)         # 原句：「畫廊金粉半零星，池館蒼苔一片青」（驚夢）
    furnish(fr)
    for z in (-1, 1):                                                       # 爬山廊只有三格宽，最后一对柱正好立在门口当中：不让它立，枋接过去插进山墙
        fr.set(6, 3, z, T.HOLLOW)
    fr.keep_clear(6, 1, -1, 6, 2, 1)
    fr.keep_clear(-5, 1, -1, 5, 3, 1)
    fr.keep_clear(-4, 1, -2, 4, 8, 2)                                       # 一直留到望板底：树冠见空就长，海棠的叶子伸进过屋里
    fr.keep_clear(-2, 1, 3, 2, 4, 6)


def stage(g, fr):
    """地面：满铺方砖，前两排架在水上，前檐柱落到水底；正中一方石台再挑出一格。临水的边包一道石梁，阶沿石压在上头（eaves）"""
    tile, cells = K.pattern("square"), {}
    for a, b in [(a, b) for a in range(-5, 6) for b in range(-3, 4)] + [(a, 4) for a in range(-2, 3)]:
        v = damp(a, b)
        cells[a, b] = "mossy_cobblestone" if v < .16 else "mossy_stone_brick" if v < MOSSY else tile(*fr.xyz(a, 0, b)[::2])
    K.stage(fr, cells, {(a, 3) for a in COLS}, g.land.wet)
    for a in (-2, 2):                                                       # 两道石梁挑着台子
        F.box(fr, "andesite", (a + .5, .32, 3.4), (.42, .34, 3.1), anchor=(a + .5, .3, 5.4))
    wet = [b for b in range(-3, 4) if g.land.wet(*fr.xyz(5, 0, b)[::2])], [b for b in range(-3, 4) if g.land.wet(*fr.xyz(-5, 0, b)[::2])]
    moist = noise.point("池馆石梁", 2.2)
    for side, line, lo, hi in (("south", 3, -5.02, -1.98), ("south", 3, 2.98, 6.02), ("south", 4, -2.02, 3.02), ("west", -2, 4, 5.02), ("east", 2, 4, 5.02),
                               *((s, a, min(q), 4.02) for s, a, q in (("east", 5, wet[0]), ("west", -5, wet[1])) if q)):
        K.girder(fr, side, line, lo, hi, [a + .5 for a in COLS], moist)
    for a, b in W.cuts(-2, 3, 1.1, 1.8, rand("池馆石沿")):                    # 台边一道矮石沿
        F.box(fr, "stone", ((a + b) / 2, 1.07, 4.92), (b - a - .008, .14, .16), anchor=((a + b) / 2, 1.6, 4.92))
    for x in (-1.92, 2.92):
        F.box(fr, "stone", (x, 1.07, 4.42), (.16, .14, .84), anchor=(x, 1.6, 4.42))


def eaves(fr):
    """檐下一排与挑出去的石台：长条的阶沿石，一块一块横着接，往水面上挑出七公分。返回石头的接缝 [(x, z, 横着的吗)]，半米一段"""
    r, seams = rand("池馆阶沿"), [(x / 2 + .25, 4, True) for x in range(-4, 6)]
    for b, x0, x1 in ((3, -5, 6), (4, -2, 3)):
        cut = [x0]
        while cut[-1] < x1:
            n = float(r.uniform(1.5, 2.5))
            cut.append(x1 if x1 - cut[-1] - n < 1.1 else cut[-1] + n)
        seams += [(x, b + q, False) for x in cut[1:-1] for q in (.25, .75)]
        for i, (p, q) in enumerate(zip(cut, cut[1:])):
            p, q = p - .07 * (p == x0), q + .07 * (q == x1)
            F.box(fr, ("stone", "andesite", "stone")[(i + b) % 3], ((p + q) / 2, .949 - .002 * (b == 3), b + .538), (q - p - .014, .13, 1.063), anchor=((p + q) / 2, 1.5, b + .5))
    return seams


def moss(fr, seams):
    """苔：砖缝石缝里先绿起来，断断续续，粗细不匀，薄薄的小片挤着爬；最湿的地方从缝里漫开，连成一摊一摊，边上碎，当中厚。走人的一道还露着灰"""
    w, r = fr.w, rand("池馆砖缝", 1)
    room = lambda x, z: -4.96 < x < 5.96 and -1.96 < z < 3.02 and (abs(x - .5) < 4.4 or z > -.9)
    wet = lambda x, z: damp(x - .5, z - .5)
    tiles = [(i / 2 + .25, k / 2, True) for i in range(-10, 12) for k in range(-4, 7)] + [(i / 2, k / 2 + .25, False) for i in range(-10, 13) for k in range(-4, 6)]
    for x, z, flat in [q for q in tiles if room(*q[:2])] + seams:
        v = wet(x, z)
        if v > .62 or r.random() < 1.6 * (v - .32):
            continue
        n, wide, u = float(r.uniform(.20, .56)), float(r.uniform(.035, .060 + .22 * max(.55 - v, 0))), (1, 0, 0) if flat else (0, 0, 1)
        q = np.array((x, 1.0075 + .010 * (z > 3.01), z)) + np.array(u) * (float(r.uniform(-.10, .10)) - n / 2)
        K.creep(w, fr.pt(*q), np.subtract(fr.pt(*u), fr.pt(0, 0, 0)), (0, 1, 0), n, wide, r)
    for i in range(-20, 26):
        for k in range(-8, 20):                                             # 一摊一摊：越湿越密，也越大
            x, z = i / 4 + float(r.uniform(-.12, .12)), k / 4 + float(r.uniform(-.12, .12))
            v = wet(x, z)
            if (room(x, z) or abs(x - .5) < 2.4 and 3 <= z < 4.8 or abs(x - .5) < 5.3 and 3 <= z < 3.9) and r.random() < 2.6 * (.41 - v):
                bloom.felt(w, *fr.pt(x, 1.010 + .008 * (z > 3), z), float(r.uniform(.18, .34) + .9 * max(.33 - v, 0)), r)
    for z, n, xs in ((-3.05, -1, (-4.6, -3.1, -1.7, .4, 2.2, 3.9, 5.3)), (-1.985, 1, (-3.4, -1.6, 1.7, 4.4))):      # 北墙脚：窗外滴水的一线最潮，苔从地里参差地爬上墙
        for x in xs:
            p, q = np.array(fr.pt(x + float(r.uniform(-.4, .4)), 1.02, z)), np.array(fr.pt(x, 1.02, z + n)) - np.array(fr.pt(x, 1.02, z))
            bloom.felt(w, *p, float(r.uniform(.26, .52) if n < 0 else r.uniform(.14, .26)), r, n=q, long=float(r.uniform(1.4, 2.4)))


def walls(fr):
    """北面次间半窗，明间一堵实墙挂画；东西两面正中开门，砖细门框"""
    for a in range(-5, 6):
        for y in range(1, 5):
            fr.set(a, y, -3, "barrier" if abs(a) in (3, 4) and y > 1 else WHITE)
    for s in (-1, 1):
        for b in range(-2, 3):
            for y in range(1, 5):
                if abs(b) > 1 or y == 4:
                    fr.set(5 * s, y, b, WHITE)
        x = .5 + 5 * s
        for z in (-1.08, 2.08):                                             # 砖框只外露一线，压在洞口外沿
            F.box(fr, "polished_andesite", (x, 2.57, z), (1.07, 3.14, .13), anchor=(x, 2.5, .5))
        F.box(fr, "polished_andesite", (x, 4.08, .5), (1.075, .13, 3.29), anchor=(x, 2.5, .5))
        F.box(fr, OAK, (.5 + 5.36 * s, 3.4, -2.86), (.34, 4.8, .34), anchor=(.5 + 6 * s, 3.0, -3.4))      # 转角的柱，露在外角，一直顶到望砖
        F.box(fr, OAK, (.5 + 2 * s, 3.4, -2.5), (.3, 4.8, 1.06), anchor=(.5 + 2 * s, 3.0, -1.6))         # 墙里的柱，两面各露一线，接住大梁的梁头
    F.box(fr, "polished_andesite", (.5, 1.15, -2.5), (11.08, .3, 1.09), anchor=(.5, 1.5, -3.5))              # 勒脚
    shut(fr, -3.0)
    propped(fr, 4.0)


def shut(fr, u0):
    """关着的三扇半窗：柳条变人字"""
    for i in range(3):
        T.leaf(fr, (u0 - 1 + 2 * i / 3, 2.05, -2.5), (1, 0, 0), (0, 1, 0), 2 / 3, 2.90, "chevrons", anchor=(u0 - 1 + 2 * (i + .5) / 3, 3.5, -1.5), seed=i)


def propped(fr, u0, tilt=58):
    """支窗：下半截固定，上半截从上端往外推，用细竿撑在下半截的上沿；扇底系两只小铃"""
    M, hinge = F._rot(0, tilt), (u0, 4.92, -2.98)
    at = lambda u, v: tuple(p + q for p, q in zip(hinge, M @ (u, -v, 0)))
    u, v, o = M @ (1, 0, 0), M @ (0, 1, 0), (u0, 3.5, -3.5)
    F.box(fr, OAK, (u0, 4.93, -2.5), (2, .06, .12), anchor=(u0, 3.5, -1.6))
    for i in (0, 1):
        T.leaf(fr, (u0 - 1 + i, 2.05, -2.5), (1, 0, 0), (0, 1, 0), 1, .95, "chevrons", anchor=(u0 - .5 + i, 2.6, -1.5), seed=i)
        T.leaf(fr, at(-.97 + .97 * i, 1.94), u, v, .97, 1.92, "chevrons", anchor=o, seed=2 + i)
    p, q = (u0 + .7, 2.99, -2.54), at(.7, 1.86)                             # 撑竿
    F.bar(fr.w, fr.pt(*p), fr.pt(*q), .05, .05, "spruce_planks", anchor=fr.pt(*o))
    for u, drop in ((-.72, .34), (.3, .46)):
        H.bell(fr, *at(u, 1.94), drop)
    fr.w.lop |= {tuple(math.floor(c) for c in fr.pt(u0 + a, 4.92 - h, -3 - b)) for a in (-.9, .9) for h, b in ((.4, .5), (.9, .5), (.9, 1.5), (1.4, 1.5))}      # 窗外的海棠枝让开窗扇


def beams(fr):
    """两榀大梁；檩头从两边山墙里挑出去接博风。屋里的檩条由屋架（kit/roof.py frame）照提栈来画，这里不重画"""
    for a in (-2, 2):
        T.beam(fr, a, -2, a, 2, 5)
    for s in (-1, 1):
        for y, d in ((8.35, .85), (7.35, 1.85)):
            for k in (-1, 1):
                F.box(fr, OAK, (.5 + k * 5.75, y, .5 + s * d), (1.1, .28, .28), anchor=(.5 + k * 6.6, y - .4, .5 + s * d))


def furnish(fr):
    """西窗下一张旧案，案前的椅子倒了；东窗下一张粗足方桌、一只坐墩；明间墙上一轴荷下水禽，歪着，轴下一盆小松。南半边空着，给人倚栏看水"""
    at = lambda x, z, face=0, **kw: U.Spot(fr, x, 1, z, face, **kw)
    s = at(-3.0, -1.52)
    U.painting_table(s, w=1.76, d=.62)
    U.inkstone(s.on(.20, .81, .02, 8), dry=True)
    U.brush(s.on(-.10, .81, .16, 40))
    U.candle(s.on(-.62, .81, -.08))
    s.block((-4, -2), (-3, -2))
    U.toppled(fr, -2.72, -.30, face=158)
    fr.set(-3, 1, -1, "barrier")
    s = at(3.56, -1.46, 4)
    U.square_table(s, w=.90, h=.80, wood=U.WARM)
    U.teacup(s.on(.12, .80, .10))
    U.teacup(s.on(-.14, .834, -.06, roll=90))
    s.block((3, -2), (3, -1))
    U.drum(at(3.10, -.62), "stone", "andesite")
    D.scroll(fr, .5, 2.60, -2.0, w=1.00, h=2.10, paint="egret", tilt=4.5, silk="stripped_birch_wood[axis=x]", cloth="gray_terracotta", old=True)
    H.penzai(fr, 0, -2)
    H.lamp4(fr, -2, 4, 0, lit=False)
    H.dusk(fr, [*((a, 3, -1) for a in range(-4, 5, 2)), *((a, 3, 1) for a in (-3, 0, 3)), (0, 7, 0)])
    floor.litter(fr, ((-4.1, 1.6, .5, 7), (4.4, .9, .5, 7), (1.9, 2.2, .5, 5)), seed=6)


def plant(g):
    """馆后：窗外看得到的一小片山脚。溪边两块卧石，海棠脚下几丛蕨，山墙外一丛杜鹃"""
    w, fr, gy, y, (cx, cz) = g.w, g.frame(), g.ground, P.GRASS + 1, g.site.c
    wet = noise.point("馆后苔", 2.2)
    for x in range(cx - 5, cx + 6):                                         # 檐下滴水的一线，草长不好，长的是苔
        for b in (-5, -4):
            if wet(x, cz + b) < (.62 if b == -4 else .36):
                w.soil(x, P.GRASS, cz + b, "moss_block")
    rock.boulder(w, cx - 4, y, cz - 7, 1.3, 2.4, 1.1, seed=3, moss=.35)     # 正对西窗；图样里的小峰只有两格厚，从画廊侧看像块板
    rock.boulder(w, cx + 3, y, cz - 8, 1.6, 1.3, 1.2, seed=2, moss=.35)
    for a, b, s in ((0, -8, "flowering_azalea"), (1, -7, "flowering_azalea"), (2, -9, "flowering_azalea"), (0, -6, "azalea"),
                    (-1, -7, "allium"), (2, -6, "allium"), (-2, -5, "short_grass"), (6, -5, "short_grass"),
                    *((a, b, "fern") for a, b in ((-5, -5), (-3, -5), (-2, -6), (2, -7), (3, -5), (5, -5)))):
        x, z = cx + a, cz + b
        if gy(x, z) is not None and w.name(x, gy(x, z), z) in G.SOILS:
            w.set(x, gy(x, z) + 1, z, s)
    G.edging(w, [(cx + a, cz - 4) for a in range(-5, 6)] + [(cx + 6, cz + b) for b in (-3, -2, 2)], gy, density=.5)
    for a, n in ((-5, 3), (5, 2)):                                          # 背阴的墙角，薜荔爬上来几尺；再多就不如粉壁了
        for k in range(1, n + 1):
            w.set(*fr.xyz(a, k, -4), "vine[south=true]")


STOP = (0, 0, 4.3, 180, 8)                                  # 导览站在石台上回头看屋里：「池館蒼苔一片青」（驚夢）
VIEWS = [
    (42.5, -58.3, 39.5, 163, -3, 64),                   # 画船船头前的水面上，斜看正面（走不到）
    (30.5, -58.4, 26.5, 270, 0, 75, "morning"),         # 从画廊走进来，一眼望穿到爬山廊
    (38.5, -58.4, 30.8, 180, 13, 82, "morning"),        # 石台上回头看屋里的苔
    (50.5, -58.4, 34, 121, -3, 65),                     # 曲桥上看东头：爬山廊的枋插进山墙，隔水是翠轩
]
