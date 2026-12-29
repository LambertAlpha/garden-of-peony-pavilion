"""花与地被的细件：牡丹、芍药芽、荼蘼花、野花丛、书带草、枯草、落花、落叶。

方块花一格一朵，朵朵齐腰，只有原版那十来种，多半是西洋花；这里按真花的尺寸一叶一瓣地拼。
都没有碰撞，不挡路。锚点一律放在花自己那一柱的空气里，明暗才对。坐标都是世界连续坐标，y 是地面的高度（草地是 -60）。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core import states as S
from core.rand import pick
from core.rand import rng as rand
from core.world import SOFT, WATER
from kit import afar
from kit import fine as F
from kit.fine import blade, cross, unit

UP = np.array((0., 1, 0))


def turn(v, axis, deg):
    """把 v 绕 axis 转 deg 度"""
    a, k, v = math.radians(deg), unit(axis), np.array(v, float)
    return v * math.cos(a) + cross(k, v) * math.sin(a) + k * float(np.dot(k, v)) * (1 - math.cos(a))


def ray(yaw, el=0.):
    """方位 yaw、仰角 el（度）的单位向量"""
    a, b = math.radians(yaw), math.radians(el)
    return np.array((math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)))


def lid(yaw, el):
    """沿 ray(yaw, el) 伸出去的叶片，朝天那一面的法线"""
    a, b = math.radians(yaw), math.radians(el)
    return np.array((-math.cos(a) * math.sin(b), math.cos(b), -math.sin(a) * math.sin(b)))


def petal(w, p, u, n, L, W, state, t=.01, round=True, **kw):
    """一片花瓣：方片外头叠一片菱形，合起来是圆头。p 是瓣根"""
    u = unit(u)
    v = unit(cross(n, u))
    m = cross(u, v)
    p = np.array(p, float)
    F.affine(w, p - v * W / 2, u * L * (.8 if round else 1), m * t, v * W, state, **kw)
    if round:
        F.affine(w, p + u * L * .30 + m * .002, u * L * .35 + v * W * .60, m * t, u * L * .35 - v * W * .60, state, **kw)


# ─────────────────────────── 牡丹 ───────────────────────────

LEAVES = ("moss_block", "green_wool", "green_concrete", "green_terracotta")
SHOOT = ("brown_terracotta", "green_terracotta", "red_terracotta")
#          外瓣             内瓣                        深心                      萼尖
TONES = {"粉": ("cherry_planks", "pink_terracotta", "pink_concrete_powder", "pink_concrete_powder"),
         "紫": ("stripped_crimson_hyphae[axis=x]", "magenta_terracotta", "crimson_planks", "magenta_terracotta"),
         "白": ("smooth_quartz", "bone_block[axis=x]", "white_terracotta", "white_terracotta")}


def compound(w, q, u, n, s, r, full=True, shade=0, **kw):
    """二回三出复叶：顶上一片三裂，两旁各一片二裂。q 是叶柄梢，u 是伸出去的方向"""
    c = lambda: LEAVES[min(3, max(0, shade + int(r.choice((0, 0, 1, 1, 2)))))]
    side = cross(n, u)
    tip = c()
    for a, L, W in ((0, .125, .074), (36, .10, .056), (-36, .10, .056)):
        blade(w, q + u * .04 * s, turn(u, n, a + r.normal(0, 4)), n + side * r.normal(0, .12), L * s, W * s, tip, **kw)
    for sg in (1, -1):
        d, tone = turn(u, n, sg * (64 + r.normal(0, 6))), c()
        m = unit(n + d * .18)
        blade(w, q + d * .025 * s, turn(d, n, -sg * 8), m, .11 * s, .060 * s, tone, **kw)
        if full:
            blade(w, q + d * .03 * s, turn(d, n, sg * 34), m, .085 * s, .044 * s, tone, **kw)


def bud(w, p, n, s, tip, r, show=False, **kw):
    """花苞：青萼裹得紧紧的，尖上才露一点颜色；底下两三片窄苞叶。show 是萼裂开、已经看得出花色的（花农叫「破绽」）"""
    n = unit(n)
    e = unit(cross(n, (.3, .1, 1)))
    a = float(r.uniform(0, 45))
    for k, green in ((0, "green_terracotta"), (45, "green_concrete_powder")):
        F.bar(w, p, p + n * .046 * s, .036 * s, .036 * s, green, up=turn(e, n, a + k), **kw)
    if show:
        for k in (0, 45):
            F.bar(w, p + n * .030 * s, p + n * .072 * s, (.034 - k * .0002) * s, (.034 - k * .0002) * s, tip, up=turn(e, n, a + 22 + k), **kw)
    F.bar(w, p + n * .042 * s, p + n * (.086 if show else .066) * s, .022 * s, .022 * s, tip, up=turn(e, n, a + 20), **kw)
    for k in range(3):
        d = turn(e, n, a + 120 * k + r.normal(0, 12))
        blade(w, p - n * .004, unit(d * .75 + n * .8), unit(n - d * .8), .075 * s, .020 * s, LEAVES[int(r.integers(0, 2))], **kw)


def bloom(w, c, n, R, tone, r, open=1., **kw):
    """重瓣的一朵：外圈大瓣平展，里头一圈圈收拢，心里露一点黄蕊。open 小于一就是刚拆苞的半开"""
    n = unit(n)
    e = unit(cross(n, (.3, .1, 1)))
    outer, inner, deep, _ = TONES[tone]
    a0 = float(r.uniform(0, 60))
    #        几瓣 仰角 瓣根离心 长 宽 高 颜色
    rings = ((8, 20, .18, .86, .72, 0.0, outer), (7, 42, .16, .74, .62, .10, outer), (6, 60, .14, .62, .50, .20, inner), (5, 76, .08, .54, .40, .28, deep))
    for i, (k, el, off, L, W, h, col) in enumerate(rings):
        el = el + (1 - open) * (78 - el) * .8
        for j in range(k):
            d = turn(e, n, a0 + i * 27 + 360 * j / k + r.normal(0, 6))
            t = math.radians(el + r.normal(0, 7))
            u = d * math.cos(t) + n * math.sin(t)
            q = R * float(r.uniform(.9, 1.08))
            petal(w, c + d * off * R + n * h * R, u, n * math.cos(t) - d * math.sin(t), L * q, W * q, col, t=.009, **kw)
    if open > .7:
        for j in range(5):
            d = turn(e, n, 72 * j + a0)
            F.bar(w, c + n * .4 * R + d * .06 * R, c + n * .80 * R + d * .14 * R, .018, .018, "yellow_terracotta" if j % 2 else "horn_coral_block", **kw)


def blur(w, c, n, R, tone, open=1.):
    """同一朵牡丹隔着湖的样子：两片错开的方料是外圈的大瓣，两片收在里头，顶上一片，开足的当中一点黄。换上去大小、颜色、朝向都不动"""
    n = unit(n)
    e, k = unit(cross(n, (.3, .1, 1))), .58 + .42 * open
    outer, inner, deep, _ = TONES[tone]
    for a, lo, hi, wide, col in ((0, .02, .36, 1.62, outer), (45, 0, .32, 1.62, outer), (22, .22, .64, 1.12, outer), (67, .18, .60, 1.12, inner), (45, .40, .84, .62, deep)):
        F.bar(w, c + n * lo * R, c + n * hi * R, wide * k * R, wide * k * R, col, up=turn(e, n, a))
    if open > .7:
        F.bar(w, c + n * .6 * R, c + n * .92 * R, .26 * R, .26 * R, "yellow_terracotta", up=e)


def moutan(w, x, y, z, h=1.1, R=.62, heads=8, open=0, half=0, tone="粉", seed=0, face=None):
    """一株牡丹：三五根虬曲的老干，梢上抽出当年的新枝，叶子团团拢成一个半球，枝头一枝一苞探在叶外。

    「是花都放了，那牡丹還早」（驚夢）：heads 个枝头里只有 open 朵早开、half 朵半开，其余都是苞。
    face 是日头和人都在的那一面（ray 的方位角），早开的总是朝着那边的几枝
    """
    r = rand("牡丹株", seed, round(x * 100), round(z * 100))
    kw = lambda p: dict(anchor=(x, max(y + .08, float(p[1])), z))
    root, stem = np.array((x, y - .03, z)), len(w.displays)
    tips, twigs, a0 = [], [], float(r.uniform(0, 360))
    n = int(r.integers(3, 6))
    bark = [("spruce_wood[axis=x]", "stripped_dark_oak_wood[axis=x]", "dark_oak_wood[axis=x]")[int(r.integers(3))] for _ in range(n)]
    for i in range(n):                                                      # 老干：一节一节拐着上去，越往上越细
        yaw = a0 + 360 * i / n + r.normal(0, 18)
        p, el, t = root + ray(yaw) * r.uniform(.02, .09), r.uniform(50, 70), r.uniform(.046, .064)
        top = h * r.uniform(.34, .50)
        for k in range(4):
            q = p + ray(yaw + r.normal(0, 36), el + r.normal(0, 17)) * top / 3.4 * r.uniform(.85, 1.2)
            F.bar(w, p, q, t, t * .92, bark[i], up=ray(yaw + 90), ext=t * .25, **kw((p + q) / 2))
            p, t = q, t * .82
            if k == 2 and r.random() < .7:
                tips.append((p, yaw + r.choice((-55, 55)), t))
        tips.append((p, yaw, t))
    order, step = r.permutation(heads), 360 / heads * (2 if heads > 6 else 1)
    if face is not None:                                                    # 靠里的几枝（i 是三的倍数）留作苞
        order = np.argsort(np.argsort([abs((a0 + step * i - face + 180) % 360 - 180) + r.uniform(0, 20) + 90 * (i % 3 == 0) for i in range(heads)]))
    for i in range(heads):                                                  # 新枝：从老干梢上抽出来，顶上一个苞
        a = a0 + step * (i + r.uniform(-.25, .25))
        p, _, t = min(tips, key=lambda q: abs((math.degrees(math.atan2(q[0][2] - z, q[0][0] - x)) - a + 180) % 360 - 180) + r.uniform(0, 40))
        rim = R * (r.uniform(.05, .3) if i % 3 == 0 else r.uniform(.45, .80))
        end = root + ray(a) * rim
        end[1] = y + h * (r.uniform(.86, .97) if i % 3 == 0 or order[i] < open + half else r.uniform(.66, .84))
        mid = (p + end) / 2 + ray(a) * .06 - UP * .02
        for b, c in ((p, mid), (mid, end)):
            F.bar(w, b, c, .017, .017, SHOOT[int(r.integers(2))], **kw((b + c) / 2))
            twigs += [b + (c - b) * f for f in (.2, .5, .8)]
        up = unit(end - mid + UP * .10)
        kind = "open" if order[i] < open else "half" if order[i] < open + half else "bud"
        lean = unit(up + ray(a) * (.9 if kind == "open" else .15))
        if kind == "bud":
            q = end + up * r.uniform(.05, .11)
            F.bar(w, end, q, .012, .012, "green_terracotta", **kw(q))
            bud(w, q, lean, r.uniform(1.15, 1.6), TONES[tone][3], r, r.random() < .32, **kw(q))
        else:
            n0, c, size, part = len(w.displays), end + up * .03, r.uniform(.155, .175) if kind == "open" else r.uniform(.115, .135), 1. if kind == "open" else .35
            bloom(w, c, lean, size, tone, r, part, **kw(end))
            afar.twin(w, n0, 20, 70, lambda one, c=c, lean=lean, size=size, part=part: blur(one, c, lean, size, tone, part))
    twigs, m, n0 = np.array(twigs), int(round(34 * R * h / .68)), len(w.displays)
    for i in range(m):                                                      # 叶：顺着半球面铺，顶上的平，越往边上越往外耷拉，从旁边看得见叶面
        th, a, k = math.degrees(math.acos(1 - .98 * (i + .5) / m)), a0 + 137.5 * i + r.normal(0, 12), r.uniform(.62, 1.)
        c = root + ray(a) * R * k * math.sin(math.radians(th))
        c[1] = y + h * (.38 + .54 * k * math.cos(math.radians(th))) + r.normal(0, .03)
        d = np.linalg.norm((twigs - c) * (1, .6, 1), axis=1) + np.maximum(0, twigs[:, 1] - c[1] + .02) * 3
        q = twigs[int(d.argmin())]
        yaw, fall = a + r.normal(0, 26), min(66., max(4., th * r.uniform(.50, .82) + r.normal(0, 7)))
        F.bar(w, q, c, .009, .009, SHOOT[int(r.integers(3))], **kw(c))
        compound(w, c - ray(yaw, -fall) * .05, ray(yaw, -fall), lid(yaw, -fall), r.uniform(1.5, 2.05), r, full=i % 3 != 0, shade=0 if k > .8 else 1, **kw(c))
    afar.mass(w, n0, 8, 72, stem=stem)


# ─────────────────────────── 芍药 ───────────────────────────

RED = ("red_terracotta", "mangrove_planks", "stripped_mangrove_wood[axis=x]", "red_terracotta", "mangrove_planks", "crimson_planks")


def paeony(w, x, y, z, stage=0, seed=0):
    """一窠芍药：「嵌雕闌芍藥芽兒淺」（尋夢）。stage 0 红芽才出土，1 茎高半尺、叶还捲着，2 叶半展、个别顶上结蕾；3 是盛花版，四月里开足了"""
    r = rand("芍药窠", seed, round(x * 100), round(z * 100))
    kw = lambda p: dict(anchor=(x, max(y + .06, float(p[1])), z))
    if stage == 3:
        return _full_paeony(w, np.array((x, y, z)), r, kw)
    n = int(r.integers(4, 7)) if stage else int(r.integers(3, 6))
    a0, n0, shoots = float(r.uniform(0, 360)), len(w.displays), []
    for i in range(n):
        a = a0 + 360 * i / n + r.normal(0, 22)
        H = {0: r.uniform(.07, .16), 1: r.uniform(.16, .28), 2: r.uniform(.28, .42)}[stage]
        p = np.array((x, y - .02, z)) + ray(a) * r.uniform(.02, .085)
        d = ray(a, r.uniform(66, 86))
        q = p + d * H
        t = .017 if stage else .022
        F.bar(w, p, q, t, t, RED[int(r.integers(3))], up=ray(a + 90), **kw(q))
        shoots.append((p, q + d * (.02 if stage == 0 else .06)))
        if stage == 0:                                                      # 芽尖：鳞片合着，像一枝笔头
            blade(w, q - d * .02, d, ray(a + 90), .055, .026, RED[int(r.integers(6))], t=.016, **kw(q))
            if H > .11:                                                     # 高的几枝，半腰裹着一片鳞叶
                blade(w, p + d * H * .45, turn(d, ray(a + 90), 16), ray(a + 60), .050, .018, RED[int(r.integers(6))], t=.006, **kw(q))
            continue
        m = 3 if stage == 1 else 4
        for j in range(m):                                                  # 捲着的嫩叶：先是紫红，展开才转绿
            v = ray(a + 360 * j / m + r.normal(0, 20), r.uniform(58, 78) if stage == 1 else r.uniform(18, 48))
            face = unit(cross(cross(v, UP), v))
            s = q - d * (0 if j < 2 else H * .22)
            L = r.uniform(.07, .11) if stage == 1 else r.uniform(.10, .15)
            col = RED[int(r.integers(6))] if stage == 1 or r.random() < .3 else LEAVES[int(r.integers(1, 4))]
            blade(w, s, v, face, L, L * (.32 if stage == 1 else .42), col, **kw(q))
            if stage == 2:
                for sg in (1, -1):
                    blade(w, s + v * L * .22, turn(v, face, sg * 40), face, L * .72, L * .28, col, **kw(q))
        if stage == 2 and i % 4 == 0:                                        # 蕾：弹子大一粒
            e = q + d * .06
            F.bar(w, q, e, .010, .010, "red_terracotta", **kw(e))
            for k in (0, 45):
                F.bar(w, e, e + d * .034, .030, .030, "green_terracotta" if k else "red_terracotta", up=ray(a + k), **kw(e))
    # 芽只有一指长，站着看几格外就挑不上了，雕栏里只剩一片光土：隔远了一枝换一件粗些的
    fat = .042 + .012 * stage
    afar.twin(w, n0, 7, 34, lambda one: [F.bar(one, p, q, fat, fat, RED[1 + i % 3], up=(1, 0, .4), **kw(q)) for i, (p, q) in enumerate(shoots)])


def _full_paeony(w, root, r, kw):
    a0, tone = float(r.uniform(0, 360)), ("粉", "紫", "白")[int(r.integers(3))]
    for i in range(int(r.integers(4, 7))):
        a = a0 + 80 * i + r.normal(0, 16)
        p = root + ray(a) * .04
        q = p + ray(a, r.uniform(62, 80)) * r.uniform(.46, .68)
        F.bar(w, p, q, .014, .014, "brown_terracotta", up=ray(a + 90), **kw(q))
        for j in range(3):
            b, c = a + 130 * j + r.normal(0, 20), p + (q - p) * (.42 + .22 * j)
            compound(w, c + ray(b, 20) * .08, ray(b, -8), lid(b, -8), r.uniform(1.2, 1.6), r, j < 2, **kw(c))
        if i < 3:
            bloom(w, q, ray(a, 70), r.uniform(.075, .10), tone, r, **kw(q))


# ─────────────────────────── 荼蘼 ───────────────────────────

WHITE = ("bone_block[axis=x]", "smooth_quartz", "bone_block[axis=x]", "white_wool")      # 白里带一点暖，落在荫里才不发蓝


def tumi(w, c, n, R, r, k=4, **kw):
    """一朵荼蘼：白花重瓣。外圈三张方片错开三十度叠着，十二个小尖就是皱边；里圈 k 瓣翘起来，拢成一个小球"""
    n = unit(n)
    e = unit(cross(n, (.31, .12, 1)))
    a = float(r.uniform(0, 60))
    col = WHITE[int(r.integers(4))]
    for j in range(3):
        d, m = turn(e, n, a + 30 * j), unit(n + r.normal(0, .09, 3))
        v = unit(cross(m, d))
        u, q = cross(v, m), R * (1.50 - .12 * j)
        F.affine(w, c - (u + v) * q / 2 + n * .005 * j, u * q, m * .006, v * q, col, **kw)
    for j in range(k):
        d = turn(e, n, a + 30 + 360 / k * j)
        t = math.radians(r.uniform(38, 60))
        u = d * math.cos(t) + n * math.sin(t)
        blade(w, c + n * .01, u, n * math.cos(t) - d * math.sin(t), R * .80, R * (.95 if k < 4 else .70), col, t=.007, **kw)
    return c, n, R, col


def spray(w, p, d, L, r, flowers=5, R=.055, leaves=4, droop=.30, thorns=0, petals=4, **kw):
    """一条花枝：先挑出去，再被花坠弯，梢头一穗白花往下垂；羽状小叶深绿。p 起点，d 去向，L 长。返回枝上的点

    thorns 是倒钩刺的个数，长在垂到裙边的几条上：「睡荼䕷抓住裙衩線」（尋夢）
    """
    p, v = np.array(p, float), unit(d)
    n = max(3, int(L / .13))
    pts = [p]
    for i in range(n):
        v = unit(v + np.array((0, -droop * (i + 1) / n - .06, 0)) + r.normal(0, .10, 3))
        pts.append(pts[-1] + v * L / n)

    def at(f):
        k = min(n - 1, int(f * n))
        return pts[k] + (pts[k + 1] - pts[k]) * (f * n - k), unit(pts[k + 1] - pts[k])
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        F.bar(w, a, b, .014, .014, "green_terracotta" if i % 3 else "brown_terracotta", **kw)
    for i in range(thorns):
        q, u = at((i + .5) / thorns)
        o = unit(cross(u, r.normal(0, 1, 3)))
        blade(w, q, unit(o - u * .55), cross(o, u), .030, .013, "red_terracotta", t=.005, **kw)
    for i in range(leaves):                                                  # 羽状复叶：五小叶
        q, u = at((i + .5) / leaves * .8)
        side = unit(cross(u, UP) * (1 if i % 2 else -1) + r.normal(0, .25, 3) - UP * .25)
        m = unit(cross(cross(side, UP), side))
        for off, a, s in ((.0, 55, .8), (.0, -55, .8), (.045, 48, 1.), (.045, -48, 1.), (.085, 0, 1.15)):
            blade(w, q + side * (off + .02), turn(side, m, a), m, .062 * s, .034 * s, LEAVES[int(r.integers(1, 4))], t=.006, **kw)
    n0, open_ = len(w.displays), []
    for i in range(flowers):                                                 # 花：聚在梢头，三五朵一穗，间着没开的小苞
        q, u = at(.999 - min(.62, .075 * flowers) * i / max(1, flowers))
        o = unit(r.normal(0, 1, 3) + np.array((0, .15, 0)) - u * .2)
        c = q + o * R * r.uniform(.6, 1.5)
        if i and r.random() < .25:
            F.bar(w, c, c + o * .03, .026, .026, "bone_block[axis=x]", up=ray(40), **kw)
        else:
            open_.append(tumi(w, c, unit(o + np.array((0, .1, 0))), R * r.uniform(.8, 1.2), r, petals, **kw))

    def far(one):
        """这一穗远看：一朵两片错开的厚片"""
        for c, m, s, col in open_:
            e = unit(cross(m, (.31, .12, 1)))
            for a, lo, hi in ((0, -.10, .46), (45, -.16, .40)):
                F.bar(one, c + m * lo * s, c + m * hi * s, 1.40 * s, 1.40 * s, col, up=turn(e, m, a))
    if open_:
        afar.twin(w, n0, 9, 45, far)
    return pts


# ─────────────────────────── 野花野草 ───────────────────────────
#  原版花草的茎叶绿得发荧光（海草、麦苗、铃兰都是），整株缩小了种就是一地塑料；叶子一律用旧绿的料一片一片拼

GREENS = ("moss_block", "green_concrete_powder", "green_wool", "green_terracotta", "green_concrete")
STRAW = ("birch_planks", "packed_mud", "brown_mushroom_block", "stripped_oak_wood[axis=x]")


def tuft(w, x, y, z, r, n=7, L=.24, W=.014, el=(76, 26), cols=GREENS, bend=0., wide=.02):
    """一丛细叶，从一点往四面披开。el 是当中一片到外圈一片的仰角；bend 是叶梢折下来的机会"""
    a0, col = float(r.uniform(0, 360)), cols[int(r.integers(len(cols)))]
    kw = dict(anchor=(x, y + max(.10, min(.7, L * .5)), z))
    for i in range(n):
        a, e = a0 + 137.5 * i + r.normal(0, 14), el[0] + (el[1] - el[0]) * (i + .5) / n + r.normal(0, 5)
        q, u = L * float(r.uniform(.72, 1.12)), ray(a, e)
        p = np.array((x, y - .012, z)) + ray(a) * wide * float(r.random())
        c = col if r.random() < .6 else cols[int(r.integers(len(cols)))]
        down = r.random() < bend
        blade(w, p, u, lid(a, e), q, W, c, t=.004, **kw)
        if down:
            v = ray(a, e - 74)
            blade(w, p + u * q * .86, v, lid(a, e - 74), q * .52, W * .9, c, t=.004, **kw)


def sedge(w, x, y, z, r, h=.30):
    """书带草一丛：细叶披下来。《長物志》说阶下「種繡墩或草花數莖於內，枝葉紛披，映階傍砌」，绣墩草就是它"""
    n = int(r.integers(5, 8)) if h < .2 else int(r.integers(7, 11))
    tuft(w, x, y, z, r, n, h * 1.15, .009 + .022 * h, (80, 22), GREENS[:4], .5 if h > .2 else .1)


def rank(w, x, y, z, r, h=.55):
    """荒草一丛，齐膝上下：长叶披散，梢头折下来，里头夹着去年的黄秆"""
    tuft(w, x, y, z, r, int(r.integers(8, 12)), h * 1.15, .012 + .022 * h, (84, 34), GREENS[:4], .5, .10)
    if r.random() < .4:
        tuft(w, x, y, z, r, 3, h * 1.25, .010, (86, 62), STRAW, .4, .07)


def clump(w, x, y, z, r, h=.5):
    """一蓬草：比荒草密，叶也宽些，从半尺见方的一块地里一起长出来"""
    tuft(w, x, y, z, r, int(r.integers(12, 17)), h * 1.15, .018 + .032 * h, (86, 36), GREENS[:4], .35, .20)


def withered(w, x, y, z, r, h=.6):
    """去年的枯草：黄秆子还立着，有的折了腰"""
    tuft(w, x, y, z, r, int(r.integers(9, 14)), h, .009, (88, 60), STRAW, .3, .07)


def iris(w, x, y, z, seed=0, h=.46, blooms=2):
    """蝴蝶花（鸢尾）一丛：剑叶排成扇面，淡紫的花三瓣垂、三瓣立"""
    r = rand("鸢尾", seed, round(x * 100), round(z * 100))
    kw = lambda p: dict(anchor=(x, max(y + .08, float(p[1])), z))
    for fan in range(int(r.integers(2, 4))):
        a = float(r.uniform(0, 180))
        o = np.array((x, y - .02, z)) + ray(r.uniform(0, 360)) * r.uniform(0, .13)
        for k in range(5):
            t = (k - 2) * 17 + r.normal(0, 5)
            u = unit(UP * math.cos(math.radians(t)) + ray(a) * math.sin(math.radians(t)))
            L = h * r.uniform(.7, 1.05) * (1 - .06 * abs(k - 2))
            blade(w, o, u, ray(a + 90), L, .040, LEAVES[int(r.integers(0, 4))], t=.006, **kw(o + u * L / 2))
            if abs(k - 2) == 2:                                              # 外侧的叶梢折下来
                q = o + u * L * .9
                blade(w, q, unit(ray(a) * math.copysign(1, t) - UP * .7), ray(a + 90), L * .36, .030, LEAVES[int(r.integers(1, 4))], t=.006, **kw(q))
    for k in range(blooms):
        d = ray(r.uniform(0, 360), r.uniform(72, 84))
        o = np.array((x, y, z)) + ray(r.uniform(0, 360)) * .06
        c = o + d * h * r.uniform(1.0, 1.25)
        F.bar(w, o, c, .012, .012, "green_terracotta", **kw(c))
        a = float(r.uniform(0, 120))
        for j in range(3):
            v = ray(a + 120 * j, -12)
            blade(w, c, v, UP, .085, .058, "purpur_block" if j else "amethyst_block", t=.006, **kw(c))
            F.bar(w, c + v * .012 + UP * .004, c + v * .045 + UP * .004, .006, .010, "yellow_terracotta", **kw(c))
            v = ray(a + 60 + 120 * j, 48)
            blade(w, c, v, UP, .070, .040, "amethyst_block", t=.006, **kw(c))


def disc(w, c, n, R, state, r, k=2, **kw):
    """一朵平开的小花：k 张方片错开角度叠着，边上露出几个小尖"""
    n = unit(n)
    e = unit(cross(n, (.31, .12, 1)))
    a = float(r.uniform(0, 90))
    for j in range(k):
        d = turn(e, n, a + 90 / k * j)
        v, s = cross(n, d), R * (1.5 - .16 * j)
        F.affine(w, c - (d + v) * s / 2 + n * .003 * j, d * s, n * .005, v * s, state, **kw)


def floret(w, c, n, R, cols, r, cup=38., heart="yellow_terracotta", petals=5, **kw):
    """花树上的一朵：五片宽瓣围成一只浅盏，心里一点蕊。n 是花朝着哪边开，cup 是瓣子翘起几度。隔着几步看的只要四片，不点蕊（heart=None）"""
    n = unit(n)
    e, a, t = unit(cross(n, (.31, .12, 1))), float(r.uniform(0, 72)), math.radians(cup)
    for j in range(petals):
        d = turn(e, n, a + 360 / petals * j)
        blade(w, c, d * math.cos(t) + n * math.sin(t), n * math.cos(t) - d * math.sin(t), R * float(r.uniform(.95, 1.12)), R * 5.4 / petals, cols[j % len(cols)], t=.005, **kw)
    if heart:
        F.bar(w, c + n * R * .10, c + n * R * .42, R * .26, R * .26, heart, up=e, **kw)


CRAB = ("pink_concrete_powder", "pink_wool", "cherry_planks")                                 # 垂丝海棠：外头一层胭脂，里头淡；没开的苞最红


def umbel(w, p, r, near=True, L=.16, R=.064):
    """垂丝海棠的一簇：五六条紫红细梗从短枝上垂下来，梗梢一朵半开的花，瓣子拢着，像一只只倒挂的小钟；间着一两个没开的小苞。
    p 是短枝；near 是人凑得近的，五瓣一蕊，带梗；不然一朵四瓣。返回各朵，隔几步看的替身（dots）照着画"""
    a0, n, out = float(r.uniform(0, 360)), 6 if near else 4, []
    for i in range(n):
        d = ray(a0 + 360 / n * i + r.normal(0, 14), r.normal(-64, 11))
        q = p + d * L * float(r.uniform(.7, 1.25))
        f, s, k = unit(d * .8 - UP * .4), R * float(r.uniform(.85, 1.1)), int(r.integers(3))
        cols = CRAB[k:] + CRAB[:k]
        out.append((q, ray(a0 * 3 + 137.5 * i, -14), s * 1.8, cols[0]))        # 吊钟从旁边看，见的是一圈花壁：替身竖着，各朝各的。顺着花口朝下摆，看见的全是背光的底面，一树花发黑
        if not near:
            floret(w, q, f, s * 1.15, cols, r, cup=float(r.uniform(38, 58)), heart=None, petals=4, anchor=tuple(q))
            continue
        F.bar(w, p, q, .007, .007, "crimson_planks", anchor=tuple(q))
        if i % 4 == 3:
            F.bar(w, q, q + d * .040, .030, .030, "pink_concrete", anchor=tuple(q))
        else:
            floret(w, q, f, s, cols, r, cup=float(r.uniform(40, 58)), anchor=tuple(q))
    return out


def dots(w, flowers, r):
    """一树花隔几步看的替身：一朵剩一片，还长在原处，大小、颜色都照那一朵。flowers 是 [(花心, 朝哪边, 径, 料)]。
    几朵并成一大片的省得更多，可十步外看着像一片片瓦，换镂空的樱叶又像一块块格子布；一朵一片，才还是一树细花"""
    for c, n, s, state in flowers:
        u = unit(cross(n, r.normal(0, 1, 3)))
        blade(w, c - u * s / 2, u, n, s, s * float(r.uniform(.8, 1.)), state, t=.014, anchor=tuple(c))


def sprout(w, p, r, n=3, L=.075, cols=("moss_block", "green_terracotta", "brown_terracotta")):
    """花间几片刚展开的嫩叶，叶尖还带着铜色"""
    a0 = float(r.uniform(0, 360))
    for k in range(n):
        a, e = a0 + 360 / n * k + r.normal(0, 20), float(r.uniform(5, 50))
        blade(w, p, ray(a, e), lid(a, e), L * float(r.uniform(.8, 1.3)), L * .5, cols[int(r.integers(len(cols)))], t=.005, anchor=tuple(p + UP * .1))


WISTERIA = ("purpur_block", "amethyst_block", "purpur_block", "purple_concrete_powder")       # 藤花：开了的淡紫，将开的深些


def raceme(w, p, L, r, W=.12):
    """一串藤花，从 p 往下垂 L 长：先开的在上头，一朵一片翻起来的旗瓣、一片拢着的龙骨瓣；越往下花越小、越没开，收成一个尖。
    隔几步一朵剩一片旗瓣，隔得更远剩两片交着的长菱形，一样上宽下尖"""
    p, sway, n, n0 = np.array(p, float), np.array((r.normal(0, .05), 0, r.normal(0, .05))), max(6, round(L / .048)), len(w.displays)
    down = lambda t: p + sway * t * t * L - UP * L * t
    for k in range(3):
        F.bar(w, down(k / 3), down((k + 1) / 3), .010 - .002 * k, .010 - .002 * k, "green_terracotta", anchor=tuple(down(.5) + UP * .1), ext=.002)
    for i in range(n):
        t = (i + .4) / n
        q, k, a0 = down(t), (1 - .86 * t ** 1.3) * (.72 if i == 0 else 1), 77. * i + r.normal(0, 12)
        for j in range(5 if t < .45 else 4 if t < .75 else 3):
            d = ray(a0 + 360 / (5 if t < .45 else 4 if t < .75 else 3) * j, 24 - 40 * t + r.normal(0, 8))
            c, kw = q + d * W * k * .55, dict(anchor=tuple(q + d * .16))
            if t < .72:                                                      # 开了的：旗瓣朝外翻，瓣根一点白
                blade(w, c - UP * .018 * k, unit(UP + d * .35), d, .062 * k + .012, .066 * k + .010, WISTERIA[0 if t < .4 else int(r.integers(2))], t=.005, **kw)
                blade(w, c, unit(d - UP * .30), unit(UP + d * .3), .046 * k + .010, .030 * k + .008, WISTERIA[1 if t < .4 else 3], t=.012, **kw)
                if j % 2 == 0:
                    F.bar(w, c + d * .006, c + d * .012 + UP * .022 * k, .012, .012, "white_terracotta", **kw)
            else:                                                            # 没开的：一粒小苞
                F.bar(w, q + d * .010, q + d * (.022 + .030 * k), .016 + .012 * k, .016 + .012 * k, WISTERIA[3 if j % 2 else 1], **kw)
    a = float(r.uniform(0, 90))

    def banners(one):
        """隔几步：一朵只剩朝外翻的那片旗瓣，放大两成，行距放宽一半"""
        F.bar(one, down(0), down(.96), .008, .008, "green_terracotta", anchor=tuple(down(.5) + UP * .1))
        m = max(5, round(L / .072))
        for i in range(m):
            t = (i + .35) / m
            k, c = 1 - .84 * t ** 1.3, 4 if t < .6 else 3
            for j in range(c):
                d, s = ray(77. * i + 360 / c * j, 24 - 40 * t), .082 * k + .016
                q, state = down(t) + d * W * k * .5 - UP * s * .45, WISTERIA[(i + j) % 4 == 3 if t < .4 else (i + j) % 2 if t < .72 else 3 - j % 2 * 2]
                blade(one, q, unit(UP + d * .35), d, s, s * 1.05, state, t=.012, anchor=tuple(down(t) + d * .16))
    afar.twin(w, n0, 9, 60, banners, then=(24, lambda one: [
        blade(one, p + UP * .02, sway * .5 - UP, ray(a + 90 * i), L * (1 - .3 * i), W * 1.5, WISTERIA[i], t=.012, anchor=tuple(down(.4))) for i in (0, 1)]))


def pinnate(w, p, d, L, r, n=5, tone=GREENS):
    """一片羽状复叶：一根叶轴往下弯，两边 n 对小叶，梢头一片。藤、槐都是这样的叶"""
    p, u = np.array(p, float), unit(d)
    at = [p]
    for _ in range(4):
        at.append(at[-1] + u * L / 4)
        u = unit(u - UP * .22)
    for a, b in zip(at, at[1:]):
        F.bar(w, a, b, .007, .007, "green_terracotta", ext=.002)
    for i in range(n):
        t = 4 * (i + .8) / (n + .6)
        k = min(3, int(t))
        q, v = at[k] + (at[k + 1] - at[k]) * (t - k), unit(at[k + 1] - at[k])
        side = unit(cross(v, UP))
        for sg in (1, -1):
            m = unit(side * sg + v * .35 - UP * float(r.uniform(.15, .5)))
            blade(w, q, m, cross(cross(m, UP), m), L * .24 * float(r.uniform(.85, 1.15)), L * .085, tone[int(r.integers(4))], t=.005)
    blade(w, at[-1], unit(at[-1] - at[-2]), UP, L * .24, L * .085, tone[int(r.integers(4))], t=.005)


def stalk(w, x, y, z, r, h, t=.007, lean=9., state="green_terracotta", **kw):
    """一根花莛，返回 (梢, 方向)"""
    d = ray(float(r.uniform(0, 360)), 90 - abs(float(r.normal(0, lean))))
    p = np.array((x, y - .01, z))
    F.bar(w, p, p + d * h, t, t, state, up=(1, 0, .01), **kw)
    return p + d * h, d


def poppy(w, x, y, z, s, r, kw):
    """丽春（虞美人）：细莛，四瓣薄如纸，红的多，间有粉的；没开的低着头"""
    tuft(w, x, y, z, r, 3, .15 * s, .034 * s, (52, 14), GREENS[1:4])
    red = ("red_concrete_powder", "red_wool", "red_terracotta", "red_concrete_powder", "pink_terracotta")[int(r.integers(5))]
    for i in range(int(r.integers(1, 3))):
        c, d = stalk(w, x + r.normal(0, .03), y, z + r.normal(0, .03), r, s * r.uniform(.26, .42), **kw)
        if i and r.random() < .5:
            F.bar(w, c, c + unit(ray(r.uniform(0, 360)) - UP) * .035, .020, .020, "green_terracotta", **kw)
            continue
        n, R, a = unit(d + r.normal(0, .22, 3)), .052 * s, float(r.uniform(0, 90))
        e = unit(cross(n, (.31, .12, 1)))
        for j in range(4):
            u = turn(e, n, a + 90 * j)
            u = unit(u + n * (.42 if j % 2 else .62))
            blade(w, c - u * .006, u, n - u * float(np.dot(n, u)), R, R * 1.28, red, t=.005, **kw)
        F.bar(w, c + n * .004, c + n * .020, .016, .016, "black_concrete_powder", up=e, **kw)


def rockjasmine(w, x, y, z, s, r, kw):
    """点地梅：贴地一丛，细莛顶上星星点点的小白花"""
    tuft(w, x, y, z, r, 2, .085 * s, .042 * s, (30, 6), GREENS[:4])
    for _ in range(int(r.integers(2, 5))):
        c, d = stalk(w, x + r.normal(0, .045), y, z + r.normal(0, .045), r, s * r.uniform(.08, .17), .005, 14., **kw)
        disc(w, c, d + r.normal(0, .25, 3), .019 * s, WHITE[int(r.integers(4))], r, 1 + int(r.random() < .5), **kw)
        if r.random() < .35:
            disc(w, c + r.normal(0, .022, 3) - UP * .008, d + r.normal(0, .4, 3), .017 * s, WHITE[int(r.integers(4))], r, 1, **kw)


def dandelion(w, x, y, z, s, r, kw):
    """蒲公英：叶子平摊一圈，黄花贴着地开，也有一两球白絮"""
    tuft(w, x, y, z, r, 5, .13 * s, .028 * s, (24, 5), GREENS[:4])
    for _ in range(int(r.integers(2, 4))):
        c, d = stalk(w, x + r.normal(0, .035), y, z + r.normal(0, .035), r, s * r.uniform(.05, .17), .007, 12., "brown_terracotta", **kw)
        if r.random() < .2:
            for k in (0, 45):                                                # 白絮：两块小方料错开，就圆了
                F.bar(w, c, c + d * (.034 - k * .0001), .030, .030, "mushroom_stem", up=ray(k), **kw)
        else:
            n = unit(d + r.normal(0, .15, 3))
            disc(w, c, n, .032 * s, "horn_coral_block" if r.random() < .5 else "yellow_wool", r, 2, **kw)
            disc(w, c + n * .010, n, .019 * s, "yellow_wool", r, 1, **kw)    # 当中鼓起来


def cress(w, x, y, z, s, r, kw):
    """二月蓝：茎高一尺上下，叶抱着茎，顶上一把淡紫的四瓣小花"""
    c, d = stalk(w, x, y, z, r, s * r.uniform(.24, .42), .009, 8., **kw)
    root = np.array((x, y, z))
    for j in range(int(r.integers(3, 5))):
        a, e, f = float(r.uniform(0, 360)), 34 - 8 * j + r.normal(0, 8), .08 + .2 * j
        blade(w, root + (c - root) * f, ray(a, e), lid(a, e), s * r.uniform(.11, .15) * (1.2 - f * .6), .058 * s, GREENS[int(r.integers(0, 4))], t=.005, **kw)
    for j in range(int(r.integers(5, 8))):
        o = unit(ray(float(r.uniform(0, 360)), r.uniform(0, 70)))
        q = c + o * s * r.uniform(.025, .075) - UP * .020 * j
        n = unit(o + UP * .5)
        e = unit(cross(n, (.31, .12, 1)))
        a, col = float(r.uniform(0, 90)), ("amethyst_block", "purpur_block", "purpur_block", "light_blue_terracotta")[int(r.integers(4))]
        for k in range(2 if j < 4 else 1):                                   # 两片菱形十字叠着，就是四瓣；底下被挡住的只给一片
            u = turn(e, n, a + 90 * k)
            blade(w, q - u * .037 * s + n * .003 * k, u, n, .074 * s, .034 * s, col, t=.004, **kw)


def solomon(w, x, y, z, s, r, kw):
    """玉竹：两三茎一丛，各弯成一张弓，叶子两列朝天，底下挂一溜白铃"""
    a0 = float(r.uniform(0, 360))
    for i in range(int(r.integers(2, 4))):
        a, h = a0 + 125 * i + float(r.normal(0, 18)), s * float(r.uniform(.11, .145))
        p, pts = np.array((x, y - .01, z)) + ray(a) * .03, []
        for e in (76, 50, 18):
            q = p + ray(a, e + r.normal(0, 5)) * h
            F.bar(w, p, q, .008, .008, "green_terracotta", up=ray(a + 90), ext=.002, **kw)
            pts += [p + (q - p) * f for f in (.5, 1.)]
            p = q
        side = ray(a + 90)
        for j, q in enumerate(pts[1:]):
            for sg in ((1, -1) if j % 2 else (-1,) if j % 4 else (1,)):
                u = unit(ray(a) * .55 + side * sg * .8 + UP * .22)
                blade(w, q, u, unit(UP - u * u[1]), s * .125, s * .062, GREENS[int(r.integers(0, 4))], t=.005, **kw)
            if j:
                F.bar(w, q - UP * .010, q - UP * .046 + ray(a) * .006, .016, .016, "bone_block[axis=x]", up=side, **kw)


def milkvetch(w, x, y, z, s, r, kw):
    """紫云英：贴地铺一层碎叶，举着一把把小伞，粉里带白"""
    tuft(w, x, y, z, r, 3, .11 * s, .034 * s, (34, 8), GREENS[:4], wide=.05)
    for _ in range(int(r.integers(2, 5))):
        c, d = stalk(w, x + r.normal(0, .06), y, z + r.normal(0, .06), r, s * r.uniform(.10, .19), .006, 14., "brown_terracotta", **kw)
        n = unit(d + r.normal(0, .2, 3))
        disc(w, c, n, .034 * s, ("magenta_terracotta", "pink_concrete_powder", "purpur_block")[int(r.integers(3))], r, 2, **kw)
        disc(w, c + n * .009, n, .017 * s, "cherry_planks" if r.random() < .6 else "white_terracotta", r, 1, **kw)


#                种法      大小         一平方米几株
WILD = {"丽春": (poppy, (1.15, 1.6), 13), "点地梅": (rockjasmine, (1.3, 1.9), 15), "蒲公英": (dandelion, (1.2, 1.7), 11),
        "二月蓝": (cress, (1.1, 1.5), 14), "玉竹": (solomon, (1.2, 1.6), 7), "紫云英": (milkvetch, (1.3, 1.9), 15)}


def patch(w, cx, cz, R, kind, ground, ok, seed=0, dense=1.):
    """一片野花：只一种，当中密、边上疏，边缘不成圆。ok(x, z) 说这一格种不种得。返回种了几株

    「雖然亭榭荒蕪，頗有閒花點綴」（拾畫）。哪几种花剧本没写，是补建：取赣南、江南三月野地里常见的，
    「草花不可繁雜，隨處植之」（《長物志》卷二）
    """
    r = rand("野花", kind, seed, cx, cz)
    plant, (lo, hi), per = WILD[kind]
    k1, k2, a1 = r.uniform(.10, .28), r.uniform(.05, .16), r.uniform(0, 360)
    put, gap = [], .62 / math.sqrt(per)
    for _ in range(int(per * math.pi * R * R * dense * 1.8)):
        t, d = r.uniform(0, 360), math.sqrt(r.random())
        rim = R * (1 + k1 * math.sin(math.radians(2 * t + a1)) + k2 * math.sin(math.radians(3 * t - a1)))
        if r.random() < (d - .45) * .9:                                      # 越靠边越疏
            continue
        x, z = cx + rim * d * math.cos(math.radians(t)), cz + rim * d * math.sin(math.radians(t))
        if any((x - a) ** 2 + (z - b) ** 2 < gap * gap for a, b in put):
            continue
        g = ground(math.floor(x), math.floor(z))
        if g is None or not ok(math.floor(x), math.floor(z)):
            continue
        put.append((x, z))
        plant(w, x, g + 1, z, float(r.uniform(lo, hi)) * (1.08 - .25 * d), r, dict(anchor=(x, g + 1.3, z)))
    return len(put)


#  西洋花 → 同色的本地野花
FOREIGN = {"allium": "二月蓝", "cornflower": "二月蓝", "blue_orchid": "二月蓝", "oxeye_daisy": "点地梅", "white_tulip": "点地梅",
           "red_tulip": "丽春", "orange_tulip": "丽春", "pink_tulip": "丽春"}


def natives(w):
    """收尾：各处零星种下的大花葱、郁金香、滨菊、矢车菊，明代赣南的荒园里不会有，就地换成同色的几株野花。返回换了几格"""
    kinds = {i: FOREIGN[S.name_of(p)] for i, p in enumerate(w.pal) if S.name_of(p) in FOREIGN}
    cells = np.argwhere(np.isin(w.g, list(kinds)))
    for i, j, k in cells:
        x, y, z = (int(a) + o for a, o in zip((i, j, k), w.o))
        kind, w.g[i, j, k], w.own[i, j, k] = kinds[int(w.g[i, j, k])], 0, 0
        patch(w, x + .5, z + .5, .62, kind, lambda a, b: y - 1 + float(w.rise(x + .5, z + .5)), lambda a, b: (a, b) == (x, z), seed=y)
    return len(cells)


def fern(w, x, y, z, r, s=.62):
    """蕨一丛：七八片羽叶从一处拱出来，先立后垂"""
    n, a0 = int(r.integers(7, 10)), float(r.uniform(0, 360))
    for i in range(n):
        a, e, L = a0 + 360 / n * i + float(r.normal(0, 12)), float(r.uniform(44, 74)), s * float(r.uniform(.72, 1.15))
        p, leaf = np.array((x, y - .01, z)) + ray(a) * .02, "azalea_leaves" if r.random() < .72 else "moss_block"
        for f, down, W in ((.62, 0, .24), (.56, 38, .22)):                   # 一片羽叶两截，叠着接，后一截垂下去
            u = ray(a, e - down)
            blade(w, p, u, lid(a, e - down), L * f, L * W, leaf, t=.005, anchor=(x, y + .3, z))
            p = p + u * L * f * .66


CUCKOO = {"红": (("red_concrete_powder", 5), ("red_terracotta", 4), ("red_wool", 2), ("pink_terracotta", 1)),
          "粉": (("pink_concrete_powder", 4), ("cherry_planks", 4), ("pink_terracotta", 3)),
          "白": (("bone_block[axis=x]", 4), ("smooth_quartz", 3), ("white_wool", 2)),
          "紫": (("magenta_terracotta", 4), ("purpur_block", 2), ("cherry_planks", 2))}


def truss(w, p, out, r, tone="粉"):
    """叶丛上的一簇杜鹃：两到四朵五瓣的漏斗花挤在一处，朝 out 那边开，间着三片叶。人贴着走过去的树丛用它，不用整格的花叶方块"""
    out = unit(np.array(out, float) + UP * .35)
    a0, at = float(r.uniform(0, 360)), tuple(np.array(p) + out * .12)
    for k in range(3):
        a, e, L = a0 + 120 * k + 60, float(r.uniform(5, 45)), float(r.uniform(.10, .16))
        blade(w, p - out * .04, ray(a, e), lid(a, e), L, L * .5, GREENS[int(r.integers(4))], t=.005, anchor=at)
    for k in range(int(r.integers(2, 5))):
        o = ray(a0 + 120 * k + r.normal(0, 20)) * (.075 if k < 3 else 0)
        o = o - out * float(o @ out)
        cols = [pick(r, CUCKOO[tone]) for _ in range(2)]
        floret(w, p + o + out * float(r.uniform(.0, .05)), out + o * 5 + r.normal(0, .12, 3), float(r.uniform(.058, .076)), cols, r, cup=float(r.uniform(26, 44)), anchor=at)


def cuckoo(w, x, y, z, h=1.2, tone="红", spike=False, canes=8, bare=.12):
    """杜鹃一丛：「遍青山啼紅了杜鵑」（驚夢）。七八根细枝从根上散开，每根分一两杈，叶从低处长起，花两三朵一簇开在枝头。

    spike 是丁香那样立着的花穗；canes 几根枝；bare 是枝头没有花的份额"""
    r = rand("杜鹃", x, z, tone)
    tips, n0 = [], len(w.displays)
    for i in range(canes):
        a, e, L = 360 / canes * i + float(r.uniform(-24, 24)), float(r.uniform(48, 84)), h * float(r.uniform(.60, 1.04))
        u, p = ray(a, e), np.array((x, y - .03, z)) + ray(a) * float(r.uniform(0, .06))
        F.bar(w, tuple(p), tuple(p + u * L), .018, .018, "stripped_dark_oak_wood[axis=x]", anchor=tuple(p + u * L + UP * .1))
        tips.append((p + u * L, a, e))
        for f in (float(r.uniform(.34, .52)), float(r.uniform(.58, .80)))[:1 + int(r.random() < .72)]:
            b, d = a + float(r.choice((-1, 1)) * r.uniform(28, 74)), e * float(r.uniform(.45, .85))
            q, v = p + u * L * f, ray(b, d)
            m = h * float(r.uniform(.20, .36))
            F.bar(w, tuple(q), tuple(q + v * m), .011, .011, "stripped_dark_oak_wood[axis=x]", anchor=tuple(q + v * m + UP * .1))
            tips.append((q + v * m, b, d))
    for q, a, e in tips:
        at = tuple(q + UP * .12)
        for k in range(3):                                                   # 叶围着枝头，低处也有
            c, d, L = a + 120 * k + float(r.uniform(-40, 40)), float(r.uniform(-12, 38)), float(r.uniform(.14, .22)) * (1.2 if spike else 1.)
            blade(w, q - UP * float(r.uniform(.02, .20)), ray(c, d), lid(c, d), L, L * .52, GREENS[int(r.integers(0, 4))], t=.005, anchor=at)
        if r.random() < bare:
            continue
        for k in range(1 if spike else int(r.integers(2, 4))):
            col, c = pick(r, CUCKOO[tone]), a + 120 * k + float(r.uniform(-40, 40))
            if spike:                                                        # 丁香的花穗：两件交叉的花影错开八分之一圈，贴图上的碎花正好一粒一粒
                L = float(r.uniform(.24, .34))
                for j in (0, 1):
                    F.spray(w, q - UP * L * .14, unit(UP + ray(a) * .25), L * (.62 + .16 * j), L * (1.14 - .16 * j), "lilac[half=upper]", math.radians(c + 45 * j), anchor=at)
                continue
            f, o = unit(UP + ray(c) * float(r.uniform(.5, 1.1))), q + ray(c) * float(r.uniform(.04, .08)) + UP * float(r.uniform(.01, .05))
            e1, L = unit(cross(f, ray(c + 90))), float(r.uniform(.13, .18))
            for j in range(2):
                v = turn(e1, f, 78 * j)
                blade(w, o - v * L / 2 + f * .003 * j, v, f, L, L * .56, col, t=.006, anchor=at)
    afar.mass(w, n0, 9, 72, .35)


IVY = (("spruce_leaves", 5), ("azalea_leaves", 4))                           # 垫在底下的老叶，只当叶隙里的暗影
FIG = ("moss_block", "green_terracotta", "green_wool", "green_terracotta", "moss_block", "green_concrete_powder")      # 面上的小叶


def ivy(w, cells):
    """薜荔：方块的藤是一格一条的直边帘子。拆成一根根贴墙爬的细茎，寸把长的小叶左一片右一片顺着茎往下压，有大有小，连成一片；底下垫几片深色的老叶，叶隙里才不露白。
    边上那几格稀、梢头的叶小，墙边吊着的几格是垂下来的藤条。隔了九格，两片小叶换成一片大的。

    cells = [(x, y, z, 贴着哪几面)]
    """
    on, patch = {(x, y, z, f) for x, y, z, faces in cells for f in faces}, {}
    for x, y, z, f in sorted(on):
        patch.setdefault((f, *(math.floor((v + .5) / afar.SIZE) for v in (x, y, z))), []).append((x, y, z, f))
    for some in patch.values():                                              # 远近照摆法的格子一方一方地换
        n0, big = len(w.displays), []
        for c in some:
            big += _cling(w, on, *c)
        afar.twin(w, n0, 9, 72, lambda one: [draw(one) for draw in big], whole=False)


def _cling(w, on, x, y, z, f):
    """一格薜荔。返回隔远了换上的那几件怎么画"""
    r, (dx, dz) = rand("薜荔叶", x, y, z, f), S.DIRS[f]
    out, side = np.array((-dx, 0, -dz), float), np.array((abs(dz), 0, abs(dx)), float)
    c = np.array((x + .5, y + .5, z + .5)) - out * .5                        # 贴着的那一面，正中
    below, wall, big = (x, y - 1, z, f) in on, S.is_full(w.get(x + dx, y, z + dz)), []

    def leaf(p, u, L, i):
        col, wide = FIG[int(r.integers(6))], float(r.uniform(.66, .84))
        blade(w, p, u, out, L, L * wide, col, t=.005, anchor=tuple(p + out * .35))
        if i % 2 == 0:
            big.append(lambda one: blade(one, p - u * L * .22, u, out, L * 1.45, L * 1.24, col, t=.007, anchor=tuple(p + out * .35)))
    if not wall:
        for k in (0, 1):
            a, b = (side * float(.26 * math.sin(1.3 * (y + t) + x + 2 * z + 3 * k) + (k - .5) * .3) for t in (1, 0))
            F.bar(w, tuple(c + a + UP * .5 + out * .04), tuple(c + b - UP * (.5 if below else .2) + out * .04), .012, .012, "stripped_spruce_wood[axis=x]", anchor=tuple(c + out * .4))
            for j in range(10 if below else 6):
                t = .47 - .10 * j
                leaf(c + a * (t + .5) + b * (.5 - t) + UP * t + out * .04, ray(float(r.uniform(0, 360)), -38), float(r.uniform(.09, .16)), j)
        return big
    edge = [(x + s * abs(dz), y, z + s * abs(dx), f) not in on for s in (-1, 1)]
    sway = lambda t, k: side * (.13 * math.sin(2.1 * (y + t) + 2.6 * k + 1.3 * (x + z)) + .29 * (k - 1))      # t 从格底量起，上下两格接得上
    for k in range(3):
        F.bar(w, tuple(c + sway(1, k) + UP * .5 + out * .010), tuple(c + sway(0 if below else .4, k) - UP * (.5 if below else .1) + out * .010), .013, .013,
              "stripped_spruce_wood[axis=x]", anchor=tuple(c + out * .4))
    span = lambda: side * float(r.uniform(-.30 if edge[0] else -.48, .30 if edge[1] else .48))      # 满格铺开，靠边的一侧收着
    for k in range(11 if below else 6):                                      # 垫底的老叶
        t, s, lie = .45 - .09 * k + float(r.normal(0, .03)), float(r.uniform(.21, .30)), ((90 if dx else 0) + float(r.normal(0, 5)), float(r.normal(0, 5)), float(r.uniform(0, 90)))
        p, m = c + span() + UP * t + out * (.012 + .003 * (k % 4)), pick(r, IVY)
        back = lambda one, g=1., p=p, m=m, s=s, lie=lie: F.box(F._World(one), m, p, (s * g, s * g, .008), *lie, anchor=p + out * .35)
        back(w)
        if k % 2 == 0:
            big.append(lambda one, back=back: back(one, 1.35))
    for k in range(3):
        for j in range(12 if below else 7):
            t, s = .48 - .082 * j + float(r.normal(0, .012)), 1 if (j + k) % 2 else -1
            if k != 1 and edge[k // 2] and r.random() < .30:                 # 边上的一根稀些
                continue
            e = math.radians(float(r.uniform(18, 82)))
            u = unit(side * s * math.sin(e) - UP * math.cos(e) + out * float(r.uniform(.05, .32)))
            at = sway(t + .5, k) if j % 3 else span()                        # 三片里有一片长在茎与茎当中
            leaf(c + at + UP * t + out * (.016 + .006 * (j % 3)), u, float(r.uniform(.12, .185)) * (1 if below else 1 - .06 * j) * (1.25 if r.random() < .12 else 1), j + k)
    return big


def bramble(w, x, y, z, r, s=1.):
    """荆条一丛：「只見半亭瓦礫，滿地荊榛」（回生）。十来根深褐的细枝斜着叉出去，梢头弯下来，一根压着一根，枝上再横出短枝；一路是成对的刺，叶只挂着零星几片，三成是枯的，一片叶也没有。
    枝走得开，刺才看得见，不要长成一团"""
    n0, a0 = len(w.displays), float(r.uniform(0, 360))
    for i in range(int(r.integers(9, 12))):
        a, dead = a0 + 137.5 * i + float(r.normal(0, 16)), r.random() < .3
        L, wood = s * float(r.uniform(.80, 1.45)), "stripped_spruce_wood[axis=x]" if dead else "dark_oak_wood[axis=x]"
        at, u, twigs = [np.array((x, y - .02, z)) + ray(a) * float(r.uniform(0, .20)) * s], ray(a, float(r.uniform(44, 82))), []
        for k in range(4):
            at.append(at[-1] + u * L / 4)
            u = unit(u - UP * float(r.uniform(.14, .42)) + ray(a + 90) * float(r.normal(0, .20)))
            F.bar(w, at[-2], at[-1], .022 - .004 * k, .022 - .004 * k, wood, anchor=tuple(at[-1] + UP * .12), ext=.004)
            if 0 < k and r.random() < .75:                                   # 横出的短枝
                v = unit(turn(u, UP, float(r.choice((-1, 1)) * r.uniform(45, 85))) + UP * float(r.uniform(-.1, .5)))
                twigs.append((at[-1], at[-1] + v * s * float(r.uniform(.16, .34))))
                F.bar(w, *twigs[-1], .009, .009, wood, anchor=tuple(at[-1] + UP * .12))
        for p, q in [*zip(at, at[1:]), *twigs]:                              # 刺成对，朝梢头斜；叶从刺根边上出
            d = unit(q - p)
            for j in range(2):
                o = p + (q - p) * (.28 + .5 * j)
                f = turn(unit(cross(d, UP + ray(a) * .1)), d, float(r.uniform(0, 180)))
                for side in (1, -1):
                    v = unit(f * side + d * .35)
                    blade(w, o, v, cross(v, d), float(r.uniform(.050, .080)), .016, wood, t=.006, anchor=tuple(o + UP * .10))
                if not dead and r.random() < .55:
                    g = float(r.uniform(.055, .095))
                    blade(w, o, unit(turn(f, d, 70) + UP * .3), UP, g, g * .6, GREENS[int(r.integers(4))], t=.004, anchor=tuple(o + UP * .10))
    afar.mass(w, n0, 8, 60, .8, .02)


def mince(w):
    """收尾：园墙里还剩着的方块草、蕨、落花、藤，就地拆成细件。

    落花原来是一格一格的 pink_petals，一朵有脸盆大，还带着梗，近看像地里长的花；拆成一瓣一瓣的才是「殘紅滿地」（尋夢）。
    牡丹亭跟前的杜鹃只用白的，不和牡丹争色。返回拆了几格
    """
    n = 0

    def take(names, out_=0):
        ids = [i for i, p in enumerate(w.pal) if S.name_of(p) in names]
        out = []
        for i, j, k in np.argwhere(np.isin(w.g, ids)):
            x, y, z = (int(a) + o for a, o in zip((i, j, k), w.o))
            if P.GARDEN[0] - out_ <= x <= P.GARDEN[2] + out_ and P.GARDEN[1] - out_ <= z <= P.GARDEN[3] + out_:
                s = w.get(x, y, z)
                w.g[i, j, k], w.own[i, j, k] = 0, 0
                if "half=upper" not in s:
                    out.append((x, y, z, s))
        return out

    vines = [(x, y, z, [f for f in ("north", "south", "east", "west") if f"{f}=true" in s]) for x, y, z, s in take(("vine",), 2)]      # 园墙朝外的一面也算
    ivy(w, vines)
    for names in (LITTER, GRASS, SHRUBS, WILDS):
        for x, y, z, s in take(names):
            back = [-.42 * sum(d[k] for d in w.kerb.get((x, z), ())) for k in (0, 1)]             # 花台边上半格压着条石：往里退，根才扎在土上
            grow(w, x, y + float(w.rise(x + .5, z + .5)), z, s, *back)                           # 长在坡上的，照坡面的高
            n += 1
    return n + len(vines)


LITTER, GRASS = ("pink_petals",), ("short_grass", "tall_grass", "fern", "large_fern", "dead_bush")
SHRUBS, WILDS = ("rose_bush", "lilac", "flowering_azalea", "azalea"), ("poppy", "azure_bluet", "dandelion", "lily_of_the_valley")


def grow(w, x, y, z, s, a=0., b=0.):
    """一格方块花草 s 换成细件，长在 (x, z) 这一格，地面高 y；a、b 是整丛往旁边挪多少"""
    name, (mx, mz) = S.name_of(s), P.BY_KEY["mu_dan"].c
    calm = math.hypot(x - mx, z - mz) < 15.5                                  # 牡丹亭跟前，不用红的
    X, Z = x + a, z + b
    if name in LITTER:
        r = rand("落瓣", x, z)
        k = 9 + 4 * int(s.split("flower_amount=")[1][0]) if "flower_amount=" in s else 13
        u, v = r.uniform(.2, .8, 2)
        litter(w, [(X + float(np.clip(r.normal(u, .32), -.15, 1.15)), y, Z + float(np.clip(r.normal(v, .32), -.15, 1.15))) for _ in range(k)], r, PINKS, size=(.05, .10), thin=.7)
    elif name in GRASS:
        r = rand("细草", x, z)
        at = lambda: (X + float(r.uniform(.1, .9)), y, Z + float(r.uniform(.1, .9)))
        if name in ("fern", "large_fern"):
            fern(w, *at(), r, s=float(r.uniform(.68, .92) if name == "fern" else r.uniform(.9, 1.1)))
            sedge(w, *at(), r, h=float(r.uniform(.14, .24)))
        elif name == "dead_bush":
            withered(w, *at(), r, h=.5)
        else:
            for _ in range(2):
                clump(w, *at(), r, h=float(r.uniform(.70, .95) if name == "tall_grass" else r.uniform(.34, .66)))
    elif name in SHRUBS:
        r = rand("灌丛", x, z)
        lilac, low, tone = name == "lilac", "azalea" in name, "白" if calm else "红" if r.random() < .7 else "粉"
        u, v, h = r.uniform(.35, .65), r.uniform(.35, .65), r.uniform(1.4, 1.8) if lilac else r.uniform(.55, .95) if low else r.uniform(1.05, 1.6)
        cuckoo(w, X + float(u), y, Z + float(v), float(h), "紫" if lilac else tone, spike=lilac, canes=5 if low else 8, bare=.75 if name == "azalea" else .12)
    elif name in WILDS:
        kind = "丽春" if name == "poppy" and not calm else "蒲公英" if name == "dandelion" else "点地梅"
        patch(w, X + .5, Z + .5, .62, kind, lambda u, v: y - 1, lambda u, v: abs(u - x) < 2 and abs(v - z) < 2 if a or b else (u, v) == (x, z), seed=math.floor(y))


# ─────────────────────────── 落花落叶、苔 ───────────────────────────

#  落红：深浅几种红粉，都是褪过色的
REDS = (("pink_concrete_powder", 26), ("cherry_planks", 24), ("pink_terracotta", 18), ("red_concrete_powder", 12), ("stripped_crimson_hyphae[axis=x]", 12), ("red_terracotta", 8))
PINKS = (("cherry_planks", 5), ("pink_concrete_powder", 3), ("pink_terracotta", 2), ("white_concrete_powder", 2), ("bone_block[axis=x]", 1))      # 桃花、海棠落的
WHITES = (("white_concrete_powder", 4), ("smooth_quartz", 3), ("bone_block[axis=x]", 3))
DEAD = (("brown_terracotta", 3), ("packed_mud", 3), ("yellow_terracotta", 2), ("brown_mushroom_block", 2), ("mangrove_planks", 1))


def litter(w, spots, r, mix=REDS, size=(.05, .10), thin=.62, tilt=7., t=.006, least=0):
    """撒一地花瓣或落叶。spots 是 (x, y, z) 的落点，y 是那一处的面；层层叠着的错开一点高低，不打闪。

    花瓣贴着地，远一点只剩一线，照大小挑是挑不上的；least 格以内望得见的一瓣不少（core/seen.py），留给一眼就要看见落红的地方
    """
    n0 = len(w.displays)
    for i, (x, y, z) in enumerate(spots):
        L = float(r.uniform(*size))
        u = ray(float(r.uniform(0, 360)), float(r.normal(0, tilt)))
        n = unit(UP + np.array((r.normal(0, .12), 0, r.normal(0, .12))))
        c = np.array((x, y + .006 + .0017 * (i % 5), z))
        blade(w, c - u * L / 2, u, n, L, L * float(r.uniform(thin - .12, thin + .16)), pick(r, mix), t=t, anchor=(x, y + .22, z))
    if least:
        F.whole(w.displays[n0:], least)


def drift(w, x, y, z, s, r, lift=0., least=0):
    """积成一摊的落花：一瓣一瓣叠起来，当中厚、边上散。s 是摊开的大小，least 见 litter"""
    spots = []
    for _ in range(int(24 + 70 * s)):
        a, d = float(r.uniform(0, 2 * math.pi)), min(1.5, abs(float(r.normal(0, .55))))
        spots.append((x + d * s * math.cos(a), y + lift + .016 * max(0., 1 - d), z + d * s * .75 * math.sin(a)))
    litter(w, spots, r, size=(.07, .13), thin=.68, least=least)


def felt(w, x, y, z, s, r, n=None, long=1.):
    """一片苔：许多小片错着角度叠成一摊，当中厚、边上碎，边缘不成方。n 是所贴那一面的法线，不给就是地面；long 是沿横向拉长几倍。

    贴在立面上的一片从脚下往上长，几片连起来就是一道苔脚；石缝里的（long 大于三）只是细细一线
    """
    n = unit(UP if n is None else n)
    e = unit(cross(n, UP) if abs(n[1]) < .9 else ray(float(r.uniform(0, 360))))
    f, q, at = cross(n, e), np.array((x, y, z), float), np.array((x, y, z)) + n * .3
    line = long > 3
    k = 4 if line else int(7 + 16 * s)
    for i in range(k):
        d = (i + .5) / k                                                     # 先铺当中的大片，再往边上撒小的
        a = float(r.uniform(0, 2 * math.pi))
        c = q + (e * math.cos(a) * long + f * math.sin(a) * .8) * s * .5 * d ** .7
        L = s * float(r.uniform(.8, 1.1)) * (.86 - .56 * d) * (1.5 if line else 1.)
        u = turn(e, n, float(r.normal(0, 16 if line or long > 1.4 else 90)))
        blade(w, c - u * L / 2 + n * (.002 + .0013 * (i % 5)), u, n, L * long ** .6, L * float(r.uniform(.55, .95)), pick(r, MOSS), t=.004, anchor=at)


MOSS = (("moss_block", 8), ("green_wool", 2), ("green_concrete_powder", 1))


# ─────────────────────────── 白绣球 ───────────────────────────

def snowball(w, x, y, z, h=2.7, R=1.25, balls=15, seed=0):
    """白绣球一丛：后花园花神报的花单里有「繡毬花」（冥判），《遵生八牋》说它「宜種牡丹台處」。

    几根斜枝，团团的叶，枝头一球一球的白花压得往下坠
    """
    r = rand("绣球", seed, round(x * 100), round(z * 100))
    root = np.array((x, y - .04, z))
    kw = lambda p: dict(anchor=(p[0], max(y + .3, float(p[1])), p[2]))
    heads = []
    a0 = float(r.uniform(0, 360))
    for i in range(6):
        a = a0 + 60 * i + r.normal(0, 14)
        p, t = root + ray(a) * .08, .07
        for k in range(4):
            q = p + ray(a + r.normal(0, 16), 76 - 13 * k + r.normal(0, 6)) * h / 3.9
            F.bar(w, p, q, t, t, "spruce_wood[axis=x]", up=ray(a + 90), ext=t * .2, **kw(q))
            p, t = q, t * .72
            if k:
                heads.append((p, a, k))
    for p, a, k in heads:                                                    # 叶：成团，外缘再挑出几片大叶
        for _ in range(2):
            c = p + ray(a + r.normal(0, 70), r.uniform(-20, 40)) * R * r.uniform(.12, .42)
            s = r.uniform(.42, .72)
            F.box(F._World(w), "azalea_leaves[persistent=true]", c, (s, s * .7, s), *(float(v) for v in (r.uniform(0, 90), r.normal(0, 16), r.normal(0, 16))), **kw(c))
        for j in range(5):
            u = ray(a + r.normal(0, 80), r.uniform(-30, 25))
            blade(w, p + u * r.uniform(.1, .3), u, unit(UP + r.normal(0, .2, 3)), r.uniform(.12, .17), r.uniform(.07, .10), LEAVES[int(r.integers(0, 4))], **kw(p))
    for i in range(balls):
        p, a, k = heads[int(r.integers(len(heads)))]
        c = p + ray(a + r.normal(0, 60), r.uniform(-25, 50)) * R * r.uniform(.28, .5)
        ball(w, c, r.uniform(.17, .23), r, **kw(c))


def ball(w, c, s, r, **kw):
    """一球绣球花：三块方料错着角度叠成球，外头再贴一层小花瓣，边上才毛糙。s 是半径"""
    for k, (yaw, pitch, roll) in enumerate(((0, 0, 0), (45, 45, 0), (20, 0, 45))):
        F.box(F._World(w), WHITE[k % 2], c, (s * 1.18,) * 3, yaw + float(r.uniform(0, 30)), pitch, roll, **kw)
    for i in range(14):
        n = unit(r.normal(0, 1, 3))
        e = unit(cross(n, r.normal(0, 1, 3)))
        blade(w, c + n * s * .86 - e * .05, e, n, .10, .075, WHITE[int(r.integers(3))], t=.008, **kw)


# ─────────────────────────── 土 ───────────────────────────

CANE = (("birch_planks", 4), ("brown_mushroom_block", 2), ("packed_mud", 2), ("stripped_bamboo_block[axis=x]", 2))
EARTH = (("soul_soil", 6), ("soul_sand", 3))                # 两样深浅相近，叠着看不出边；湿泥（mud）落在日头里发蓝，不用
#  收尾时要盖一层湿土的：这几种土日头底下都偏橙
RAW = ("podzol", "rooted_dirt", "coarse_dirt", "dirt")
TURF = ("grass_block", "moss_block", "pale_moss_block")


def loam(w, x, y, z, s, r):
    """一片湿土：薄薄一层铺在方块上，上头再散一两小片碎土，边角错开，看不出是一格一格的。底下本来就是黑土的，不用再铺"""
    for k in range(w.name(math.floor(x), math.floor(y) - 1, math.floor(z)) == "soul_soil", 1 + int(r.integers(1, 3))):
        q = s * float(r.uniform(.94, 1.12) if not k else r.uniform(.18, .42))
        a, b = (0., 0.) if not k else (float(r.uniform(-.4, .4)), float(r.uniform(-.4, .4)))
        yaw, up = float(r.normal(0, 9) if not k else r.uniform(0, 90)), y + .003 + .004 * k + float(r.uniform(0, .003))
        F.box(F._World(w), pick(r, EARTH) if k else "soul_soil", (x + a, up, z + b), (q, .012, q * float(r.uniform(.85, 1.1))),
              yaw, float(r.normal(0, .5)), float(r.normal(0, .5)), anchor=(x, y + .3, z))


def fray(w, x, y, z, d, r, paved=False):
    """土的边：碎土往草里洒几片，苔往土里伸一片，间或披一丛草，一格一格的直边就没有了。挨着铺地的一边洒得碎而密。d 是朝外的那一边"""
    at = lambda v: (x + .5 + d[0] * v + abs(d[1]) * float(r.uniform(-.5, .5)), z + .5 + d[1] * v + abs(d[0]) * float(r.uniform(-.5, .5)))
    for k in range(8 if paved else 4):
        if k == 3:
            a, b = at(float(r.uniform(.34, .46)))
            felt(w, a, y + .022, b, float(r.uniform(.24, .40)) * (.5 if paved else 1.), r)
            continue
        a, b = at(float(r.uniform(.46, .68)))
        L = float(r.uniform(.24, .56)) * (.5 if paved else 1.)
        u, c = ray(float(r.uniform(0, 360)), float(r.normal(0, 1))), np.array((a, y + .022 + .0017 * k + float(r.uniform(0, .0015)), b))
        blade(w, c - u * L / 2, u, UP, L, L * float(r.uniform(.5, .85)), pick(r, EARTH), t=.010, anchor=(a, y + .3, b))
    if r.random() < .30:
        a, b = at(float(r.uniform(.42, .60)))
        sedge(w, a, y, b, r, h=float(r.uniform(.12, .24)))


def humus(w, leaves=True, seed=0):
    """收尾：灰化土在真机里是一块一块的亮橙，全园换成粗泥与苔，竹根下苔多些，一片一片地变，撒一层枯叶。

    园里露着的根土、粗泥也偏橙，都薄薄盖一层湿土，边上打毛；孤零零的一格像个井盖，还给草和苔。
    换料不换主人，路上的、各处院里的一起换。返回换了几格
    """
    f = noise.point(("旧土", seed), 2.7)
    v = lambda x, z: min(max((f(x, z) - .5) * 1.6 + .5 + rand("土粒", x, z).uniform(-.06, .06), 0), .999)
    lap = lambda x, z: any(w.inside(x + a, P.WATER, z + b) and w.kind[w.own[w.at_idx(x + a, P.WATER, z + b)]] == WATER for a in range(-2, 3) for b in range(-2, 3))
    pod = np.array([S.name_of(p) == "podzol" for p in w.pal])[w.g]
    stem = np.array([S.name_of(p) == "bamboo" for p in w.pal])[w.g]
    n = 0
    for i, j, k in np.argwhere(pod):
        x, y, z = (int(a) + o for a, o in zip((i, j, k), w.o))
        cane = bool(stem[max(0, i - 1):i + 2, j + 1:j + 3, max(0, k - 1):k + 2].any())
        q = v(x, z)
        s = "moss_block" if q < (.42 if cane else .28) or lap(x, z) else "coarse_dirt"      # 溪边潮，全是苔
        n += bool(w.soil(x, y, z, s) or w.repaint(x, y, z, s))
        r = rand("枯叶", x, z)
        if leaves and not S.is_full(w.get(x, y + 1, z)) and r.random() < .45:
            spots = [(x + r.uniform(0, 1), y + 1.012, z + r.uniform(0, 1)) for _ in range(int(r.integers(2, 6)))]
            litter(w, spots, r, *((CANE, (.10, .17), .17) if cane else (DEAD, (.07, .13), .5)))
    raw = np.isin(w.g, [i for i, p in enumerate(w.pal) if S.name_of(p) in RAW]) & (w.own != 0)
    bare, sides = [], ((1, 0), (-1, 0), (0, 1), (0, -1))
    for i, j, k in np.argwhere(raw):
        x, y, z = (int(a) + o for a, o in zip((i, j, k), w.o))
        if not (P.GARDEN[0] <= x <= P.GARDEN[2] and P.GARDEN[1] <= z <= P.GARDEN[3]):
            continue
        if not w.is_air(x, y + 1, z) and w.kind[w.own[w.at_idx(x, y + 1, z)]] != SOFT:      # 台阶、阶石底下的看不见
            continue
        if not lap(x, z) and w.rise(x + .5, z + .5) < .1:                    # 湖边溪边的岸土另有人管；井里、缸里的水不算。压在坡皮底下的也不用
            bare.append((x, y, z))
    known = set(bare)
    for x, y, z in bare:
        edge = [d for d in sides if (x + d[0], y, z + d[1]) not in known and S.is_full(w.get(x + d[0], y, z + d[1])) and not S.is_full(w.get(x + d[0], y + 1, z + d[1]))]
        turf = [d for d in edge if w.name(x + d[0], y, z + d[1]) in TURF]
        if len(turf) > 2 and not any((x + a, y, z + b) in known for a, b in sides) and w.soil(x, y, z, "moss_block" if v(x, z) < .5 else "grass_block"):
            continue
        r = rand("湿土", x, z)
        loam(w, x + .5, y + 1, z + .5, 1.10, r)
        for d in edge:
            fray(w, x, y + 1, z, d, r, paved=d not in turf)
    return n
