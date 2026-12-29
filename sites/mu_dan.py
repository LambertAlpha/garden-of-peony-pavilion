"""牡丹亭：「牡丹亭畔，芍藥闌邊，共成雲雨之歡」。

1617 年刻本《尋夢》插图里的样子：单檐方亭，方座宝顶，矮台，四面只有一圈低栏板。
亭子立在山坡削出的台地上，比平地高三格；亭前两级牡丹台夹着踏步。
"""

import math

from config import site_plan as P
from core import noise
from core import states as S
from core.mount import DEAR
from core.rand import rng as rand
from kit import bloom as B
from kit import fine as F
from kit import path as K
from kit import plant as G
from kit import rock
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

TILES = R.Tiles(wear=.35, moss=.16)                      # 「池亭儼然」（尋夢）：骨架没塌，瓦旧了、返了苔
SOIL = "soul_soil"                                       # 花台里头的实块
POSTS = [(a, b) for a in (-4, 4) for b in (-4, -2, 2, 4)] + [(a, b) for a in (-2, 2) for b in (-4, 4)]


def build(g):
    w, fr = g.w, g.frame()
    w.dear.update({g.site.name: DEAR, g.site.name + "·花木": DEAR / 2})
    # 台基与踏步：南面正对湖，东面下到芍药阑，西面接爬山廊，北面通后山
    T.base(fr, -5, 5, -5, 5, steps=[("south", -1, 1), ("east", -1, 1)])
    for k in (1, 2):                                                        # 南面底下两级接着台基的那一级，一口气下到平地
        fr.box(-1, -k, 6 + k, 1, -k, 6 + k, "andesite_stairs[facing=north]")
    x, _, z = fr.xyz(0, 0, 0)
    K.pave(w, K.rect(x - 4, z - 4, x + 4, z + 4), fr.xyz(0, 0, 0)[1], "square")
    # 柱枋
    T.posts(fr, POSTS, 1, 5)
    T.beams(fr, 4, 4, 6)
    heads(fr)
    for d, line in (("south", 4), ("north", -4), ("east", 4), ("west", -4)):    # 卍字低栏：只在柱与柱的窄间，正间敞着。刻本里亭边是一圈低栏，望柱头雕莲蕾
        for a in (-3, 3):
            T.wan_rail(fr, line, a, a, d, 1, T.RED)
    T.seat(fr, -4, -1, 1, "north", 1, T.RED, back=False)                    # 北面正间一条坐槛，坐着看山
    sh = R.pavilion(fr, 6, 7, code="SFSFTT", tiles=TILES, corner="nen", top="square")
    sh.frame((-3.5, 4.5, -3.5, 4.5))                                        # 彻上露明：抬头是椽子望砖，一层层收到正中的垂莲
    slipped(fr, sh)
    y = sh.cage(2.4)
    H.lamp4(fr, 0, 6, 0, lit=False)
    F.box(fr, "dark_oak_planks", (.5, (y + 6.9) / 2, .5), (.03, y - 6.9, .03))
    T.plaque(fr, "牡丹亭", .5, 5.74, 4.62, scale=2.6)
    n0 = len(w.displays)
    T.couplet(fr, "牡丹亭畔", "芍藥闌邊", 2, 4.73, 2.5, scale=1.45)         # 集原句：「牡丹亭畔，芍藥闌邊」（驚夢）
    F.whole([d for d in w.displays[n0:] if d.get("one", 0) > 0], 48)        # 隔湖望亭的封面离这里三十九格，视角收得窄，字还认得出：细笔也要齐（kit/letters.py 平常只管到三十六格）
    fr.keep_clear(-1, 1, 5, 1, 3, 6)
    fr.keep_clear(-1, 0, 7, 1, 3, 8)
    fr.keep_clear(5, 1, -1, 7, 3, 1)
    begonia(fr)
    furnish(fr)
    # 台地收边：两级牡丹台用条石，东胁那一溜白牡丹也是，其余两面理湖石。石缝和沿口里露的是里头的实块，用和园土一样的深色料：一条条石料分得清，沿里头就是土
    g.beds = H.terrace(w, [c for c in P.rect(x - 6, z + 6, x + 6, z + 9) if abs(c[0] - x) > 1 and not (c[0] > x + 4 and c[1] > z + 7)], g.ground, P.GRASS,
                       stone=((SOIL, 1),), seed=1)
    flank(w, x + 6, z + 2, z + 5)
    for a, b, rx, ry, rz in ((-7, 9, .62, .75, 1.25), (-7, 3, 1.0, 1.6, 1.4), (7, -5, .9, 1.4, 1.2)):
        gy = g.ground(x + a, z + b)
        rock.boulder(w, x + a, (gy if gy is not None else P.GRASS) + 1, z + b, rx, ry, rz, seed=x + a)


def flank(w, x, z0, z1):
    """东胁种白牡丹的一溜土，比台地低一级，南头接着低一级的花台：贴夹道砌一米高的条石，里头台地的土坎也砌上，一直到亭子的台基底下。
    两座石台之间是一条走得过去的夹道，背阴，石脚多苔"""
    y, damp = P.GRASS, noise.point(("花台苔", 1), 3.0)                        # 和花台的苔是同一片
    for z in range(z0, z1 + 1):
        w.set(x, y + 1, z, SOIL)
    for at, foot in ((x + 1, y + 1), (x, y + 2)):
        W.revet(w, lambda u, h, o, at=at: (at + o, h, u), z0, z1 + 1, foot, foot + 1, rand("东胁花台", at), wet=lambda u: damp(x, u) - .12)


def slipped(fr, sh):
    """东北角从檐口往上滑掉了六垄盖瓦，长长短短；底瓦还在，剩着一摊摊苫背的泥，长了苔和草；椽子望砖都好好的，屋里不漏天光。碎瓦落在檐下的草里"""
    w, r = fr.w, rand("碎瓦")
    sh.slipped = {(1, sh.z0): 1.7, (2, sh.z0): 2.7}                         # 北坡近东角
    for _ in range(11):
        x, z = 2.6 + r.normal(0, .8), -7.0 + r.normal(0, .35)
        c = fr.pt(x, 0, z)
        gy = w.o[1]
        for y in range(int(c[1]) + 2, int(c[1]) - 4, -1):
            if not w.is_air(int(c[0] // 1), y, int(c[2] // 1)):
                gy = y
                break
        s = r.uniform(.10, .22)
        turn = float(r.uniform(0, 180)), float(r.normal(0, 9)), float(r.normal(0, 9))
        F.box(F._World(w), "deepslate_tiles", (c[0], gy + 1.02, c[2]), (s, .025, s * r.uniform(.5, .9)), *turn, anchor=(c[0], gy + 1.4, c[2]))


def heads(fr):
    """柱头：每根檐柱挑出一个云头梁头；四角各一根搭角梁，连着相邻两面的柱，由戗就落在它上面"""
    log = "stripped_dark_oak_wood[axis=x]"
    for a, b in POSTS:
        for dx, dz in ((1, 0), (0, 1)):
            s = (a > 0) - (a < 0) if dx else (b > 0) - (b < 0)
            if abs(a if dx else b) == 4:
                p = lambda o, y: fr.pt(a + .5 + dx * s * o, y, b + .5 + dz * s * o)
                F.bar(fr.w, p(.1, 6.48), p(.58, 6.48), .22, .16, log, anchor=p(.7, 6.1))
                F.bar(fr.w, p(.55, 6.51), p(.70, 6.51), .13, .13, log, anchor=p(.7, 6.1))
    for s in (-1, 1):
        for t in (-1, 1):
            p, q = (.5 + s * 4, 6.62, .5 + t * 2), (.5 + s * 2, 6.62, .5 + t * 4)
            F.bar(fr.w, fr.pt(*p), fr.pt(*q), .34, .22, log, anchor=fr.pt(.5 + s * 2.6, 6.2, .5 + t * 2.6))


def begonia(fr):
    """亭心三格见方铺海棠纹：望砖侧立勾出一朵朵海棠，里头填卵石，外圈一道砖线；四周仍是方砖"""
    at, y = (.5, 1.5, .5), 1.0
    for k, (s, h, st) in enumerate(((3.0, .008, "polished_deepslate"), (2.88, .013, "light_gray_concrete_powder"))):
        F.box(fr, st, (.5, y + h / 2, .5), (s, h, s), anchor=at)
    n, p = 4, .72
    for i in range(n):
        for j in range(n):
            cx, cz = .5 + (i - (n - 1) / 2) * p, .5 + (j - (n - 1) / 2) * p
            c = F.flower(cx, cz, .31, 1.0, 3)
            for a, b in zip(c, c[1:] + c[:1]):
                F.bar(fr.w, fr.pt(a[0], y + .012, a[1]), fr.pt(b[0], y + .012, b[1]), .014, .026, "polished_deepslate", anchor=fr.pt(*at), ext=.006)
            F.box(fr, ("light_gray_terracotta", "tuff")[(i + j) % 2], (cx, y + .010, cz), (.17, .012, .17), 45, anchor=at)
            if i < n - 1 and j < n - 1:                                     # 四朵之间的空当，嵌一小方砖
                F.box(fr, "polished_deepslate", (cx + p / 2, y + .010, cz + p / 2), (.10, .012, .10), 45, anchor=at)


def furnish(fr):
    """偏在西北角的一张旧漆方桌、两只鼓凳：《長物志》说亭榭里的几榻要「舊漆方面粗足，古樸自然」。坐槛上搁着半枝折柳：
    「恰好花園內，折取垂柳半枝」（驚夢）"""
    w = fr.w
    H.table(fr, -3, -3, w=1.02, d=1.02, h=.82, wood="spruce_planks")
    for x, z in ((-1.45, -2.55), (-2.45, -1.40)):
        a = (x, 1.9, z)
        for y0, y1, d in ((.0, .05, .34), (.05, .14, .37), (.14, .33, .41), (.33, .42, .37), (.42, .47, .36)):
            F.prism8(fr, "spruce_planks" if y0 in (.0, .42) else "stripped_spruce_wood", (x, 1 + (y0 + y1) / 2, z), d, y1 - y0, anchor=a)
    r = rand("折柳")
    p, yaw = (-.05, 1.515, -3.62), 172.                                     # 柳枝：横搁在北面坐槛上，梢头搭下来
    for i in range(7):
        q = (p[0] + .15 * math.cos(math.radians(yaw)), p[1] + (.004 if i < 5 else -.06 * (i - 4)), p[2] + .15 * math.sin(math.radians(yaw)))
        F.bar(w, fr.pt(*p), fr.pt(*q), .016 - .0015 * i, .016 - .0015 * i, "spruce_wood[axis=x]" if i < 3 else "green_terracotta", anchor=fr.pt(p[0], 2.0, p[2] + .3))
        for s in (1, -1):
            a, b = fr.pt(*p), fr.pt(*(o + d for o, d in zip(p, B.ray(yaw + s * r.uniform(18, 46), r.uniform(-7, 6)))))
            u, tip = [n - m for m, n in zip(a, b)], fr.pt(p[0], 2.0, p[2] + .3)
            F.blade(w, a, u, (0, 1, 0), r.uniform(.09, .13), .017, B.LEAVES[int(r.integers(0, 2))], t=.004, anchor=tip)
        p, yaw = q, yaw + r.normal(3, 7)


MOSSED = {"stone_brick_stairs": "mossy_stone_brick_stairs", "andesite_stairs": "mossy_cobblestone_stairs", "stone_bricks": "mossy_stone_bricks", "andesite": "mossy_cobblestone"}


def forsaken(g):
    """「牡丹亭，芍藥闌，怎生這般悽涼冷落，杳無人跡」（尋夢）：台沿、踏步返苔，砖缝里长草，前台滑脱了一块踏步石，躺在草里"""
    w, fr, gy, (cx, cz) = g.w, g.frame(), g.ground, g.site.c
    r, wet = rand("亭荒"), noise.point(("亭苔", 2), 2.6)
    deck = [(a, b) for a in range(-5, 6) for b in range(-5, 6) if max(abs(a), abs(b)) == 5]
    G.moss(w, [fr.xyz(a, 0, b)[::2] for a, b in deck], lambda x, z: fr.y, seed=4, amount=.45)
    for a, b in deck:                                                       # 阶沿石上的苔：一片一片，朝北、朝西多
        q = wet(a, b) - .10 * (b == -5) - .06 * (a == -5)
        for _ in range(2 if q < .45 else 0):
            x, z = a + r.uniform(.1, .9), b + r.uniform(.1, .9)
            B.felt(w, *fr.pt(x, 1.012, z), r.uniform(.28, .55), r)
        if q < .52 and not (abs(a) <= 1 or abs(b) <= 1) and r.random() < .75:
            x, z = (v + .5 + .42 * ((v == 5) - (v == -5)) + r.normal(0, .06) for v in (a, b))
            B.sedge(w, *fr.pt(x, 1.0, z), r, h=r.uniform(.16, .30))
    for x, z in [(cx + a, cz + b) for b in range(6, 13) for a in (-1, 1)] + [(cx + a, cz + b) for a in (6, 7, 8) for b in (-1, 1)]:      # 踏步两侧：苔往里长
        y = gy(x, z)
        if y is None:
            continue
        s = w.get(x, y, z)
        old = s.split("[")[0]
        new = MOSSED.get(old)
        if new and wet(x, z) < .60:
            w.repaint(x, y, z, new + s[len(old):])
    for x, z in P.rect(cx - 6, cz + 10, cx + 7, cz + 16):                   # 亭前铺地：草从石缝里长，靠边多，当中有人走过的地方少
        y = gy(x, z)
        if y is None or w.name(x, y, z) in G.SOILS or not S.is_full(w.get(x, y, z)) or not w.is_air(x, y + 1, z):
            continue
        q = wet(x, z) + (.22 if abs(x - cx) <= 1 else 0)
        for i in range(3 if q < .36 else 2 if q < .5 else 1 if q < .66 else 0):
            t = r.random()
            a, b = (x + round(r.random()), z + t) if i % 2 else (x + t, z + round(r.random()))
            B.sedge(w, a, y + 1, b, r, h=r.uniform(.10, .26) * (1.2 - q))
    dead = []                                                               # 没人扫的枯叶：聚在栏脚、柱根、踏步的阴角里
    for a, b in ((-3.6, -3.6), (4.6, -3.6), (-3.6, 4.6), (4.6, 4.6), (-3.7, .5), (3.2, -3.7), (-2.6, 4.6)):
        dead += [fr.pt(min(4.9, max(-3.9, a + r.normal(0, .5))), 1.0, min(4.9, max(-3.9, b + r.normal(0, .5)))) for _ in range(9)]
    B.litter(w, dead, r, B.DEAD, (.08, .15), .5)
    x, z = cx - 1.9, cz + 10.55                                             # 滑脱的踏步石
    F.box(F._World(w), "andesite", (x, -59.90, z), (.95, .28, .45), 9, 0, 6, anchor=(x, -59.4, z))
    B.felt(w, x - .1, -59.745, z, .34, r)
    for a, b, h in ((-2.5, 10.9, .34), (-1.3, 10.2, .28), (-1.7, 11.0, .22), (-2.4, 10.1, .30)):
        B.sedge(w, cx + a, -60, cz + b, r, h=h)


# 牡丹二十一株，分三层花台：前台一色粉，二台一色紫，亭子两胁一色白——「參差數級，以次列種」，又「忌二種並列」（《長物志》卷二）
#         (x, z, 高, 冠半径, 枝头, 早开, 半开)，x、z 从亭心量起
PEONY = {
    "粉": [(-4.55, 8.55, 1.05, .62, 8, 0, 0), (-3.35, 8.70, .92, .56, 7, 1, 0), (-2.15, 8.50, 1.15, .64, 9, 0, 1), (2.75, 8.60, 1.10, .62, 8, 1, 0),
           (3.95, 8.55, .95, .58, 7, 0, 1), (5.20, 6.45, 1.00, .58, 7, 0, 0)],
    "紫": [(-4.65, 6.55, 1.20, .66, 9, 0, 0), (-3.40, 6.40, 1.00, .58, 7, 0, 1), (-2.20, 6.60, 1.25, .66, 9, 1, 0), (2.80, 6.50, 1.15, .64, 8, 0, 0),
           (4.00, 6.65, 1.30, .68, 9, 1, 0)],
    "白": [(-5.60, -4.50, 1.10, .60, 8, 0, 0), (-5.50, -3.35, .95, .54, 7, 0, 0), (-5.60, -2.20, 1.15, .60, 8, 0, 0), (-5.55, 3.40, 1.05, .58, 7, 0, 0),
           (-5.60, 4.70, 1.20, .62, 8, 1, 0), (6.55, -4.60, 1.00, .56, 7, 0, 0), (6.60, -3.40, 1.15, .60, 8, 0, 0), (6.55, -2.25, .95, .54, 7, 0, 1),
           (6.36, 3.50, 1.10, .60, 8, 0, 0), (6.34, 4.75, 1.00, .56, 7, 0, 0)],
}


def plant(g):
    """「是花都放了，那牡丹還早」（驚夢）：二十一株、一百六十多个枝头，早开的五朵、半开的四朵，其余都还是苞"""
    w, gy, (cx, cz) = g.w, g.ground, g.site.c
    for tone, beds in PEONY.items():
        for i, (dx, dz, h, wide, heads, a, b) in enumerate(beds):
            if G.FULL:                                                      # 盛花版：谷雨前后，开了七八成
                a, b = heads - 3, 2
            x, z = cx + dx, cz + dz
            B.moutan(w, x, gy(math.floor(x), math.floor(z)) + 1, z, h, wide, heads, a, b, tone, seed=i, face=90 if dz > 6 else 180 if dx < 0 else 0)
    r = rand("牡丹台草")
    for x, z in g.beds + [(cx + a, cz + b) for a in (-6, 6) for b in (-5, -4, -3, 3, 4, 5)]:      # 台上除了牡丹，只有没人拔的细草
        y = gy(x, z) + 1
        w.keep_clear(x, y, z, x, y + 1, z)
        for _ in range(int(r.integers(1, 4))):
            a, b, h = x + r.uniform(.05, .95), z + r.uniform(.05, .95), r.uniform(.14, .32)
            (B.withered if r.random() < .25 else B.sedge)(w, a, y, b, r, h=h)
    a0, b0, a1, b1 = P.BY_KEY["shao_yao"].rect
    slope = lambda x, z: None if a0 <= x <= a1 and b0 <= z <= b1 else gy(x, z)      # 坡上的杜鹃不许蔓到芍药阑里去
    g.perch += G.azaleas(w, [(cx + a, cz + b) for a in range(-9, 10) for b in range(-11, -5)], slope, seed=5, per=2.2, gap=4)
    B.snowball(w, cx - 7.6, gy(cx - 8, cz + 6) + 1, cz + 6.3, seed=1)
    G.edging(w, [(cx + a, cz - 6) for a in range(-6, 7)] + [(cx - 7, cz + b) for b in range(2, 7)], gy, density=.55)
    forsaken(g)


STOP = (6, -3, 19, 162, -8)                                 # 导览站在路口：亭、花台、秋千同时入画
VIEWS = [
    (54, -57.4, 59, 186, 0, 50, "dusk"),              # 隔湖
    (59.5, -58.4, 33, 180, -8, 75),                    # 正面
    (71, -58.4, 29, 150, -6, 75),                      # 秋千架下
    (59.5, -55.4, 17, 180, -14, 80),                   # 亭内看山
]
