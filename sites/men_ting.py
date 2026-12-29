"""入口门厅（补建）：原文没有写大门，只说「原來有座大花園」（閨塾），总得有个进处。

等级按杜宝的官：南安知府，四品。《明史》卷六十八：三品至五品「門三間，三架，黑油，錫環」——
三开间，前后两步架，门扇装在脊柱中缝上；门漆黑，环用锡，不用铜钉、朱漆、斗栱。
悬山两坡，正脊两头起纹头。两面山墙只砌在脊柱左右，四根角柱都露在外面，院墙的墙头伸到檐下为止。
门里一方窄庭，迎面照壁漏窗，窗后种竹立石：《長物志》「庭際不可鋪細方磚」，所以铺冰裂石板；槐榆「宜植門庭」，所以东头留一株槐。
"""

import math

from config import site_plan as P
from kit import fine as F
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import stone
from kit import things as H
from kit import timber as T

TILES = R.Tiles(wear=.01)
Y0 = 7                                                                      # 檐口瓦：世界 y=-54，正好越过两边院墙的墙头
OUT = [(a, b) for a in (-6, -2, 2, 6) for b in (-2, 2)]                     # 前后檐柱：三间，4-4-4
MID = [(a, 0) for a in (-6, -2, 2, 6)]                                      # 脊柱一列，门扇就在这条线上
LOG, OAK, WALL, BRICK = "stripped_dark_oak_log", "dark_oak_planks", "smooth_quartz", "tuff_bricks"


def court(c):
    """前庭：照壁脚下和东头墙角的一溜土，其余铺石板"""
    x, z = c
    bed = K.rect(x - 7, z - 7, x + 7, z - 7) | K.rect(x + 5, z - 7, x + 7, z - 5)
    return bed, K.rect(x - 7, z - 7, x + 7, z - 3) - bed


def build(g):
    w, fr = g.w, g.frame()
    floor(g)
    with w.part(P.BY_KEY["men_ting"].name, polite=True):                    # 院墙的墙头伸进檐下，望板给它让一格
        sh = R.gable(fr, 7, 3, Y0, "SFT", TILES, ends="wen", wall=1)
    sh.frame((-5, 6, -1.5, 2.5), cols=(-1.5, 2.5), ceil=lambda d: max(.6 * d - 1.22, .12 * d - .26))       # 屋面陡，望砖从桁条背上平着出来，再取一条直坡，到脊为止
    frame(fr)
    gate(fr)
    for s in (-1, 1):
        drum_stone(fr, .5 + 1.60 * s, 1.52)
        bench(fr, .5 + 4 * s, 1.27)
        H.lamp4(fr, 4 * s, 5, 2)
        H.penzai(g.frame(dz=-7), 5 * s, 0)                                  # 照壁漏窗两边各一盆
    fr.keep_clear(-1, 1, -7, 1, 3, 5)


def floor(g):
    """屋里方砖，门外条石，前庭冰裂石板；照壁脚下和东头墙角留一溜土种草木"""
    w, y, (x, z), (bed, ice) = g.w, P.GRASS, g.site.c, court(g.site.c)
    K.pave(w, K.rect(*g.site.rect), y, "square", border="polished_andesite")
    K.pave(w, K.rect(x - 6, z + 3, x + 6, z + 5), y, "flag")
    K.pave(w, ice, y, "ice")
    K.ice_seams(w, x - 7, z - 6, x + 4, z - 3, y, seed=4)
    K.ice_seams(w, x + 5, z - 4, x + 7, z - 3, y, seed=5, density=.7)           # 槐树底下到东墙的一角
    for a, b in bed | K.rect(x - 7, z - 12, x + 7, z - 9) | {(x + a, z + b) for a in (-7, 7) for b in range(-2, 2)}:
        w.soil(a, y, b, K.SOIL(a, b) if a > x + 3 or b < z - 8 else "moss_block")      # 照壁脚下一线全是苔，腐叶只在树下


def column(fr, x, z, y1, y2, d=.46, core="dark_oak_fence", out=1, cap=0.):
    """檐柱：真柱径约柱高的十分之一，一整块原木太粗，栅栏又太细，外面包一层八角细件；脚下石鼓磴。

    挨着墙的柱子 core 用 barrier：栅栏会朝墙伸出横杆。out 是朝外的方向，锚点放在外面那格空气里。cap 是柱头再往上接多少：檐柱要一直接到桁条底下
    """
    if core:
        fr.box(x, y1, z, x, y2, z, core)
    a = (x + .5, y1 + 1.2, z + .5 + .6 * out)
    F.prism8(fr, LOG, (x + .5, (y1 + y2 + 1 + cap) / 2, z + .5), d, y2 + 1 + cap - y1, anchor=a)
    F.prism8(fr, "polished_andesite", (x + .5, y1 + .15, z + .5), d + .24, .30, anchor=a)


def frame(fr):
    """柱、枋、山墙"""
    for a, b in OUT:
        column(fr, a, b, 1, Y0 - 2, core="barrier" if abs(a) == 6 else "dark_oak_fence", out=b // 2, cap=.72)
    for a in (-6, 6):
        fr.box(a, 1, -1, a, Y0 - 1, 1, WALL)
        fr.box(a, 1, -1, a, 1, 1, BRICK)
        T.beam(fr, a, -1, a, 1, Y0 - 1)
    for a, b in MID:                                                        # 两头的脊柱砌在山墙里，外面不露
        fr.box(a, 1, b, a, Y0, b, WALL if abs(a) == 6 else f"{LOG}[axis=y]")
        if abs(a) == 6:
            fr.box(a, 1, b, a, 1, b, BRICK)
    for a in (-2, 2):                                                       # 门边：板壁前后各露出半根脊柱
        for s in (-1, 1):
            column(fr, a, .5 * s, 1, Y0 - 2, core=None, out=s)
    for b in (-2, 2):
        T.beam(fr, -6, b, 6, b, Y0 - 1, eave=True)
        for a in (-2, 2):                                                   # 檐柱与门边的脊柱之间，前后各一根短梁
            T.beam(fr, a, b // 2, a, b // 2, Y0 - 1)
    T.beam(fr, -6, 0, 6, 0, Y0 + 1)                                         # 脊檩


def gate(fr):
    """脊柱一线：明间黑漆双扇门，次间粉壁"""
    for s in (-1, 1):
        fr.box(3 * s, 1, 0, 5 * s, 1, 0, BRICK)
        fr.box(3 * s, 2, 0, 5 * s, Y0, 0, WALL)
        fr.box(3 * s, Y0 - 1, 0, 5 * s, Y0 - 1, 0, f"{LOG}[axis=x]")
    fr.box(-1, 5, 0, 1, 5, 0, f"{LOG}[axis=x]")                             # 中槛
    fr.box(-1, 6, 0, 1, 7, 0, OAK)                                          # 走马板
    leaves(fr)


def leaves(fr, open_=93):
    """门扇：黑漆素面，锡铺首、锡环，朝里开"""
    a = (.5, 2.6, .5)
    B = lambda st, c, s, *r: F.box(fr, st, c, s, *r, anchor=a)
    for s in (-1, 1):
        B(LOG, (.5 + s * 1.42, 3.0, .5), (.16, 4.0, .46))                   # 抱框
        hx, wd, ht = .5 + s * 1.32, 1.3, 3.86
        t = math.radians(open_)
        ux, uz = -s * math.cos(t), -math.sin(t)                             # 从门轴到门边
        nx, nz = s * math.sin(t) * -1, math.cos(t)                          # 门的正面
        yaw = -s * open_
        cx, cz = hx + ux * wd / 2, .42 + uz * wd / 2
        B("black_concrete_powder", (cx, 1.05 + ht / 2, cz), (wd, ht, .09), yaw)
        for k in (.08, .5, .92):                                            # 背面三道穿带
            B("black_terracotta", (cx - nx * .06, 1.05 + ht * k, cz - nz * .06), (wd * .96, .1, .05), yaw)
        px, pz = hx + ux * (wd - .22), .42 + uz * (wd - .22)
        disc(fr, "iron_block", (px + nx * .05, 2.38, pz + nz * .05), .25, .03, yaw + 90, anchor=a)
        for sz, st, d in ((.19, "light_gray_concrete", .075), (.12, "black_concrete_powder", .082)):      # 锡环：方片斜挂，中间再压一片黑
            B(st, (px + nx * d, 2.27, pz + nz * d), (sz, sz, .02), yaw, 0, 45)
    B(LOG, (.5, 1.07, .5), (2.7, .14, .18))                                 # 门槛：官宅的高门槛能抽掉，这里只留一道低的，不绊脚
    for k in (-1.5, -.5, .5, 1.5):                                          # 门簪
        B("spruce_planks", (.5 + k * .62, 5.45, 1.08), (.19, .19, .2), 0, 0, 45)


def disc(fr, state, c, d, t, yaw=0, **kw):
    """竖着的圆片，轴沿局部 x 再转 yaw"""
    for i, q, wide in F.slices(d):
        F.box(fr, state, c, (t + .0008 * i, d, wide), yaw, q, **kw)


def drum_stone(fr, x, z):
    """抱鼓石：一只门枕石上立一面石鼓，鼓面朝左右；高不过一格"""
    a = (x, 2.2, z + .3)
    F.box(fr, "polished_andesite", (x, 1.16, z), (.40, .32, .96), anchor=a)
    F.box(fr, "smooth_stone", (x, 1.37, z), (.32, .10, .80), anchor=a)
    disc(fr, "smooth_stone", (x, 1.74, z), .70, .24, anchor=a)
    disc(fr, "polished_andesite", (x, 1.74, z), .42, .30, anchor=a)
    fr.set(math.floor(x), 1, math.floor(z), "barrier")


def bench(fr, x, z, w=2.7):
    """懒凳：靠墙一条长板，等门的人坐的"""
    a = (x, 2.4, z)
    for i in (-1, 0, 1):
        fr.set(math.floor(x) + i, 1, math.floor(z), "barrier")
    F.box(fr, OAK, (x, 1.47, z), (w, .08, .42), anchor=a)
    F.box(fr, OAK, (x, 1.24, z), (w - .5, .06, .08), anchor=a)
    for s in (-1, 1):
        F.box(fr, OAK, (x + s * (w / 2 - .22), 1.22, z), (.07, .44, .36), anchor=a)


def plant(g):
    w, gy, y, (x, z) = g.w, g.ground, P.GRASS + 1, g.site.c
    G.court(w, x + 6, y, z - 6, h=8, seed=13)                               # 槐。种子挑过：冠匀，枝叶不压到檐口
    G.edging(w, [c for c in court((x, z))[0] if c not in ((x + 6, z - 6), (x - 5, z - 7), (x + 5, z - 7))], gy, density=.45, seed=4)
    # 照壁后面的窄院：窗里正好一丛新竹，后面几竿高的探出墙头，旁边一块小石
    G.clump(w, x - 1, y, z - 10, n=4, lo=4, hi=5, seed=1)
    G.clump(w, x + 1, y, z - 11, n=5, lo=7, hi=8, seed=3)
    stone.peak(w, x + 3, y, z - 10, "小峰", "south", True, 1.05, sink=.1, mix=stone.PALE)
    G.edging(w, [(x + a, z + b) for a in range(-7, 8) for b in (-12, -9)] + [(x + a, z + b) for a in (-7, 7) for b in range(-2, 2)], gy, density=.35, seed=6)
    w.keep_clear(x - 7, y, z - 12, x + 7, y + 2, z + 1)


STOP = (0, 0, 8.5, 180, -7)                                 # 导览站在大门外：两边廊柱、灯，从门里望见照壁
VIEWS = [
    (58.5, -58.4, 96, 180, -7, 72, "dusk"),             # 园外正面
    (66, -58.4, 99, 150, -10, 55),                      # 斜侧面：檐口怎样越过院墙
    (52.8, -58.4, 82.6, 268, -6, 85),                   # 刚进六角门回头看前庭
    (61.5, -58.4, 81.8, 85, -2, 78),                    # 照壁漏窗与六角洞门
]
