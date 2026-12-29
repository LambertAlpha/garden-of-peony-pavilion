"""听雨轩（借名）：南溪边一间小轩，窗下种芭蕉，雨点打在蕉叶上，坐在屋里听。

名字借自苏州拙政园，《牡丹亭》里没有。南安府署真有过的是一座綠陰亭，「亭側有池，竹樹森列」（雍正《江西通志》），所以也让它一面临水、三面竹蕉。
蕉上听雨却是原文里的：「芭蕉葉上雨難留，芍藥稍頭風欲收」（玩真）、「斜添他幾葉翠芭蕉」（寫真）；
《園冶》说「窗虛蕉影玲瓏」，《長物志》说窗下的蕉「但取短者為佳」。
屋里一榻、一琴、一轴蕉石，够一个人躺着听雨；窗用直线的冰裂，地用条砖铺席纹。陈设都是补建。
形制：三间，进深一间半，前面半间是廊。卷棚屋顶，不起正脊：《園冶》说卷可以用在轩上，《長物志》嫌它像官府听讼的地方，这里取前一说；
两头硬山粉墙，瓦与墙齐，照的是苏州清代小厅，没有晚明的凭据。
"""

import math

from config import site_plan as P
from core.world import Frame
from kit import fine as F
from kit import floor, stone
from kit import furniture as U
from kit import painting as D
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

TILES = R.Tiles(wear=.10, moss=0)                                            # 屋面小，旧瓦再多就连成一条直带；苔瓦颜色浅，像污迹，不要


def build(g):
    w, fr = g.w, g.frame()
    x, y, z = fr.xyz(0, 0, 0)
    # 台面与地面平，进门不用上台阶：外圈条石，屋里方砖；西面一溜石脚直接落进溪里
    fr.box(-4, 0, -3, 4, 0, 3, "polished_andesite")
    K.pave(w, K.rect(x - 3, z - 2, x + 3, z + 2), y, "plain")
    floor.bricks(fr, [(a, b) for a in range(-3, 4) for b in range(-2, 4)], weave=True, old=(("cracked_stone_bricks", .06),), seed=3)
    fr.box(4, -2, -3, 4, -1, 3, "stone_bricks")
    walls(fr)
    W.gate(w, *fr.xyz(-4, 1, 2), "slim", "east", clear=1)                   # 前廊东头开一口小门，过一方天井出花墙：下雨不走回头路
    w.soil(x + 5, y, z - 2, "polished_andesite")
    T.posts(fr, [(a, b) for a in (-2, 2) for b in (1, 3)], 1, 4)
    T.beam(fr, -3, 1, 3, 1, 5)
    T.beam(fr, -3, 3, 3, 3, 5, eave=True)
    for a in (-2, 2):
        T.beam(fr, a, -2, a, 0, 5)
        T.beam(fr, a, 2, a, 2, 5)
    roof(fr)
    T.long_window(fr, [(-3, 1), (3, 1)], 1, 4, "south", kind="fine_ice", seed=2)      # 长窗：两边小间关着，正间三扇摘了，敞着
    for a in (-3, 3):
        T.sill(fr, 3, a, a, "south", 1)
    furnish(w, fr)
    vat(fr, 3.5, 5.8)
    fr.keep_clear(1, 1, 4, 3, 3, 6)                                          # 缸边只留草皮，公共花木不种到这里来
    T.plaque(fr, "聽雨軒", .5, 4.74, 3.62, scale=2.2)
    T.couplet(fr, "芭蕉葉上雨難留", "芍藥稍頭風欲收", 2, 3.73, 1.95)      # 原句：「芭蕉葉上雨難留，芍藥稍頭風欲收」（玩真）
    fr.keep_clear(-1, 1, 1, 1, 3, 5)
    with w.part("听雨轩·石", polite=True):                                   # 贴着背后的园墙
        stone.peak(w, x + 2, y + 1, P.GATE[1] - 1, "小峰", "north", scale=.95, sink=.1, mix=stone.PALE)


def walls(fr):
    """三面粉墙，脚下一道磨砖裙。西山墙临水开窗，花样取直线的冰裂（连钱、鱼鳞之类《園冶》说「一概屏之」）；后墙开一口空窗，正对蕉石"""
    for a, b in [(a, b) for a in (-4, 4) for b in range(-3, 4)] + [(a, -3) for a in range(-3, 4)]:
        fr.set(a, 1, b, "polished_andesite")
        fr.box(a, 2, b, a, 5, b, W.WHITE)
    W.window(fr.w, *fr.xyz(4, 2, 0), 3, 2, "fine_ice", "west", seed=5, state="dark_oak_planks", frame="dark_oak_planks", thick=.034, deep=.05)
    back = Frame(fr.w, *fr.xyz(1, 2, -3), "south")
    back.box(0, 0, 0, 2, 1, 0, "barrier")
    F.border(back, [(.004, .004), (2.996, .004), (2.996, 1.996), (.004, 1.996)], .16, "polished_andesite", deep=1.1)


def back_eave(fr):
    """后檐收进了一格，不走 Shell.trim，这里补上：封檐板、椽头、望砖、滴水"""
    y, z = 7.0, -4.0                                                         # 瓦口的高度、檐口的位置
    A = lambda x, v=-.8: (x, y + v, z - .5)
    for i in range(3):
        F.box(fr, "dark_oak_planks", (-4 + 3 * i + 1.5, y - .18, z - .027), (3, .26, .05), anchor=A(-2.5 + 3 * i, .2))
    F.box(fr, "light_gray_concrete_powder", (.5, y - .515, z + .52), (8.96, .025, .96), anchor=(.5, y - 1, z + .5))
    for i in range(36):
        F.box(fr, "dark_oak_planks", (-4 + .125 + .25 * i, y - .57, z + .47), (.08, .085, 1.06), anchor=(-3.9 + .25 * i, y - 1, z - .3))
    for i in range(1, 27):
        F.box(fr, TILES.curve, (-4 + i / 3, y - .07, z - .062), (.17, .17, .03), 0, 0, 45, anchor=A(-4 + i / 3, .2))


def roof(fr):
    """卷棚硬山：前檐深、后檐收一格（后墙外就是园墙），所以不用两坡对称的 R.gable；屋里抬头是船篷似的弧顶"""
    sh = R.Shell(fr, -4, 4, -5, 5, 6, "SFTTS=", TILES)
    sh.slopes(-4, 4)
    sh.soffit(sides="ns")
    for x in range(-4, 5):
        for c in ((x, -1, -5), (x, 0, -5), (x, -1, -4)):
            del sh.B[c]
        sh.B[(x, 0, -4)] = "deepslate_tile_slab[type=top]"
        sh.plated.add((x, -4))                                               # 檐口收进来的这一圈换了半砖，记下来，瓦垄才铺到新檐口
    for a in (-4, 4):                                                        # 山墙一直砌到瓦下；外面再补一层斜边的粉面，遮住一级一级的台阶
        for z in range(-3, 5):
            for j in range(sh.rg[5 - abs(z)][0]):
                sh.B[(a, j, z)] = W.WHITE
    sh.lay()
    for a, s in ((-4, -1), (4, 1)):
        edge = a + (s > 0)
        sh.pediment(edge + s * .011, 1.0)
        R.shan.close(sh, edge + s * .0015 - .008, s, 1.02, sh.n + .5, 0, "smooth_quartz", 1.1)
        R.shan.crest(sh, edge + s * .035, s)
        sh.verge(edge - s * .3, s, (1.0, .15), size=None, style="ying")
        W.corbel(fr, a, 3, 5.81, out=.94)
        W.corbel(fr, a, -3, 6.31, out=.94, way=-1)
    back_eave(fr)
    for x in range(-3, 4):
        fr.set(x, 6, -3, W.WHITE)
    sh.frame((-3, 4, -2, 3.5), cols=(-1.5, 2.5))                             # 卷棚顶平下来的那一段，椽子正好弯成船篷似的弧顶


def furnish(w, fr):
    """西窗下一榻，三面矮屏；东头一轴蕉石，画下一张琴桌、一只坐墩；后窗下一张小几，几上一把壶。琴上落了灰"""
    s = U.Spot(Frame(w, *fr.xyz(3, 0, -1), "east"), .5, 1, .56)              # 榻照《長物志》卷六：坐高一尺二寸，屏高一尺三寸，长七尺多
    U.couch(s, w=2.24, d=1.0, backs=.416)
    U.bolster(s.on(-.84, .394, .04, 88), ln=.56)
    s.block((-1, 0), (0, 0), (1, 0))
    east = Frame(w, *fr.xyz(-2, 0, -1), "west")
    s = U.Spot(east, .5, 1, -.42)
    U.qin_table(s)
    U.qin(s.on(0, .72, 0, 2), dust=True)
    s.block((0, -1), (0, 0))
    U.drum(U.Spot(east, .62, 1, .36), "clay", "cyan_terracotta")
    D.scroll(east, .5, 2.28, -1.0, w=.96, h=2.10, paint="plantain", tilt=-2.2)
    s = U.Spot(fr, .5, 1, -1.56)
    U.painting_table(s, w=1.16, d=.42, h=.80)
    U.teapot(s.on(.18, .80, 0, 160))
    U.teacup(s.on(-.06, .80, .06))
    U.calamus(s.on(-.36, .80, 0, 8))
    s.block((0, -2))
    H.lamp4(fr, -2, 4, -1, lit=False)
    H.dusk(fr, [(-2, 3, -1), (0, 3, -1), (2, 3, -1), (0, 3, 1)])


def vat(fr, x, z):
    """接檐溜的缸：摆在前檐滴水底下，垫一块石，落了两片蕉叶的碎角"""
    s = U.Spot(fr, x, 1, z, 14)
    s.round("andesite", (0, .03, 0), .86, .06, 6)
    U.crock(s.on(0, .06, 0), .62, 1.32)
    for u, t, turn, ln in ((.12, -.10, 35, .20), (-.14, .13, 110, .13)):
        s.box("moss_block", (u, .686, t), (ln, .006, ln * .55), turn, 0, 3)
    fr.set(math.floor(x), 1, math.floor(z), "barrier")


def plant(g):
    w, (x, z), y = g.w, g.site.c, g.site.stand
    # 三丛：西窗两旁临水，后窗外靠着石，前檐角挨着缸。都让开窗心，影子落在格子上，不把窗堵死
    for a, b, h, n, size, room in ((-4.55, -.9, 1.4, 5, 1.15, (-7, -3.4, -4.2, 1)), (-4.5, -1.7, .8, 3, .95, (-7, -4, -4.2, 0)), (-4.5, 3.6, 1.2, 3, 1.1, (-7, 1.6, -4.2, 6)),
                                   (-1.1, 5.5, 1.4, 4, 1.15, (-4, 4.3, 1.4, 6.8)), (-3.8, -4.3, 1.1, 5, 1.05, (-5.5, -6, -2.5, -3.2))):
        G.banana(w, x + a, y, z + b, ((0, 0, h, n),), size, tuple(c + d for c, d in zip(room, (x, z, x, z))))
    G.clump(w, x + 4, y, z - 5, 4, 5, 7, seed=4)                             # 前檐角两竿，遮住花墙的墙头；檐下长不高
    G.clump(w, x + 3, y, P.GATE[1] - 2, 6, 6, 8, seed=2)                     # 后院一丛挨着石头，收在后窗里看（《園冶·峭壁山》）；只有这一行露天，竹梢能高出墙去


STOP = (-1, 0, -7, 0, -4)                                   # 导览站在轩前石径上：穿过屋里，看得见后窗里的石与蕉
VIEWS = [
    (36.5, -58.4, 60.5, 0, -4, 85),                    # 石径上看正面：穿过屋里，看得见后窗里的石与蕉
    (30.5, -58.9, 59.6, 345, -1, 78),                  # 南溪桥上往南看：「這一灣流水」（尋夢），左边蕉窗，右边荼蘼
    (36.4, -58.4, 67.6, 352, 0, 72),                   # 后窗：一竿竹、一块石、一丛蕉
    (39.4, -58.4, 69.4, 130, 0, 85, "overcast"),       # 屋里回望：榻、冰裂窗、湖面
]
