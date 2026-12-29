"""小庭深院：「裊晴絲吹來閒庭院，搖漾春如線」「亂煞年光遍，人立小庭深院」（驚夢）。

北面三间是杜丽娘的绣房，南面一方天井，四面高墙。屋里照唱词一件一件摆：
「瓶插映山紫，爐添沉水香」（驚夢）是当中那张窄案上的一瓶一炉；「炷盡沉煙，拋殘繡線」是绣绷和散下来的线；「沒揣菱花，偷人半面」是镜台；
「且自隱几而眠」是窗下的几和椅，梦从这里起；「衣桁前，妝閣畔，畫屏間」（尋夢）是衣架和床前那架曲屏，「幾曲屏山展，殘眉黛深淺」（尋夢）；
「開我西閣門，展我東閣牀」（驚夢）：床在东间，镜台、绣绷在西间，明间开着的一扇门也在西边；
「翠生生出落的裙衫兒茜」是搭在衣架上的衣裳。屋子在府里，天天有人收拾，样样整齐。
案上那轴折枝牡丹是补建，唱词没说挂什么画，取的是「牡丹雖好，他春歸怎占的先」（驚夢）。窗心用「柳條變井字」（《園冶·戶槅》），床这边的糊了纸：「日高花影紗窗」（尋夢）。
院里照「井梧聲」（診祟）、「西風淚雨梧桐」（鬧殤）、「幾葉翠芭蕉」（寫真）：一口井，一株梧桐，三丛芭蕉。
房子用硬山卷棚，不起正脊；檐廊的栏杆作卍字，《長物志》「卍字者宜閨閤中」。
从六角门进来，蕉叶和梧桐把院子遮去一半；路贴着绣房绕一道弯，西南角的月洞门还藏在另一丛芭蕉后面。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core.rand import rng as rand
from core.rand import share
from core.world import Frame
from kit import bloom as B
from kit import fine as F
from kit import floor, stone
from kit import furniture as U
from kit import painting as D
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import timber as T

TILES = R.Tiles(wear=.01)
Y0 = 6                                                                      # 檐口瓦：台面以上第六层
COLS = (-5, -2, 2, 5)                                                       # 三间：3-4-3
LOG, OAK, WALL = "stripped_dark_oak_log", "dark_oak_planks", "smooth_quartz"
PAPER = "mushroom_stem"                                                     # 窗纸


def build(g):
    w, (x, z) = g.w, g.site.c
    yard(g)
    h = Frame(w, x, g.site.stand, z - 3, "south")                           # 绣房自己的坐标：y=0 是台面，比院子高一格
    T.base(h, -5, 5, -3, 3, steps=[("south", -1, 1)])
    K.pave(w, K.rect(x - 4, z - 2, x + 4, z - 1), h.y, "plain")
    h.box(-4, 0, -2, 4, 0, 0, "light_gray_concrete_powder")                 # 屋里细砖正铺，床前到案前一块地衣
    floor.tiles(h, -4, -2, 5, 1, seed=3)
    e = Frame(w, x, g.site.stand, z - 3, "south", mirror=True)              # 床在东间：床和它的窗、帘从东头往西数，x 往西
    house(h, e)
    furnish(e)
    h.keep_clear(-1, 1, 1, 1, 3, 5)


# ─────────────────────────── 绣房 ───────────────────────────

def house(h, e):
    sh = R.gable(h, 5, 4, Y0, tiles=TILES, roll=True, over=0, wall=3)
    for a in (-5, 5):
        h.box(a, 1, -3, a, 5, 1, WALL)
        h.box(a, 1, 3, a, 5, 3, WALL)                                       # 山墙砌到前檐，檐下的垛头才有墙托着；廊子两头各留一个洞口
        h.set(a, 5, 2, "barrier")                                           # 洞口上一根过木，托着上头的粉壁
        F.box(h, f"{LOG}[axis=z]", (a + .5, 5.85, 2.5), (.99, .30, 1.0), anchor=(a + .5 + (.7 if a > 0 else -.7), 5.6, 2.5))
    h.box(-4, 1, -3, 4, 5, -3, WALL)
    # 檐柱、檐枋、梁
    T.posts(h, [(a, 3) for a in COLS if abs(a) < 5], 1, 4)
    T.beam(h, -4, 3, 4, 3, 5, eave=True)
    for a in (-2, 2):
        T.beam(h, a, -2, a, 2, 5)
    # 一排窗：明间落地长窗开着两扇，次间半窗
    T.beam(h, -4, 1, 4, 1, 5)
    h.box(-4, 6, 1, 4, 6, 1, WALL)
    F.box(h, OAK, (.5, 6.5, 2.03), (9, 1, .05), anchor=(.5, 4.5, 2.5))      # 窗上的垫板，外面看不见白墙
    T.long_window(h, [(-1, 1)], 1, 4, "south", kind="wells", paper=PAPER, jamb=False)
    for s in (-1, 1):
        T.long_window(h, [(3 * s, 1), (4 * s, 1)], 1, 4, "south", sill=1, kind="wells", paper=PAPER if s > 0 else None, jamb=False)
    for a in (-2, 2):
        wall_post(h, a, 1, 1, 4)
    leaf(e, 2.0, 1.1, 84)                                                   # 「開我西閣門」
    sh.frame((-4, 5, -2, 3.5), cols=(-1.5, 2.5))
    # 卍字栏：次间檐下和两头
    for a, b in (((-4, 3), (-3, 3)), ((3, 3), (4, 3)), ((-5, 2), (-5, 2)), ((5, 2), (5, 2))):
        low_rail(h, a, b, 1)
    U.blind(e, -3.95, -2.05, 5.0, 2.06, .92, cane=(("green_terracotta", .72), ("pale_moss_block", .16), ("brown_terracotta", .12)))        # 「亂颯起湘簾翠」（診祟）


def wall_post(fr, x, z, y1, y2, d=.4):
    """窗间的步柱：圆柱贴着一块抱框，两边的窗扇就靠在抱框上"""
    fr.box(x, y1, z, x, y2, z, "barrier")
    n, c, a = y2 + 1 - y1, (y1 + y2 + 1) / 2, (x + .5, y1 + 1.5, z + 1.2)
    F.prism8(fr, LOG, (x + .5, c + .36, z + .36), d, n + .72, anchor=a)                      # 柱头插进梁里，同 timber.posts
    F.box(fr, OAK, (x + .5, c, z + .10), (1.0, n, .16), anchor=a)


def leaf(fr, x, z, turn):
    """一扇开着的长窗：门轴在 (x, z)，朝里转 turn 度"""
    t = math.radians(turn)
    ux, uz = -math.cos(t), -math.sin(t)
    T.leaf(fr, (x, 1, z), (ux, 0, uz), (0, 1, 0), .75, 3.96, "wells", 1.14, paper=PAPER, anchor=(x - .5, 3.5, z - .5))


def low_rail(fr, a, b, y, high=.86, wood="mangrove_planks"):
    """卍字低栏：寻杖一根，下面一格一个卍字，不立望柱（立莲头望柱的是 timber.wan_rail）。沿 x 或只占一格沿 z；挡人靠隐形屏障"""
    (x0, z0), (x1, z1) = a, b
    side = (x0, z0) == (x1, z1)                                             # 廊子两头：一格，沿 z
    n = 1 if side else abs(x1 - x0) + 1
    at = (lambda s, v: fr.pt(x0 + .5, y + v, z0 + s)) if side else (lambda s, v: fr.pt(min(x0, x1) + s, y + v, z0 + .5))
    for x in range(min(x0, x1), max(x0, x1) + 1):
        fr.set(x, y, z0, "barrier")
    up = (1, 0, 0) if side else (0, 0, 1)
    lo, hi = -.36, n + .36
    if side:
        lo, hi = 0, n + .36
    mid = at(n / 2, high + .5)
    w = fr.w
    for v, t in ((high, .09), (.68, .05), (.10, .07)):
        F.bar(w, at(lo, v), at(hi, v), t, t + .02, wood, anchor=mid)
    W = (hi - lo) / n
    for i in range(n):
        for p, q, r, s in F.wan(W, .55):
            F.bar(w, at(lo + W * i + p, .12 + q), at(lo + W * i + r, .12 + s), .05, .05, wood, up=up, anchor=mid, ext=.02)


# ─────────────────────────── 屋里 ───────────────────────────

def furnish(h):
    """东间一张床，床前半架曲屏；当中靠墙一轴画、一张窄案，案上一瓶一炉；窗下一几一椅；西间镜台、绣墩、绣绷。x 从正中往西数，-4 是东山墙"""
    at = lambda x, z, face=0, **kw: U.Spot(h, x, 1, z, face, **kw)
    s = at(-3.23, -.92, 90, anchor=(-2.2, 2.6, -.3))                         # 「香薰繡被眠」
    U.canopy_bed(s)
    s.block((-4, -2), (-4, -1), (-3, -2), (-3, -1), tall=2)
    s = at(-1.84, -1.24, 90, anchor=(-1.2, 2.5, -.8))
    U.fold_screen(s, w=.38)
    s.block((-2, -2), (-2, -1), tall=2)
    U.clothes_rack(at(-.92, -1.70), w=1.24)
    h.set(-1, 1, -2, "barrier")
    s = at(-3.26, .54)                                                       # 床脚一只薰笼（《長物志》臥室「置薰籠、衣架、盥匜」），「香薰繡被眠」
    U.brazier(s)
    s.block((-4, 0))
    D.scroll(h, 1.10, 2.52, -2.0, w=.92, h=2.04, paint="peony")
    s = at(1.10, -1.72)
    U.qin_table(s, w=1.20, d=.40, h=.80, wood=U.WARM)
    s.block((0, -2), (1, -2))
    p = s.on(.34, .80, -.01)                                                 # 「瓶插映山紫」
    U.vase(p, h=.25)
    U.sprig(p, .25, reach=.40, lean=.55, blooms=9, seed=5, size=.034)
    U.censer(s.on(-.26, .80, .02))                                           # 「爐添沉水香」
    s = at(-1.06, .46)                                                       # 「且自隱几而眠」
    U.painting_table(s, w=1.45, d=.56, h=.80)
    s.block((-2, 0), (-1, 0))
    U.open_book(s.on(-.12, .80, -.04, 176), w=.38, d=.24)
    U.brush_pot(s.on(.52, .80, .12), n=3)
    U.rose_chair(at(-1.02, -.16, 8))
    s = at(3.98, -1.70)                                                      # 「停半晌、整花鈿」
    U.dresser(s)
    s.block((3, -2), (4, -2))
    U.drum(at(3.92, -1.02), U.WARM, "stripped_dark_oak_wood[axis=x]", skirt="pink_terracotta")
    s = at(3.95, .44, 180)                                                   # 「拋殘繡線」
    U.embroidery(s)
    s.block((3, 0), (4, 0))
    U.basket(at(3.16, .30))
    floor.rug(h, .95, -.58, 2.2, 1.30)
    for x, z in ((-3, -1), (0, -1), (3, -1)):
        h.set(x, 4, z, "light[level=15]")


# ─────────────────────────── 天井 ───────────────────────────

# 路、石、井都从院子当中量起
PATH = [(7, 0), (6.3, 1.6), (4, 2.7), (.5, 2.7), (-3, 2), (-5.1, 3), (-8, 4.5)]      # 一条 S：出门向南，贴着绣房，绕石头
STONE = (-1, 5)                                                             # 「藉以粉壁為紙，以石為繪」（《園冶》）：正对绣房的门，稍偏一点
WELL = (3, 5)
# 只长苔、不铺石板的地方（圆心，两个半径）：石脚、梧桐、三丛芭蕉、西墙根
BEDS = ((-.5, 5.9, 1.25, 1.2), (6.5, 5.8, 1.6, 1.5), (-3.6, 6.1, 1.6, 1.25), (3.9, 1.2, 1.1, .60), (7.2, -2.2, 1.1, 1.2), (-6.8, -1.5, .8, 4.4))
FLAG = (("tuff", .12), ("stone", .50), ("andesite", .38))                    # 由深到浅
FOOT = [(a, 6) for a in range(-1, 2)] + [(-7, b) for b in range(-6, 3)] + [(6, b) for b in range(-7, -4)] + [(-5, 6), (-4, 6), (1, 5)]      # 墙根、石脚长草的几格


def yard(g):
    """青苔石板：「庭際不可鋪細方磚」（《長物志》）。底下的方块只有一样苔、路上一样泥，看得见的石板和厚苔都是薄片"""
    w, y, (x, z) = g.w, P.GRASS, g.site.c
    inside, line = K.rect(*g.site.rect), [(x + a, z + b) for a, b in PATH]
    for a, b in inside:
        w.soil(a, y, b, "moss_block")
    way = {c for c in K.trail(line, 3) if c in inside}
    K.walk(w, way | K.rect(x - 1, z + 1, x + 1, z + 3), g.ground, lambda a, b: "tuff")
    flags(w, x, y + 1, z, K.Trace(line))
    well(g.frame(dx=WELL[0], dz=WELL[1]))
    stone.peak(w, x + STONE[0], y + 1, z + STONE[1], "冠云", "south", scale=.6, sink=.1, mix=stone.PALE)


def flags(w, x, y, z, T):
    """石板一排一排横铺，宽窄长短不一，缝对不上方格。人走的一道缝里干净；离路越远苔越厚、石板越少，到墙根、石脚、树底下就全是苔了：没人天天去踩的地方，雨水养着它"""
    r, mottle, G, slabs = rand("庭院石板"), noise.point("庭院的苔", 1.9), F._World(w), []

    def bed(a, b):
        """离最近的一块苔地还有多远，在里头是负的"""
        return min((math.hypot((a - p) / u, (b - q) / v) - 1) * min(u, v) for p, q, u, v in BEDS)

    def damp(a, b):
        """这一处潮不潮：0 是路当中，1 是墙根"""
        d, e = T.off(x + a, z + b), min(a + 7, 8 - a, 7 - b, bed(a, b) + .2)
        return min(max((d - .5) / .6, 0), 1) * min(max(.24 * (d - .7) + .66 * max(0, 1 - e / 1.2) + 1.1 * (mottle(a + 9, b + 9) - .40), 0), 1)

    def row(b0, b1, x0, x1):
        """一排石板：从 x0 到 x1，进深 b0 到 b1"""
        n = max(1, round((x1 - x0) / .86))
        at = np.r_[0, np.cumsum(r.uniform(.62, 1.38, n))]
        at = x0 + (x1 - x0) * at / at[-1]
        for a0, a1 in zip(at, at[1:]):
            a, b, k = (a0 + a1) / 2, (b0 + b1) / 2, damp((a0 + a1) / 2, (b0 + b1) / 2)
            if bed(a, b) < r.uniform(-.22, .14) or r.random() < 1.7 * (k - .50):
                continue
            wide, deep, top = a1 - a0 - r.uniform(.028, .05), b1 - b0 - r.uniform(.028, .05), .026 + .014 * r.random()
            slabs.append((a, b, wide / 2, deep / 2))
            q = r.normal(0, .6)
            F.box(G, share(min(max(.62 * mottle(a + 40, b) + .62 * r.random() - .12 - .3 * k, 0), .999), FLAG), (x + a, y + top - .03, z + b), (wide, .06, deep),
                  q, r.normal(0, .35), r.normal(0, .35), anchor=(x + a, y + .4, z + b))
            if r.random() < .10:                                             # 压裂了的：斜着一道细缝
                t = r.uniform(24, 60) * (1 if r.random() < .5 else -1)
                ln = min(wide / abs(math.cos(math.radians(t))), deep / abs(math.sin(math.radians(t)))) * .97
                F.box(G, "cobbled_deepslate", (x + a + r.uniform(-.1, .1) * wide * (abs(t) > 45), y + top + .001, z + b), (ln, .004, .011), t, anchor=(x + a, y + .4, z + b))
            for u, m, ln in (((1, 0, 0), (a - wide / 2, b + deep / 2 + .02), wide), ((0, 0, 1), (a + wide / 2 + .02, b - deep / 2), deep)):      # 苔从缝里往石面上爬
                if r.random() < 2.6 * k - .05:
                    K.creep(w, (x + m[0], y + top - .004, z + m[1]), u, (0, 1, 0), ln, .060 + .085 * k, r)

    def rows(b0, b1, n, x0, x1):
        at = np.r_[0, np.cumsum(r.uniform(.8, 1.2, n))]
        at = b0 + (b1 - b0) * at / at[-1]
        for p, q in zip(at, at[1:]):
            row(p, q, x0, x1)
    rows(-3, 1, 7, 6.02, 7.98)                                               # 六角门里
    rows(-3, 1, 7, -6, -5.02)
    for x0, x1 in ((-6.98, -1.02), (2.02, 7.98)):                            # 踏步两边
        rows(1.02, 2, 2, x0, x1)
    rows(2, 4, 3, -6.98, 7.98)
    for x0, x1 in ((-6.98, 1.98), (5.02, 7.98)):                             # 井台两边
        rows(4, 6.9, 5, x0, x1)
    for _ in range(330):                                                     # 一摊一摊的厚苔，边上盖到石板上来
        a, b = r.uniform(-6.9, 7.9), r.uniform(-3, 6.95)
        k = damp(a, b)
        if r.random() > 1.6 * k - .32 or bed(a, b) < -.3 or -5.05 < a < 6.05 and b < 1.05 or 1.9 < a < 5.1 and b > 3.9 or -1.1 < a < 2.1 and b < 2.1:
            continue
        on = any(abs(a - p) < u and abs(b - q) < v for p, q, u, v in slabs)
        B.felt(w, x + a, y + (.036 if on else .006), z + b, r.uniform(.30, .52) + .34 * k, r)


def well(fr):
    """「井梧聲」：八角石井栏，上口外翻一道唇边，井台三尺见方"""
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            fr.set(a, 0, b, "polished_andesite" if a or b else "water")
            fr.set(a, -1, b, "mossy_stone_bricks" if a or b else "water")
    fr.set(0, -2, 0, "mossy_cobblestone")
    a = (.5, 1.9, .5)
    for q in range(4):                                                      # 井台面：四块条石，头尾相咬
        F.box(fr, ("andesite", "stone")[q % 2], (.5 + (-.485, -.99, .485, .99)[q], 1.0 + .002 * q, .5 + (-.99, .485, .99, -.485)[q]), (1.97, .10, .97), 90 * (q % 2), anchor=(-.6, 1.6, -.6))
    F.ring8(fr, (.5, 1.0, .5), .50, .15, .60, "stone", anchor=a)
    F.ring8(fr, (.5, 1.60, .5), .47, .22, .12, "smooth_stone", anchor=a)
    fr.set(0, 1, 0, "barrier")                                              # 免得人掉下去


WU = (("oak_leaves", 6), ("jungle_leaves", 3), ("azalea_leaves", 2))


def plant(g):
    w, gy, y, (x, z), (x0, z0, x1, z1) = g.w, g.ground, P.GRASS + 1, g.site.c, g.site.rect
    G.court(w, x + 5, y, z + 5, h=9, mix=WU, wood="acacia_wood", R=1.5, seed=41)                     # 梧桐：青灰的直干，过了墙头才分枝，正在井边
    G.banana(w, x + 6.4, y, z - 2.4, ((0, 0, 1.9, 6), (.2, .9, 1.0, 4)), size=1.15, seed=1)          # 一进门右手，衬着白山墙
    G.banana(w, x + 3.5, y, z + 1.4, ((0, 0, 1.2, 5), (.8, .1, .7, 3)), seed=2)                      # 东窗下
    G.banana(w, x - 3.6, y, z + 5.4, ((0, 0, 2.0, 6), (-.9, -.1, 1.2, 5), (.8, .3, .8, 3)), size=1.2, seed=3)      # 挡在月洞门前面，隔着叶子看得见半个门
    G.edging(w, [(x + a, z + b) for a, b in FOOT], gy, density=.6)
    w.tall(x + 7, y, z + 3, "large_fern")                                   # 门边墙根一丛蕨，遮住剥落的粉皮
    gossamer(w, x, y, z)
    w.keep_clear(x0, y, z0, x1, y + 2, z1)


# 游丝 (从哪, 到哪, 当中垂多少)，都从庭心的地面量起：梧桐杈口、蕉叶梢各到绣房檐口，一缕从梧桐搭到石峰顶上，横过眼前；末一缕也从石峰起，往西飘，那一头断着
SILK = [((4.78, 5.15, 4.80), (1.30, 5.74, 1.45), .62), ((4.60, 5.02, 5.10), (-.80, 4.44, 4.85), .42), ((-4.40, 3.28, 3.60), (-1.10, 5.74, 1.45), .55),
        ((-.80, 4.44, 4.85), (-3.50, 5.30, 4.10), -.20)]


def gossamer(w, x, y, z):
    """「裊晴絲吹來閒庭院，搖漾春如線」（驚夢）：晴天里小虫吐的游丝，剧里头一句名句。三缕搭在梧桐、芭蕉、石峰和绣房的檐口之间，一缕从石峰顶上飘开去，断着头。

    丝要细，当中垂下来、左右有点荡，各走各的，不结成网；绷直了就成了绳子。都走在墙头以上，衬着天和树荫，落到粉墙前头就看不见了。料用最白的，另给它亮。隔了十二步看不见，不勉强
    """
    o, r = np.array((x + .5, y, z + .5)), rand("晴丝")
    for a, b, sag in SILK:
        a, b, n0, loose = o + a, o + b, len(w.displays), sag < 0
        t = np.linspace(0, 1, 9 if loose else 7)[:, None]
        wave = np.sin(6.5 * t + r.uniform(0, 6.28)) * np.sin(math.pi * t * (.5 if loose else 1))      # 系着的一头不动，断了的一头荡得最开
        at = a + (b - a) * t - B.UP * 4 * sag * t * (1 - t) + (B.unit(np.cross(b - a, B.UP)) + B.UP * .5) * wave * (.16 if loose else .05)
        for p, q in zip(at, at[1:]):
            F.bar(w, p, q, .0055, .0055, "snow_block", up=(.7, .7, .1), ext=.002, light=(15, 11))
        F.whole(w.displays[n0:], 12, one=n0 + 1)                             # 少一节就不成一缕


STOP = (5, 0, 3, 110, -6)                                   # 导览站在天井里：石峰、芭蕉、绣房的廊，尽头是圆门
VIEWS = [
    (49.4, -58.4, 82.6, 68, -4, 85),                    # 六角门里第一眼
    (43.7, -58.4, 87.3, 172, -8, 90),                   # 天井里看绣房
    (42.5, -57.4, 80.4, 0, -3, 88),                     # 绣房门口看天井
    (42.9, -57.4, 80.7, 176, 4, 98),                    # 站在门口看屋里
]
