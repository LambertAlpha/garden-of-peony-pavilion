"""闺塾：「原來有座大花園，花明柳綠，好耍子哩」（《閨塾》，春香领了出恭牌回来说的话）。

陈最良在这里教杜丽娘读《毛詩》。三间小屋带半间前廊，素木、灰瓦、甘蔗脊，照 1617 年刻本《玩真》插图里那座书斋：
檐口平直，半墙方窗，台边一道低栏，不挂挂落。长窗折起来靠在两边，丽娘坐着抬头，穿过房门与前廊，
正好斜斜望见院角的便门，和门外的花。

陈设按《長物志》：书案照天然几的摆法「設於室中左偏東向，不可迫近窗檻」，「齋中僅可置一軸於上」，书架十二格而「下格不可置書，以近地卑濕故也」；
窗「用木為粗格，中設細條三眼，眼方二寸，不可過大」，「窗下填板尺許」。
丽娘桌上是《閨塾》里那四样惹先生发笑的文具：螺子黛、画眉细笔、薛涛笺、鸳鸯砚；先生案头搁着出恭牌和一把荆条，
瓶里两三枝花，「蟻上案頭沿硯水，蜂穿窗眼咂瓶花」（閨塾）；廊下挂一面云板，「待我敲三聲雲板」（閨塾）。
窗格背后衬绛纱：「怎樣負的這一弄明窗新絳紗」（閨塾）。《長物志》卷一说窗「不可用絳素紗」，与唱词相左，这里从唱词。
墙上那轴沙洲双鸟是补建，取先生开讲的第一首诗：「關關雎鳩，在河之洲」（閨塾）。屋子在府里，天天有人上课，样样整齐。
院子也照《長物志·山齋》：「庭際沃以飯瀋，雨漬苔生，綠褥可愛。繞砌可種翠芸草令遍」。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core.rand import pick
from core.rand import rng as rand
from core.world import Frame
from kit import bloom as B
from kit import fine as F
from kit import furniture as U
from kit import painting as D
from kit import path as K
from kit import plant as G
from kit import rock
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

TILES = R.Tiles(wear=.10)
WOOD = "dark_oak_planks"
WHITE = "smooth_quartz"
GAUZE = "red_terracotta"                                # 绛纱
EAVE = 6                                                # 檐口瓦那一层（局部）
# 院里两条小径的中线与半宽，从屋心量起：圭门到书房门，折向便门
WALKS = (((10.6, .2), (8.5, .1), (6.6, -.05), (5, 0)), 1.22), (((7, -.2), (6.3, -1.6), (5.7, -3.6), (5.5, -6.6)), .86)
PEBBLE = (("stone", .34), ("andesite", .30), ("gravel", .17), ("tuff", .13), ("mossy_cobblestone", .06))


def build(g):
    w, fr = g.w, g.frame()
    x, y, z = fr.xyz(0, 0, 0)
    floor(w, fr, x, y, z)
    # 硬山：屋面前坡盖住廊子，后檐只到墙为止，离西墙、北墙的瓦帽各空出一格
    sh = R.gable(g.frame(dx=1), 4, 4, EAVE, code="SFTT", tiles=TILES, ends="ganzhe", over=0)
    walls(fr, sh)
    timber(fr, sh)
    north(w, x, y, z)
    front(fr)
    side = W.window(w, x - 1, y + 2, z + 4, 2, 2, "triple", "south", state=WOOD, frame=WOOD, thick=.030, deep=.044)
    F.box(side, GAUZE, (1, 1, .5), (1.9, 1.9, .010), anchor=(1, 1, -.6))
    furnish(fr, Frame(w, x - 1, y, z - 3, "south"))
    yard(w, x, y, z)
    T.plaque(fr, "閨塾", .5, 4.74, 4.62, scale=2.2, style="粉地")
    fr.keep_clear(-1, 1, 1, 1, 3, 9)                    # 书房门到圭门


def floor(w, fr, x, y, z):
    """室内木地板，《長物志》说地屏「南方卑濕，空鋪最宜，略多費耳」；廊外一道阶沿石；院里一条小石子路从圭门到书房门，再折向便门"""
    T.base(fr, -4, 4, -3, 4)
    w.box(x - 2, y, z - 3, x + 1, y, z + 3, "spruce_planks")
    fr.box(-4, 0, 5, 4, 0, 5, "smooth_stone")
    pebbles(w, x, y, z)


def pebble(w, x, top, z, d, r):
    """一颗石子：六角，顺着一个方向拉长一点，歪着一点；大的上头再收一层，看着是鼓的"""
    q, k, lean, st = r.uniform(0, math.pi), r.uniform(.68, .96), r.normal(0, .035, 2), pick(r, PEBBLE)
    p = np.array((math.cos(q), math.sin(q)))

    def side(deg, ln):
        e = np.array((math.cos(math.radians(deg)), math.sin(math.radians(deg))))
        e = (k * e + (1 - k) * (p @ e) * p) * ln
        return np.array((e[0], lean @ e, e[1]))
    for s, up in ((1, 0), (.68, .009))[:1 + (d > .15)]:
        for i, a, t in F.slices(d * s, 3):
            e, f = side(a, d * s), side(a + 90, t)
            F.affine(w, np.array((x, top + up - .06 - .0013 * i, z)) - (e + f) / 2, e, (0, .06, 0), f, st, anchor=(x, top + .3, z))


def pebbles(w, x, y, z):
    """小石子路：「小亂石砌如榴子者」（《園冶》），大小相间，一颗挤着一颗，照中线铺，路边是弯的；苔从缝里、从两边漫上来。底下的方块只垫一样深色，看不出方格"""
    r, roads, got = rand("书房小径"), [(K.Trace([(x + a, z + b) for a, b in line]), hw) for line, hw in WALKS], np.zeros((0, 3))
    deep = lambda u, v: max(hw - way.off(u, v) for way, hw in roads)          # 离路边多深，负的在路外
    yard = lambda u, v: x + (6 if v > z - 4 else 5) < u < x + 10 and z - 6 < v
    bed = [(a, b) for a, b in K.rect(x + 5, z - 6, x + 9, z + 2) if yard(a + .5, b + .5) and min(deep(a + i, b + j) for i in (.1, .9) for j in (.1, .9)) > 0]
    K.pave(w, bed, y, lambda a, b: "cobbled_deepslate")
    for n, lo, hi in ((700, .19, .26), (6000, .12, .18), (40000, .07, .11)):  # 先摆大的，小的往空里填
        for u, v, d in zip(r.uniform(x + 5, x + 10, n), r.uniform(z - 6, z + 3, n), r.uniform(lo, hi, n)):
            if (np.hypot(got[:, 0] - u, got[:, 1] - v) < (got[:, 2] + d) * .47).any() or not yard(u, v) or deep(u, v) < d * .35 or lo == .19 and r.random() < .8:
                continue
            got = np.r_[got, [(u, v, d)]]
            pebble(w, u, y + 1.012 + .05 * d + r.uniform(0, .008), v, d, r)
    for way, hw in roads:
        for i in range(int(way.n / .24)):
            at, _, n = way.at((i + r.random()) * .24)
            u, v = at + n * (1 if i % 2 else -1) * (hw + r.uniform(-.16, .08))
            if yard(u, v) and deep(u, v) < .20:
                B.felt(w, u, y + 1.018, v, r.uniform(.20, .40), r)
    for u, v, d in got[r.random(len(got)) < .05]:                             # 缝里
        if deep(u, v) < .55:
            B.felt(w, u + d * .5, y + 1.012, v, r.uniform(.12, .20), r)


def yard(w, x, y, z):
    """竹下一条石凳，廊柱旁一盆小松（「可種花木，列盆景」）"""
    fr = Frame(w, x + 8, y, z + 3, "south")               # 圭门进来左手边
    for c, s in (((.6, 1.46, .5), (1.9, .13, .52)), ((-.05, 1.2, .5), (.24, .4, .42)), ((1.25, 1.2, .5), (.24, .4, .42))):
        F.box(fr, "andesite", c, s, 4, anchor=(.6, 1.8, .5))
    for a in (0, 1):
        fr.set(a, 1, 0, "barrier")
    H.penzai(Frame(w, x + 6, y, z + 5, "south"))


def north(w, x, y, z):
    """北山墙：从便门进来，夹弄里头一眼就是它。青砖勒脚，当中一扇盲窗（补建），墙根让苔漫上来"""
    fr = Frame(w, x, y, z - 4, "north")
    W.plinth(fr, -2, 4, 1, .72, seed=4)
    W.blind(fr, 1, 2.35, 1.8, 1.8, "ice", seed=5)


def under(sh, z):
    """第 z 排瓦底下的第一格"""
    r = 4 - abs(z - 1)
    return EAVE + (sh.rg[r][0] if r < len(sh.rg) else int(sh.top)) - 1


def walls(fr, sh):
    """三面粉墙砌到瓦底；墙根一道石勒脚（细件，只在屋外）"""
    fr.box(-4, 1, -3, 4, 5, -3, WHITE)
    for s in (-4, 4):
        for z in range(-3, 4):
            fr.box(s, 1 if z < 3 else 6, z, s, max(under(sh, z), 5), z, WHITE)
        F.box(fr, "andesite", (s + .5 + math.copysign(.52, s), 1.15, 0), (.06, .3, 6.04))
    F.box(fr, "andesite", (.5, 1.15, -3.02), (9.1, .3, .06))
    x, y, z = fr.xyz(0, 0, 0)
    for side, line in (("north", [(a, z - 4) for a in range(x - 3, x + 3)]), ("south", [(a, z + 4) for a in range(x - 3, x + 3)]), ("west", [(x - 3, b) for b in range(z - 4, z + 5)])):
        W.aged(fr.w, line, [y + 1] * len(line), [y + 6] * len(line), side, wear=.2, seed=3, foot=.4)      # 有人住着，只有几道雨渍、一处掉灰


def timber(fr, sh):
    """梁架：廊柱、窗缝上的枋、两榀大梁，上面是椽子望砖"""
    T.posts(fr, [(a, 4) for a in (-4, -2, 2, 4)] + [(a, 2) for a in (-2, 2)], 1, 4)
    T.beam(fr, -4, 4, 4, 4, 5, eave=True)
    T.beam(fr, -3, 2, 3, 2, 5)
    for a in (-4, -2, 2, 4):
        T.beam(fr, a, 3, a, 3, 5)
    for a in (-2, 2):
        T.beam(fr, a, -2, a, 1, 5)
    fr.box(-3, 6, 2, 3, under(sh, 2), 2, WOOD)           # 窗缝以上的夹堂板
    sh.frame((-3, 4, -3, 3.5), cols=(-1.5, 2.5))         # 屋面比屋子往前错一格，这里的 z 从屋脊算


def leaf(fr, c, w, h, yaw=0, pitch=0, foot=0., anchor=None):
    """一扇窗，c 是扇心，w×h 是扇面"""
    M = F._rot(yaw, pitch)
    u, v = M @ (1, 0, 0), M @ (0, 1, 0)
    T.leaf(fr, np.array(c) - u * w / 2 - v * h / 2, u, v, w, h, "triple", foot, anchor=anchor, paper=GAUZE)


def front(fr):
    """明间的长窗折起来靠在两边，留三格宽的门；两次间半墙半窗，北边那扇支着"""
    for a in (-3, 3):
        fr.set(a, 1, 2, WHITE)
        F.box(fr, WOOD, (a + .5, 2.03, 2.5), (1.0, .08, 1.12), anchor=(a + .5, 2.4, 3.2))      # 窗台
    fr.box(-3, 2, 2, -3, 4, 2, "barrier")
    leaf(fr, (-2.5, 3.53, 2.1), 1.0, 2.9, anchor=(-2.5, 3.5, 3.2))
    F.box(fr, WOOD, (-2.5, 4.99, 2.30), (1.0, .05, .42), anchor=(-2.5, 4.4, 3.2))      # 窗扇装在柱子里皮，枋在柱心：窗头上盖一块板接住
    for a in (-1.81, -1.19, 2.19, 2.81):                 # 抱框：厚到柱心，柱子两边才不漏光
        F.box(fr, WOOD, (a, 3.0, 2.28), (.40, 3.98, .46), anchor=(a, 3, 3.2))
    for s, x0 in ((1, -.93), (-1, 1.93)):                 # 长窗：上格心、下裙板，一扇压一扇，朝廊子里折
        for k, yaw in enumerate((88, 82)):
            c, at = (x0 + s * .09 * k, 2.52), (x0 + s * .4, 3.0, 2.8)
            leaf(fr, (c[0], 2.99, c[1]), .74, 3.86, s * yaw, foot=1.14, anchor=at)
    t = 50                                               # 支窗：上缘吊在枋下，一根撑杆顶住下缘
    dy, dz = math.cos(math.radians(t)), math.sin(math.radians(t))
    leaf(fr, (3.5, 4.93 - .95 * dy, 2.95 + .95 * dz), .92, 1.88, 0, -t, anchor=(3.5, 3.4, 3.3))
    F.bar(fr.w, fr.pt(3.16, 2.1, 3.0), fr.pt(3.16, 4.93 - 1.8 * dy, 2.95 + 1.8 * dz), .05, .05, WOOD, anchor=fr.pt(3.5, 3.4, 3.3))
    for a, b in ((-4, -2), (2, 4)):
        T.fine_rail(fr, (a, 4), (b, 4), 1, T.PLAIN, high=.62)


def furnish(fr, sf):
    """老师的书斋：先生偏左朝东，两张学生桌面对着他，背后一轴画，左手靠墙一架书，右手一张琴。sf 是靠北墙那架书的坐标系"""
    at = lambda x, z, face=0, **kw: U.Spot(fr, x, 1, z, face, **kw)
    s = at(1.0, -.52)
    U.painting_table(s, wood=U.DARK)
    s.block((0, -1), (1, -1))
    top = lambda u, t, turn=0: s.on(u, .81, t, turn)                         # 先生坐在 -t 那边，他的右手是 -u
    U.open_book(top(.02, -.06, 180))
    U.inkstone(top(-.42, -.04, 180))
    U.brush_rest(top(-.60, -.10, 6))
    U.brush_pot(top(-.80, .10))
    U.switch(top(-.22, .255, 3))
    U.tally(top(.46, .14, 24))
    U.teacup(top(.36, -.20))
    U.vase(top(.80, .12), U.BRONZE, h=.23)
    U.sprig(top(.80, .12), .23, reach=.36, lean=.5, blooms=4, petals=("pink_terracotta", "cherry_planks"), seed=2, twigs=2)
    U.cap_chair(at(1.0, -1.40), U.DARK)
    D.scroll(fr, 1.0, 2.40, -2.0, w=1.12, h=2.36, paint="shoal")
    s = at(-1.60, -1.66)
    U.qin_table(s)
    U.qin(s.on(0, .72, 0))
    s.block((-2, -2))
    s = U.Spot(sf, 0, 1, .24)
    U.bookcase(s, w=1.84, wood=U.DARK, seed=1)
    s.block((-1, 0), (0, 0), tall=2)
    s = at(-1.5, .50)                                                        # 丽娘的桌子：她面朝先生，右手是 +u
    U.painting_table(s, w=1.30, d=.58, h=.76, wood=U.DARK)
    s.block((-2, 0))
    top = lambda u, t, turn=0, s=s: s.on(u, .76, t, turn)
    U.papers(top(-.02, .06, 2), w=.30, d=.21, tint="pink_terracotta")        # 薛濤箋
    U.duck_ink(top(.34, .04))
    U.brush(top(.10, .22, 12), ln=.15)                                       # 畫眉細筆
    U.kohl(top(.50, -.14))
    U.books(top(-.44, .02, 4), n=2, case="blue_terracotta")
    s = at(2.5, .50)                                                         # 春香的桌子
    U.painting_table(s, w=1.30, d=.58, h=.76, wood=U.DARK)
    s.block((2, 0))
    U.open_book(s.on(-.06, .76, .05, 9), w=.38, d=.25)
    U.inkstone(s.on(.34, .76, .02), w=.09, d=.14)
    U.brush(s.on(.30, .76, .18, -28))
    U.stool(at(-1.5, 1.40), U.DARK)
    U.stool(at(2.12, 1.52, 32), U.DARK)                                      # 春香的凳子还歪在一边
    U.cloud_board(U.Spot(fr, 3.52, 4.98, 4.50, anchor=(3.4, 3.5, 5.2)), drop=1.74)      # 吊在檐枋底下，比支起来的窗扇低，站着够得到
    H.lamp4(fr, -2, 4, 0)                                                    # 丽娘桌上那根梁底下，挂一盏纱灯
    for x, z in ((2, -1), (0, 1), (-2, -2)):                                 # 暗灯：画、书架、三张桌子都要看得清
        fr.set(x, 4, z, "light[level=15]")


def plant(g):
    w, gy, y, (x, z) = g.w, g.ground, g.site.stand, g.site.c
    yard = [(a, b) for a in range(P.GARDEN[0] + 1, P.INNER_WALLS[0][0]) for b in range(P.GATE[1] + 1, P.GARDEN[3]) if w.is_air(a, y, b)]      # 四面墙当中
    f = noise.point(("苔院", 1), 3.0)
    for a, b in yard:                                     # 「雨漬苔生，綠褥可愛」
        v = f(a, b)
        if v < .72:
            w.soil(a, gy(a, b), b, "moss_block")
        elif v > .86:
            w.soil(a, gy(a, b), b, "podzol")
    G.clump(w, x + 7, y, z + 5, 5, 5, 7, seed=2)
    rock.boulder(w, x + 9, y, z + 5, .7, 1.3, 1.0, seed=4)
    G.banana(w, x + .5, y, z + 6.4, ((0, 0, 1.8, 6), (1.0, 0, 1.1, 4)), size=1.15, seed=1)
    H.flat_rocks(g.frame(facing="south"), [(8, -5), (9, -4)], seed=2)
    ring = [(x + a, z + b) for a in range(-3, 5) for b in (-5, 5)] + [(x + 6, z + b) for b in (2, 3, 4)]
    G.edging(w, ring, gy, density=.75, seed=1)
    for a, b in yard:                                     # 院子有人洒扫：别处不让荒草长进来
        w.keep_clear(a, y, b, a, y, b)


STOP = (11, 0, .3, 92, -3)                                  # 导览站在回廊里，隔着圭门望进院子
VIEWS = [
    (17.5, -58.38, 81.8, 92, -3, 72, "morning"),       # 廊里隔着圭门
    (13.6, -58.38, 83.6, 165, -2, 80, "morning"),      # 石凳边望便门：「原來有座大花園」
    (8.2, -58.38, 81.4, 98, 0, 85, "morning"),         # 门口看室内
    (7.0, -58.75, 83.6, 207, -2, 70, "morning"),       # 丽娘的座位
]
