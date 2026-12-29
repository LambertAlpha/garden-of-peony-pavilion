"""画船：「雨絲風片，煙波畫船」。

《長物志》卷十论舟：「底惟平」「幔以板，不以蓬簟」「以布絹作帳，用蔽東西日色，無日則高捲」；
《遵生八牋》卷八论轻舟（1591）：「兩傍硃欄」「中置桌凳，後倉以藍布作一長幔，兩邊走簷，前縛中倉柱頭，後縛船尾」。
照这两条：平底低舷、木板顶、蓝布幔，无桅无龙头，船尾一支橹。栏杆两说相反（文震亨说「不用欄楯」），取高濂的朱栏，离剧作更近。
柳阴里另系一只小船（补建，原文没有），照《長物志》同卷论小船：「時繫於柳陰曲岸，執竿把釣」「以藍布作一長幔，兩邊走簷，前以二竹為柱，後縛船尾」。
水线以下和舱板用方块（走得上去），水上的弧线——舷板、板顶、布幔——全用细件，才有船的样子。
叫画船，船身上就得有画：上舷一道青绿地的缠枝卷草，压在朱线底下，近水一溜鱼鳞浪，船头两边各画一只鹢首（鷁首是古来画船的旧例，原文没有写到，算补画）。
「畫船拋躱」（拾畫）：三年没人撑，彩画剥得只剩一半，越近水剥得越多，帐子褪了、破了，舷边吃水的一线长了青苔。
"""

import math

import numpy as np

from config import site_plan as P
from core.rand import rng as rand
from core.world import Frame
from kit import afar
from kit import fine as F
from kit import furniture as U
from kit import things as H

WOOD, PLANK, DARK, RED = "dark_oak_planks", "stripped_spruce_log", "stripped_dark_oak_log", "stripped_mangrove_log"
GREY, BARK = "acacia_wood", "spruce_log"                                   # 晒成银灰的旧板（金合欢树皮顺着长向铺，正是这个样子）；水线下泡黑的板
CLOTH, FADED, DUSTY = "gray_wool", "gray_concrete_powder", "cyan_terracotta"           # 青布：折缝里还是深青，大面褪成青灰，晒足三年的地方发白
INDIGO, SEAM = "light_blue_terracotta", "lapis_block"                      # 短幔背阴，还是旧靛青；长幔晒得久，只剩拼缝里断断续续一线本色
CANE = "stripped_birch_log[axis=x]"                                        # 旧竹篙：青皮早没了，枯黄
SILK = "red_terracotta", "pink_terracotta"                                 # 两边挡日头的绢帐：绛色，晒得着的地方褪了一层
TEAL = ("dark_prismarine", "warped_planks", "cyan_terracotta")             # 彩画的青绿地，褪成灰青
OCHRE, CHALK, VERMILION = "yellow_terracotta", "mushroom_stem", "mangrove_planks"                         # 卷草的赭黄、浪头的粉白、朱线
# 舷线：离船心 z → (半宽, 舷顶高)；船头朝 +z，y=0 是舱板面，水面在 -.11
SHEER = ((-6.7, 1.24, 1.10), (-5.6, 1.62, .78), (-2.8, 1.75, .58), (.3, 1.78, .53), (3.3, 1.75, .58), (5.6, 1.58, .82), (7.1, 1.14, 1.20))
POSTS = (.3, -1.4, -3.1, -4.8)
TOP = 2.4                                                                  # 中舱柱高


def sheer(z):
    """舷线上任一处的 (半宽, 舷顶高)：把 SHEER 几个点连成顺滑的弧"""
    Z, V = np.array([p[0] for p in SHEER]), np.array([p[1:] for p in SHEER])
    z = min(max(z, Z[0]), Z[-1])
    k = min(int(np.searchsorted(Z, z, "right")) - 1, len(Z) - 2)
    g = np.gradient(V, Z, axis=0)
    h, t = Z[k + 1] - Z[k], (z - Z[k]) / (Z[k + 1] - Z[k])
    return tuple(float(q) for q in (2 * t ** 3 - 3 * t ** 2 + 1) * V[k] + (t ** 3 - 2 * t ** 2 + t) * h * g[k] + (3 * t ** 2 - 2 * t ** 3) * V[k + 1] + (t ** 3 - t ** 2) * h * g[k + 1])


def build(g):
    c, w = g.site, g.w
    fr = Frame(w, c.c[0], c.floor, c.c[1], c.face, mirror=True)            # 泊在低堤西侧：局部 +x 朝东，对着堤上的跳板
    hull(fr)
    paint(fr)
    cabin(fr)
    goods(fr)
    skiff(w, *P.SKIFF)


def B(fr, st, x, y, z, sx, sy, sz, yaw=0, pitch=0, roll=0):
    """一件方料，坐标从船心算起；锚点落在舱里的空格"""
    F.box(fr, st, (x + .5, y, z + .5), (sx, sy, sz), yaw, pitch, roll, anchor=(x + .5, max(y, .5), z + .5))


def hull(fr):
    """平底：水线下一层实木，舱板面高出水面一线；两舷各两道舷板、一道本色压条，头尾渐收渐翘"""
    fr.box(-1, -1, -5, 1, -1, 5, WOOD)
    fr.box(-1, -1, 1, 1, -1, 5, "spruce_planks")
    fr.box(0, -2, -4, 0, -2, 4, WOOD)
    n = 18
    zs = [SHEER[0][0] + (SHEER[-1][0] - SHEER[0][0]) * i / n for i in range(n + 1)]
    for s in (-1, 1):
        at = lambda z, half, y: fr.pt(.5 + s * half, y, .5 + z)
        for z0, z1 in zip(zs, zs[1:]):
            (h0, y0), (h1, y1) = sheer(z0), sheer(z1)
            a, low = at((z0 + z1) / 2, 1.7, .7), min(max(abs(z0 + z1) / 2 - 4.6, 0) / 1.6, 1)      # low：头尾的舷板往下放宽，接住翘起的船底

            def strake(st, down, tall, deep, inset, ext=.012):
                F.bar(fr.w, at(z0, h0 - inset, y0 - down), at(z1, h1 - inset, y1 - down), tall, deep, f"{st}[axis=x]", anchor=a, ext=ext)
            strake(DARK, .25 + .14 * low, .5 + .28 * low, .26, .14)
            strake(BARK, .72, .5, .22, .16 + .10 * low)
            strake(PLANK, -.02, .08, .33, .13)
            strake(DARK, .505, .035, .04, -.005)                           # 上下舷板的搭缝压一道线
    # 船头船尾：底板翘起收口（宽窄两块叠着，补上两角），迎面一道横木
    for s, z0, z1, y1, wd in ((1, 5.42, 7.1, .5, 2.2), (-1, -5.42, -6.7, .42, 2.4)):
        t = math.degrees(math.atan2(y1, abs(z1 - z0)))
        for k, wide in ((1, wd), (.55, wd + .5)):
            B(fr, WOOD, 0, y1 * k / 2 - .05 - (k < 1) * .02, z0 + (z1 - z0) * k / 2, wide, .1, math.hypot(z1 - z0, y1) * k + .04, 0, -s * t)
        B(fr, f"{DARK}[axis=x]", 0, y1 + .3, z1, wd + .06, .74, .12)
        B(fr, f"{PLANK}[axis=x]", 0, y1 + .7, z1, wd + .16, .08, .2)
    # 泊船：船头外插一根竹篙，细绳松松绕着
    for i in range(8):
        p, q = (fr.pt(2.6, -2.3 + .6 * j, 5.28 + .031 * j) for j in (i, i + 1))
        F.bar(fr.w, p, q, .075, .075, CANE, anchor=fr.pt(2.9, 1.4, 5.4))
        F.bar(fr.w, np.array(q) - (0, .012, 0), np.array(q) + (0, .012, 0), .092, .092, "packed_mud", anchor=fr.pt(2.9, 1.4, 5.4))
    half, y = sheer(3.9)                                                   # 缆桩：船帮上一对短桩
    for z in (3.76, 4.06):
        B(fr, f"{DARK}[axis=y]", half - .05, y + .17, z, .095, .46, .095)
    B(fr, f"{DARK}[axis=z]", half - .05, y + .27, 3.91, .062, .056, .50)
    for k in range(4):                                                     # 缆绳绕的几道
        B(fr, "light_gray_wool", half - .05, y + .07 + .033 * k, 4.06, .124, .030, .124, 0, 0, 3 if k % 2 else -3)
    for p, q in (((half - .02, y + .16, 4.10), (1.93, y + .06, 4.46)), ((1.93, y + .06, 4.46), (2.07, .96, 4.74))):
        F.bar(fr.w, *(fr.pt(x + .5, y, z + .5) for x, y, z in (p, q)), .035, .035, "light_gray_wool", anchor=fr.pt(2.4, 1.4, 5.4))
    # 舷外隐形屏障，免得一脚踏空；东舷留一格上船。两格高：只有一格，从跳板上迈得上去，沿着船帮外头穿帐子走
    for x, z in [(x, z) for z in range(-5, 6) for x in (-2, 2) if (x, z) != (2, 2)] + [(x, z) for z in (-6, 6) for x in (-1, 0, 1)]:
        fr.box(x, 0, z, x, 1, z, "barrier")
    gangway(fr)
    fr.keep_clear(-3, 0, -7, 2, 3, 7)
    fr.keep_clear(3, 0, -7, 3, 3, 0)


def gangway(fr):
    """跳板：两块五公分厚的旧长板，一头搭在低堤沿上，一头搁在东舷船帮上，板底下空着。脚下是看不见的屏障，和堤一样平；船帮里头垫一只踏脚的木箱"""
    r, half, y = rand("跳板"), *sheer(2.)
    for z in (1.42, 2.58):                                                   # 船帮上一对扶桩，夹着跳板，上下船扶它
        B(fr, f"{DARK}[axis=y]", half - .05, y + .40, z, .075, 1.0, .075, 0, 0, 1.5 if z < 2 else -1)
        B(fr, f"{DARK}[axis=y]", half - .05, y + .915, z, .10, .05, .10)
    fr.set(2, 0, 2, "barrier")
    fr.set(1, 0, 2, "spruce_slab[type=bottom]")
    a, b = np.array((5.42, 1.050, 2.5)), np.array((half + .28, y + .050, 2.5))
    lay = lambda p, q, tall, wide, state, up=(0, 1, 0): F.bar(fr.w, fr.pt(*p), fr.pt(*q), tall, wide, state, up=up, anchor=fr.pt(3.6, 1.6, 2.5))
    for s, e, st in ((-1, .10, "spruce_planks"), (1, -.06, "stripped_spruce_wood[axis=x]")):
        o = (0, 0, s * .165)
        lay(a + o + (e, 0, 0), b + o - (.16 + e, .008, 0), .052, .31, st)
    for k in range(6):                                                       # 钉在板面上防滑的横木条，有一条掉了
        if k != 3:
            c = a + (b - a) * (.12 + .152 * k) + (0, .040, 0)
            lay(c - (0, 0, .30 + r.uniform(0, .03)), c + (0, 0, .30 + r.uniform(0, .03)), .026, .045, "stripped_dark_oak_wood[axis=x]")


def paint(fr):
    """船身的彩画，沿着船帮的弧走：朱线一道，底下青绿地上缠枝卷草，近水一溜鱼鳞浪；剥了一半，越近水剥得越多。船头两边各一只鹢首"""
    w, r = fr.w, rand("画船彩画", 3)
    lose = {s: _patches(r) for s in (-1, 1)}
    for s in (-1, 1):
        def at(z, down, out=0.):
            half, y = sheer(z)
            return np.array(fr.pt(.5 + s * (half - .008 + out), y - down, .5 + z), float)

        def side(z):                                                       # 船帮在这里朝外的方向
            t = at(z + .1, 0) - at(z - .1, 0)
            n = np.cross(t, (0, 1., 0))
            n /= np.linalg.norm(n)
            return n if np.dot(n, at(0, 0, 1) - at(0, 0)) > 0 else -n
        air = lambda z: at(z, .1, .45)

        def line(pts, wide, st, out):
            F.stroke(w, [at(z, d, out) for z, d in pts], wide, .012, st, [side((p[0] + q[0]) / 2) for p, q in zip(pts, pts[1:])], anchor=air(pts[len(pts) // 2][0]))
        kept = lambda z, d, s=s: lose[s](z) > .38 + 1.1 * max(d - .20, 0)
        for d, st, wide in ((.085, VERMILION, .045), (.405, OCHRE, .022)):                                  # 朱线、底边一道赭黄
            z = -6.35
            while z < (6.85 if d < .1 else 5.35):
                q = min(z + r.uniform(.45, .8), 6.9 if d < .1 else 5.4)
                if kept((z + q) / 2, d - .06) or d < .1 and r.random() < .5:
                    line([(z, d), ((z + q) / 2, d), (q, d)], wide, st, .012)
                z = q + .004
        for k in range(4):                                                 # 青绿地：四条细带各剥各的，边就参差了
            z, d = -6.3, .150 + .0665 * k
            while z < 5.9:
                q = min(z + r.uniform(.28, .75), 5.95)
                if kept((z + q) / 2, d):
                    line([(z, d), (q, d)], .067, TEAL[int(r.choice(3, p=(.45, .25, .30)))], .004 + .0007 * k)
                elif r.random() < .16:                                     # 露出底下的腻子
                    line([(z + .05, d), (z + .05 + r.uniform(.10, .26), d)], r.uniform(.014, .030), "packed_mud", .003)
                z = q + .003
        T, wave = .92, lambda z: .25 - .058 * math.sin(2 * math.pi * z / .92)
        for i in range(-7, 6):                                             # 缠枝：一条波起波伏的藤，每个弯里卷一朵
            z0 = i * T
            for j in range(8):
                p, q = z0 + T * j / 8, z0 + T * (j + 1) / 8
                if -6.2 < p and q < 5.25 and kept(p, wave(p)) and r.random() < .9:
                    line([(p, wave(p)), (q, wave(q))], .024, OCHRE if r.random() < .7 else "packed_mud", .018)
            for j, up in ((1, 1), (3, -1)):
                c = z0 + T * j / 4
                if -6.0 < c < 5.1 and kept(c, .25):
                    curl = [(c + a, .25 + up * (.035 - b)) for a, b in F.spiral(0, 0, .072, .012, -200, 230, 9)]
                    line(curl, (.024, .014), OCHRE, .019)
                    line([(c + .10, .25 + up * .06), (c + .17, .25 + up * .012)], (.034, .012), CHALK if r.random() < .3 else OCHRE, .019)
        z = -6.0
        while z < 5.2:                                                     # 鱼鳞浪：两层弧套着
            if kept(z, .47) and r.random() < .75:
                for rad, st in ((.085, CHALK), (.052, TEAL[1])):
                    line([(z + a, .515 - b) for a, b in F.spiral(0, 0, rad, rad, 172, 8, 5)], .016, st, .012)
            z += .175
        for z in np.arange(-5.4, 5.3, .42):                                # 吃水线上一溜青苔、水锈
            if r.random() < .62:
                half, _ = sheer(z)
                p, q = (np.array(fr.pt(.5 + s * (half - .04), -.075 + r.uniform(0, .05), .5 + z + o), float) for o in (0, r.uniform(.25, .5)))
                F.bar(w, p, q, r.uniform(.03, .07), .025, "moss_block" if r.random() < .25 else "green_terracotta", anchor=p + side(z) * .5 + (0, .6, 0))
        yi(line, r)


def _patches(r):
    """彩画还在不在：沿船身一片一片地剥，不逐块撒"""
    k = [(r.uniform(.5, 2.4), r.uniform(0, 6.28), r.uniform(.5, 1)) for _ in range(5)]
    tot = sum(a for _, _, a in k)
    return lambda z: .5 + .5 * sum(a * math.sin(f * z + p) for f, p, a in k) / tot * 1.9


def yi(line, r):
    """鹢首：船头两边各画一只大水鸟，长颈昂着、脑后披翎，翅上几笔长羽。只用线，不填实，剥得断断续续"""
    for pts, w0, w1, st, out in (
            (((-.44, -.13), (-.30, -.175), (-.15, -.15), (-.05, -.06), (-.01, .05), (.04, .125), (.10, .150)), .125, .062, CHALK, .020),         # 身子到颈
            (((.055, .150), (.165, .150)), .088, .080, CHALK, .022), (((.185, .155), (.27, .145), (.36, .112)), .042, .012, OCHRE, .026),        # 头、喙
            (((.19, .136), (.31, .116)), .009, .007, "black_terracotta", .030),
            (((.05, .185), (-.04, .220), (-.15, .222)), .024, .008, VERMILION, .024), (((.03, .160), (-.07, .178), (-.18, .160)), .022, .008, CHALK, .024),      # 翎
            (((-.15, -.09), (-.34, -.03), (-.55, .075)), .042, .010, CHALK, .026), (((-.17, -.125), (-.38, -.085), (-.62, .005)), .040, .010, OCHRE, .024),      # 翅
            (((-.20, -.16), (-.42, -.140), (-.65, -.065)), .038, .010, CHALK, .026), (((-.42, -.19), (-.56, -.205), (-.70, -.165)), .034, .010, VERMILION, .024)):
        m = len(pts) - 1
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            if m == 1 or r.random() < .86:
                st = "light_gray_concrete_powder" if st == CHALK and i % 2 else st
                line([(5.98 + x, .365 - y) for x, y in (p, q)], (w0 + (w1 - w0) * i / m, w0 + (w1 - w0) * (i + 1) / m), st, out)
    for d, st, out in ((.050, OCHRE, .030), (.026, "black_terracotta", .036)):                               # 眼
        line([(5.98 + .120 - d / 2, .365 - .163), (5.98 + .120 + d / 2, .365 - .163)], d, st, out)


def cabin(fr):
    """中舱：四对朱柱顶着木板，两旁朱栏，檐下蓝布短幔，柱边束着绛帐；后舱一幅长幔，前缚柱头，后缚船尾"""
    r = rand("画船布", 2)
    for z in POSTS:
        for s in (-1, 1):
            B(fr, f"{RED}[axis=y]", s * 1.5, .5 + (TOP - .5) / 2, z, .13, TOP - .5, .13)
        B(fr, WOOD, 0, TOP + .02, z, 3.0, .1, .1)
    zm, L = (POSTS[0] + POSTS[-1]) / 2, POSTS[0] - POSTS[-1]
    for s in (-1, 1):
        B(fr, f"{DARK}[axis=z]", s * 1.5, TOP + .1, zm, .16, .18, L + 1.0)
        for y, t in ((1.04, .08), (.88, .045), (.74, .045)):
            a = POSTS[2] if s < 0 and t > .05 else POSTS[-1]               # 西边栏杆尾上一截脱了榫，斜搭着
            B(fr, f"{RED}[axis=z]", s * 1.5, y, (POSTS[0] + a) / 2, t, t, POSTS[0] - a)
    B(fr, f"{RED}[axis=z]", -1.53, .86, -3.92, .08, .08, 1.68, 0, -13)
    # 板顶：七块长板拼成平缓的弧，隔一块压一块；有一块换过，有一块滑脱了半尺
    R = 4.66
    for i in range(-3, 4):
        a, q = math.radians(i * 7.7), R + (.035 if i % 2 else 0)
        B(fr, f"{DARK if i == -1 else GREY}[axis=z]", q * math.sin(a), TOP + .5 - R + q * math.cos(a), zm - (.35 if i == 2 else 0), .66, .06, L + 1.3, 0, 0, -i * 7.7)
    for z0, z1 in zip(POSTS, POSTS[1:]):
        for s in (-1, 1):
            valance(fr, r, s * 1.70, z0 - .08, z1 + .08)
            if not (s < 0 and z1 == POSTS[2]):
                curtain(fr, s * 1.60, z1)
    ragged(fr, r)
    # 后舱长幔：六幅布拼的，当中坠下去，最外一幅扯破了
    q = lambda a, t: fr.pt(.5 + a * 1.4, TOP - .03 - 1.0 * t - .19 * 4 * t * (1 - t) * (1 - .35 * a * a), .5 + POSTS[-1] - 1.75 * t)
    sheet(fr.w, r, q, 12, fr.pt(.5, 2.7, .5 + POSTS[-1] - .9), torn={(11, 5), (11, 4), (11, 3), (10, 5), (10, 4), (9, 5), (0, 5)})
    # 橹，搁在西舷后角：一段柄、一片叶
    for a, b, tall, deep in (((-.7, 1.75, -5.0), (-2.45, .12, -6.95), .1, .1), ((-2.45, .12, -6.95), (-3.15, -.6, -7.75), .06, .28)):
        p, q = (fr.pt(x + .5, y, z + .5) for x, y, z in (a, b))
        F.bar(fr.w, p, q, tall, deep, f"{PLANK}[axis=x]", anchor=fr.pt(0, 1.2, -4.5))


def hang(w, q, n, m, ink, at, far, back, lining):
    """挂着的软布，q、ink、at 同 U.drape。褶片一片压着一片，各压住三分之一，近看才软；褶子当中衬一整张同色的薄布：小片在客户端里挑剩几条，也不透天。
    衬布夹在正中，里外两面都看得见褶棱。back(a, t) 是它上头的点，lining=(几条, 几截, 料)。far 是隔八格、隔二十四格换的两档，各切 (几条, 几截)：
    头一档一道褶还有一正一反两面，对岸看得出是打褶的；再远只剩一张布
    """
    n0, (c, e, st) = len(w.displays), lining
    rough = lambda k, g: lambda one: _pleats(one, q, k, g, lambda i, j: ink(int((i + .5) * n / k), int((j + .5) * m / g)), at, .020, 1.1)
    _pleats(w, q, n, m, ink, at, .010, 1.34)
    afar.twin(w, n0, 8, 70, rough(*far[0]), whole=False, then=(24, rough(*far[1])))
    n1 = len(w.displays)
    _pleats(w, back, c, e, lambda i, j: st, at, .006, 1.04)
    F.whole(w.displays[n1:], 70)


def _pleats(w, q, n, m, ink, at, thick, lap):
    """一张布切成 n 条、m 截，每片照四角斜切，横里放宽到 lap 倍"""
    P = np.array([[q(i / n, j / m) for j in range(m + 1)] for i in range(n + 1)], float)
    for i, j in np.ndindex(n, m):
        a, b, c, d = P[i, j], P[i + 1, j], P[i, j + 1], P[i + 1, j + 1]
        ex, ey, st = (b - a + d - c) / 2 * lap, (c - a + d - b) / 2 * 1.05, ink(i, j)
        up = np.cross(ex, ey)
        if st and np.linalg.norm(up) > 1e-6:
            up *= (thick + .0012 * ((i + 2 * j) % 4)) / np.linalg.norm(up)   # 挨着的几片厚薄差一点点，压着的地方不抢面
            F.affine(w, (a + b + c + d) / 4 - (ex + ey + up) / 2, ex, ey, up, st, anchor=at)


def valance(fr, r, x, z0, z1):
    """檐下的短幔：一整幅布打着褶垂下来，挂在绢帐外头，下缘跟着褶子起伏，是一条连着的波边。背阴，还是旧靛青一色；有的扯掉了一角"""
    s, L, p = 1 if x > 0 else -1, z0 - z1, r.uniform(0, 6.28)
    n, m = round(L / .20), 3
    B(fr, CLOTH, x, TOP - .035, (z0 + z1) / 2, .05, .05, L)

    def q(a, t, fold=1., off=.015, long=1.):
        out = U.crease(a, n, L * 1.55, L) * (.40 + .60 * t) * (1 + .3 * math.sin(7 * a + p))
        drop = .37 + .05 * math.sin(4.4 * a + p) + .026 * math.sin(2 * math.pi * n * a + math.pi / 4)
        return fr.pt(x + s * (out * fold + off) + .5, TOP - .05 - drop * t * long, z0 - L * (a + .006 * t * math.sin(17 * a + p)) + .5)
    torn = int(r.integers(-1, 2))                                           # 扯掉的一角在哪一头，0 是没有
    hang(fr.w, q, 4 * n, m, lambda i, j: None if torn and j > (i if torn < 0 else 4 * n - 1 - i) // 2 else INDIGO, fr.pt(x + s * .5 + .5, 1.6, (z0 + z1) / 2 + .5),
         ((2 * n, 1), (3, 1)), lambda a, t: q(a, t, .15, .010, .66), (3, 1, INDIGO))


def bleached(r, n, m):
    """绢帐的颜色：n 道褶，每道四条，切成 m 截。褶谷里还是绛色，褶棱晒得褪了一层，长短不一；一溜到底就成了条纹布"""
    lo, hi = (np.repeat(r.integers(*q, n) / 15 * m, 4).tolist() for q in ((0, 4), (7, 15)))
    return lambda i, j: SILK[i % 4 < 2 and lo[i] + (i % 4) * m / 15 <= j < hi[i]]


def curtain(fr, x, z):
    """束在柱边的绢帐：上头张开大半间，一道道褶子兜着弯收到柱子上，腰里一根带子勒住，下头又散开。z 是柱子"""
    r, s = rand("绢帐", x, z), 1 if x > 0 else -1
    n, wide, tie, low, (p, k) = 7, 1.02 + r.uniform(-.10, .06), 1.26, .60 + r.uniform(-.05, .04), r.uniform(0, 6.28, 2)
    up, m = 8, 10                                                           # 带子以上切八截，以下两截：弯都在上头

    def q(a, t, fold=1.):
        i = t * m
        top, foot = TOP - .08 - .030 * math.sin(math.pi * 4 * a) ** 2, low + .035 * math.sin(5 * a + k)
        if i <= up:
            u = i / up
            at, y = (.02 + a * wide) * (1 - u ** 2.3) + (.02 + .15 * a) * u ** 2.3, top + (tie - top) * u - .20 * a * a * math.sin(math.pi * u) * u      # 离柱子越远的褶子坠得越弯
            span = wide * (1 - u ** 2.3) + .15 * u ** 2.3
        else:
            u = (i - up) / (m - up)
            span = .15 + .27 * math.sin(math.pi / 2 * u) ** .8
            at, y = .095 + (a - .5) * span + .03 * u, tie + (foot - tie) * u
        out = U.crease(a, n, 1.45, span) * (.55 + .45 * min(1, 1.6 * u if i <= up else 1)) * (1 + .30 * math.sin(4 * a + p + .3 * i))
        return fr.pt(x + s * max(out, -.055) * fold + .5, y, z + .06 + at + .5)
    hang(fr.w, q, 4 * n, m, bleached(r, n, m), fr.pt(x + .5 + s * .5, 1.6, z + .7), ((2 * n, 5), (3, 5)), lambda a, t: q(a, t, .15), (3, 5, SILK[0]))
    for g, (d, t) in enumerate(((.125, .20), (.135, .17))):                   # 带子绕两道，打个结，垂下两头
        B(fr, "brown_terracotta", x, tie + .012 - .034 * g, z + .155, d, .030, t)
    B(fr, "brown_terracotta", x + s * .070, tie, z + .155, .035, .055, .050, 0, 20)
    for g in (-1, 1):
        B(fr, "brown_terracotta", x + s * .078, tie - .10 - .02 * g, z + .155 + g * .022, .012, .17, .026, 0, g * 7)


def ragged(fr, r):
    """西边一幅只剩一个钩挂着：褶子从钩子那里散下来，一边长一边短，下摆扯成了条"""
    z0, n, m, (p, k) = POSTS[2] + .10, 6, 9, r.uniform(0, 6.28, 2)
    left = np.repeat(r.integers(8, 18, 2 * n) * m / 14, 2)                    # 每一条还剩几截

    def q(a, t, fold=1.):
        span = .05 + .54 * math.sin(math.pi / 2 * min(1, 1.35 * t)) ** .85
        out = U.crease(a, n, 1.20, span) * (.30 + .70 * min(1, 2.4 * t)) * (1 + .35 * math.sin(4 * a + p + 2 * t))
        long = .98 + .78 * math.sin(math.pi * (.22 + .72 * a))
        return fr.pt(-1.60 - max(out, -.055) * fold + .5, TOP - .10 - long * t, z0 + a * span + .035 * t * math.sin(7 * a + k) + .5)
    ink = bleached(r, n, m)
    hang(fr.w, q, 4 * n, m, lambda i, j: ink(i, j) if j < left[i] else None, fr.pt(-1.62, 1.6, z0 + .8), ((2 * n, 5), (3, 5)), lambda a, t: q(a, t * .55, .15), (3, 3, SILK[0]))
    B(fr, U.BRASS, -1.60, TOP - .085, z0 + .01, .05, .05, .02)


def sheet(w, r, q, n, air, torn=()):
    """斜拉的长幔：几幅布缝成一张，当中坠着，日头晒得最多的地方褪得最白；两边折下来一溜，扯破的地方挂着几缕。

    q(a, t) 给出布面上的点，a 横着 -1..1，t 从上到下 0..1；一张布切成 n 条、每条六截，torn 是没了的几块
    """
    m, wave = 6, r.normal(0, .17, n)                                       # 一条布一个成色
    sun = lambda t: .16 + .62 * min(t * 1.7, 1) - .30 * max(t - .70, 0) / .30      # 檐下深，当中褪得多，尾梢沾了水
    P = lambda a, t: np.array(q(a, t), float)

    def lay(a0, a1, t0, t1, st, thick=.020, lift=0., ext=.010):
        a, t = (a0 + a1) / 2, (t0 + t1) / 2
        p, e, across = P(a, t0), P(a, t1), P(a1, t) - P(a0, t)
        up = np.cross(e - p, across)
        up *= (1 if up[1] > 0 else -1) / np.linalg.norm(up)
        F.bar(w, p + up * lift, e + up * lift, thick, float(np.linalg.norm(across)) + .006, st, up=up, anchor=air, ext=ext)
    for k in range(n):
        a0, a1 = -1 + 2 * k / n, -1 + 2 * (k + 1) / n
        for i in range(m):
            if (k, i) in torn:
                if (k, i - 1) not in torn:                                 # 破口上挂着的几缕
                    for _ in range(3):
                        a, ln = r.uniform(a0, a1), r.uniform(.10, .34)
                        p = P(a, i / m)
                        F.bar(w, p + (0, .01, 0), p + (P(a, min(i / m + .1, 1)) - p) * .5 - (0, ln, 0), .012, .035, (FADED, DUSTY)[int(r.integers(2))], anchor=air)
                continue
            s = sun((i + .5) / m) + wave[k]
            lay(a0, a1, i / m, (i + 1) / m, DUSTY if s > .86 else FADED if s > .40 else CLOTH, lift=.006 * (k % 2))
        for a, st, wd in ((r.uniform(.2, .45), INDIGO, .007), (r.uniform(.6, .85), CLOTH, .012)):    # 顺着垂下来的细褶：棱上一线灰蓝，沟里还深着
            for i in range(m):
                if (k, i) not in torn and r.random() < .6:
                    lay(a0 + (a1 - a0) * a - wd, a0 + (a1 - a0) * a + wd, i / m, (i + 1) / m, st, .010, .017)
        if k % 3 == 0 and k:                                               # 布幅相接的缝
            for i in range(m):
                if not {(k, i), (k - 1, i)} & set(torn) and r.random() < .72:
                    lay(a0 - .032 / n, a0 + .032 / n, i / m, (i + 1) / m, SEAM, .012, .020)
    for a in (-1, 1):                                                      # 两边的走檐
        for i in range(m * 3):
            t = (i + .5) / (m * 3)
            if (0 if a < 0 else n - 1, int(t * m)) in torn:
                continue
            p, e = P(a, t - .5 / m / 3), P(a, t + .5 / m / 3)
            ln = .12 + .06 * r.random() + .03 * (i % 2)
            F.bar(w, p - (0, ln / 2, 0), e - (0, ln / 2, 0), ln, .022, (FADED, CLOTH, DUSTY)[int(r.integers(3))], anchor=air, ext=.006)


def goods(fr):
    """中舱一桌两墩，桌上酒壶瓷盏；前舱茗炉与酒坛（《長物志》：前仓「置壺榼、茗爐、茶具之屬」）"""
    H.table(fr, 0, -2, w=.95, d=.95, h=.66, y=0, wood="spruce_planks")
    for st, x, y, z, *s in (("brown_terracotta", .12, .76, -2.1, .17, .2, .17), ("brown_terracotta", .12, .9, -2.1, .07, .1, .07),
                            ("smooth_quartz", -.2, .69, -1.85, .1, .06, .1), ("smooth_quartz", -.15, .69, -2.25, .1, .06, .1)):
        B(fr, st, x, y, z, *s)
    for z in (-.9, -3.1):
        F.prism8(fr, "packed_mud", (.5, .22, .5 + z), .44, .44, anchor=(.5, .8, .5 + z))
    F.prism8(fr, "brown_terracotta", (-.55, .27, 1.55), .46, .54, anchor=(-.5, .8, 1.5))
    B(fr, "red_wool", -1.05, .58, 1.05, .3, .1, .3, 20)
    B(fr, "mud_bricks", -1.0, .2, 1.75, .42, .4, .42)
    B(fr, "polished_blackstone", -1.0, .5, 1.75, .22, .2, .22, 30)
    r = rand("舱板苔")
    for x, z in ((-1, 5), (-1, -5), (0, -5), (1, -4)):                     # 船头船尾没人踩的角上，舱板返了苔，一小摊一小摊的
        for _ in range(5):
            a, b, c = x + r.normal(0, .22), z + r.normal(0, .28), r.uniform(.10, .26)
            B(fr, "moss_block" if r.random() < .4 else "green_terracotta", a, .007 + .002 * _, b, c, .014, c * r.uniform(.5, 1.4), int(r.integers(90)))


def skiff(w, cx, cz, yaw, post):
    """柳下的小船（补建，原文没有）：丈余长、三尺阔；蓝布长幔前面两根竹柱撑着，一路斜到船尾。post 是系缆的那块岸石"""
    fr, y0 = F._World(w), P.GRASS                                           # y0 是舱板面，刚露出水
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    at = lambda x, y, z: (cx + c * x + s * z, y0 + y, cz - s * x + c * z)

    def put(st, x, y, z, sx, sy, sz, pitch=0, roll=0):
        F.box(fr, st, at(x, y, z), (sx, sy, sz), yaw, pitch, roll, anchor=at(x * .5, .9, z))

    def bar(st, a, b, tall, deep):
        F.bar(w, at(*a), at(*b), tall, deep, st, anchor=at(0, .9, (a[2] + b[2]) / 2), ext=.01)
    line = ((-2.2, .38, .46), (-1.1, .54, .30), (1.1, .54, .30), (2.3, .34, .52))
    for k in (-1, 1):
        for (z0, h0, t0), (z1, h1, t1) in zip(line, line[1:]):
            bar(f"{GREY}[axis=x]", (k * h0, t0 - .285, z0), (k * h1, t1 - .285, z1), .57, .06)      # 船帮吃水一掌
        bar(CANE, (k * .5, .18, 1.0), (k * .5, 1.53, 1.0), .055, .055)
    put(WOOD, 0, -.02, 0, 1.04, .06, 2.5)
    for z, k in ((1.72, 1), (-1.65, -1)):
        put(WOOD, 0, .06, z, .9, .06, 1.2, -k * 9)
    put(WOOD, 0, .235, 2.33, .76, .59, .06)
    put(WOOD, 0, .185, -2.23, .84, .59, .06)
    put(WOOD, 0, .26, -.2, 1.02, .05, .3)
    bar(CANE, (-.6, 1.5, 1.0), (.6, 1.5, 1.0), .05, .05)
    sheet(w, rand("小船布", 1), lambda a, t: at(a * .63, 1.52 - .85 * t - .12 * 4 * t * (1 - t) * (1 - .3 * a * a), 1.0 - 2.9 * t), 6, at(0, 1.9, -.4), torn={(5, 5), (5, 4)})
    # 缆：船头一根细绳，松松地搭到岸石上
    px, pz = post
    w.set(px, P.GRASS, pz, "andesite")
    F.box(fr, "andesite", (px + .55, P.GRASS + 1.25, pz + .5), (.34, .5, .3), 20)
    a, b = at(0, .5, 2.28), (px + .62, P.GRASS + 1.36, pz + .42)
    m = tuple((p + q) / 2 - (.28 if i == 1 else 0) for i, (p, q) in enumerate(zip(a, b)))
    for p, q in ((a, m), (m, b)):
        F.bar(w, p, q, .035, .035, "light_gray_wool", anchor=(m[0], P.GRASS + 1.2, m[2]))
    x, z = int(cx), int(cz)
    w.keep_clear(x - 1, P.GRASS, z - 2, x + 2, P.GRASS + 2, z + 2)


STOP = (6, 0, -5, 60, -2)                                   # 导览站在长堤上：画船横在翠轩前
VIEWS = [
    (48.5, -58.4, 41.5, 60, -2, 66),                   # 堤上看船：画船横在翠轩前
    (27, -58.4, 41, 290, 7, 62, "overcast"),           # 轩前平台望船：「雨絲風片」
    (44.5, -58.4, 54.5, 160, 6, 66),                   # 船尾：长幔、橹、脱了榫的栏杆
    (44, -58.4, 60, 119, 1, 42),                       # 听雨轩前的路上望柳下小船，后面是翠轩
]
