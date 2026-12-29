"""荒坟：「葬我梅樹之下」「女墳兒三尺」（《鬧殤》）；「守的箇梅根相見」（《尋夢》）；「墓門梅，立著箇沒字碑」（《秘議》）。

一座女坟，三尺高的土馒头，紧挨着梅根东侧。三年没人照管：封土叫雨水冲圆了，冲出几道沟，东北角塌下来一块，露着土；背阴的一面全是苔。
罗圈石走了样，有的沉下去，有的滚在一边。碑略歪，没有字，也就不替它拟字。梅树的根伏地爬过来，压着圈石钻进封土：「梅根相見」。
坟头还有寒食祭扫留下的旧痕：半埋的一只粗碗，细竿上几条褪了色的纸——「年年寒食」（《秘議》）、「清明寒食一碗飯兒澆」（《鬧殤》）。
园子东半边停在柳梦梅拾画之后、开坟之前，所以坟是完好的，石上也没有掘坟那夜才挂的黄钱。
"""

import math
from itertools import pairwise

import numpy as np

from core.rand import rng as rand
from kit import bloom, stone
from kit import carving as V
from kit import fine as F

BARK = "dark_oak_wood[axis=x]"


def build(g):
    w, (x, z), y = g.w, g.site.c, g.site.stand
    c = np.array((x + .5, y, z + .5))
    barrow(w, c)
    ring(w, c)
    stele(w, c + (0, 0, 2.5))
    root(w, c)
    offering(w, c)
    for a in (-1, 0, 1):                                                   # 踩得上坟头，也走不进土里
        for b in (-1, 0, 1):
            w.set(x + a, y, z + b, "barrier")
    w.set(x, y, z + 2, "barrier")                                          # 碑：南沿正贴着碑面


def barrow(w, c):
    """封土。料成片地变：苔从背阴的北面、西面爬上来，冲沟和塌口里露着土"""
    f = V.Rock([], [], [], 9)

    def earth(C, deep):
        q = C - c
        n = V.ripple(C, .95, f.table, 1) + .45 * V.ripple(C, .34, f.table, 2)
        bare = 1.6 * np.exp(-(np.linalg.norm((q - (1.12, .5, -1.05)) / (.60, .60, .60), axis=1)) ** 2) + 1.3 * deep - .35 * np.maximum(-q[:, 2], 0) / 1.7 - .25 * np.maximum(-q[:, 0],
            0) + .75 * n
        a, b = np.quantile(bare, (.68, .90))
        return ["soul_soil" if v > b else "coarse_dirt" if v > a else "mossy_cobblestone" if m > .8 and h < .4 else "moss_block" for v, m, h in zip(bare, n, q[:, 1])]
    stone.clad(w, stone.library()["封土"]["fine"], c, None, earth, seed=1)
    r = rand("封土", 1)                                                    # 荒草一丛一丛，顶上和背阴处密。细件不染草色，借用本身带绿、带枯黄的苗叶：垂藤倒过来插是野草，熟麦是枯草
    st = stone.Placed("封土", c, np.eye(3))
    weeds = (("cave_vines", 180, 1.), ("cave_vines_plant", 180, .85), ("wheat[age=6]", 0, 1.25), ("wheat[age=7]", 0, 1.35), ("dead_bush", 0, 1.))
    for u, v, s, n in ((-.25, -.55, .56, 6), (.42, -.20, .46, 4), (-.62, .40, .44, 4), (.15, .62, .46, 4), (.62, .85, .36, 3), (-.95, -.25, .42, 4), (-.20, 1.25, .34, 3),
        (-.72, -1.05, .50, 5), (.10, -1.35, .46, 4), (.95, .20, .34, 2),
                       (-1.15, .75, .40, 3), (-1.2, -.8, .46, 3), (1.25, .95, .34, 2)):
        lean = int(r.choice(5, p=(.44, .18, .13, .13, .12)))               # 一丛里多半是同一种草
        for _ in range(n):
            a, b = c[0] + u + r.normal(0, .17), c[2] + v + r.normal(0, .17)
            top = max((h for h in np.arange(0, 1.3, .06) if st.has(np.array((a, c[1] + h, b)))), default=0)
            name, turn, tall = weeds[lean if r.random() < .7 else (0, 0, 1, 2, 3)[int(r.integers(5))]]
            k = s * r.uniform(.6, 1.15)
            F.box(F._World(w), name, (a, c[1] + top + k * tall / 2 - .05, b), (k, k * tall, k), float(r.uniform(0, 90)), turn + float(r.normal(0, 8)), float(r.normal(0, 8)),
            anchor=(a, c[1] + top + .45, b))


def ring(w, c):
    """罗圈石：一圈条石歪歪斜斜，沉的沉、错的错；东北角塌出两块滚在一边，正南对着碑留个口"""
    r = rand("罗圈石", 2)

    def curb(p, yaw, L, pitch, roll):
        """一块条石：三件方料错几度叠着，棱角就磨圆了"""
        fr, st = F._World(w), ("andesite", "mossy_cobblestone", "andesite", "tuff", "stone")[int(r.integers(5))]
        a = tuple(p + (0, .75, 0))
        for k, (s, q) in enumerate((((L, .30, .28), 0), ((L * .93, .255, .322), 5), ((L * 1.05, .235, .225), -4))):
            F.box(fr, st, tuple(p + r.normal(0, .006, 3)), s, yaw + q * .6, pitch + q, roll + q * .5, anchor=a)
        if r.random() < .7:                                                # 上面、缝里的苔
            bloom.felt(w, *(p + (r.uniform(-.1, .1), .160, r.uniform(-.03, .03))), L * float(r.uniform(.5, .8)), r)
    for deg in (118, 147, 176, 205, 232, 258, 285, 342, 12, 38, 64):       # 从正东往正南数的角度：90 是正南（留口），300–330 是塌掉的东北角
        a = math.radians(deg)
        p = c + (1.55 * math.cos(a) + r.normal(0, .03), r.uniform(.03, .13), 1.88 * math.sin(a) + r.normal(0, .03))
        curb(p, math.degrees(math.atan2(1.88 * math.cos(a), 1.55 * math.sin(a))) + r.normal(0, 6), r.uniform(.45, .70), r.normal(0, 5), r.normal(0, 5))
    for u, v, h, yaw, pitch, roll in ((1.74, -1.66, .06, 60, 9, 24), (2.06, -1.04, .02, 12, -16, 6)):
        curb(c + (u, h, v), yaw, .56, pitch, roll)


def stele(w, p):
    """没字碑：圆首，碑身一整块，往后仰、往西歪；碑座半沉在土里，缝里生苔。两面都没有字"""
    fr, a = F._World(w), (p[0], p[1] + 1.0, p[2] + .6)
    M = F._rot(0, -4, 3.5)                                                 # 往后（北）仰四度，往西歪三度半
    at = lambda u, v, d=0.: tuple(p + (0, .16, 0) + M @ np.array((u, v, d)))

    def slab(st, u, v, wd, ht, dp, d=0., turn=0.):
        t = math.radians(turn)
        e = M @ np.array((math.cos(t), math.sin(t), 0))
        o = np.array(at(u, v, d))
        F.bar(w, o - e * wd / 2, o + e * wd / 2, ht, dp, st, up=M @ np.array((-math.sin(t), math.cos(t), 0)), anchor=a)
    rim = [(.3263 * math.cos(q), 1.055 + .3263 * math.sin(q)) for q in (math.pi * k / 16 for k in (1, 3, 5, 7))]      # 碑首是十六边形的上半个：从肩到顶的四个角
    slab("stone", 0, .27, .64, .54, .15)
    slab("stone", 0, (.54 + rim[0][1]) / 2, .64, rim[0][1] - .538, .151)   # 碑身一直做到肩上
    for i, ((u0, v0), (u, v)) in enumerate(pairwise(rim)):                 # 圆头一层层往上收，和碑身同一个面、接缝处不叠：一叠就有一道棱，侧着光看是一根黑线
        slab("stone_slab[type=top]", 0, v0, 2 * u, 2 * (v - v0) + .002, .151)
        t = math.atan2(v - v0, u0 - u)
        for s in (-1, 1):                                                  # 两头露着的三角由一条斜边填满，只低半毫米
            slab("stone", s * ((u0 + u) / 2 - .035 * math.sin(t)), (v0 + v) / 2 - .035 * math.cos(t), math.hypot(u0 - u, v - v0), .07, .150 - .001 * (i % 2), turn=-s * math.degrees(t))
    r = rand("碑苔")
    for u, v, s, side, long in ((-.17, .07, .30, 1, 1.5), (.19, .05, .22, 1, 1.6), (-.27, .25, .16, 1, 1.), (.17, 1.19, .17, 1, 1.2), (.08, .05, .36, -1, 1.8), (-.12, .42, .42, -1, 1.)):
        bloom.felt(w, *at(u, v, side * .078), s, r, M @ (0, 0, side), long)
    F.box(fr, "andesite", tuple(p + (0, .06, .02)), (.98, .24, .54), 2, 3, -3, anchor=a)
    for u, h, v, s in ((-.36, .205, .16, .26), (.30, .172, -.14, .32)):
        bloom.felt(w, *(p + (u, h, v)), s, r)


def root(w, c):
    """「守的箇梅根相見」：大梅树东面的一条老根伏地爬过来，压着圈石，分三股钻进封土"""
    def run(pts, t0, t1):
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            t = t0 + (t1 - t0) * i / max(len(pts) - 2, 1)
            m = [(u + v) / 2 for u, v in zip(a, b)]
            for k in (0, 45):                                              # 两件错开叠着，根才是圆的
                q = math.radians(k + 11 * i)
                F.bar(w, a, b, t * (.98 if k else 1), t * .72, BARK, up=(math.cos(q) * .3, math.cos(q), math.sin(q)), anchor=(m[0], m[1] + .32, m[2]), ext=.035)
    P = lambda *q: c + q
    run([P(-2.75, -.02, -.12), P(-2.25, .05, .02), P(-1.88, .13, -.16), P(-1.57, .30, -.28)], .27, .20)
    run([P(-1.57, .30, -.28), P(-1.28, .52, -.48), P(-.98, .74, -.52), P(-.76, .80, -.70)], .18, .11)                         # 中股：越过圈石，贴坡往上，扎进去
    run([P(-1.70, .20, -.24), P(-1.48, .36, .12), P(-1.24, .54, .48), P(-1.08, .52, .86), P(-.88, .40, 1.12)], .15, .07)      # 南股
    run([P(-1.95, .10, -.14), P(-1.64, .14, -.70), P(-1.44, .30, -1.08), P(-1.16, .38, -1.38)], .14, .07)                     # 北股


def offering(w, c):
    """寒食的旧痕：碑前半埋一只粗碗，坟头斜插一根细竿，褪了色的纸条只剩三四缕"""
    fr, b = F._World(w), c + (-.42, .02, 3.02)
    F.ring8(fr, tuple(b), .095, .022, .085, "brown_terracotta", alt={2: "terracotta", 5: "gray_terracotta"}, anchor=tuple(b + (0, .4, .2)))
    F.box(fr, "gray_terracotta", tuple(b + (0, .012, 0)), (.18, .02, .18), 20, anchor=tuple(b + (0, .4, .2)))
    F.box(fr, "coarse_dirt", tuple(b + (.01, .035, 0)), (.16, .035, .16), 50, 4, anchor=tuple(b + (0, .4, .2)))                      # 碗里积了土
    o, t = c + (.46, .92, .42), c + (.66, 2.02, .60)
    F.bar(w, o, t, .026, .026, "stripped_spruce_log[axis=x]", anchor=tuple(t))
    for st, u, wd, ht, *turn in (("pale_oak_planks", .99, .050, .34, 15, 0, 9), ("bone_block", .95, .045, .27, 62, 5, -14), ("pale_oak_planks", .90, .048, .21, 118, 0, 11),
                                 ("birch_planks", .97, .040, .15, 160, 5, -6)):
        q = o + (t - o) * u + F._rot(*turn) @ (wd / 2 + .008, -ht / 2, 0)      # 一条边贴着竿，从那里垂下来
        F.box(fr, st, tuple(q), (wd, ht, .006), *turn, anchor=tuple(t))


def plant(g):
    w, (x, z), y, r = g.w, g.site.c, g.site.stand, rand("坟草", 1)
    for a in range(-2, 3):                                                 # 坟脚一圈都是苔
        for b in range(-2, 5):
            if (a, b) not in ((-2, -2), (2, 4), (-2, 4), (-2, 3)):
                w.soil(x + a, y - 1, z + b, "moss_block")
    worn = [("coarse_dirt", -.22, .02, 17), ("coarse_dirt", .30, .10, -14)]
    for k in range(11):
        a = 2 * math.pi * (k + r.uniform(-.2, .2)) / 11
        worn.append(("moss_block", (.5 + r.uniform(.46, .66)) * math.cos(a), (.5 + r.uniform(.26, .42)) * math.sin(a), -math.degrees(a) + float(r.uniform(-14, 14))))
    for i, (s, u, v, yaw) in enumerate(worn):                              # 碑前踩秃的一小片：土铺底，四边叫苔压回来，露出歪歪的一块。都是整格大的薄片，粗细才跟旁边的地面一样
        F.box(F._World(w), s, (x + .42 + u, y + .006 + .0011 * i, z + 4.14 + v), (1., .02, 1.), yaw, anchor=(x + .42, y + .5, z + 4.2))
    for a, b in ((2, -2), (1, -3), (-1, -3), (2, 2)):                      # 坟后草深，坟前稀
        w.tall(x + a, y, z + b, "tall_grass")
    for a, b in ((0, -3), (2, -1), (2, 1), (-2, -3)):
        w.set(x + a, y, z + b, "fern" if r.random() < .4 else "short_grass")
    for a, b in ((-1, 3), (2, 3), (2, 0)):
        w.set(x + a, y, z + b, "azure_bluet")
    w.keep_clear(x - 4, y, z + 2, x + 2, y + 2, z + 4)                     # 碑前留得出站的地方，路过的人也一眼看得见碑
    w.keep_clear(x - 1, y, z + 5, x + 1, y + 2, z + 5)


STOP = (.1, 0, 5.9, 172, 2)                                 # 导览站在碑前
VIEWS = [
    (100.6, -58.4, 17.4, 172, 2, 72),                  # 碑前
    (100.4, -58.4, 16.8, 150, -6, 85),                 # 梅、坟、石洞在一处
    (101.5, -58.4, 5.2, 55, -4, 85),                   # 坟后，草最深
]
