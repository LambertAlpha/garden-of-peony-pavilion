"""濯缨水阁：「斷煙中見水閣摧殘，畫船拋躱，冷鞦韆尚挂下裙拖」（《拾畫》）。

原文只说有一座水阁，已经残了；名字和样子借苏州网师园的濯缨水阁（清代实例，明代旁证是张宏《止園圖》里的歇山水榭）：
三间，卷棚歇山，石柱落水，水从阁底流过，台面离水只有一尺来高。《長物志·廣池》：「最廣處可置水閣」。
半在岸上、半在水上：西面临水全敞，朱栏鹅颈（《長物志》亭榭廊廡許用「朱欄及鵝頸承坐」）；南北半窗，东面开门。
「摧殘」是没人照管，不是遭劫。毛病都从漏雨的西北角起：背阴当风，望板先朽，瓦落了，底下的挂落、靠背跟着朽掉，地上返苔；
北窗一扇脱了榫，南窗摘下一扇靠在墙边。柱梁还正，仍站得住人。
坏在西北，是因为柳梦梅从东北的断垣走来，沿湖岸绕到阁前：北边一路看得见，正面从湖上望过来也看得见。局部坐标左右翻过（东面的门、西面的水不变），+x 朝北。
东南角贴着曲廊亭，两檐迎面，那只翼角照样做全，走线小一号，两边的檐才离得开。
陈设照《長物志》卷十论亭榭的意思：不蔽风雨，只放旧漆、方面、粗足的桌凳，不放精细家具——一张粗足方桌、两只杌子、一张空琴几。都是补建。
窗心用「玉磚街」（《園冶·戶槅》），横竖错缝，像砌砖；地上也是条砖错缝，漏雨的一角让苔吃了。
"""

import math
from functools import partial

import numpy as np

from core import noise
from core import states as S
from core.rand import rng as rand
from core.world import Frame
from kit import fine as F
from kit import floor
from kit import furniture as U
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

COLS = (-5, -2, 2, 5)                                                       # 三间：3-4-3，进深一间 6 格
MID = (-1, 0, 1)
OAK, PALE, BARE = "dark_oak_planks", "pale_oak_planks", "acacia_wood[axis=z]"          # 望板：好的；瓦没了、日晒雨淋褪成灰的，同半亭
TILES = R.Tiles(wear=.24, moss=.05, sick=(4, 2))                            # 病根在望砖塌了的那几格：瓦落尽的一角，边上最旧
# 翼角：西南角照常；东北角的戗尖断了；东南角小一号；西北角在 bare_corner 里
WINGS = {(-1, 1): {}, (1, -1): dict(tip=(.30, .20)), (-1, -1): dict(lift=.8, out=.3, reach=2.6, tip=(.26, .46), size=.29)}


def turned(g):
    """左右翻过的局部坐标"""
    return Frame(g.w, g.site.c[0], g.site.floor, g.site.c[1], g.site.face, mirror=True)


def build(g):
    w, fr = g.w, turned(g)
    stage(g, fr)
    # 柱枋：临水一排细柱；后檐的柱子包在粉墙里
    T.posts(fr, [(a, 3) for a in COLS], 1, 4)
    T.beams(fr, 5, 3, 5)
    for a in (-2, 2):
        T.beam(fr, a, -2, a, 2, 5)
    walls(g, fr)
    # 西面临水：次间鹅颈椅，明间敞开，两级石阶下到水面——沧浪之水，可以濯缨
    T.bench(fr, 5, 3, 1, T.RED, gaps={(a, 3) for a in MID}, sides=("south",))
    fr.set(3, 1, 4, "air")                                                  # 靠背掉了一块，落在屋里
    T.leaf(fr, (2.55, 1.05, 1.25), (.94, 0, .34), (-.34, 0, .94), 1.5, .62, "pickets", wood=T.Wood(bar="mangrove_planks"), anchor=(3.2, 1.6, 1.9))
    fr.box(-1, 0, 4, 1, 0, 4, "andesite_stairs[facing=north]")              # 石阶和垂带收尾时统一贴（kit/path.treads）
    fr.box(-1, -1, 5, 1, -1, 5, "andesite_slab[type=top,waterlogged=true]")
    for a, b, st in ((-1, .55, "stone"), (.55, 2, "andesite")):             # 贴着水的一块踏石，刚刚出水
        F.box(fr, st, ((a + b) / 2, -.035, 5.52), (b - a - .012, .13, 1.08), anchor=((a + b) / 2, .5, 5.5))
    for a, b in ((-5, -2), (-2, 2)):                                        # 挂落剩了两间，漏雨那间的没了
        p, q = fr.pt(a + .625, 5, 3.5), fr.pt(b + .375, 5, 3.5)
        F.frieze(w, (p[0], p[2]), (q[0], q[2]), p[1])
    sh = R.xieshan(fr, 7, 5, 6, tiles=TILES, roll=True, c=3, style="tou", which=WINGS)
    sh.frame((-4.5, 5.5, -2, 3.5), cols=(-1.5, 2.5), hole={(5, 3), (4, 3), (5, 2), (4, 2)})
    bare_corner(fr, sh)
    w.later.append(partial(fallen, fr))
    furnish(fr)
    T.plaque(g.frame(), "濯纓水閣", .5, 4.74, 3.62, scale=2.0)               # 字不能跟着翻
    fr.keep_clear(-1, 1, -6, 1, 3, 3)
    r = rand("水阁柳", 1)
    for b in range(-6, 7):                                                  # 南边那株柳只许搭到檐角，不许盖住半面屋
        fr.keep_clear(-3 - int(r.integers(0, 2)), 6, b, 7, 16, b)


def stage(g, fr):
    """阁底：水上那一半搁在四道石梁上，梁下立石柱；临水的边包着通长的石梁，上头压一圈挑出来的阶沿石；漏雨的一角苔最厚"""
    damp = noise.point("水阁", 3.0)
    cells = {(a, b): "mossy_stone_brick" if damp(a, b) < (.62 if a > 2 and b > 0 else .24) else "polished_andesite" for a in range(-5, 6) for b in range(-3, 4)}
    K.stage(fr, cells, {(a, b) for a in COLS for b in (0, 3)}, g.land.wet)
    for a in COLS:
        F.box(fr, "andesite", (a + .5, .34, 1.4), (.42, .32, 5.5), anchor=(a + .5, .3, 4.3))
    r, over = rand("水阁阶沿"), {s: [b for b in range(-3, 4) if g.land.wet(*fr.xyz(s, 0, b)[::2])] for s in (5, -5)}
    moist = noise.point("水阁石梁", 2.4)
    K.girder(fr, "south", 3, -5.02, 6.02, [a + .5 for a in COLS], moist)
    for i, (a, b) in enumerate(W.cuts(-5.07, 6.07, 1.5, 2.5, r)):
        F.box(fr, ("stone", "andesite", "stone")[i % 3], ((a + b) / 2, .949, 3.785), (b - a - .014, .13, .57), anchor=((a + b) / 2, 1.5, 3.9))
    for s, side, x in ((5, "east", 5.785), (-5, "west", -4.785)):
        if over[s]:
            K.girder(fr, side, s, min(over[s]), 4.02, [.5, 3.5], moist)
            for i, (a, b) in enumerate(W.cuts(min(over[s]), 3.49, 1.5, 2.5, r)):
                F.box(fr, ("andesite", "stone")[i % 2], (x, .949, (a + b) / 2), (.57, .13, b - a - .014), anchor=(x + (.7 if s > 0 else -.7), 1.2, (a + b) / 2))
    dry = [(a, b) for (a, b), m in cells.items() if m == "polished_andesite" and abs(a) < 5 and abs(b) < 3]
    floor.bricks(fr, dry, old=(("mossy_stone_bricks", .14), ("cracked_stone_bricks", .10)), seed=5)


def walls(g, fr):
    """东面次间粉墙、明间门；南北各一段粉墙、四扇半窗"""
    w = g.w
    for s in (-1, 1):
        for a in (2, 3, 4, 5):
            fr.box(s * a, 1, -3, s * a, 4, -3, "smooth_quartz")
        fr.box(s * 5, 1, -2, s * 5, 4, -2, "smooth_quartz")
        F.box(fr, "polished_andesite", (.5 + s * 3.55, 1.16, -2.5), (3.98, .32, 1.09), anchor=(.5 + s * 3.5, 2.5, -3.4))        # 勒脚
        F.box(fr, "polished_andesite", (.5 + s * 5, 1.16, -.02), (1.09, .32, 6.03), anchor=(.5 + s * 5.8, 2.5, .5))
        F.box(fr, OAK, (.5 + s * 1.47, 2.5, -2.5), (.18, 3.0, 1.1), anchor=(.5, 2.5, -2.5))                                       # 门框
    T.long_window(fr, [(a, -3) for a in MID], 4, 4, "north", kind="bricks")
    F.box(fr, OAK, (.5, 4.08, -2.5), (3.0, .16, 1.1), anchor=(.5, 2.5, -2.5))
    for s, side, gone in ((5, "east", 1), (-5, "west", 0)):                 # 南窗正对下水的踏石，摘掉一扇，那条路才走得通
        T.long_window(fr, [(s, b) for b in (-1, 0, 1, 2) if b != gone], 1, 4, side, sill=1, kind="bricks")
        fr.set(s, 1, gone, "smooth_quartz")
        fr.box(s, 2, gone, s, 4, gone, "barrier" if s > 0 else "air")       # 歪着的那扇还挡得住人；另一扇摘了，翻得出去
    T.leaf(fr, (-2.81, 1.02, -1.10), (1, 0, 0), (0, .966, -.259), .76, 3, "bricks", anchor=(-2.5, 2.4, -.8))                 # 摘下来的一扇，靠在后墙
    fr.set(-3, 1, -2, "barrier")
    T.leaf(fr, (5.95, 1.68, 1.30), (0, .12, .993), (0, .993, -.12), .76, 3, "bricks", anchor=(6.4, 3.4, 1.5))              # 脱了榫的一扇，坠下一截，斜在框外
    # 旧迹：墙根返潮，粉皮一片片剥落，挨着漏雨角的北墙最重。种子是挑过的：薄片不伸进门洞、不探出墙角
    y = fr.xyz(0, 1, 0)[1]
    rows = {"east": [(a, -3) for a in range(5, -6, -1)], "north": [(5, b) for b in range(-3, 3)], "south": [(-5, b) for b in range(-3, 3)]}
    for (side, line), wear, seed in zip(rows.items(), (1.1, 1.7, .65), (4, 59, 143)):
        W.aged(w, [fr.xyz(a, 0, b)[::2] for a, b in line], [y] * len(line), [y + 4] * len(line), side, wear=wear, seed=seed, foot=.32)


def bare_corner(fr, sh):
    """瓦落椽露的一角。断口一层层退进去：角梁和摔网椽伸得最远，椽头落在原来那条起翘的檐口线上，还靠断剩的连檐连着；望板朽得长短不齐；再往里才是瓦，一垄一垄断在不同的地方"""
    r, X, Z = rand("水阁残角", 4), sh.x1 + 1, sh.z1 + 1
    turn = lambda p, side: p if side else (X - Z + p[2], p[1], Z - X + p[0])      # 西檐的画法对折到北檐
    at = lambda side, u, d, y=None: np.array(turn((X - u, sh.p(d) if y is None else y, Z - d), side))      # u 离角多远，d 离檐口多远；不给 y 就是瓦面
    for a in range(5):
        for b in range(5 - a):
            fr.box(sh.x1 - a, sh.y0 - ((a, b) != (2, 2)), sh.z1 - b, sh.x1 - a, sh.y0 + 3, sh.z1 - b, "air")
    for a, b in ((4, 1), (3, 2), (2, 3), (1, 4)):                           # 断口上的瓦掏空，换成薄薄一张
        fr.box(sh.x1 - a, sh.y0 - (max(a, b) == 4), sh.z1 - b, sh.x1 - a, sh.y0 + 1, sh.z1 - b, "air")
        sh.plated.add((sh.x1 - a, sh.z1 - b))

    def sheet(side, u0, u1, d0, d1):
        """一张瓦，底下一层望板"""
        mid, ex, ez = at(side, (u0 + u1) / 2, (d0 + d1) / 2), at(side, u0, d0) - at(side, u1, d0), at(side, u0, d0) - at(side, u0, d1)
        mid[1] = (sh.p(d0) + sh.p(d1)) / 2
        sh._plate(mid, ex, ez, .13, 0, sh.shown(math.floor(mid[0]), math.floor(mid[2])))
        sh._plate(mid, ex, ez, .04, -.135, OAK)

    def cheek(side, u, d, low):
        """断口里露出来的芯子，拿旧板挡上，不露整块的方角"""
        for a in (d, d + .5):
            top = sh.p(a) - .15
            sh.stick(at(side, u - .014, a, (low + top) / 2), at(side, u - .014, a + .5, (low + top) / 2), top - low, .02, OAK)

    def tip(d, dy=0.):
        up, out = R.flare(d)
        return X - d + out, up + dy, Z + out
    for side, ribs in ((1, "#/##.#/##.##/"), (0, "#.#/##.##/##.")):
        for u, d in ((4, 1), (3, 2)):
            sheet(side, u, u + 1, d, d + 1)
            for k, short in enumerate((.76, .45, .16)):                     # 檐口这一头断得参差
                c, e = u + (k + .5) / 3, d - 1 + short + float(r.uniform(-.12, .12))
                sheet(side, c - 1 / 6, c + 1 / 6, e, d)
                sh.row(at(side, c, e), at(side, c, d), sh.t.tile, True)
        cheek(side, 5, 1, .0)
        cheek(side, 4, 2, 1.0)
        rod = lambda pts, size, state=OAK, **kw: sh.rod([turn(p, side) for p in pts], size, state, **kw)
        for i, c in enumerate(ribs):                                        # 摔网椽从角柱头撒开；"/" 断了半截，"." 没了
            d = .36 + .27 * i
            q, t, k = np.array((X - 2.95 - .2436 * d, .03, Z - 2.9)), np.array(tip(d, -.10)), 1 if c == "#" else float(r.uniform(.45, .75))
            if c != ".":
                rod([q, q + (t - q) * k], (.105, .105))
        for i in range(4):                                                  # 往里几根直的，接着好的那一段檐
            u = 4.125 + .25 * i
            sh.stick(at(side, u, 2, -.23), at(side, u, -.05 if i != 1 else .7, -.23), .085, .085, OAK)
        for i, u in enumerate((4.45, 4.1, 3.7, 3.35, 3.0, 2.7)):            # 望板：靠檐口的朽得多
            if i != 1 + side:
                p, q = at(1, 5, .17 + i / 3, -.166), at(1, u + float(r.uniform(-.2, .2)), .17 + i / 3, -.166 - float(r.uniform(0, .05)))
                rod([tuple(p), tuple(q)], (.03, .30), PALE if i % 3 == 2 else BARE)
        rod([tuple(at(1, 4.3, 1.1, -.29)), tuple(at(1, 3.5, 1.5, -.86))], (.03, .28), BARE)      # 一块钉子脱了一头，垂着
        for i in range(3):                                                  # 枋上散着几块，漏得见天
            u, d = 2.7 + float(r.uniform(0, .5)), 2.2 + .33 * i
            rod([tuple(at(1, u, d, .03 + .03 * i)), tuple(at(1, u + 1.9, d + float(r.uniform(-.12, .12)), .02 + .03 * i))], (.035, .27), BARE)
        rod([tip(d, .02) for d in ((5.6, 3.6, 2.5, 1.6, 1.0) if side else (5.6, 3.2))], (.13, .09))
    sh.rod([turn(p, 0) for p in (tip(3.2, .02), (X - 1.75, -.72, Z + .06))], (.13, .09), OAK)       # 北檐的连檐断了，垂着
    sh.rod([(X - 3.1, .14, Z - 3.1), (X + .12, -.03, Z + .12)], (.27, .24), OAK)                 # 老戗
    sh.rod([(X - .14, .02, Z - .14), (X + .74, 1.20, Z + .74)], (.22, .20), OAK)                 # 嫩戗，斜立在老戗头上
    sh.rod([(X - 1.3, .20, Z - 1.3), (X - .45, .27, Z - .45), (X + .16, .58, Z + .16)], (.17, .15), OAK)      # 菱角木、扁檐木，把夹角填顺


def fallen(fr):
    """掉下来的瓦碎在檐下的草里，横着几截断椽"""
    w, r = fr.w, rand("水阁碎瓦", 1)
    for _ in range(40):
        x, z = 6.9 + r.normal(0, .5), 3.4 + r.normal(0, 1.2)
        p = fr.pt(x, 1, z)
        c = [math.floor(v) for v in p]
        s = float(r.uniform(.10, .25))
        if w.is_air(*c) and S.is_full(w.get(c[0], c[1] - 1, c[2])):         # 水面上、石级上不放
            F.box(fr, "deepslate_tiles" if r.random() < .6 else "cobbled_deepslate", (x, 1.025, z), (s, .025, s * float(r.uniform(.45, .9))),
                  float(r.uniform(0, 180)), float(r.normal(0, 10)), float(r.normal(0, 10)), anchor=(x, 1.4, z))
    for a, b in (((7.75, 1.05, 2.5), (6.35, 1.07, 3.9)), ((6.55, 1.06, 1.3), (7.35, 1.10, 2.2)), ((7.0, 1.14, 2.75), (6.15, 1.10, 2.45))):
        F.bar(w, fr.pt(*a), fr.pt(*b), .105, .105, OAK, anchor=fr.pt((a[0] + b[0]) / 2, 1.8, (a[2] + b[2]) / 2))


def furnish(fr):
    """粗足旧桌上半局残棋，两只杌子倒了一只；对面窗下一张空琴几。中间留空走路"""
    at = lambda x, z, face=0, **kw: U.Spot(fr, x, 1, z, face, **kw)
    s = at(4.42, .50, 2)
    U.square_table(s, w=1.04, h=.80, wood=U.WARM)
    s.block((4, 0))
    p = s.on(0, .80, 0, 6)                                                   # 棋盘：线画粗些才看得见
    p.box("birch_planks", (0, .014, 0), (.50, .028, .50))
    for i in range(9):
        q = -.216 + .054 * i
        p.box("dark_oak_planks", (q, .0288, 0), (.004, .0014, .436))
        p.box("dark_oak_planks", (0, .0290, q), (.436, .0014, .004))
    for i, (u, v) in enumerate(((2, 2), (2, 5), (3, 3), (5, 2), (4, 4), (5, 5), (3, 6), (6, 4), (1, 4), (6, 6), (2, 6), (7, 5), (5, 3))):
        p.round("black_concrete" if i % 2 else "white_concrete", (-.216 + .054 * u, .035, -.216 + .054 * v), .040, .010, 3)
    for q, st in ((-1, "black_concrete"), (1, "white_concrete")):            # 两只棋罐
        c = s.on(q * .37, .80, q * .30)
        c.round(U.WARM, (0, .035, 0), .110, .070, 4)
        c.round(st, (0, .068, 0), .086, .006, 4)
    U.stool(at(3.42, .56, 8), w=.42)
    U.toppled(fr, 3.66, 1.92, face=38, make=U.stool, a=.21, up=0, w=.42)
    s = at(-3.5, .5)                                                         # 琴几空着：琴是佳器，不会留在这里淋雨
    U.qin_table(s, w=1.36, h=.76)
    s.block((-4, 0))
    floor.litter(fr, ((4.3, 2.3, .7, 12), (-3.7, 1.9, .5, 6), (1.6, -1.6, .4, 4)), seed=7)
    H.dusk(fr, [(a, 3, b) for a in (-4, -1, 2, 4) for b in (-1, 1)])


def plant(g):
    w, fr = g.w, turned(g)
    base = [fr.xyz(a, 0, -4)[::2] for a in range(-6, 7) if abs(a) > 1] + [fr.xyz(s * 6, 0, b)[::2] for s in (-1, 1) for b in range(-3, 4)]
    G.edging(w, base, g.ground, density=.6)
    for a, b, n, side in ((-4, -3, 3, "north"), (-5, -3, 2, "north"), (5, -3, 4, "north"), (5, -2, 2, "east"), (-5, -3, 2, "west")):       # 墙根的藤，只上到半墙
        dx, dz = S.DIRS[side]
        for k in range(1, n + 1):
            if S.is_full(fr.get(a, k, b)):
                fr.set(a + dx, k, b + dz, f"vine[{S.OPP[side]}=true]")


STOP = (2.1, 0, .7, 88, 0)                                  # 导览站在阁里望湖：翠轩、秋千、牡丹亭都在对岸
VIEWS = [
    (78, -59.2, 42, 280, -5, 68),                       # 湖上斜看：水阁在前，曲廊亭在后
    (84, -58.4, 31, 305, -4, 72, "morning"),            # 北岸来路，一扇窗歪在框外
    (80, -55, 38, 290, 14, 40),                         # 漏雨的一角，连着屋里
    (93.6, -58.4, 43.2, 88, 0, 84, "dusk"),             # 阁内望湖
]
