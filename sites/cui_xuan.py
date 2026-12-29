"""翠轩：「朝飛暮捲，雲霞翠軒；雨絲風片，煙波畫船——錦屏人忒看的這韶光賤」。

《園冶·軒》：「軒式類車，取軒軒欲舉之意，宜置高敞，以助勝則稱」——所以檐高五格、翼角嫩戗高扬，
东面（朝湖）与南面全敞，北、西两面是半窗粉墙，窗外就是竹坡，「翠」从背后透进来。
「朝飛暮捲」化用王勃「畫棟朝飛南浦雲，珠簾暮捲西山雨」：檐下挂竹帘，正间与北次间的卷着，南次间那幅没人收，放下一截。
面阔三间 3-6-3，进深八格，前两格是檐廊；台前临水平台，正间前铺冰裂，台口石莲柱木栏（《長物志·欄干》「石蓮柱二，木欄為雅」）。
半窗用密密的柳条，隔着看竹子；屋里条砖错缝。墙上不挂画，画在石头上：后门前一架大理石插屏刻竹石，屏前一榻。陈设是补建，原文只有「翠軒」两个字。
"""

from config import site_plan as P
from core import noise
from core.rand import rng as rand
from kit import fine as F
from kit import floor
from kit import furniture as U
from kit import painting as D
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

TILES = R.Tiles(wear=.16)
WOOD, WHITE = "dark_oak_planks", "smooth_quartz"
KX, KZ = 6, 4                                                              # 柱网半宽；局部 +x 是世界的北，+z 朝湖


def build(g):
    w, fr = g.w, g.frame()
    terrace(g, fr)
    T.base(fr, -KX, KX, -KZ, KZ, steps=[("south", -1, 1), ("north", -1, 1)])
    x0, fy, z0 = fr.xyz(0, 0, 0)
    K.pave(w, K.rect(x0 - 3, z0 - 5, x0 + 3, z0 + 5), fy, "plain")
    floor.bricks(fr, [(x, z) for x in range(-5, 6) for z in range(-3, 4)], old=(("cracked_stone_bricks", .07), ("mossy_stone_bricks", .08)), seed=2)
    # 柱枋：前檐四柱、步柱一排，步枋把檐廊和里间分开
    T.posts(fr, [(x, KZ) for x in (-6, -3, 3, 6)] + [(x, 1) for x in (-6, -3, 3)], 1, 5)
    walls(fr)
    T.beams(fr, KX, KZ, 6)
    T.beam(fr, 1 - KX, 1, KX - 1, 1, 6)
    for x in (-3, 3):
        T.beam(fr, x, 1 - KZ, x, KZ - 1, 6)
    R.xieshan(fr, 8, 6, 7, tiles=TILES, corner="nen", ends="cimao", c=3, style="ban").frame((-5.5, 6.5, -3.5, 4.5), cols=(-2.5, 3.5))
    # 鹅颈承坐：两边次间和整个南面，正间敞着
    T.bench(fr, KX, KZ, 1, T.RED, gaps={(x, KZ) for x in range(-3, 4)} | {(KX, z) for z in range(-KZ, 2)}, sides=("south", "west", "east"))
    for a, b, drop, tilt in ((-2.25, .46, .07, 0), (.54, 3.25, .07, 0), (3.75, 6.30, .07, 0), (-5.35, -2.75, 1.0, 2)):      # 一间一领，不是通长一根
        U.blind(fr, a, b, 5.96, 4.24, drop, tilt=tilt, roll=.18, cord="brown_terracotta", anchor=((a + b) / 2, 5.4, 3.9))
    T.plaque(fr, "翠軒", .5, 5.74, 4.62, scale=2.8)
    T.couplet(fr, "朝飛暮捲雲霞翠軒", "雨絲風片煙波畫船", 3, 4.73, 2.0)      # 集原句：「朝飛暮捲，雲霞翠軒；雨絲風片，煙波畫船」（驚夢）
    furnish(fr)
    H.dusk(fr, [*((a, 3, b) for a in (-4, -1, 2, 4) for b in (-1, 2)), (0, 9, 0)])
    fr.keep_clear(-1, 1, 5, 1, 3, 5)
    fr.keep_clear(-1, 1, -6, 1, 3, -5)
    for k in range(6):                                                      # 东南翼角四周留空：柳树让开，挑出去的角才看得见
        w.keep_clear(x0 + 4 + k, fy + 5, z0 + 5 + k, x0 + 6 + k, fy + 13, z0 + 8 + k)


def terrace(g, fr):
    """临水平台：两边条石，正间前一方冰裂（《園冶·冰裂地》「宜於山堂、水坡、臺端、亭際」）；台口石莲柱木栏，正中敞开，踏步下到水边。台帮是错缝的条石，和远香堂的一样"""
    w, y, (x, z) = g.w, P.GRASS, g.site.c
    r, damp = rand("翠轩平台"), noise.point("翠轩台苔", 3.0)
    K.pave(w, K.rect(x + 5, z - 6, x + 7, z + 8), y, "flag")
    K.pave(w, K.rect(x + 5, z - 3, x + 7, z + 3), y, "plain")
    K.pave(w, K.rect(x + 5, z - 2, x + 7, z + 2), y, "ice")
    K.ice_seams(w, x + 5, z - 2, x + 7, z + 2, y, seed=4, density=.6)
    for b in range(-6, 6):
        gate = abs(b) <= 1
        w.set(x + 8, y, z + b, "andesite_stairs[facing=west,half=bottom]" if gate else "andesite")
        for a in (8, 9) if gate else (8,):
            for yy in range(P.YMIN, y):
                w.set(x + a, yy, z + b, "andesite" if yy == y - 1 else "stone_bricks")
    for i, st in enumerate(("stone", "andesite")):                          # 水边歇脚的一方，高出水面一掌
        F.slab(w, (x + 9.5, y - .035, z - .25 + 1.5 * i), (1.06, .13, 1.49), st, anchor=(x + 9.5, y + .4, z - .25 + 1.5 * i))
    for a, b in ((z - 6, z - 1), (z + 2, z + 6)):
        W.revet(w, lambda u, h, o: (x + 9 + o, h, u), a, b, P.WATER - .3, y + 1, r, cope=.50, wet=lambda u: damp(x + 9, u), foot=y - .1)
    for s, go in ((z - 1, 1), (z + 2, -1)):                                 # 踏步凹进去的两边
        W.revet(w, lambda u, h, o, s=s, go=go: (u, h, s + go * o), x + 8, x + 9, y, y + 1.002, r)
    W.revet(w, lambda u, h, o: (u, h, z + 6 + o), x + 8, x + 9.05, P.WATER - .3, y + 1, r, cope=.50)      # 南头，和拐过去退进一格的一段
    W.revet(w, lambda u, h, o: (x + 8 + o, h, u), z + 6.05, z + 9, y - .4, y + 1, r, cope=.50, wet=lambda u: damp(x + 8, u))
    for a, b in ((6, 2), (-2, -5)):
        rail(fr, a, b, 8)


def rail(fr, a, b, z):
    """石莲柱夹木栏：柱不高、不雕鸟兽；挡人靠隐形屏障"""
    a, b = max(a, b), min(a, b)
    p = lambda s, h: (s + .5, h, z + .5)
    mid = p((a + b) / 2, .9)
    n = max(1, round((a - b) / 3.5))
    for i in range(n + 1):
        s = a + (b - a) * i / n
        F.box(fr, "andesite", p(s, .42), (.24, .84, .24), anchor=mid)
        F.box(fr, "smooth_stone", p(s, .92), (.17, .2, .17), 45, anchor=mid)
    for h, t in ((.66, .1), (.3, .07)):
        F.box(fr, "mangrove_planks", p((a + b) / 2, h), (a - b, t, t), anchor=mid)
    for x in range(b, a + 1):
        fr.set(x, 0, z, "barrier")


def walls(fr):
    """半窗粉墙：西墙正中开后门，次间与北墙是柳条格半窗"""
    for x in range(-KX, KX + 1):
        for y in range(1, 6):
            if abs(x) <= 1 and y < 5:
                continue
            fr.set(x, y, -KZ, "barrier" if abs(x) in (4, 5) and 2 <= y <= 4 else WHITE)
    for z in range(1 - KZ, 2):
        for y in range(1, 6):
            fr.set(KX, y, z, "barrier" if z < 1 and 2 <= y <= 4 else WHITE)
    for u0, n in ((-5., 2), (4., 2)):                                       # 每扇六七十厘米，柳条十来厘米一根
        sash(fr, lambda s, u0=u0: (u0 + s, 2.05, -3.5), (1, 0, 0), n, 3)
    sash(fr, lambda s: (6.5, 2.05, s - 3.), (0, 0, 1), 4, 5)
    for x in (-2.5, 3.5):                                                  # 墙里的柱，两面各露一线
        F.box(fr, WOOD, (x, 3.85, -3.5), (.3, 5.7, 1.06), anchor=(x, 3.5, -2.6))
    for x, z in ((-5.85, -3.85), (6.85, -3.85), (6.85, 1.85)):             # 转角的柱，露在外角，和墙里的一样顶到望砖
        F.box(fr, WOOD, (x, 3.85, z), (.34, 5.7, .34), anchor=(x + (.4 if x > 0 else -.4), 3.5, z))
    for x in (-1.0, 2.0):                                                  # 后门的框
        F.box(fr, WOOD, (x, 3.0, -3.5), (.2, 4.0, 1.08), anchor=(.5, 3.0, -3.5))
    F.box(fr, WOOD, (.5, 4.9, -3.5), (3.2, .2, 1.07), anchor=(.5, 3.0, -3.5))


def sash(fr, at, u, wide, n):
    """一排半窗，n 扇：柳条格（《園冶·戶槅》「後人減為柳條槅」，棂距「如空僅闊寸許為佳」）"""
    for i in range(n):
        o = at(wide * i / n)
        T.leaf(fr, o, u, (0, 1, 0), wide / n, 2.90, "slats", anchor=(o[0] + (.9 if u[2] else wide / n / 2) * (-1 if u[2] else 1), 3.5, o[2] + (wide / n / 2 if u[2] else .9)))


def furnish(fr):
    """石插屏挡住后门，屏前一榻；北次间方桌两椅，还留着一盆菖蒲；南次间空着看竹，只在角上摆一盆石头"""
    at = lambda x, z, face=0, **kw: U.Spot(fr, x, 1, z, face, **kw)
    s = at(.5, -1.58, anchor=(.5, 3.2, -.6))
    U.screen(s, w=2.62, h=2.10, foot=.56, paint="bamboo", ground=D.MARBLE)
    s.block((-1, -2), (0, -2), (1, -2), tall=2)
    s = at(.5, -.52)                                                         # 「長榻無屏」
    U.couch(s, d=.94)
    U.bolster(s.on(-.84, .394, 0, 84), ln=.52)
    s.block((-1, -1), (0, -1), (1, -1))
    s = at(4.5, -.5, 0)
    U.square_table(s, w=.96)
    U.calamus(s.on(-.12, .82, -.10, 20), 1.15)
    U.teapot(s.on(.22, .82, .16, 35))
    U.teacup(s.on(-.10, .82, .28))
    s.block((4, -2), (4, -1), (4, 0))
    U.round_chair(at(4.46, -1.40, 5))
    U.round_chair(at(4.78, .66, 152))
    s = at(-4.46, -1.56, 15)
    U.incense_stand(s, w=.44, h=.86)
    U.table_stone(s.on(0, .86, 0, -25), 1.1)
    s.block((-5, -2))
    floor.litter(fr, ((-3.9, 1.7, .8, 10), (3.4, 2.6, .5, 5), (-1.9, -2.3, .4, 5)), seed=4)


def plant(g):
    w, gy, (x, z) = g.w, g.ground, g.site.c
    G.moss(w, [(x + 5, z + b) for b in range(-6, 9)] + [(x + 7, z + b) for b in (-6, -5, -4, 6, 7, 8)], gy, seed=3, amount=.42)   # 只在靠台基和两头的边上，走路的当中是干净的
    for b, n in ((6, 4), (5, 2), (-6, 3), (-4, 1)):                         # 背阴的后墙脚，薜荔爬上来几尺
        for k in range(n):
            w.set(x - 5, P.GRASS + 1 + k, z + b, "vine[east=true]")
    G.edging(w, [(x + a, z + b) for a in range(-4, 5) for b in (-7, 7)] + [(x - 5, z + b) for b in range(-6, 7)], gy, density=.55)


STOP = (-1, -1, -3, 100, -4, "hua_chuan")                   # 导览站在画船头的舱板上：隔水正看翠轩
VIEWS = [
    (42, -58.4, 35, 82, -4, 62, "morning"),            # 湖上看正面：朝东的轩，晨光照进屋里
    (27.4, -58.4, 44.5, 170, 10, 80),                  # 平台：条石、冰裂、石莲柱木栏，尽头接画廊
    (23.5, -57.4, 38, 90, 2, 75),                      # 屋里：榻、刻竹石的插屏、半窗外的竹
    (18.5, -57.4, 36.5, 285, 0, 80),                   # 屋里望船
]
