"""断井颓垣：「原來姹紫嫣紅開遍，似這般都付與斷井頹垣」（《驚夢》）。

一座老院子剩下的一角：西墙塌了大半，南墙只剩墙根，井栏倒了两片，井水还在。墙塌处长出一树垂丝海棠，
四周的花却开得最盛——姹紫是丁香、二月蓝，嫣红是杜鹃、蔷薇、丽春；井边三株牡丹还没开。花越盛，墙越颓。
墙照 1617 年刻本里的院墙下毛石、中粉壁、上瓦三段，断口露青砖；井照《長物志·鑿井》放在树下、旁有顽石。
是没人照管塌的，不是火烧的，所以没有焦黑。站在荼蘼架西口正好望见。
"""

import math

from core import noise
from core.rand import pick
from core.rand import rng as rand
from core.world import SOFT
from kit import bloom as B
from kit import fine as F
from kit import path as K
from kit import plant as G
from kit import stone as S
from kit import things as H
from kit import wall as W

FEET = -60
# 下面几张表都从这一处的中心量起
TREE = (-2, 2)                                          # 海棠长在墙的豁口里
# 老院子残存的铺地，从架口断断续续铺到井边。底下的方块只用一种苔，一行一个 z，x 从 -1 起；看得见的石板是薄片，见 flags
FLOOR = {-2: "    #", -1: "#   ##", 0: "    ###", 1: "########", 2: "#######", 3: "  #"}
PAVED = {(i - 1, z) for z, row in FLOOR.items() for i, c in enumerate(row) if c == "#"}
WALK = K.Trace([(6.7, 1.2), (3.9, 1.0), (2.2, .5), (1.1, .8), (-1.1, 1.1)])     # 人走进来、绕着井看的一道：石板留得最多
FLAG = (("stone", 5), ("andesite", 4), ("tuff", 2))
ROOTS = (("子", 2.42, 4.50, 82, .95), ("砾", 2.98, 4.20, 20, 1.15), ("子二", -1.52, 1.42, 25, .85), ("砾", -1.02, 1.86, 60, 1.05),
         ("子", -1.48, -4.50, 8, .90), ("子", -1.42, 3.52, 65, .78))            # 墙根断在土里，留几块半埋的石头：哪一种，在哪里，转多少，多大
LITTER = [(3, 0), (1, 1), (4, 1), (0, 2), (1, 2), (2, 2), (4, 2), (1, 3)]                       # 落花积在这几格
OPEN = [(x, z) for x in range(2, 6) for z in range(-2, 3)] + [(x, z) for x in range(-1, 3) for z in range(4)]
OPEN += [(2, -3), (3, -3), (4, -4)]                                       # 从架口望井和顽石，中间不许长高草


def build(g):
    w, fr, (x, z) = g.w, g.frame(facing="south"), g.site.c
    H.well(g.frame(dx=1, dz=-1, facing="south"))
    west = W.run(w, x - 2, z - 4, x - 2, z + 1, FEET, top=8, wear=.5, seed=5, broken={0: 2, 3: 3, 4: 2, 5: 0})
    south = W.run(w, x - 2, z + 4, x + 2, z + 4, FEET, top=6, wear=.5, seed=7, broken={0: 2, 1: 3, 2: 2, 3: 1, 4: 0})
    # 当中两格还顶着瓦，两头缓缓塌下去，墙头只剩碎砖
    for wall in (west, south):
        W.crumble(w, wall)
        W.age(w, wall, ("east", "west") if wall is west else ("north", "south"))
        W.butts(w, wall)
    for k, (kind, a, b, yaw, size) in enumerate(ROOTS):
        S.lay(w, kind, x + a, FEET - .10, z + b, yaw, size, seed=k + 3, moss=.5)
    debris(fr)
    stone(w, x + 3, z - 4)
    for a, b in PAVED:
        fr.set(a, 0, b, "moss_block")
    flags(w, x, z)
    with w.part(g.site.name + "·花木", SOFT):            # 小径上留几格给落花
        for a, b in LITTER:
            fr.keep_clear(a, 1, b, a, 1, b)


def flags(w, x, z):
    """没人管的石板地：一排一排错着缝，离人走的那一道越远缺得越多；有的裂成两半，有的一头翘起来，靠海棠根的翘得最高。缺了石板的坑里是湿土，苔从缝里漫出来，漫到石板上"""
    r, mottle, fr, y = rand("断井石板"), noise.point("断井的苔", 1.7), F._World(w), FEET
    at, holes, slabs = -2.4, [], []
    while at < 3.1:
        deep = float(r.uniform(.42, .60))
        a, b = -1.0 + float(r.uniform(-.1, .5)), at + deep / 2
        while a < 7.1:
            wide = float(r.uniform(.56, 1.12))
            c, d = a + wide / 2, WALK.off(a + wide / 2, b)
            a += wide
            rim, by = math.hypot(max(abs(c - 1.5) - wide / 2, 0), max(abs(b + .5) - deep / 2, 0)), max(abs(c - 1.5), abs(b + .5))
            if rim < .84 or d > 2.6 and by > 1.5 or c < -.7 or b > 2.75 and abs(c - 1.4) > 1:       # 让开井栏、墙根和花
                continue
            if by > 1.5 and r.random() > 1.02 - .30 * d - .5 * max(0, mottle(c, b) - .45):          # 井台上的压得实，都在
                holes.append((c, b, wide, deep, d))
                continue
            slabs.append((c, b, wide, deep, d))
        at += deep
    for c, b, wide, deep, d in slabs:
        root = max(0, 1 - math.hypot(c + 1.5, b - 2.2) / 2.4)
        tip, st = (r.normal(0, .9 + 3.2 * root), r.normal(0, .7 + 2.4 * root)), pick(r, FLAG)
        yaw, top, wd, dp = float(r.normal(0, .9 + .8 * d)), .030 + .014 * float(r.random()) + .035 * root, wide - float(r.uniform(.03, .06)), deep - float(r.uniform(.03, .06))

        def put(u, wd, yaw, tip, top, c=c, b=b, dp=dp, st=st):
            q = math.radians(yaw)
            F.box(fr, st, (x + c + u * math.cos(q), y + top - .035, z + b - u * math.sin(q)), (wd, .07, dp), yaw, *tip, anchor=(x + c, y + .4, z + b))
        if r.random() < .26 and wide > .7:                                  # 裂成两半，各歪各的
            k = float(r.uniform(.35, .65))
            put(-(1 - k) * wd / 2 - .008, k * wd - .012, yaw + float(r.normal(0, 1.6)), tip, top)
            put(k * wd / 2 + .008, (1 - k) * wd - .012, yaw + float(r.normal(0, 1.6)), (tip[0] + float(r.normal(0, 1.4)), tip[1] - float(r.uniform(.6, 2.2))), top - .006)
        else:
            put(0, wd, yaw, tip, top)
        wet = min(1, .35 + .30 * d + .8 * max(0, mottle(c, b) - .4))
        for u, m, ln in (((1, 0, 0), (c - wide / 2, b + deep / 2), wide), ((0, 0, 1), (c + wide / 2, b - deep / 2), deep)):
            if r.random() < wet:                                            # 苔从缝里往石面上爬
                K.creep(w, (x + m[0], y + top - .002, z + m[1]), u, (0, 1, 0), ln, .07 + .10 * wet, r)
        if r.random() < .42 * wet:                                          # 又从一角漫上来一摊
            B.felt(w, x + c + wide * .42 * float(r.choice((-1, 1))), y + top + .001, z + b + deep * .40 * float(r.choice((-1, 1))), float(r.uniform(.20, .40)), r)
    for k, (c, b, wide, deep, d) in enumerate(sorted(holes, key=lambda q: q[4])):
        if k in (0, 3):                                                     # 人走的一道上缺的两块，坑里还是湿土
            H.bare(w, x + c, y + .004, z + b, wide * .46, deep * .52, r)
        elif r.random() < .75:
            B.felt(w, x + c, y + .008, z + b, float(r.uniform(.34, .62)), r)
        if r.random() < .30 and (math.floor(c), math.floor(b)) not in LITTER:
            B.sedge(w, x + c + float(r.uniform(-.2, .2)), y, z + b + float(r.uniform(-.15, .15)), r, float(r.uniform(.12, .22)))


def stone(w, x, z):
    """井旁一块顽石：不是立着供人看的峰，是一块两头高、中间塌下去的湖石，半截埋在土里，旁边崩下来一小块；和园里别处的点石是同一种石、同一样手艺，石脚漫着苔"""
    for kind, a, b, c, yaw, size in (("鞍", .62, 0, .55, 24, .60), ("子二", 1.62, -.05, .92, 110, (.76, .68, .80))):
        S.lay(w, kind, x + a, FEET + b, z + c, yaw, size, seed=x + z, moss=.45, core=kind == "鞍")
    r = rand("顽石苔")
    for a, b, s in ((-.25, .95, .5), (.55, 1.05, .6), (1.30, 1.32, .45), (1.45, .30, .5), (-.35, .30, .45)):
        B.felt(w, x + a, FEET + .008, z + b, s, r)


def debris(fr):
    """碎砖落瓦散在墙脚，越近越密；墙皮扑倒在地，摔成大小三块，粉面朝天、断边露砖"""
    r = rand("断井碎砖")
    B = lambda st, c, s, *q: F.box(fr, st, c, s, *q, anchor=(c[0], c[1] + 1.2, c[2]))
    for c, wd, dp, yaw, pitch, roll in (((-.3, 1.20, 3.25), 1.15, .72, 12, -13, 7), ((.75, 1.10, 2.75), .62, .5, -34, 6, -8), ((-.45, 1.07, 2.25), .42, .36, 58, -5, 6)):
        for dy, kw, kd in ((0, 1, .78), (23, .74, 1)):       # 两层错开几度，断边才参差
            up = F._rot(yaw + dy, pitch, roll) @ (0, .135, 0)
            B("stone_bricks", c, (wd * kw, .24, dp * kd), yaw + dy, pitch, roll)
            B("smooth_quartz", tuple(p + q for p, q in zip(c, up)), (wd * kw * .93, .05, dp * kd * .9), yaw + dy, pitch, roll)
    for _ in range(26):
        z, side = r.uniform(-1.6, 3.8), 1 if r.random() < .75 else -1
        x = -1.5 + side * (.75 + abs(r.normal(0, .55)))
        if r.random() < .55:
            B(("stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks")[int(r.integers(3))], (x, 1.08, z), (.42, .17, .22), float(r.uniform(0, 180)), 0, float(r.normal(0, 12)))
        else:
            B("deepslate_tiles", (x, 1.05, z), (.38, .06, .34), float(r.uniform(0, 180)), 0, float(r.normal(0, 14)))
    B("stone_bricks", (-1.5 + r.normal(0, .15), 1.59, -4.55), (.44, .18, .24), float(r.uniform(-40, 40)))
    for i in range(20):                                  # 井台与残砖上也落了几瓣
        x, z = (2.2 + r.normal(0, 1.1), .6 + r.normal(0, .55)) if i < 12 else (-.1 + r.uniform(0, 1.0), -.5 + r.uniform(-1.2, 1.2))
        t = r.uniform(.07, .12)
        B("cherry_planks" if r.random() < .6 else "pink_wool", (x, 1.01, z), (t, .012, t * .75), float(r.uniform(0, 180)))


def crab(w, r, x, z):
    """墙的豁口里长出来的一树垂丝海棠：丛生三本，斜着出来，越往上越细，花沿着小枝一簇一簇吊下来（kit/plant.py 的 drape）；
    中间立几格屏障，免得人穿过去"""
    w.box(x, FEET, z, x, FEET + 3, z, "barrier")
    w.set(x, FEET + 1, z + 1, "barrier")                                    # 往墙根斜出去的那一本，齐胸高，也要绊得住人
    c = (x + .5, FEET, z + .5)

    def limb(t0, t1, *pts):
        return G.stem(w, [tuple(p + q for p, q in zip(c, v)) for v in pts], t0, t1, "acacia_wood", core=False)
    limbs = [limb(.36, .11, (0, -.1, 0), (.03, 2.0, -.02), (.0, 3.6, .0), (.15, 4.7, -.1), (.1, 6.0, .1)),
             limb(.26, .09, (.05, 1.9, 0), (1.0, 3.1, -.3), (1.9, 4.4, -.7), (2.4, 5.6, -1.0)),
             limb(.24, .09, (0, 2.3, 0), (-.7, 3.4, -.9), (-1.1, 4.5, -1.7), (-1.2, 5.6, -2.2)),
             limb(.27, .10, (-.18, -.1, .2), (-.5, 1.5, .8), (-1.1, 3.2, 1.5), (-1.3, 4.5, 2.0), (-1.2, 5.6, 2.3)),
             limb(.20, .08, (-.6, 1.8, .9), (.4, 3.2, 1.6), (1.1, 4.5, 2.0), (1.3, 5.6, 2.2))]
    G.drape(w, r, limbs, 2.8, "acacia_wood")


def plant(g):
    w, gy, (x, z) = g.w, g.ground, g.site.c
    r, clear = rand("断井花"), {(x + a, z + b) for a, b in OPEN}
    crab(w, r, x + TREE[0], z + TREE[1])
    for a, b, side, top in ((-2, -1, "east", -58), (-2, -3, "west", -58), (-2, -2, "west", -58), (-1, 4, "north", -59)):      # 断口上搭着几缕藤
        G.creeper(w, [(x + a, z + b)], lambda *_: top, side, seed=z + b, p=1, lo=2, hi=3)
    for a, b in ((-1, -4), (-1, -3), (0, -4)):           # 姹紫：贴着白墙
        w.tall(x + a, FEET, z + b, "lilac")
    bare = lambda a, b: w.name(a, FEET - 1, b) in G.SOILS and w.is_air(a, FEET, b) and (a - x, b - z) not in PAVED
    for a, b, s in ((.8, -3.1, 1.0), (-.7, -4.8, .8), (-3.1, -2.4, .9)):
        B.patch(w, x + a, z + b, s, "二月蓝", gy, lambda *c: bare(*c) and c not in clear, seed=2, dense=1.2)
    for a, b in ((4, -3), (5, -5), (-3, 4), (3, 4), (-3, 0)):             # 嫣红
        w.tall(x + a, FEET, z + b, "rose_bush")
    for a, b in ((5, -4), (5, -3), (4, 4), (-3, -1), (3, 5)):
        w.set(x + a, FEET, z + b, "flowering_azalea")
    for a, b, s in ((4.6, -1.6, .9), (4.2, 3.7, 1.1)):
        B.patch(w, x + a, z + b, s, "丽春", gy, bare, seed=2, dense=1.1)
    for i, (a, b, h, R, heads) in enumerate(((1.3, 3.45, 1.05, .60, 8), (-.55, 3.3, .95, .55, 7), (.4, 5.5, 1.15, .62, 8))):
        B.moutan(w, x + a, FEET, z + b, h, R, heads, 0, int(i == 2), "紫", seed=40 + i, face=0)
    for a, b in LITTER:                                  # 落红
        w.set(x + a, FEET, z + b, f"pink_petals[facing={('north', 'east', 'south', 'west')[int(r.integers(4))]},flower_amount={int(r.integers(2, 5))}]")
    G.petals(w, x + TREE[0], z + TREE[1], gy, n=110, wind=(2, -.6), seed=1, sig=(2.8, 2.2))
    G.edging(w, [(a, b) for a in range(x - 3, x + 5) for b in range(z - 5, z + 6) if (a, b) not in clear], gy, density=.4, seed=5)
    for a, b in clear:
        w.keep_clear(a, FEET, b, a, FEET + 1, b)


STOP = (7.1, 0, 1.1, 92, -4)                                # 导览站在荼蘼架西口：井栏、塌墙都在眼前
VIEWS = [
    (23.6, -58.38, 66.6, 92, -4, 80),                  # 荼蘼架西口望过来
    (19.6, -58.38, 67.6, 135, 2, 80),                  # 井边
    (17.5, -58.38, 57.5, 10, -2, 80),                  # 从北面回看残墙
    (11.2, -58.38, 60.5, 300, 0, 80),                  # 墙背后
]
