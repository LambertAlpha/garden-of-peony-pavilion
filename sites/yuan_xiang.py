"""远香堂（借名）：全园主厅，隔着湖正对牡丹亭。

名字借自苏州拙政园，《牡丹亭》里没有；剧中相当的去处只叫「堂上」：「報堂上夫人穩便」（尋夢）。
形制也照那座四面厅：四面长窗，不砌一堵实墙，外面绕一圈檐廊，坐在厅里四面都是景。那座厅是清代重建的，四面厅没有晚明的凭据；
堂要宏敞、前后有轩有庭、台阶用石，则是《長物志》卷一的话。
等级按知府四品（《明史》卷六十八）：厅堂至多五间七架，屋脊许用瓦兽，不做重檐重栱，梁柱门窗不用朱。
有一处不合制度：同一条也「不許歇山轉角」。四面厅四面都要出檐，这里仍用歇山，凭的是 1617 年刻本把杜家绣房、门楼都画成歇山。
厅前平台直到水边；池边的栏杆照《長物志》卷一：矮石莲柱夹一道木栏，比整段石栏雅。
厅后贴墙一条窄院，「藉以粉壁為紙，以石為繪」（《園冶·峭壁山》），开着后窗看就是一幅画。
屋里的摆法借「爹娘寬坐後堂，女孩兒敢進三爵之觴」（訓女）：屏前两把圈椅并排朝湖，案上三只酒爵，倒了一只。那一幕在衙署后堂，不在花园里。
两边的短榻照《長物志》卷十「敞室」：「列木几極長大者於正中，兩傍置長榻無屏者各一」。屋里三年没人坐：椅子少了、倒了，风把叶子吹到了屋角。
后步柱之间的飞罩是补建：明代只见于文字，实物都是清代的，花样取这座厅的名字，两股藤缠着荷花、荷叶、莲蓬。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core.rand import pick
from core.rand import rng as rand
from kit import fine as F
from kit import floor, rock, stone
from kit import furniture as U
from kit import painting as D
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

TILES = R.Tiles(wear=.08, moss=0)                        # 瓦只旧，不生苔：苔瓦的颜色太浅，大屋顶上看着像污迹
OUTER = [(a, b) for a in (-9, -7, -3, 3, 7, 9) for b in (-5, 5)] + [(a, b) for a in (-9, 9) for b in (-3, 3)]      # 檐柱：2-4-6-4-2 × 2-6-2
CORNER = [(a, b) for a in (-7, 7) for b in (-3, 3)]
CORE = [(a, b) for a in (-3, 3) for b in (-3, 3)]                                                                  # 明间四根步柱
SLABS = K._blend(21, [("mossy_stone_bricks", 6), ("stone_bricks", 88), ("cracked_stone_bricks", 6)], 2.2)          # 平台：条石错缝
PEBBLE = K._mix(("gravel", 45), ("andesite", 25), ("cobblestone", 22), ("stone", 8))                              # 后院：鹅子石铺在不常走的地方（《園冶》）
LOG = "stripped_dark_oak_log"
WOOD = "dark_oak_planks"


def build(g):
    w, fr, back = g.w, g.frame(), g.frame(facing="south")
    x, y, z = fr.xyz(0, 0, 0)
    terrace(w, x, z)
    court(w, x, z)
    T.base(fr, -9, 9, -5, 5)
    K.pave(w, K.rect(x - 8, z - 4, x + 8, z + 4), y, "plain")
    w.box(x - 7, y, z - 3, x + 7, y, z + 3, "light_gray_concrete_powder")                          # 屋里磨砖斜铺，「惟廳堂廣廈中鋪，一概磨磚」（《園冶·鋪地》）
    floor.tiles(fr, -6.46, -2.46, 7.46, 3.46, diag=True, seed=1)
    floor.border(fr, -6.46, -2.46, 7.46, 3.46, .54)
    H.steps(fr, 0, 6, w=5, h=1, side="polished_andesite_stairs")
    H.steps(back, 0, 6, w=3, h=1, side="polished_andesite_stairs")
    # 柱枋：当中四根步柱粗一号，一直顶到梁架
    T.posts(fr, OUTER, 1, 5)
    T.posts(fr, CORNER, 1, 5, drum=False)
    T.posts(fr, CORE, 1, 6, d=.60)
    T.beams(fr, 9, 5, 6)
    T.beams(fr, 7, 3, 6)
    sh = R.xieshan(fr, 11, 7, 7, code="S=FSFTT", tiles=TILES, corner="shui", ends="shou", c=4, style="juan")
    sh.frame((-8.5, 9.5, -4.5, 5.5), cols=(-2.5, 3.5))
    infill(fr, sh)
    windows(fr)
    flying_screen(fr)
    side = {(a, b) for a in range(-2, 3) for b in (-5, 5)}                   # 明间前后敞着，其余檐柱之间一圈坐槛
    T.bench(fr, 9, 5, 1, T.RED, gaps=side | set(OUTER), back=False)
    furnish(fr)
    T.plaque(fr, "遠香堂", .5, 5.72, 5.62, scale=2.8, style="金字")
    fr.keep_clear(-2, 1, 4, 2, 3, 8)
    fr.keep_clear(-1, 1, -7, 1, 3, -4)
    back.keep_clear(12, 6, -7, 13, 16, 7)                                    # 东山墙外留一线，免得柳枝压到瓦上


def terrace(w, x, z):
    """厅前平台：与平地同高，条石铺到水边，直驳岸，台帮一色错缝的条石，水直抵石脚；左右两处踏步下水，中间三根石莲柱夹一道木栏。(x, z) 是厅的中心"""
    y, z, r = P.GRASS, z - 8, rand("远香堂平台")                               # z 挪到平台的北沿，再往北一格就是湖
    K.pave(w, P.rect(x - 10, z, x + 10, z + 2), y, SLABS)
    for a in range(x - 10, x + 11):
        for k in range(P.YMIN, y):
            w.set(a, k, z, "mossy_stone_bricks" if r.random() < .15 else "stone_bricks")
    w.box(x + 1, P.WATER - 1, z - 1, x + 7, P.WATER, z - 1, "water")         # 浅滩挖深，水直抵石岸
    for a in (x - 6, x + 4):
        w.box(a, y, z, a + 2, y, z, "polished_andesite_stairs[facing=south]")
        w.box(a, P.YMIN, z - 1, a + 2, P.WATER - 1, z - 1, "stone_bricks")
        w.box(a, P.WATER, z - 1, a + 2, P.WATER, z - 1, "andesite")
        w.box(a, P.YMIN, z - 2, a + 2, P.WATER - 1, z - 2, "stone_bricks")
        w.box(a, P.WATER, z - 2, a + 2, P.WATER, z - 2, "stone_brick_stairs[facing=south,waterlogged=true]")
        w.keep_clear(a, y, z - 2, a + 2, y + 3, z)
        for i, st in enumerate(("stone", "andesite")):                       # 踏步当中歇脚的一方，高出水面一掌
            F.slab(w, (a + .75 + 1.5 * i, y - .035, z - .5), (1.49, .13, 1.06), st, anchor=(a + .75 + 1.5 * i, y + .4, z - .5))
        for s, go in ((a, 1), (a + 3, -1)):                                  # 踏步凹进去的两边
            W.revet(w, lambda u, h, o, s=s, go=go: (s + go * o, h, u), z, z + 1, y, y + 1.002, r)
    damp = noise.point("远香台苔", 3.0)
    for a, b in ((x - 10, x - 6), (x - 3, x + 4), (x + 7, x + 11)):
        W.revet(w, lambda u, h, o: (u, h, z - o), a, b, P.WATER - .3, y + 1, r, cope=.50, wet=lambda u: damp(u, z), foot=y - .1)
    W.revet(w, lambda u, h, o: (x - 10 - o, h, u), z - .05, z + 2, P.WATER - .3, y + 1, r, cope=.50, wet=lambda u: damp(x - 10, u), foot=y - .1)      # 西头拐过去，到路边为止
    fw, zc = F._World(w), z + .3
    w.keep_clear(x + 1, y, z - 1, x + 3, y + 1, z - 1)
    for a in (x - 2.5, x + .5, x + 3.5):
        an = (a, y + 2.2, zc)
        F.box(fw, "andesite", (a, y + 1.30, zc), (.24, .60, .24), anchor=an)
        F.box(fw, "smooth_stone", (a, y + 1.68, zc), (.25, .17, .25), 45, anchor=an)
    for h, t in ((.50, .10), (.24, .06)):
        F.box(fw, "mangrove_planks", (x + .5, y + 1 + h, zc), (6.0, t, t), anchor=(x + .5, y + 2.2, zc))


def court(w, x, z):
    """厅后窄院：廊檐下一条鹅子路，贴墙留一道土，立一座小峰，高不过墙；西边沿花墙也走得通"""
    wall = P.GATE[1]                                                         # 背后的园墙
    K.pave(w, P.rect(x - 10, wall - 3, x + 10, wall - 2) + P.rect(x - 10, z - 5, x - 10, wall - 4), P.GRASS, PEBBLE)
    for a in range(-10, 11):
        w.soil(x + a, P.GRASS, wall - 1, "podzol" if a % 5 == 1 else "moss_block")
    with w.part("远香堂·石", polite=True):
        stone.peak(w, x + 4, P.GRASS + 1, wall - 1, "小峰", "north", scale=1.15, sink=.1, mix=stone.PALE)


def gui(w, x, y, z, h=6, R=1.8, seed=0):
    """桂：一大三小四团密叶拢成圆冠，冠底离地三格，人从下面走得过。三月不开花，只给绿叶"""
    r, cells = rand("桂", x, z, seed), set()
    a0, cy = r.random() * 6.28, y + h - 1 - R * .7
    if R > 2:                                                                # 大株人从底下走过：一本往上收细，离地两格多分三股托着冠，脚下露根
        k, o = rand("桂的干", x, z, seed), np.array((x + .5, y, z + .5))     # 弯另取一支随机数，冠不跟着变
        trunk = G.stem(w, [o - (0, .6, 0), o + (.12, .9, -.08), o + (-.08, 1.9, .10), o + (.04, 2.7, 0)], .60, .38, "oak_wood")
        G.flare(w, k, o, .33, "oak_wood", 6)
        for i in range(3):
            v = np.array((math.cos(a0 + i * 2.09), 0, math.sin(a0 + i * 2.09)))
            G.stem(w, [trunk[-1] - (0, .16, 0), o + v * R * .24 + (0, 3.4, 0), o + v * R * .46 + (0, cy - y, 0), o + v * R * .74 + (0, cy - y + .7, 0)], .34, .12, "oak_wood")
    else:                                                                    # 小株是几根细干，用整块方块就成了木桩
        for i in range(2):
            a = a0 + i * 2.6
            foot, top = (x + .5 + .16 * math.cos(a), y - .05, z + .5 + .16 * math.sin(a)), (x + .5 + .55 * math.cos(a), cy + .3, z + .5 + .45 * math.sin(a))
            F.bar(w, foot, top, .15, .15, "oak_wood[axis=x]", anchor=(x + .5, y + 1.5, z + .5))
    for dx, dy, dz, k in ((0, 0, 0, 1), *((math.cos(a0 + i * 2.09) * R * .7, r.uniform(-.6, .1), math.sin(a0 + i * 2.09) * R * .7, .72) for i in range(3))):
        for a in range(int(x - R * 2), int(x + R * 2) + 1):
            for b in range(y + 3, y + h + 1):
                for c in range(int(z - R * 2), int(z + R * 2) + 1):
                    if math.hypot((a - x - dx) / (R * k), (b - cy - dy) / (R * k * .85), (c - z - dz) / (R * k)) < 1 + r.normal(0, .07):
                        cells.add((a, b, c))
    for c in sorted(cells):
        if c[1] > y + 3 or r.random() < .6:                                  # 冠底参差，不是一刀切平
            w.set(*c, G.leaf(pick(r, (("oak_leaves", 5), ("dark_oak_leaves", 3), ("azalea_leaves", 1)))))
    G.fringe(w, rand("桂的碎叶", x, z, seed), cells, 150 if R > 2 else 80, (("azalea_leaves", 3), ("spruce_leaves", 2)), (.40, .76), edge=.7)


def infill(fr, sh):
    """步枋以上到望砖之间的夹堂：刷白的薄板，压一道木边；步柱与檐柱之间搭廊川"""
    y, h = fr.y + 7, sh.y0 + sh.ceil(4.5) - 7
    for p, q in (((-6.5, -2.5), (7.5, -2.5)), ((-6.5, 3.5), (7.5, 3.5)), ((-6.5, -2.5), (-6.5, 3.5)), ((7.5, -2.5), (7.5, 3.5))):
        a, b = fr.pt(p[0], 0, p[1]), fr.pt(q[0], 0, q[1])
        for lift, tall, deep, st in ((h / 2, h, .05, "smooth_quartz"), (.03, .06, .10, WOOD), (h - .22, .20, .20, f"{LOG}[axis=x]")):
            F.bar(fr.w, (a[0], y + lift, a[2]), (b[0], y + lift, b[2]), tall, deep, st, anchor=((a[0] + b[0]) / 2, y - .6, (a[2] + b[2]) / 2))
    for a in (-3, 3):
        T.beam(fr, a, -2, a, 2, 6)
        for b in (-4, 4):
            T.beam(fr, a, b, a, b, 6, drop=.32)
    for a in (-8, 8):
        for b in (-3, 3):
            T.beam(fr, a, b, a, b, 6, drop=.32)


def windows(fr):
    """长窗「人字變六方」：临湖一面次间关着，透着格子看水；朝后院一面三间全开，粉墙一幅长卷收进屋来；两山也敞开当中三扇。

    上面的横风窗连成一圈不断；摘不掉的窗扇推开了，靠着步柱立在屋里
    """
    kind = "long_hex"

    def leaf(x, z, turn, s=1):
        """开着的一扇：门轴在 (x, z)，关着的时候往 s 那边伸，朝屋里转 turn 度"""
        a = math.radians(turn)
        T.leaf(fr, (x, 1, z), (s * math.cos(a), 0, -math.copysign(math.sin(a), z)), (0, 1, 0), .75, 3.96, kind, 1.14, anchor=(x + s * .5, 3.2, z - math.copysign(.9, z)))
    T.long_window(fr, [(x, 3) for x in range(-2, 3)], 5, 5, "south", kind=kind)
    T.long_window(fr, [(x, -3) for x in (*range(-2, 3), -6, -5, -4, 4, 5, 6)], 5, 5, "north", kind=kind)
    T.long_window(fr, [(x, 3) for x in (-6, -5, -4, 4, 5, 6)], 1, 5, "south", kind=kind)
    for s in (-1, 1):
        for k, turn in enumerate((88, 78)):                                  # 临湖明间：两边各折起两扇
            leaf(.5 + s * (2.64 - .11 * k), 3.42, turn, -s)
        leaf(.5 + s * 3.38, -2.42, 80, s)                                    # 后面次间各留一扇，靠着明间的步柱
    for side, s in (("east", 1), ("west", -1)):
        T.long_window(fr, [(7 * s, z) for z in (-2, 2)], 1, 5, side, kind=kind)
        T.long_window(fr, [(7 * s, z) for z in (-1, 0, 1)], 5, 5, side, kind=kind)


# ─────────────────────────── 飞罩 ───────────────────────────

FRAME, VINE, LIT = U.DARK, "dark_oak_planks", U.WARM
#  左半边，原点在枋底正中，单位米。EDGE 是里缘的花边；KNOT 是两股藤的交点，写成（外缘上的点，里缘上的点）；TURN 是转角那一环的两头
EDGE = ((-2.38, -2.24), (-2.25, -2.04), (-2.23, -1.80), (-2.29, -1.58), (-2.24, -1.40), (-2.06, -1.29), (-1.86, -1.20), (-1.73, -1.05), (-1.66, -.89),
        (-1.53, -.78), (-1.32, -.735), (-1.08, -.70), (-.90, -.61), (-.75, -.52), (-.50, -.475), (-.25, -.46), (0, -.42))
KNOT = (((-2.64, -2.22), (-2.38, -2.22)), ((-2.64, -1.76), (-2.24, -1.78)), ((-2.64, -1.26), (-2.20, -1.38)), ((-2.64, -.78), (-1.86, -1.20)),
        ((-2.02, -.07), (-1.60, -.83)), ((-1.32, -.07), (-1.30, -.73)), ((-.70, -.07), (-.76, -.52)), ((0, -.07), (0, -.42)))
TURN = ((-2.50, -.20), (-1.80, -1.02))


def lotus(s, c, r, turn=0.):
    """木雕的一朵莲，侧面看：七瓣，两瓣平展，五瓣上举"""
    at = D._turn(c, 1, turn)
    for a, ln, wd in ((168, .96, .30), (12, .96, .30), (140, .98, .34), (40, .98, .34), (113, 1.02, .36), (67, 1.02, .36), (90, 1.12, .40)):
        u, v = ln * r * math.cos(math.radians(a)), ln * r * math.sin(math.radians(a))
        s.leaf(FRAME, at(0, 0), at(u, v), wd * r * 1.3)
        if r > .13:
            s.leaf(LIT, at(u * .34, v * .34), at(u * .84, v * .84), wd * r * .42)
    s.disc(VINE, at(0, r * .02), r * .30, .7, turn)


def pad(s, c, w, h, turn=0.):
    """侧看的荷叶，像撑开的伞，下缘微微翻卷"""
    at, n = D._turn(c, 1, turn), 8
    x, arch = [w * (i / n - .5) for i in range(n + 1)], [math.sin(math.pi * i / n) for i in range(n + 1)]
    top = [(x[i], h * (.16 + .62 * arch[i] ** .62)) for i in range(n + 1)]
    low = [(x[i], h * (.02 + .12 * arch[i] + (.13 if i % 4 == 2 else -.08 if i == 4 else 0))) for i in range(n + 1)]
    s.fill(FRAME, [at(*q) for q in top], [at(*q) for q in low], 0)
    for i in (1, 3, 5, 7):
        s.leaf(LIT, at(0, h * .06), at(x[i] * .92, top[i][1] * .86), .014)


def bud(s, c, r, turn=0.):
    at = D._turn(c, 1, turn)
    for a, wd in ((112, .5), (68, .5), (90, .62)):
        s.leaf(FRAME, at(0, 0), at(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))), wd * r)
    s.leaf(LIT, at(0, r * .3), at(0, r * .88), r * .18)


def pod(s, c, r, turn=0.):
    """莲蓬"""
    at = D._turn(c, 1, turn)
    o = at(0, 0)
    s.quad(FRAME, at(0, r * .42), [a - b for a, b in zip(at(r * .5, 0), o)], [a - b for a, b in zip(at(0, r * .84), o)])
    for q in (-1, 1):
        s.leaf(FRAME, o, at(q * r * .55, r * .84), r * .50)
    s.strip(LIT, at(-r * .52, r * .84), at(r * .52, r * .84), r * .14)


def flying_screen(fr):
    """飞罩：悬在后步柱之间的横风窗底下，宽五米四，当中净高三米五，两边的垂脚离地一米六，把后院那面粉墙框成一幅画。

    上面一道边框，里缘一道起伏的花边，当中两股藤一路打着交叉，每一环里长出一样：花苞、荷叶、莲花、莲蓬
    """
    s = D.Sheet(5.4, 2.4, "飞罩")
    W, H = s.w, s.h
    knots = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in KNOT]
    for q in (1, -1):
        at = lambda p, q=q: (W / 2 + q * p[0], H + p[1])
        for i, ((o0, e0), (o1, e1)) in enumerate(zip(KNOT, KNOT[1:])):
            p0, p1 = np.array(knots[i]), np.array(knots[i + 1])
            for side, (a, b) in enumerate(((o0, o1), (e0, e1))):              # 一股靠外，一股靠里，到交点就换过来
                m = np.array(TURN[side]) if i == 3 else (np.array(a) + b) / 2
                s.line(VINE, [at(p0 + (p1 - p0) * j / 7 + (m - (p0 + p1) / 2) * math.sin(math.pi * j / 7) * .90) for j in range(8)], .034)
        s.line(FRAME, [at(p) for p in D._curve(EDGE, 1)], .050)
        s.line(FRAME, [at((-2.67, 0)), at((-2.67, -2.30))], .060)
        s.line(FRAME, [at((-2.70, -2.24)), at((-2.36, -2.24))], .050)
        s.line(VINE, [at(knots[4]), at((-2.05, -.30)), at((-2.22, -.33))], .024)
        pad(s, at((-2.27, -.36)), .36, .24, 38 * q)
        for i, what, size, k, turn in ((0, bud, (.22,), .28, None), (1, pad, (.27, .20), .42, 6), (2, lotus, (.17,), .30, 8), (3, lotus, (.36,), .20, 14),
                                       (4, pad, (.44, .30), .50, -4), (5, pod, (.20,), .34, -62), (6, pad, (.36, .20), .52, 4)):
            (u0, v0), (u1, v1) = knots[i], knots[i + 1]
            c = (u0 + (u1 - u0) * k, v0 + (v1 - v0) * k)
            s.line(VINE, [at(knots[i]), at(c)], .024)
            what(s, at(c), *size, q * (math.degrees(math.atan2(v1 - v0, u1 - u0)) - 90 if turn is None else turn))
    lotus(s, (W / 2, H - .40), .30)
    s.line(FRAME, [(0, H - .035), (W, H - .035)], .070)
    o, u = np.array(fr.pt(0, 0, 0)), np.array(fr.pt(1, 0, 0))
    s.carve(fr.w, fr.pt(-2.2, 2.6, -2.5), u - o, (0, 1, 0), .040, fr.pt(.5, 4.4, -1.4))
    for x in (-2.17, 3.17):                                                  # 垂脚底下各一枚莲花柱头
        c = U.Spot(fr, x, 2.6, -2.5, anchor=(x, 3.2, -1.6))
        for y, d, h in ((.055, .120, .030), (.015, .145, .050), (-.040, .115, .060), (-.085, .070, .035)):
            c.round(FRAME, (0, y, 0), d, h, 4)


# ─────────────────────────── 屋里 ───────────────────────────

def furnish(fr):
    """正中朝湖：一架座屏，绢地横披山水；屏前天然几，几前两把圈椅夹一张香几。东西各一几两椅，窗下各一张短榻。当中三格见方空着。

    「爹娘寬坐後堂」的位子还在，人不在了：东边的椅子歪着一把，西边倒了一把
    """
    at = lambda x, z, face=0, **kw: U.Spot(fr, x, 1, z, face, **kw)
    s = at(.5, -1.60, anchor=(.5, 3.2, -.6))
    U.screen(s, paint="landscape", k=1.06, lift=.21, back="waters")
    s.block((-1, -2), (0, -2), (1, -2), tall=2)
    s = at(.5, -.62, anchor=(.5, 2.6, .2))
    U.scroll_table(s)
    s.block((-1, -1), (0, -1), (1, -1))
    top = lambda u, t, turn=0: s.on(u, .88, t, turn)
    p = top(-.82, .02)                                                       # 尊里剩一把枯枝
    U.vase(p, U.BRONZE, h=.32, kind="尊")
    U.sprig(p, .32, reach=.52, lean=.55, blooms=0, seed=3)
    U.table_stone(top(.78, 0, 12))
    U.tray(top(-.06, .05))
    for k, turn in ((-1, 20), (0, -35)):
        U.jue(top(-.06 + .13 * k, .05, turn).on(0, .016, 0))
    U.jue(top(.09, .06, 60).on(0, .046, 0, roll=-88))
    for q in (-1, 1):                                                        # 主位
        U.round_chair(at(.5 + q * .82, .34, -6 * q))
    s = at(.5, .30, 22)
    U.incense_stand(s, h=.80)
    U.censer(s.on(0, .80, 0))
    s.block((-1, 0), (0, 0), (1, 0))
    for x, face in ((-2.60, 90), (3.60, -90)):                               # 客座
        s = at(x, 1.0, face)
        U.side_table(s)
        U.teacup(s.on(.06, .74, .04))
        U.cap_chair(at(x, .28, face))
        s.block((math.floor(x), 0), (math.floor(x), 1))
    U.cap_chair(at(-2.42, 1.74, 68))
    U.toppled(fr, 3.30, 2.02, face=-64, make=U.cap_chair, b=.34, up=.73)
    for x in (-3, 3):
        fr.set(x, 1, 2, "barrier")
    for q in (-1, 1):                                                        # 短榻，不设屏，背着湖
        s = at(.5 + 5 * q, 2.44, 180, anchor=(.5 + 5 * q, 2.4, 1.5))
        U.couch(s, d=.88)
        s.block(*((5 * q + k, 2) for k in (-1, 0, 1)))
    U.bolster(U.Spot(fr, -5.30, 1.394, 2.44, 172), ln=.50)
    floor.litter(fr, ((5.3, .9, .75, 11), (2.4, -2.1, .55, 8), (-5.9, -1.9, .5, 6), (-1.7, 2.9, .5, 6)), seed=2)
    H.dusk(fr, [(a, 3, b) for a in range(-6, 7, 3) for b in (-2, 1)])
    fr.box(0, 6, 0, 0, 9, 0, "chain[axis=y]")
    H.lamp4(fr, 0, 5, 0, lit=False)                                                     # 只悬一盏，从脊下垂到梁底


def plant(g):
    w, gy, (x, z), y, wall = g.w, g.ground, g.site.c, P.GRASS + 1, P.GATE[1]
    gui(w, x - 5, y, wall - 1, 6, 1.8)                                       # 墙前两株，高不过墙
    gui(w, x + 8, y, wall - 1, 6, 1.6)
    gui(w, x + 15, y, z + 5, 8, 2.6)                                         # 东南角外一株大的
    rock.scatter(w, [(x + a, wall - 1) for a in (1, 5, 6, -8, -3)], gy, seed=4)
    G.edging(w, P.rect(x - 10, wall - 1, x + 10, wall - 1) + P.rect(x + 11, z - 5, x + 11, wall - 2), gy, density=.6)


STOP = (-10, -1, -10, 314, -7)                              # 导览站在堤南桥上：平台、踏步、整座堂
VIEWS = [
    (46.6, -58.4, 52.7, 330, -8, 75),                  # 堤南桥上看正面：平台、下水的踏步、石莲柱木栏
    (58.5, -58.4, 58.6, 180, -3, 60, "morning"),       # 站在平台上，隔湖望牡丹亭
    (54.5, -57.4, 61.4, 0, 2, 80, "overcast"),         # 进门看中堂：山水插屏、天然几、两把圈椅，两边一几两椅
    (59.5, -57.6, 64.6, 0, 0, 72, "morning"),          # 坐在短榻上看后院：粉墙为纸，以石为画
]
