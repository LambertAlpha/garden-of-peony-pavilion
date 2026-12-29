"""大梅树：「呀，無人之處，忽然大梅樹一株，梅子磊磊可愛」「偏則他暗香清遠，傘兒般蓋的周全」「這梅樹依依可人」（《尋夢》）。

时在三月，花早落尽，枝上是青叶青果（「葉兒青」），所以不做粉花树；全园只此一株。
样子照话里的「傘兒般」：全高七格、冠径九格、伞底离地三格，底下坐得下几个人（《學圃雜疏》「偃蓋婆娑，下可坐數十人」）。
园门、画廊、池馆、牡丹亭、芍药阑、秋千六处隔着湖石，至多望得见冠边百分之四五，认不出是梅；穿出石洞才忽然撞上。东边画墙比冠顶还矮一格多，不靠墙挡。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core import states as S
from core.rand import pick
from core.rand import rng as rand
from core.world import SOFT
from kit import afar, rock
from kit import bloom as B
from kit import fine as F
from kit import plant as G

R = 4.4                                                                    # 冠半径：东沿离画墙还有三格
BARK = "acacia_wood[axis=x]"                                               # 灰褐的老皮：伞底下全是阴，深色的木头一到这里就成了一团黑。斜杆的长边是自身的 x，树皮的纹路要顺着它
SKIN = (("lime_concrete_powder", 5), ("lime_terracotta", 3))               # 青梅的皮：黄绿发亮的多，掺几颗青的，在暗叶底下才看得见。只用没有花纹的料：西瓜皮、海绵近看一颗颗都是条纹和孔
FINE = (("azalea_leaves", 5), ("birch_leaves", 4))                          # 破边的碎叶，一亮一暗。细件不吃群系色，橡叶做不成
# 墙上的薜荔 {离梅几格: 垂几格}：画墙从北往南数，北墙从西往东数。一丛当中长、两边短，丛与丛之间留着粉壁；最长的也离地一格，墙根那格归草
WEST = {-9: 2, -8: 4, -7: 3, -6: 4, -5: 1, 1: 1, 5: 2, 6: 4, 7: 3, 8: 1, 10: 2, 11: 3}
NORTH = {-1: 1, 0: 3, 1: 2, 3: 2, 4: 1}


def build(g):
    w, (x, z), y = g.w, g.site.c, g.site.stand
    rock.boulder(w, x - 3, y, z + 1, 1.0, .5, .8, seed=3)                  # 一块平石，正好坐看石洞出口


def plant(g):
    w, (x, z), y = g.w, g.site.c, g.site.stand
    creepers(w, x, z)
    x, z = x - 1, z - 1                                                    # 干基占两格见方，伞心落在站点中心
    crown = set(G.plum(w, x, y, z, R=R, clear=3, fruit=0, seed=1)) | limbs(w, x, y, z)
    canopy(w, crown, x + 1.5, z + 1.5)
    floor(w, x + 1, y, z + 1)


def limbs(w, x, y, z):
    """老干曲折：方块堆的树干像砌出来的，全换成斜接的八角料——干身三折，五根大枝像伞骨，根贴着地皮爬。返回裹着枝梢的那几格叶"""
    for c in [(a, b, c) for a in range(x - 5, x + 8) for b in range(y, y + 6) for c in range(z - 5, z + 8)]:
        if w.name(*c) in ("dark_oak_wood", "dark_oak_stairs", "jungle_wood"):
            w.set(*c, "air")
    r = rand("梅枝", x, z)
    cx, cz = x + 1., z + 1.
    side = (cx - 1.5, y + 1.6, cz + 1.4)                                    # 干的锚点，落在干旁的空处

    def limb(pts, t0, t1, n=2, at=None):
        """一节一节收细，n 件扁料转着叠：两件的带棱，像老皮；四件的圆"""
        line, thick = G.taper(pts, t0, t1)
        for a, b, t in zip(line, line[1:], thick):
            m = (a + b) / 2
            for k in range(n):
                q = math.radians(180 / n * k + 11)
                F.bar(w, a, b, t, t * (.414 if n > 2 else .80), BARK, up=(math.cos(q), .02, math.sin(q)), anchor=at or (m[0], max(m[1], y + .3), m[2]), ext=t * .12 + .001 * k)
        return line
    trunk = limb([(cx - .45, y - .2, cz - .4), (cx - .3, y + 1.1, cz - .25), (cx + .35, y + 2.2, cz + .05), (cx + .12, y + 3.4, cz + .42), (cx + .45, y + 5.5, cz + .2)], 1.24, .42, 4, side)
    for i in range(30):                                                    # 老干上的瘿节、断枝留下的疙瘩，爬着苔藓，正南晒着的一面没有：梅要挑枝老、长了苔的（《長物志》卷二）
        q = r.uniform(.04, .78 if i < 8 else .40)
        p, d = G.along(trunk, q)
        v, half = B.unit(B.cross(d, B.ray(137.5 * i, 0))), .61 - .41 * q
        if i < 8:
            s = r.uniform(.16, .30)
            F.bar(w, p + v * half * .5, p + v * (half + r.uniform(.02, .12)) + (0, .05, 0), s, s * r.uniform(.8, 1.2), BARK, up=B.ray(r.uniform(0, 360), 40), anchor=side)
        elif v[2] < .80:
            for k, moss in enumerate(("moss_block", "pale_moss_block", "green_terracotta")):      # 一块苔三片叠着，边才不齐
                L = r.uniform(.16, .40)
                F.blade(w, p + d * (r.normal(0, .10) - L / 2) + B.cross(d, v) * r.normal(0, .08) + v * half, d, v, L, L * r.uniform(.5, .8), moss, t=.016 + .003 * k, anchor=side)
    for b in range(5):                                                     # 屏障一直顶到冠心：人撞得着干，整格的叶也有处落脚
        w.set(x, y + b, z, "barrier")
    w.set(x, y + 5, z, G.leaf(G.PLUM[0][0]))
    tips = set()
    for i in range(5):                                                     # 大枝：从干腰出来就拐，一左一右几道弯，越走越细，梢头埋进叶里；弯上再分一杈。梅枝贵曲，直着伸上去就像张开的手
        a = .7 + i * 1.2566 + r.normal(0, .15)
        d, s = 3.0 + .5 * r.random(), 1 if i % 2 else -1
        p = lambda q, h, k=0.: (cx + .1 + q * math.cos(a + k), y + h, cz + .05 + q * math.sin(a + k))
        bends = (.26, 2.22, .42), (.46, 2.55, -.08), (.66, 3.22, .24), (.84, 3.50, .02), (1, 4.45, -.10)
        arm = limb([p(.1, 1.5 + .3 * r.random()), *(p(d * q, h, k * s) for q, h, k in bends)], .48, .07)
        (q, _), k = G.along(arm, .50), a - s * r.uniform(.7, 1.1)
        limb([q, q + B.ray(math.degrees(k), 12) * .55, q + B.ray(math.degrees(k + .5 * s), 22) * 1.05, q + B.ray(math.degrees(k + .2 * s), 42) * 1.55], .20, .05)
        e = p(d, 4, -.10 * s)
        for u, v in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):            # 枝梢总有叶子裹着，不从伞底的缺口露出断头
            c = math.floor(e[0]) + u, y + 4, math.floor(e[2]) + v
            if w.set(*c, G.leaf(pick(r, G.PLUM))):
                tips.add(c)
    for a, n in ((.35, 2.0), (1.75, 1.8), (2.9, 1.7), (4.1, 2.0), (5.3, 1.6)):
        a += r.normal(0, .1)
        p = lambda s, h, k=0.: (cx - .42 + s * math.cos(a + k), y + h, cz - .38 + s * math.sin(a + k))
        limb([p(.25, .95), p(.80, .30, .05), p(n * .7, .02, .02), p(n, -.16, .16)], .60, .16)
    return tips


def creepers(w, x, z):
    """画墙和北墙上的薜荔：从瓦帽底下挂出来，长短不齐；园里没人剪，庵那一侧没有"""
    top = lambda a, b: next(y for y in range(P.YMAX, P.GRASS, -1) if S.is_full(w.get(a, y, b)))
    for side, hang in (("west", {(P.HUA_QIANG[0], z + d): n for d, n in WEST.items()}), ("south", {(x + d, P.GARDEN[1]): n for d, n in NORTH.items()})):
        for c, n in hang.items():
            G.creeper(w, [c], top, side, p=1, lo=n, hi=n)


def canopy(w, crown, cx, cz):
    """伞面：整格的叶只作芯，用深色的，外头披满薄叶片，棱上往外支，直边都破开。朝南大半圈的檐口离人只有一两格，整格的叶在那里一面就是一块亮板：芯收进去，换成小叶一层层平铺出来；伞底披的叶片也小一半、密一倍。
    檐口和伞底再抽出一根根小枝，叶子一左一右，「梅子磊磊」就结在这些枝上，多半在西南两面的檐口：人从石洞出来、站在树下，抬眼就是"""
    r, spin, low = rand("梅冠", len(crown)), rand("檐叶转", len(crown)), min(c[1] for c in crown)
    turn = lambda c: math.atan2(c[2] + .5 - cz, c[0] + .5 - cx)
    far = lambda c: math.hypot(c[0] + .5 - cx, c[2] + .5 - cz)
    under = [c for c in sorted(crown) if (c[0], c[1] - 1, c[2]) not in crown and w.name(c[0], c[1] - 1, c[2]) in ("air", "barrier")]
    rim = [c for c in under if far(c) > R - 1.4]
    eaves = {c for c in crown if far(c) > R - 1.25 and c[1] < low + 2 and c[2] + 1.5 > cz}
    core = crown - eaves
    near = {c for c in core if c[1] < low + 2 or far(c) > R - 1.4}
    for c in sorted(crown):                                                # 花木碰到不空的格子一律让开，自己种的也不例外：换料得先收掉
        w.set(*c, "air")
    for c in sorted(core):
        w.set(*c, G.leaf("spruce_leaves"))                                 # 不吃群系色的里头数它最暗：日头照着也只是叶隙里的影子
    with w.part("大梅树·檐叶", SOFT):                                      # 另记一个名字：验收量梅冠露几成，这几格照整格的叶算
        for c in sorted(eaves):                                            # 一格二十六片，多半平着：晒亮的那一面朝天，底下看上去是一层压一层的荫；四片里有一片耷拉下来
            for i in range(26):
                p, k = np.array(c) + r.uniform(-.08, 1.08, 3), r.uniform(.28, .44)
                v = B.ray(math.degrees(turn(c)) + r.normal(0, 60), -r.uniform(*((2, 26) if i % 4 else (35, 75))))
                t = B.unit(B.cross(v, B.UP))
                t, v = t * math.cos(q := spin.uniform(-.8, .8)) + v * math.sin(q), v * math.cos(q) - t * math.sin(q)      # 在片子自己的面里转个角度：上下边都是平的，正对着人就是一块方格布
                F.affine(w, p - t * k / 2, t * k, B.cross(v, t) * .008, v * k * r.uniform(.8, 1.15), G.leaf(pick(r, FINE)), anchor=np.clip(p, np.array(c) + .1, np.array(c) + .9))
    for c in sorted(core):                                                 # 整叶的贴图格子粗，从叶缝里露出来就是一块方格布。望得见的侧面、底面先贴两层打底：里头一层深、外头一层浅，角度错开
        for d in G.SIDES:
            if d[1] > 0 or d[2] < 0 < c[1] - low - 1 or w.name(*(a + b for a, b in zip(c, d))) not in ("air", "barrier"):
                continue
            d = np.array(d, float)
            a = B.cross(d, (0, 0, 1.) if d[1] else B.UP)
            b = B.cross(d, a)
            for i in range(8):
                q, k = r.normal(0, .3) + .79 * (i > 3), r.uniform(.50, .66)
                t = B.unit(a * math.cos(q) + b * math.sin(q) + d * r.normal(0, .16))
                v = B.unit(B.cross(t, d + a * r.normal(0, .16)))
                m = np.array(c) + .5 + d * (.515 + .009 * i) + sum(e * (h * .5 - .25 + r.normal(0, .05)) for e, h in ((a, i % 2), (b, i // 2 % 2)))
                F.affine(w, m - (t + v) * k / 2, t * k, B.cross(v, t) * .006, v * k, G.leaf("spruce_leaves" if i < 4 or r.random() < .2 else "azalea_leaves"), anchor=m + d * .3)
    G.shingle(w, r, sorted(core - near), 3, FINE, (.28, .50))
    G.shingle(w, r, sorted(near), 6, FINE, (.22, .40), (6, 60))
    top, k, peak = [c for c in sorted(core) if (c[0], c[1] + 1, c[2]) not in core], rand("梅冠的顶", len(crown)), max(c[1] for c in core) + 1
    G.shingle(w, k, top, 5, FINE, (.34, .60), (12, 50), skip=lambda x, y, z: (x, y - 1, z) not in core)      # 朝天的一面从亭上、山上望得见：多披几层
    for _ in range(64):                                                    # 最上一层是平盘，当中垫起一丘碎叶，顶才是圆的
        a, d = k.uniform(0, 6.28), 2.9 * math.sqrt(k.random())
        G.tuft(w, k, (cx + math.cos(a) * d, peak + .02 + .55 * (1 - (d / 3.1) ** 2) * k.random(), cz + math.sin(a) * d), k.uniform(.40, .78), pick(k, FINE), 34)
    G.shingle(w, r, [c for c in under if c in core], 8, FINE, (.18, .32), (50, 86), skip=lambda x, y, z: (x, y + 1, z) not in core)      # 抬头正看见的是伞底，整格的芯不能露
    west = lambda c: math.cos(turn(c) - 2.0) > .1                          # 朝西南的那半圈
    for i, c in enumerate([rim[int(k)] for k in r.permutation(len(rim))] + [under[int(k)] for k in r.permutation(len(under))[:44]]):
        out = i < len(rim)
        a = turn(c) + r.normal(0, .5) if out else r.uniform(0, 6.28)
        p = np.array(c, float) + (r.uniform(.15, .85), .12, r.uniform(.15, .85))
        if out:
            p += (math.cos(a) * .20, r.uniform(0, .35), math.sin(a) * .20)
        k = int(r.integers(3, 9)) if r.random() < (.88 if west(c) else .5) else 0
        twig(w, r, p, a, r.uniform(-28, -4) if out else r.uniform(-70, -38), r.uniform(.45, .85) if out else r.uniform(.55, .95), k)


def twig(w, r, p, a, el, ln, n):
    """垂出来的一条小枝：先平后坠，叶子一左一右；n 颗青梅两三颗一簇，贴着枝子吊着"""
    at, u = [p], B.ray(math.degrees(a), el)
    for _ in range(4):
        at.append(at[-1] + u * ln / 4)
        u = B.unit(u + (0, -.16 - .05 * n, 0) + r.normal(0, .07, 3))
    for i, (b, c) in enumerate(zip(at, at[1:])):
        F.bar(w, b, c, .020 - .003 * i, .020 - .003 * i, "green_terracotta" if i > 1 else BARK, ext=.003)
    for i in range(int(7 + 6 * ln)):
        q, d = G.along(at, .12 + .88 * (i + .5) / int(7 + 6 * ln))
        side = B.unit(B.cross(d, B.UP) * (1 if i % 2 else -1) + d * .55 + r.normal(0, .22, 3) - (0, .22, 0))
        L = r.uniform(.085, .130)
        B.blade(w, q, side, B.cross(B.cross(side, B.UP), side), L, L * .52, B.GREENS[int(r.integers(4))], t=.005)
    if n:
        n0, got = len(w.displays), []
        for i in range(n):                                                 # 一簇两三颗，挨着挤着，长在同一个短枝上
            q, _ = G.along(at, (.42, .74, .96)[i // 3] + r.normal(0, .02))
            o, s = B.ray(120 * i + r.uniform(-30, 30), -38), r.uniform(.070, .098)
            c = q + o * (.62 * s + .012) - (0, .012 * (i % 3), 0)
            F.bar(w, q, c, .007, .007, "green_terracotta", anchor=tuple(c - (0, s, 0)))
            got.append((c, s, fruit(w, r, c, s, r.random() < .26)))
        afar.twin(w, n0, 10, 40, lambda one: [F.bar(one, c - (0, .40 * s, 0), c + (0, (.40 + .01 * k) * s, 0), s * .80, s * .80, col, up=(math.cos(.785 * k), 0, math.sin(.785 * k)),
                                                    anchor=tuple(c - (0, s, 0))) for c, s, col in got for k in (0, 1)])      # 隔远了剩两件错开八分之一圈，还是圆的


def fruit(w, r, c, s, ripe=False):
    """一颗青梅，s 是径：腰上四件扁料转着叠成八角，上下各收两圈，一圈比一圈小。小小一颗七件，才是圆的，不是一枚绿骰子，也不是一颗螺帽。
    ripe 是朝阳的一面晒红了：「紅綻雨肥天」（尋夢）。返回皮色"""
    st, a, n, at = pick(r, SKIN), r.uniform(0, 1.57), B.unit((r.normal(0, .2), 1, r.normal(0, .2))), tuple(c - (0, .75 * s, 0))
    up = lambda k: (math.cos(a + .785 * k), 0, math.sin(a + .785 * k))
    for k in range(4):
        F.bar(w, c - n * s * .17, c + n * s * (.17 + .004 * k), s, s * .42, st, up=up(k), anchor=at)
    for k in (0, 1):
        F.bar(w, c - n * s * .33, c + n * s * (.33 + .004 * k), s * .64, s * .64, st, up=up(k + .5), anchor=at)
    F.bar(w, c - n * s * .47, c + n * s * .47, s * .40, s * .40, st, up=up(0), anchor=at)
    if ripe:
        sun = B.unit((-.3, .45, .84))                                      # 朝南偏西：从石洞出来、站在树下，看见的正是这一面
        for off, wide, col in ((.40, .62, "orange_terracotta"), (.44, .40, "red_terracotta")):
            for k in (0, 1):
                F.bar(w, c + sun * s * .2, c + sun * s * (off + .01 * k), s * wide, s * wide, col, up=(math.cos(a + .785 * k), 1, math.sin(a + .785 * k)), anchor=at)
    return st


def floor(w, cx, y, cz):
    """伞下满地苔，背阴的北边积着落叶，成片，不撒点；另有几颗落梅"""
    f, r = noise.point(("梅下", 1), 2.3), rand("落梅", cx, cz)
    for a in range(-5, 6):
        for c in range(-5, 6):
            if math.hypot(a, c) < 3.9 + .7 * (f(cx + a + 40, cz + c) - .5):
                v = f(cx + a, cz + c) if c < 0 else 0
                w.soil(cx + a, y - 1, cz + c, "podzol" if v > .62 else "coarse_dirt" if v > .53 else "moss_block")
    for _ in range(9):
        a, d = r.uniform(0, 6.28), r.uniform(1.7, 3.6)
        c = np.array((cx + .5 + d * math.cos(a), y + .05, cz + .5 + d * math.sin(a)))
        if w.is_air(*(math.floor(v) for v in c)):
            fruit(w, r, c, r.uniform(.070, .090), r.random() < .3)
    w.keep_clear(cx - 3, y, cz - 3, cx, y + 2, cz + 3)                     # 西半边留人坐卧，东半边让给坟后的荒草


STOP = (-2, 0, 4, 215, -14)                                 # 导览站在石洞出口往里两步：一整株，树下是坟
VIEWS = [
    (94.8, -58.4, 14.6, 245, -10, 85),                 # 钻出石洞，忽然一株
    (98.5, -58.4, 24.5, 180, -8, 75),                  # 隔着深潭
    (98.6, -58.8, 15.4, 180, -8, 70),                  # 伞底下
]
