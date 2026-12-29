"""庵里的供具与铺设：神位牌、神龛与天宫、雲霞㡠、桌围、净瓶残梅、金字经、长明灯、钟、鼓、旛幢、招旛、梅花纸帐、春容。

《魂遊》那一夜殿里点到的东西都在这里：「鋪了些雲霞㡠」「再看這青詞上」「再瞧這淨瓶中，咳，便是俺那塚上殘梅哩」「斷鼓零鐘金字經」「閃搖搖春殿燈」，
《秘議》又补了位置：「高處玉天金闕，下面東嶽夫人，南斗真妃」。是座道观：供神像、青词、三清，桌围上绣太极八卦，不照佛寺摆。
器物的尺寸照《長物志》卷七、卷十与《遵生八牋》；神像不塑，画在绢上挂起来，是道观里做道场的神轴；原文没有说是塑是画。
每件都放在一个「座」（furniture.Spot）上，自己的坐标：u 向右、v 向上、t 朝前。
"""

import math

import numpy as np

from core.rand import rng as rand
from kit import fine as F
from kit import furniture as U
from kit import letters
from kit import painting as D

LACQ, DARK, GILT, GOLD = "stripped_mangrove_wood[axis=x]", "stripped_dark_oak_wood[axis=x]", "yellow_terracotta", "raw_gold_block"      # 朱漆、乌木、旧金、贴金
TEAL, GLAZE, INDIGO, CREAM = "warped_planks", "dark_prismarine", "blue_terracotta", "bone_block[axis=x]"                               # 石绿、琉璃、绀青、粉
INK, BRONZE = "black_concrete_powder", "gray_terracotta"
PETAL = ("red_terracotta", "pink_terracotta", "red_terracotta", "cherry_planks")


def script(s, text, c, size, state, down=True, gap=1.04, lift=.006):
    """一行小字：c 是头一个字的中心（座上的坐标），down 竖排"""
    e = [s.M @ np.array(v, float) for v in ((1, 0, 0), (0, 1, 0))]
    letters.write(s.w, text, s.pt(*c), (-e[1] if down else -e[0]) * size * gap, e[0], e[1], size, state, lift, anchor=s.at)


# ─────────────────────────── 供具 ───────────────────────────

def tablet(s, text, w=.36, h=1.08, size=.128, ink=INK, face=CREAM, body=DARK):
    """神位牌：三层座、牌身、云头牌额，两边一溜云耳。粉面墨书，竖排"""
    for y, h0, a, d in ((.025, .05, w + .20, .24), (.085, .07, w + .08, .17), (.140, .04, w + .16, .21)):
        s.box(body, (0, y, 0), (a, h0, d))
    for a in (-1, 1):
        s.box(GILT, (0, .085, a * .086), (w + .04, .014, .004))
    lo, hi = .16, h - .13
    s.box(body, (0, (lo + hi) / 2, 0), (w, hi - lo, .055))
    s.box(face, (0, (lo + hi) / 2, .029), (w - .115, hi - lo - .07, .006))
    s.rim_up(GILT, (0, (lo + hi) / 2, .031), w - .075, hi - lo - .030, .018, .012)
    for a in (-1, 1):                                                        # 云耳：上下各一簇卷云，当中留直边
        for y, k, o in ((.055, .135, .020), (.155, .110, .012), (.240, .080, 0), (.440, .076, 0), (.525, .100, .010), (.615, .118, .014)):
            q = s.on(a * (w / 2 + o), lo + y * (hi - lo) / .66, 0, pitch=90)
            q.round(GILT, (0, 0, 0), k, .030, 4)
            q.round(body, (0, 0, 0), k - .018, .040, 4)
            q.round(GILT, (0, 0, 0), k * .34, .044, 3)
    for u, y, k in ((-.10, .015, .115), (.10, .015, .115), (0, .045, .16)):   # 牌额：三朵云，当中一颗珠
        q = s.on(u, hi + y, 0, pitch=90)
        q.round(GILT, (0, 0, 0), k, .050, 4)
        q.round(body, (0, 0, 0), k - .022, .062, 4)
    s.on(0, hi + .045, .034, pitch=90).round("red_concrete", (0, 0, 0), .052, .014, 4)
    n = len(text)
    script(s, text, (0, (lo + hi) / 2 + (n - 1) / 2 * size * 1.04, .032), size, ink)


def plum(s, y, k=1., seed=0):
    """净瓶里的半枝残梅：老枝三折，两根岔，开着六七朵，掉了的只剩萼。「殘梅半枝紅蠟裝」「身似殘梅樣，有水無根」（魂遊）"""
    r, bark = rand("残梅", seed), "brown_terracotta"
    limbs = [([(0, y - .10, 0), (.03, y + .10, .01), (-.07, y + .24, .03), (.02, y + .40, .02), (-.05, y + .58, .05), (-.03, y + .70, .06)], .017, .007),
             ([(-.07, y + .24, .03), (-.20, y + .33, .05), (-.24, y + .45, .06), (-.34, y + .52, .05)], .011, .005),
             ([(.02, y + .40, .02), (.14, y + .46, -.02), (.20, y + .58, -.01)], .010, .005)]
    for pts, t0, t1 in limbs:
        s.bend(bark, [(u * k, y + (v - y) * k, t * k) for u, v, t in pts], t0, t1, up=(0, 0, 1))
    spots = [(1, .95, 1), (1, .52, 1), (2, .98, 1), (0, .97, 1), (0, .66, 1), (0, .80, 0), (2, .45, 1), (1, .74, 0), (0, .40, 0), (2, .72, 0)]
    for i, (n, q, open_) in enumerate(spots):
        pts = limbs[n][0]
        j = min(int(q * (len(pts) - 1)), len(pts) - 2)
        p = [a + (b - a) * (q * (len(pts) - 1) - j) for a, b in zip(pts[j], pts[j + 1])]
        f = s.on(p[0] * k, y + (p[1] - y) * k, p[2] * k + .012, turn=r.uniform(-50, 50), pitch=r.uniform(35, 90))
        if not open_:                                                        # 花苞，或只剩花萼
            f.round("red_terracotta", (0, .012, 0), .022, .022, 3)
            continue
        for a in range(5):                                                   # 五瓣
            g = f.on(0, 0, 0, 72 * a)
            g.box(PETAL[(i + a) % 4], (0, .003 + .001 * (a % 2), .021), (.030, .005, .034))
        f.box("yellow_terracotta", (0, .010, 0), (.015, .010, .015))


def petals(s, w, d, n, seed=0, size=(.030, .048), skip=()):
    """散落的梅瓣：「就將梅花散在經臺之上」（魂遊）。skip 是要让开的几块（u0, t0, u1, t1）"""
    r, k = rand("梅瓣", seed, w, d), 0
    for _ in range(n * 6):
        u, t = r.uniform(-w / 2, w / 2), r.uniform(-d / 2, d / 2)
        if any(a < u < c and b < t < e for a, b, c, e in skip):
            continue
        q = r.uniform(*size)
        s.on(u, .003 + .0012 * (k % 4), t, r.uniform(0, 180), r.uniform(-9, 9), r.uniform(-9, 9)).box(PETAL[k % 4], (0, 0, 0), (q, .0035, q * .78))
        k += 1
        if k == n:
            return


def sutra(s, n=7, w=.135, d=.34):
    """金字经：经折装一卷，绀青纸，泥金字，摊开几折。「斷鼓零鐘金字經」（魂遊）"""
    x = -(n - 1) * w * .49
    for i in range(n):
        q = 1 if i % 2 else -1
        p = s.on(x + i * w * .98, .016, 0, roll=q * 11)
        p.box(INDIGO, (0, 0, 0), (w, .006, d))
        for j in range(4):
            p.box(GILT, (-w * .34 + w * .225 * j, .0036, .004 * (j % 2)), (.0085, .0012, d * (.80 if j != 2 or i % 3 else .46)))
        for a in (-1, 1):
            p.box(GILT, (0, .0036, a * (d / 2 - .012)), (w, .0012, .004))
    for a in (-1, 1):                                                        # 前后两块包绢的面板
        s.box(LACQ, (a * (n * w * .49 + .062), .010, 0), (.13, .020, d + .012))


def ding(s, k=1., state=BRONZE, sticks=3):
    """供桌上的香炉：鼎形，三足、两只立耳，腹上一道回纹。炉灰里插三炷香"""
    for q in range(3):
        a = math.radians(90 + 120 * q)
        c, e = k * math.cos(a), k * math.sin(a)
        s.bend(state, [(.080 * c, .10 * k, .080 * e), (.108 * c, .055 * k, .108 * e), (.095 * c, 0, .095 * e)], .042 * k, .026 * k, up=(e, 0, -c))
    for y0, y1, d in ((.07, .10, .20), (.10, .17, .27), (.17, .225, .29), (.225, .245, .24), (.245, .265, .295)):
        s.round(state, (0, (y0 + y1) / 2 * k, 0), d * k, (y1 - y0) * k, 4, 11)
    for i in range(8):                                                       # 腹上的凸纹
        c = s.on(0, .145 * k, 0, 11 + 45 * i)
        c.box(GILT, (0, 0, .1385 * k), (.060 * k, .030 * k, .006))
    for a in (-1, 1):
        s.bend(state, [(a * .118 * k, .25 * k, 0), (a * .150 * k, .31 * k, 0), (a * .150 * k, .37 * k, 0)], .034 * k, .030 * k, flat=.8, up=(0, 0, 1))
    s.round("light_gray_concrete_powder", (0, .266 * k, 0), .25 * k, .006, 4, 11)
    for i in range(sticks):
        u = (i - (sticks - 1) / 2) * .045 * k
        s.bar("red_terracotta", (u, .26 * k, 0), (u * 1.5, .26 * k + .23, .004 * i), .0065, up=(0, 0, 1))
        s.bar("light_gray_concrete", (u * 1.5, .26 * k + .23, .004 * i), (u * 1.54, .26 * k + .247, .004 * i), .0070, up=(0, 0, 1))


def magpie(s, k=1.):
    """鹊尾炉：小香炉安一条长柄，柄尾像喜鹊尾巴，拿在手里行香，不用时平放在案上。「南枝外有鵲鑪香」（魂遊）。柄朝 +u"""
    s.round(BRONZE, (0, .008, 0), .092 * k, .016, 3)
    s.round(BRONZE, (0, .030, 0), .036 * k, .030, 2)
    s.round(GILT, (0, .072, 0), .098 * k, .056, 3)
    s.round("gray_terracotta", (0, .101, 0), .084 * k, .006, 3)
    s.bend(GILT, [(.045 * k, .080, 0), (.13 * k, .094, 0), (.28 * k, .070, 0), (.36 * k, .040, 0)], .020, .016)
    for a in (-1, 0, 1):                                                     # 尾羽三岔，搭在案面上
        s.bar(GILT, (.355 * k, .042, 0), ((.440 + .025 * (a == 0)) * k, .010, a * .034 * k), .024, .008)
    s.bar("red_terracotta", (.006, .100, .004), (.010, .215, .006), .007)


def plate(s, fruit="pink_terracotta", state="white_concrete", d=.20):
    """高足盘，堆几只桃子"""
    s.round(state, (0, .012, 0), d * .50, .020, 4)
    s.round(state, (0, .045, 0), d * .26, .060, 3)
    s.round(state, (0, .084, 0), d, .018, 4)
    for u, v, t in ((-.045, .118, .030), (.045, .118, .028), (0, .118, -.045), (0, .168, .004)):
        s.round(fruit, (u, v, t), .072, .056, 4)
        s.round("cherry_planks", (u, v + .026, t), .046, .018, 3)


def qing(s):
    """铜磬一口，垫着锦垫，旁边搁一根槌：「歸天磬響」（魂遊）"""
    s.round("red_terracotta", (0, .022, 0), .27, .040, 4)
    s.round("yellow_terracotta", (0, .044, 0), .22, .010, 4)
    for y0, y1, d in ((.048, .070, .12), (.070, .115, .19), (.115, .185, .225), (.185, .200, .24)):
        s.round(BRONZE, (0, (y0 + y1) / 2, 0), d, y1 - y0, 4, 11)
    s.round("black_concrete", (0, .2006, 0), .205, .0015, 4, 11)
    s.on(.21, 0, .04, 74).bar(DARK, (-.12, .012, 0), (.10, .012, 0), .015)
    s.on(.21, 0, .04, 74).bar("red_terracotta", (.10, .014, 0), (.15, .014, 0), .030)


# ─────────────────────────── 太极八卦桌围 ───────────────────────────

GUA = ((1, 0, 1), (0, 0, 0), (1, 1, 0), (1, 1, 1), (0, 1, 0), (0, 0, 1), (1, 0, 0), (0, 1, 1))      # 离坤兑乾坎艮震巽，从上顺着转；每卦从里往外


def bagua(m, c, R, line=GILT, light=CREAM, dark="black_concrete"):
    """后天八卦围着一个太极，m 是画纸"""
    n, q = 16, R * .40
    m.disc(line, c, q * 2.22)
    m.disc(dark, c, q * 2)
    us = [-math.cos(math.pi * i / n) for i in range(n + 1)]
    m.fill(light, [(c[0] + q * u, c[1] + q * math.sqrt(max(0, 1 - u * u))) for u in us],
           [(c[0] + q * u, c[1] + q * math.copysign(math.sqrt(max(0, .25 - (abs(u) - .5) ** 2)), u)) for u in us])
    m.disc(dark, (c[0] - q / 2, c[1]), q * .30)
    m.disc(light, (c[0] + q / 2, c[1]), q * .30)
    for i, gua in enumerate(GUA):
        a = math.radians(90 - 45 * i)
        e, f = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        for j, solid in enumerate(gua):
            p = R * (.60 + .165 * j)
            for k0, k1 in (((-1, 1),) if solid else ((-1, -.16), (.16, 1))):
                h = R * .23
                m.strip(line, (c[0] + e[0] * p + f[0] * h * k0, c[1] + e[1] * p + f[1] * h * k0), (c[0] + e[0] * p + f[0] * h * k1, c[1] + e[1] * p + f[1] * h * k1), R * .085)


def scud(m, c, k, ink, line, flip=1):
    """一朵如意云：三个圆头，拖一条尾巴"""
    P = D._turn(c, k, 0, flip)
    m.blade(ink, [P(-.95, -.10), P(-.55, -.16), P(-.15, -.12), P(.25, -.06)], .16 * k)
    for x, y, d in ((.0, .04, .46), (.34, -.02, .40), (.17, .26, .42)):
        m.disc(ink, P(x, y), d * k)
    for x, y, d, a in ((.0, .04, .30, 40), (.34, -.02, .26, 160), (.17, .26, .27, 90)):
        pts = [P(x + d * .5 * math.cos(math.radians(a + t)), y + d * .5 * math.sin(math.radians(a + t))) for t in range(0, 271, 54)]
        m.line(line, pts, .034 * k, .020 * k)


def frontal(s, w, h, field="red_terracotta", band=TEAL, line=GILT):
    """桌围：一幅绣帷挂在供桌前脸，上头一道横帔，当中太极八卦，两边云朵，脚下一排海水。原点是桌沿正中，往下挂 h"""
    b = D.Board(s.fr, (0, 0, 0))
    b.w, b.o, b.u, b.v, b.n, b.at = s.w, s.pt(0, 0, 0), s.M[:, 0], s.M[:, 1], s.M[:, 2], s.at
    b.slab(field, (0, -h / 2), (w, h), 0, .012)
    m = D.Sheet(w, h, "桌围")
    for y in (.020, h - .185):
        m.strip(line, (.02, y), (w - .02, y), .012)
    for x in (.020, w - .020):
        m.strip(line, (x, .02), (x, h - .18), .012)
    bagua(m, (w / 2, (h - .16) * .52), (h - .16) * .42, line)
    for a in (-1, 1):
        scud(m, (w / 2 + a * w * .305, h * .50), h * .23, line, field, a)
        scud(m, (w / 2 + a * w * .415, h * .26), h * .15, line, field, -a)
        scud(m, (w / 2 + a * w * .205, h * .20), h * .13, line, field, a)
    b.paint(m, (0, -h / 2), .012)
    b.slab(band, (0, -.080), (w + .03, .160), .012, .024)                    # 横帔
    n = max(6, round(w / .19))
    for i in range(n):                                                       # 帔脚一片一片的垂头，坠着流苏
        u = -w / 2 + w * (i + .5) / n
        b.slab((LACQ, "cyan_terracotta")[i % 2], (u, -.180), (w / n * .86, .070), .010, .022)
        b.slab((LACQ, "cyan_terracotta")[i % 2], (u, -.213), (w / n * .50, .050), .0095, .0215, 45)
        b.slab(line, (u, -.262), (.012, .050), .012, .020)
    for y in (-.012, -.146):
        b.slab(line, (0, y), (w + .03, .010), .024, .027)
    for i in range(n - 1):
        b.slab(line, (-w / 2 + w * (i + 1) / n, -.080), (.044, .044), .024, .027, 45)


# ─────────────────────────── 神龛：「高處玉天金闕，下面東嶽夫人，南斗真妃」（秘議） ───────────────────────────

def tiled(s, u, v, t, w, d, h, tile=GLAZE, line=GILT, out=.055):
    """一小片琉璃顶：前坡、两头的坡、起翘的戗脊、正脊上一对吻。(u, v) 是檐口正中，t 是脊的进深"""
    W, G = w / 2 + out, d / 2 + out
    top, a = W - G * .75, math.degrees(math.atan2(h, G))
    s.box(tile, (u, v + h / 2, t + G / 2), (2 * W - G * .7, .018, math.hypot(G, h)), pitch=a)
    for q in (-1, 1):
        s.box(tile, (u + q * (W - G * .42), v + h * .44, t + .01), (math.hypot(G * .8, h), .017, G * 1.1), roll=-q * math.degrees(math.atan2(h, G * .8)))
        hip = (top, h, 0), (W - G * .22, h * .26, G * .74), (W, h * .05, G), (W + .030, h * .20, G + .028), (W + .044, h * .44, G + .040)
        s.bend(line, [(u + q * a_, v + b_, t + c_) for a_, b_, c_ in hip], .020, .012, ext=.2)
        s.bend(line, [(u + q * top, v + h + .008, t), (u + q * (top + .012), v + h + .050, t), (u + q * (top - .012), v + h + .078, t)], .026, .012, up=(0, 0, 1))
    n = max(5, round(2 * W / .055))
    for i in range(1, n):                                                    # 瓦垄
        x = -W + 2 * W * i / n
        k = min(1., (W - abs(x)) / (G * .75))                                # 靠两头的几垄短，到戗脊为止
        s.bar(line if i % 4 == 0 else tile, (u + x, v + .014, t + G), (u + x, v + .014 + h * k, t + G * (1 - k)), .012, .016, up=(0, 1, .4))
    s.box(line, (u, v + h + .012, t), (2 * top + .03, .030, .026))
    s.box(line, (u, v - .010, t + G - .012), (2 * W - .03, .014, .016))
    for i in range(max(3, round(w / .085))):                                 # 檐下一排斗栱
        x = -w / 2 + w * (i + .5) / max(3, round(w / .085))
        s.box((TEAL, LACQ)[i % 2], (u + x, v - .036, t + d / 2 + .012), (.040, .036, .050))


def immortal(s, robe, beard, k=1.):
    """一尊坐像：金面，不画眉眼；道冠、长须、大袖，背后一圈圆光"""
    s.on(0, .245 * k, -.045 * k, pitch=90).round(GILT, (0, 0, 0), .185 * k, .008, 4)
    s.on(0, .245 * k, -.040 * k, pitch=90).round("smooth_sandstone", (0, 0, 0), .150 * k, .008, 4)
    s.box(GOLD, (0, .125 * k, -.055 * k), (.200 * k, .250 * k, .018))
    s.round(GLAZE, (0, .015 * k, 0), .255 * k, .030 * k, 4)
    for y, d, h in ((.055, .225, .050), (.105, .180, .060), (.158, .140, .055), (.193, .118, .026)):
        s.round(robe, (0, y * k, 0), d * k, h * k, 4)
    for a in (-1, 1):                                                        # 两只大袖合在胸前
        s.bend(robe, [(a * .060 * k, .188 * k, .010 * k), (a * .092 * k, .130 * k, .050 * k), (a * .020 * k, .120 * k, .096 * k)], .050 * k, .060 * k)
        s.bar(GILT, (a * .028 * k, .092 * k, .100 * k), (a * .022 * k, .150 * k, .100 * k), .012 * k, up=(1, 0, 0))
        s.bar(CREAM, (a * .030 * k, .208 * k, .046 * k), (0, .165 * k, .062 * k), .014 * k, up=(0, 0, 1))
    s.round("smooth_sandstone", (0, .236 * k, .004 * k), .066 * k, .064 * k, 4)
    s.round("black_terracotta", (0, .266 * k, -.004 * k), .068 * k, .026 * k, 4)
    s.box(GOLD, (0, .292 * k, 0), (.034 * k, .032 * k, .022 * k))
    s.box(beard, (0, .200 * k, .040 * k), (.022 * k, .050 * k, .010 * k), pitch=-8)


def hall_of(s, u, v, t, w, d, h, who=None, tiers=1):
    """天宫里的一座小殿：座子垫高一截（人在底下仰着看，坐像才不被栏杆挡住），金柱，后壁一片暗赭，坐着一尊像"""
    s.box(CREAM, (u, v + .060, t), (w + .04, .120, d + .05))
    s.box(LACQ, (u, v + .112, t), (w + .07, .018, d + .08))
    for i in range(round(w / .10)):                                          # 座子上的壶门
        s.box("red_terracotta", (u - w / 2 + w * (i + .5) / round(w / .10), v + .055, t + d / 2 + .026), (.060, .060, .006))
    v += .120
    s.box("brown_terracotta", (u, v + h / 2, t - d / 2 + .010), (w, h, .014))
    xs = (-1, 1) if w < .7 else (-1, -.56, .56, 1)
    for a in xs:
        s.box(GOLD, (u + a * (w / 2 - .018), v + h / 2, t + d / 2 - .018), (.024, h, .024))
    s.box(TEAL, (u, v + h - .026, t + d / 2 - .018), (w, .036, .020))
    s.box(GILT, (u, v + h - .049, t + d / 2 - .016), (w - .05, .010, .020))
    if who:
        immortal(s.on(u, v, t - .01), *who, k=(h - .060) / .33)
    tiled(s, u, v + h + .055, t, w, d, .115)
    if tiers > 1:
        y, w2 = v + h + .165, w * .62
        s.box("brown_terracotta", (u, y + .06, t), (w2 - .02, .12, d * .5))
        for i in range(5):
            s.box(GOLD, (u + (i - 2) * (w2 - .04) / 4, y + .06, t + d * .25 + .005), (.018, .12, .016))
        tiled(s, u, y + .165, t, w2, d * .62, .125)


def heaven(s, w=3.4, d=.44):
    """玉天金阙：云头上托着一座平台，当中正殿两重檐，左右各一座配殿，两头一对阙，坐的是三清。「守著三清像，換水添香」（旁疑）"""
    s.box(LACQ, (0, .020, 0), (w, .040, d))
    s.box(GILT, (0, .032, d / 2 + .003), (w, .012, .008))
    t, n = -.02, round(w / .13)
    hall_of(s, 0, .04, t, .82, .32, .47, ("yellow_terracotta", "light_gray_concrete"), 2)
    for a, robe, beard in ((-1, "cyan_terracotta", "black_terracotta"), (1, "red_terracotta", "white_concrete")):
        hall_of(s, a * .85, .04, t, .58, .30, .41, (robe, beard))
        for y, k in ((.17, .24), (.42, .19)):                                # 阙：上下两层，越往上越小
            s.box("brown_terracotta", (a * 1.46, .04 + y, t), (k - .03, .26, k - .03))
            for b in (-1, 1):
                s.box(GOLD, (a * 1.46 + b * (k / 2 - .02), .04 + y, t + k / 2 - .02), (.020, .26, .020))
            s.box(LACQ, (a * 1.46, .04 + y - .02, t + k / 2 - .016), (k - .08, .15, .012))
        tiled(s, a * 1.46, .325, t, .20, .20, .070, out=.045)
        tiled(s, a * 1.46, .640, t, .16, .16, .100, out=.050)
        for c, k in ((.475, .11), (1.235, .13), (1.62, .10)):                # 殿与殿之间一截栏杆
            for y in (.075, .120):
                s.box(TEAL, (a * c, y, d / 2 - .02), (k, .014, .012))
            for b in (-1, 1):
                s.box(GILT, (a * c + b * k / 2, .090, d / 2 - .02), (.016, .100, .016))
    m = D.Sheet(w + .10, .34, "云")                                          # 台下的云，雕成镂空的一片
    tones = ("clay", "cyan_terracotta"), ("smooth_sandstone", GILT), ("pink_terracotta", "red_terracotta")
    for i in range(9):
        x, q = .16 + (w - .22) * i / 8, 1 if i % 2 else -1
        scud(m, (x, .10 + .04 * (i % 2)), .30 + .07 * m.r.random() - .05 * (i % 2), *tones[i % 3], q)
    m.carve(s.w, s.pt(-m.w / 2, -.25, d / 2 + .035), s.M[:, 0], s.M[:, 1], .022, s.at)
    for i in range(1, n):
        s.box(GILT, (-w / 2 + w * i / n, -.014, d / 2 - .010), (.030, .028, .030))


def goddess(name):
    """雲霞㡠：绢上一位女仙，凤冠、大袖、执圭，立在云头。東嶽夫人绛衣，身后是山；南斗真妃翠衣，头上六颗星"""
    east = name == "東嶽夫人"
    robe, shade, panel, scarf = (LACQ, "brown_terracotta", TEAL, "clay") if east else (TEAL, GLAZE, LACQ, "pink_terracotta")
    m = D.Sheet(.82, 1.56, name)
    P = lambda x, y: (.41 + x, .17 + y)
    for y0, y1, ink in ((1.06, 1.56, "birch_planks"), (.60, 1.06, "stripped_birch_wood[axis=x]"), (.0, .30, "birch_planks")):       # 绢旧了，上下都发黄
        m.quad(ink, (.41, (y0 + y1) / 2), (.82, 0), (0, y1 - y0))
    if east:                                                                 # 泰山：三峰，青绿
        for a, b, pk, ink in ((.03, .44, ((.03, 1.18), (.20, 1.42), (.30, 1.34), (.44, 1.20)), "cyan_terracotta"), (.40, .79, ((.40, 1.20), (.56, 1.36), (.67, 1.47), (.79, 1.22)), GLAZE)):
            top = D._ridge(m, a, b, pk, .006, 12)
            m.fill(ink, top, [(u, 1.14) for u, _ in top])
            m.line(GILT, top, .006)
    else:                                                                    # 南斗六星：斗四星、柄两星
        six = ((.10, 1.40), (.22, 1.46), (.36, 1.42), (.46, 1.49), (.62, 1.46), (.60, 1.36))
        m.line(GILT, six, .005, ext=0)
        for c in six:
            m.disc("red_concrete", c, .044)
            m.disc(GOLD, c, .030)
    blue, pink = ("clay", "cyan_terracotta"), ("pink_terracotta", "red_terracotta")
    for x, y, k, ink, q in ((.13, 1.16, .16, blue, 1), (.70, 1.12, .17, pink, -1), (.10, .92, .12, pink, 1), (.74, .84, .12, blue, -1)):
        scud(m, (x, y), k, *ink, q)
    m.disc(GILT, P(0, .985), .350)                                           # 圆光
    m.disc("smooth_sandstone", P(0, .985), .325)
    m.disc(D.LEAF, P(0, .985), .290)
    for q in (-1, 1):                                                        # 帔帛：从肩后绕出来，垂在两边
        X = lambda *p, q=q: [P(q * x, y) for x, y in p]
        m.line(scarf, D._curve(X((.10, .84), (.27, .78), (.31, .58), (.24, .42), (.30, .24), (.34, .06), (.27, -.05)), 2), .034, .026)
        m.line(GILT, D._curve(X((.115, .855), (.285, .79), (.327, .58), (.257, .42), (.317, .24), (.357, .06)), 2), .005)
    xs = (-.255, -.215, -.17, -.135, -.10, -.05, 0, .05, .10, .135, .17, .215, .255)                     # 长衣：肩窄摆宽
    top = (.055, .20, .40, .80, .845, .875, .88, .875, .845, .80, .40, .20, .055)
    low = (.030, .012, .004, 0, .006, .012, .016, .012, .006, 0, .004, .012, .030)
    m.fill(robe, [P(x, y) for x, y in zip(xs, top)], [P(x, y) for x, y in zip(xs, low)])
    for x0, x1, y in ((-.10, -.205, .40), (-.075, -.150, .36), (.075, .150, .36), (.10, .205, .40)):       # 裙褶
        m.leaf(shade, P(x0, y), P(x1, .02), .022)
    m.line(GILT, [P(x, y + .012) for x, y in zip(xs, low)], .014)
    m.fill(panel, [P(-.055, .52), P(.055, .52)], [P(-.066, .040), P(.066, .040)])                      # 蔽膝
    for x in (-.060, .060):
        m.strip(GILT, P(x * .92, .52), P(x * 1.1, .040), .007)
    for y in (.11, .22, .33, .44):
        m.spot(GILT, P(0, y), .034, 45)
        m.spot(panel, P(0, y), .016, 45)
    for q in (-1, 1):                                                        # 大袖
        U_, L_ = ((.020, .610), (.075, .690), (.120, .800), (.165, .775), (.205, .640), (.232, .520)), ((.020, .515), (.075, .420), (.120, .330), (.165, .290), (.205, .330), (.232, .470))
        m.fill(robe, [P(q * x, y) for x, y in U_], [P(q * x, y) for x, y in L_])
        m.line(GILT, [P(q * x, y) for x, y in L_], .012)
        m.line(D.WHITE, [P(q * x, y + .020) for x, y in L_[:4]], .010)
        for a, b in (((.125, .760), (.150, .400)), ((.165, .700), (.190, .440)), ((.090, .640), (.105, .460))):
            m.leaf(shade, P(q * a[0], a[1]), P(q * b[0], b[1]), .016)
        m.strip(D.WHITE, P(q * .070, .868), P(q * .004, .735), .024)         # 交领
        m.strip(panel, P(q * .088, .856), P(q * .022, .725), .014)
        m.leaf(GILT, P(q * .012, .520), P(q * .050, .150), .016)             # 组绶
    m.strip(D.WHITE, P(0, .535), P(0, .765), .036)                           # 圭
    m.leaf(D.WHITE, P(0, .735), P(0, .805), .038)
    m.disc(D.WHITE, P(-.012, .575), .040)
    m.disc(D.WHITE, P(.012, .560), .038)
    m.strip(D.SHELL, P(0, .850), P(0, .910), .040)                           # 颈、面、发
    m.disc(D.INK, P(0, .985), .150, 1.02)
    for q in (-1, 1):
        m.disc(D.INK, P(q * .070, .960), .056, 1.35)
    m.disc(D.WHITE, P(0, .958), .112, 1.17)
    m.leaf(D.INK, P(-.052, 1.004), P(.052, 1.004), .030)
    for q in (-1, 1):                                                        # 眉眼只各一线
        m.strip(D.INK, P(q * .013, .972), P(q * .038, .976), .0042)
        m.strip(D.INK, P(q * .014, .956), P(q * .034, .957), .0052)
    m.spot("red_terracotta", P(0, .918), .011, 45)
    m.strip(GILT, P(-.074, 1.026), P(.074, 1.026), .020)                      # 凤冠
    m.disc(GILT, P(0, 1.062), .088, .92)
    m.disc("red_concrete", P(0, 1.058), .030)
    for q in (-1, 1):
        m.blade(GILT, [P(q * .022, 1.040), P(q * .070, 1.074), P(q * .118, 1.092), P(q * .150, 1.122)], .030)
        m.blade(GILT, [P(q * .030, 1.030), P(q * .080, 1.046), P(q * .125, 1.050)], .022)
        m.line(GILT, [P(q * .122, 1.052), P(q * .118, .990), P(q * .124, .925)], .0055)
        m.spot("red_concrete", P(q * .124, .918), .016, 45)
    for x, y, k, ink, q in ((-.19, -.055, .24, blue, 1), (.19, -.060, .24, blue, -1), (-.02, -.090, .26, pink, 1)):
        scud(m, P(x, y), k, *ink, q)
    for q in (-1, 1):
        m.disc("red_terracotta", P(q * .040, .004), .034, .7)
    m.strip(GILT, (.735, .985), (.735, 1.475), .126)                         # 榜题：朱地金字，写在画上
    m.strip("red_terracotta", (.735, .995), (.735, 1.465), .106)
    return m


def tent(s, name, h=1.86, w=.98):
    """挂起来的一幅神像：锦边，上下木轴"""
    m = goddess(name)
    k = (w - .13) / m.w
    b = D.Board.of(s, h - m.h * k / 2 - .10, 0)
    b.slab("brown_terracotta", (0, 0), (w, m.h * k + .20), 0, .010)
    b.slab(GILT, (0, 0), (m.w * k + .045, m.h * k + .045), .010, .0125)
    b.slab("smooth_sandstone", (0, 0), (m.w * k, m.h * k), .0125, .0150)
    b.paint(m, (0, 0), .0150, k)
    c = s.on((.735 - m.w / 2) * k, h - m.h * k / 2 - .10 + (1.402 - m.h / 2) * k, .0150 + 3 * D.STEP + .001)
    script(c, name, (0, 0, 0), .104 * k, "yellow_terracotta", gap=1.10, lift=.004)
    for y in (-1, 1):
        b.slab(DARK, (0, y * (m.h * k / 2 + .10)), (w + .06, .040), -.004, .034)


def niche(s, w=3.44, base=1., h=1.92, d=.46):
    """神龛：底下一座神台接供桌，两间各挂一位女仙，当中一条金云柱；上头横披、斗栱，托着天宫。s 立在后墙脚下正中，朝外"""
    top = base + h
    for i in (-1, 0, 1):                                                     # 神台
        s.box("brown_terracotta", (i * w / 3, base / 2, d / 2), (w / 3 - .004, base - .02, d - .04))
        s.rim_up(GILT, (i * w / 3, base / 2, d - .016), w / 3 - .16, base - .30, .016, .010)
    s.box(LACQ, (0, base + .025, d / 2), (w + .06, .050, d))
    s.box("brown_terracotta", (0, base + h / 2, .010), (w, h, .012))
    for a in (-1, 1):
        s.box(LACQ, (a * (w / 2 - .045), base + h / 2, d - .06), (.090, h, .090))
        s.box(LACQ, (a * (w / 2 - .020), base + h / 2, d / 2 - .03), (.030, h, d - .08))
        for y in (.10, h - .30):
            s.box(GOLD, (a * (w / 2 - .045), base + y, d - .06), (.100, .040, .100))
        s.box(LACQ, (a * .17, base + h / 2, d - .06), (.060, h, .060))
        tent(s.on(a * .86, base + .02, .030), ("東嶽夫人", "南斗真妃")[a < 0])
    c = D.Sheet(.27, h - .30, "云柱")                                        # 当中一条：绛地金云
    for i in range(6):
        scud(c, (.13 + .02 * (i % 2), .16 + .255 * i), .20, GILT, "brown_terracotta", 1 if i % 2 else -1)
    q = D.Board.of(s, base + h / 2 - .10, .025)
    q.slab(LACQ, (0, 0), (.30, h - .20), 0, .010)
    q.paint(c, (0, 0), .010)
    s.box(LACQ, (0, top - .035, d - .06), (w, .080, .080))
    s.box(TEAL, (0, top - .110, d - .06), (w - .10, .070, .040))
    s.box(GILT, (0, top - .152, d - .055), (w - .10, .012, .044))
    n = 14
    for i in range(n):                                                       # 欢门：一排垂头，坠流苏
        u, ink = -w / 2 + .10 + (w - .20) * (i + .5) / n, ("red_terracotta", "cyan_terracotta")[i % 2]
        s.box(ink, (u, top - .205, d - .055), ((w - .20) / n * .92, .100, .014))
        s.box(ink, (u, top - .255, d - .055), ((w - .20) / n * .60, (w - .20) / n * .60, .013), roll=45)
        s.box(GILT, (u, top - .345, d - .055), (.014, .070, .014))
    for a in (-1, 1):                                                        # 两边的幔，往柱上收
        U.cloth(s.on(a * (w / 2 - .215), 0, d - .115), .27, h - .24, "red_terracotta", 5, .026, top=top - .14, gather=.30, seed=3 + a)
        s.box(GILT, (a * (w / 2 - .19), base + .62, d - .110), (.22, .040, .080))
    for i in range(21):                                                      # 斗栱
        u = -w / 2 + .07 + (w - .14) * i / 20
        s.box((TEAL, LACQ)[i % 2], (u, top + .030, d - .045), (.070, .050, .090))
        s.box((LACQ, TEAL)[i % 2], (u, top + .075, d - .020), (.120, .040, .140))
        s.box(GILT, (u, top + .098, d - .012), (.120, .010, .150))
    heaven(s.on(0, top + .105, d / 2 + .02), w - .02, d + .06)
    p = s.on(0, top - .335, d + .020, pitch=-9)                              # 「玉天金闕」一块小匾
    p.box("black_terracotta", (0, .125, 0), (.74, .250, .026))
    p.rim_up(GOLD, (0, .125, .010), .78, .290, .030, .040)
    script(p, "玉天金闕", (.249, .125, .0135), .158, GOLD, down=False)


# ─────────────────────────── 钟、鼓、灯、旛 ───────────────────────────

def _stand(s, w, h, wood=LACQ):
    """钟架，门字形：两根立柱插在抱鼓墩里，上头一根弯梁，两头翘起来，梁下一道花牙"""
    x = w / 2 - .06
    for a in (-1, 1):
        s.box(wood, (a * x, h / 2, 0), (.075, h, .075))
        s.box(wood, (a * x, .055, 0), (.110, .110, .58))
        for b in (-1, 1):
            s.box(wood, (a * x, .26, b * .115), (.050, .34, .100), pitch=-b * 20)
            q = s.on(a * x, .150, b * .215, 90)
            for i, turn, t in F.slices(.150):
                q.box(wood, (0, 0, 0), (.150, t, .092 + .001 * i), roll=turn)
        s.box(GILT, (a * x, h - .10, 0), (.084, .030, .084))
    s.bend(wood, [(-w * .66, h + .115, 0), (-w * .56, h + .030, 0), (-w * .42, h, 0), (w * .42, h, 0), (w * .56, h + .030, 0), (w * .66, h + .115, 0)], .090, .090, ext=.12)
    s.box(wood, (0, h - .165, 0), (w - .12, .050, .050))
    for a in (-1, 1):
        s.box(TEAL, (a * (x - .13), h - .085, 0), (.18, .085, .022))
        s.box(TEAL, (a * (x - .055), h - .230, 0), (.050, .110, .022))
        s.bend(GILT, [(a * w * .66, h + .115, 0), (a * w * .70, h + .175, 0), (a * w * .655, h + .200, 0)], .040, .016, up=(0, 0, 1))


def bell(s, w=1.02, h=1.86):
    """钟架：一口铜钟，径半米；钟钮、两道弦纹、四个撞座、八瓣的口。旁边斜靠一根钟杵。「撲地香騰」「內鳴鐘鼓」（魂遊）"""
    _stand(s, w, h)
    top = h - .19
    s.bend(BRONZE, [(-.055, top - .130, 0), (-.050, top - .030, 0), (0, top + .005, 0), (.050, top - .030, 0), (.055, top - .130, 0)], .040, .040, ext=.25, up=(0, 0, 1))
    y, k = top - .130, 1.
    ring = ((0, .030, .20), (.030, .070, .30), (.070, .130, .365), (.130, .330, .395), (.330, .470, .415), (.470, .560, .450), (.560, .610, .500))
    for a, b, d in ring:
        s.round(BRONZE, (0, y - (a + b) / 2, 0), d * k, b - a + .002, 4, 11)
    for a, d in ((.135, .405), (.325, .412), (.475, .458), (.600, .512)):    # 弦纹
        s.round("brown_terracotta", (0, y - a, 0), d, .014, 4, 11)
    s.round("black_concrete", (0, y - .611, 0), .45, .002, 4, 11)
    for i in range(4):
        q = s.on(0, y - .400, 0, 90 * i)
        q.on(0, 0, .208, pitch=90).round("brown_terracotta", (0, .006, 0), .085, .018, 4)
        for a in (-1, 1):                                                    # 钟身上的竖格
            q.box("brown_terracotta", (a * .070, .165, .198), (.010, .180, .008))
    m = s.on(.36, 0, .20, 0, pitch=-13)                                      # 钟杵靠在柱上
    m.bar(DARK, (0, 0, 0), (0, 1.02, 0), .028, up=(0, 0, 1))
    m.round(DARK, (0, 1.06, 0), .080, .150, 4)


def drum(s, h=1.52, d=.80, deep=.56):
    """鼓架：一面朱漆大鼓，两头蒙皮，钉两圈铜钉，横搁在架上，鼓面朝人"""
    c = h - d / 2 - .02
    for a in (-1, 1):
        for b in (-1, 1):
            s.box(LACQ, (a * (d / 2 + .075), (c + .16) / 2, b * .20), (.060, c + .16, .060))
            s.box(GILT, (a * (d / 2 + .075), c + .175, b * .20), (.075, .035, .075))
        s.box(LACQ, (a * (d / 2 + .075), .050, 0), (.085, .100, .62))
        s.box(LACQ, (a * (d / 2 + .075), c - .02, 0), (.050, .070, .46))
        s.box(TEAL, (a * (d / 2 + .075), .42, 0), (.030, .080, .40))
    for b in (-1, 1):
        s.box(LACQ, (0, c - d / 2 - .045, b * .20), (d + .20, .060, .060))
        s.box(TEAL, (0, c - d / 2 - .120, b * .20), (d + .10, .085, .024))
        s.box(LACQ, (0, .20, b * .20), (d + .10, .050, .045))
    q = s.on(0, c, 0, pitch=90)                                              # 鼓身：中腰鼓出来
    for y, k in ((0, 1.), (-.13, .975), (.13, .975), (-.22, .93), (.22, .93)):
        q.round(LACQ, (0, y, 0), d * k, .14 if abs(y) < .2 else deep - .44, 4, 22.5)
    for a in (-1, 1):
        q.round("smooth_sandstone", (0, a * deep / 2, 0), d * .915, .020, 4, 22.5)
        for i in range(24):                                                  # 沿着鼓边一圈铜钉
            t = 15 * i + 7.5
            k = d * .5 * .915 / math.cos(math.radians((t % 45) - 22.5)) - .022
            q.on(0, a * (deep / 2 + .012), 0, -t).box(GILT, (k, 0, 0), (.022, .010, .022), 45)
    for u, t in ((-.05, .0), (.05, .01)):                                    # 一对鼓槌搁在鼓背上
        z = s.on(u, c + d / 2 + .012, t, 84)
        z.bar(DARK, (-.20, .010, 0), (.16, .010, 0), .020)
        z.round("red_terracotta", (.18, .014, 0), .044, .044, 3)


def ever(s, drop, oil="smooth_sandstone"):
    """长明灯：三根链子吊一只铜盏，盏里一汪油、一点灯火。原点是梁下的钩子，往下 drop 是灯盏的口。「閃搖搖春殿燈」（魂遊）"""
    a = -drop
    s.bar(BRONZE, (0, 0, 0), (0, a + .42, 0), .014, up=(1, 0, 0))
    s.round(GILT, (0, a + .41, 0), .10, .030, 4)
    for i in range(3):
        t = math.radians(120 * i + 30)
        s.bar(BRONZE, (.03 * math.cos(t), a + .41, .03 * math.sin(t)), (.155 * math.cos(t), a + .02, .155 * math.sin(t)), .011, up=(math.sin(t), 0, -math.cos(t)))
    for y, d in ((0, .34), (-.030, .355), (-.060, .32), (-.090, .24), (-.115, .13)):
        s.round(GILT if y == -.030 else BRONZE, (0, a + y, 0), d, .031, 4, 11)
    s.round(oil, (0, a + .012, 0), .285, .008, 4, 11)
    s.box("brown_terracotta", (0, a + .030, 0), (.012, .040, .012))
    s.bar(BRONZE, (0, a - .12, 0), (0, a - .20, 0), .020, up=(1, 0, 0))
    s.box("red_terracotta", (0, a - .27, 0), (.040, .15, .040), 45)
    flame(s, 0, a + .045, 0, 1.5)


def flame(s, u, v, t, k=1.):
    """一点灯火：自己发光"""
    q = s.pt(u, v, t)
    for y, w, h, st in ((.020, .020, .034, "shroomlight"), (.046, .013, .030, "ochre_froglight")):
        c = s.on(u, v + y * k, t, 45)
        F.place(s.w, st, c.pt(0, 0, 0), c.M, (w * k, h * k, w * k), s.at, light=(15, 15))
    return q


def pennant(s, h=1.9, w=.30, field="yellow_terracotta", trim="red_terracotta", seed=0):
    """殿里挂的繡旛：三角旛头、旛身几格、两条旛手、三条旛足。原点是挂钩，往下垂。「香靄繡旛幢」（魂遊）"""
    r, sway = rand("繡旛", seed), .020
    s.bar(DARK, (0, .0, 0), (0, -.10, 0), .010, up=(1, 0, 0))
    F.hook(s.w, s.pt(0, 0, 0), DARK, .010)
    for i in range(3):                                                       # 旛头：一层一层宽下来
        s.box((trim, field, trim)[i], (0, -.115 - .045 * i, 0), (w * (.34 + .33 * i), .046, .022 - .004 * i))
    s.box(DARK, (0, -.235, 0), (w + .10, .022, .026))
    n, y = 4, -.246
    p = (h - .62) / n
    for i in range(n):
        o, tilt = sway * math.sin(i * 1.3 + seed), 1.6 * math.cos(i * 1.3 + seed)
        s.box(field, (0, y - p / 2, o), (w, p + .004, .012), pitch=tilt)
        s.box(trim, (0, y - .014, o), (w + .012, .026, .018))
        s.on(0, y - p / 2, o + .007, pitch=90).round(TEAL, (0, 0, 0), w * .56, .004, 4)
        s.on(0, y - p / 2, o + .008, pitch=90).round(CREAM, (0, 0, 0), w * .40, .005, 4)
        s.box(trim, (0, y - p / 2, o + .010), (w * .19, w * .19, .006), roll=45)
        y -= p
    s.box(trim, (0, y - .012, 0), (w + .012, .026, .018))
    for a in (-1, 1):                                                        # 旛手
        ln = h * r.uniform(.44, .50)
        s.box(trim, (a * (w / 2 + .034), -.246 - ln / 2, .004), (.040, ln, .010))
        s.box(GILT, (a * (w / 2 + .034), -.246 - ln - .03, .004), (.018, .070, .012))
    for a in (-1, 0, 1):                                                     # 旛足
        s.box((TEAL, trim, TEAL)[a + 1], (a * w * .34, y - .20, .004 * a), (w * .26, .37 + .06 * (a == 0), .010), pitch=2 * a)
        s.box(GILT, (a * w * .34, y - .41 - .03 * (a == 0), .004 * a), (.020, .070, .012))


def chuang(s, h=1.7, d=.40, colours=("red_terracotta", "yellow_terracotta", "cyan_terracotta")):
    """幢：三层圆盖一层套一层垂下来，每层一圈垂头，坠流苏"""
    s.bar(DARK, (0, 0, 0), (0, -.10, 0), .014, up=(1, 0, 0))
    F.hook(s.w, s.pt(0, 0, 0), DARK, .014)
    s.round(GILT, (0, -.10, 0), d * .5, .030, 4)
    y, tier = -.12, (h - .40) / 3
    for i, ink in enumerate(colours):
        k = d * (1 - .07 * i)
        s.round(LACQ, (0, y - .015, 0), k + .06, .030, 4)
        for q in range(8):                                                   # 一圈八片，中间空
            c = s.on(0, y - .03, 0, 45 * q)
            wide = 2 * (k / 2) * math.tan(math.pi / 8)
            c.box(ink, (0, -tier / 2 + .04, k / 2), (wide * 1.02, tier - .06, .012))
            c.box(GILT, (0, -tier + .085, k / 2 + .003), (wide * 1.02, .014, .012))
            c.box((colours[(i + 1) % 3], CREAM)[q % 2], (0, -tier * .48 + .04, k / 2 + .004), (wide * .46, wide * .46, .010), roll=45)
            c.box(ink, (0, -tier + .045, k / 2), (wide * .60, wide * .60, .010), roll=45)
            c.box(GILT, (0, -tier - .02, k / 2), (.012, .060, .012))
        y -= tier
    s.box("red_terracotta", (0, y - .12, 0), (.050, .24, .050), 45)


def classics(s, w=1.30, h=2.16, d=.44, seed=0):
    """经橱：上头三格敞着，一函一函的道经，绢面、贴签；底下两扇小门。「細展度人經藏」（魂遊）"""
    r, wood = rand("经橱", seed), LACQ
    for a in (-1, 1):
        s.box(wood, (a * (w / 2 - .03), h / 2, 0), (.060, h, d))
    s.box("brown_terracotta", (0, h / 2, -d / 2 + .012), (w - .06, h, .014))
    s.box(wood, (0, h + .015, .010), (w + .14, .050, d + .08))
    s.box(GILT, (0, h - .012, d / 2 + .004), (w, .010, .010))
    s.box(wood, (0, .055, 0), (w, .110, d))
    ys = (.74, 1.20, 1.66)
    for y in (*ys, h - .025):
        s.box(wood, (0, y - .015, 0), (w - .08, .030, d - .02))
    for a in (-1, 1):                                                        # 小门
        s.box(wood, (a * (w / 4 - .02), .42, d / 2 - .022), (w / 2 - .070, .56, .024))
        s.rim_up(GILT, (a * (w / 4 - .02), .42, d / 2 - .008), w / 2 - .16, .44, .012, .008)
        s.on(a * .050, .42, d / 2 - .006, pitch=90).round(GOLD, (0, 0, 0), .050, .014, 4)
    for y in ys:
        x = -w / 2 + .085
        while x < w / 2 - .20:
            k, n = r.uniform(.090, .118), int(r.integers(1, 4))
            for j in range(n):                                               # 一函：绢面匣子，书根朝外，贴一条白签
                st = (INDIGO, "red_terracotta", INDIGO, "yellow_terracotta", "cyan_terracotta")[int(r.integers(5))]
                q = s.on(x + .095, y + .001 + k * j, .010 + r.normal(0, .010), r.normal(0, 1.6))
                q.box("birch_planks", (0, k / 2, -.004), (.176, k - .022, .30))
                for b in (.006, k - .010):
                    q.box(st, (0, b, 0), (.188, .012, .315))
                for b in (-1, 1):
                    q.box(st, (b * .089, k / 2, 0), (.010, k - .008, .315))
                q.box("white_concrete", (.02, k / 2, .148), (.036, k - .034, .004))
            x += .205 + (.12 if r.random() < .18 else 0)


# ─────────────────────────── 东房：「東頭房兒，有箇嶺南柳相公養病」（魂遊） ───────────────────────────

def chunrong():
    """春容：「撚青梅閒廝調。倚湖山夢曉，對垂楊風裊。忒苗條，斜添他幾葉翠芭蕉」（寫真）。

    红裙绿袄（「翠翹金鳳，紅裙綠襖」，魂遊），人只占画的一半高，倚着一角湖石，手里半枝青梅；帧首几行小字小到认不出，和诗又添了几行
    """
    m, r = D.Sheet(.62, 1.26, "春容"), rand("春容", 5)
    G1, G2, RED, FOLD, LIGHT = "moss_block", "green_terracotta", "red_terracotta", LACQ, "pink_terracotta"
    m.leaf(D.PALE, (.02, .115), (.60, .108), .016)
    m.leaf(D.PALE, (.20, .092), (.56, .088), .010)
    # 芭蕉几叶，在石后
    D._plantain_leaf(m, (.120, .50), (.300, .985), -.03, .092, "tuff", (D.SILK, D.DEEP), 4)
    D._plantain_leaf(m, (.115, .50), (.030, 1.015), .02, .098, D.MOSS, (D.SILK, D.DEEP), 5)
    D._plantain_leaf(m, (.110, .50), (-.004, .740), .10, .072, "tuff", (D.SILK, D.DEEP), 3)
    D._lake_stone(m, (.128, .100), .345)
    # 垂杨：一根斜枝从右上角探进来，几缕顺着风往左飘
    m.line(D.UMBER, D._curve([(.625, 1.115), (.560, 1.150), (.490, 1.140), (.420, 1.168)], 1), .013, .006)
    wisp = (.600, 1.128, .40, .030), (.565, 1.146, .52, .050), (.530, 1.146, .34, .040), (.497, 1.140, .44, .056), (.462, 1.150, .27, .040), (.430, 1.162, .33, .052)
    for i, (x, y, ln, bow) in enumerate(wisp):
        pts = [(x - bow * k ** 1.7, y - ln * k) for k in (0, .2, .4, .6, .8, 1.)]
        m.line(D.LEAF, pts, .0035, .0025)
        for j in range(2, int(ln / .030)):
            k = j / int(ln / .030)
            a, q = (x - bow * k ** 1.7, y - ln * k), 1 if j % 2 else -1
            m.leaf((D.MOSS, "tuff", D.OLIVE)[(i + j) % 3], a, (a[0] + q * .013 - .004, a[1] - .026), .0068)
    P = lambda x, y: (.375 + x, .108 + y)
    # 裙：高腰，往右摆出去一点
    xs = (-.108, -.088, -.069, -.052, -.036, 0, .038, .058, .080, .106, .138)
    top = (.034, .125, .250, .370, .435, .440, .435, .365, .245, .120, .034)
    low = (.020, .007, 0, -.004, -.004, 0, -.002, -.004, 0, .008, .020)
    m.fill(RED, [P(x, y) for x, y in zip(xs, top)], [P(x, y) for x, y in zip(xs, low)])
    for x0, x1, y0, ink, t in ((-.030, -.082, .40, FOLD, .013), (-.014, -.040, .38, LIGHT, .010), (.006, .006, .40, FOLD, .012), (.020, .046, .38, LIGHT, .010),
                               (.032, .090, .40, FOLD, .014), (.050, .118, .30, FOLD, .009)):
        m.leaf(ink, P(x0, y0), P(x1, .012), t)
    m.line(D.WHITE, [P(x, y + .010) for x, y in zip(xs, low)], .006)
    for x in (-.030, .034):                                                  # 鞋尖
        m.leaf(FOLD, P(x - .014, .000), P(x + .016, .002), .012)
    # 袄
    xs = (-.066, -.052, -.034, -.014, .014, .034, .052, .066)
    top = (.556, .582, .594, .601, .601, .594, .582, .556)
    low = (.338, .322, .315, .311, .311, .315, .322, .338)
    m.fill(G1, [P(x, y) for x, y in zip(xs, top)], [P(x, y) for x, y in zip(xs, low)])
    m.line(G2, [P(x, y + .004) for x, y in zip(xs, low)], .008)
    for a, b in (((-.034, .50), (-.046, .335)), ((.036, .50), (.050, .335)), ((-.010, .44), (-.018, .325))):
        m.leaf(G2, P(*a), P(*b), .009)
    # 左袖：肘搁在石头上，手垂着
    U_, L_ = ((-.150, .492), (-.126, .505), (-.100, .528), (-.076, .562), (-.052, .590)), ((-.150, .392), (-.126, .372), (-.100, .392), (-.076, .438), (-.052, .490))
    m.fill(G1, [P(*q) for q in U_], [P(*q) for q in L_])
    m.line(G2, [P(*q) for q in L_], .007)
    m.leaf(G2, P(-.070, .545), P(-.118, .410), .010)
    m.strip(D.WHITE, P(-.153, .494), P(-.152, .390), .013)
    m.leaf(D.SHELL, P(-.156, .478), P(-.188, .452), .016)
    # 右袖：抬到胸前，拈着半枝青梅
    U_, L_ = ((.022, .505), (.045, .520), (.070, .548), (.092, .540), (.112, .478)), ((.022, .432), (.045, .386), (.070, .368), (.092, .382), (.112, .440))
    m.fill(G1, [P(*q) for q in U_], [P(*q) for q in L_])
    m.line(G2, [P(*q) for q in L_], .007)
    m.leaf(G2, P(.090, .525), P(.060, .395), .010)
    m.strip(D.WHITE, P(.019, .508), P(.020, .430), .013)
    twig = [P(.010, .478), P(.026, .540), P(.070, .588), P(.098, .650)]
    m.line(D.UMBER, twig, .0060, .0030)
    m.line(D.UMBER, [P(.062, .580), P(.108, .592)], .0040, .0025)
    m.leaf(D.SHELL, P(.022, .472), P(-.006, .496), .017)
    for x, y, d in ((.050, .578, .021), (.106, .580, .022), (.082, .606, .019), (.102, .646, .017)):                    # 青梅
        m.disc(D.OLIVE, P(x, y - .012), d)
        m.spot(D.LEAF, P(x - .003, y - .009), .006, 30)
    for a, b in (((.034, .552), (.012, .582)), ((.092, .632), (.124, .640)), ((.074, .594), (.060, .626))):
        m.leaf(D.MOSS, P(*a), P(*b), .009)
    # 交领、腰间一条绦子
    for q in (-1, 1):
        m.strip(D.WHITE, P(q * .021, .604), P(q * -.003, .515), .0095)
        m.strip(G2, P(q * .029, .598), P(q * .006, .506), .0060)
    m.line(D.GOLD, [P(-.020, .330), P(-.030, .230), P(-.027, .150)], .0050, .0040)
    m.disc("weathered_copper", P(-.029, .238), .017)
    # 颈、发、面
    m.strip(D.SHELL, P(0, .592), P(0, .622), .020)
    m.disc(D.INK, P(.002, .676), .088, 1.06)
    for q in (-1, 1):
        m.disc(D.INK, P(q * .038, .652), .034, 1.45)
    m.disc(D.INK, P(-.008, .734), .054, .92)
    m.disc(D.INK, P(.026, .724), .040, .9)
    m.disc(D.WHITE, P(0, .656), .064, 1.18)
    m.leaf(D.INK, P(-.030, .683), P(.032, .683), .017)
    for q in (-1, 1):
        m.strip(D.INK, P(q * .0070, .6635), P(q * .0205, .6660), .0022)
        m.strip(D.INK, P(q * .0075, .6535), P(q * .0185, .6545), .0028)
        m.disc(D.FLESH, P(q * .019, .643), .011)
    m.spot("red_concrete", P(0, .6325), .0062, 45)
    # 「翠翹金鳳」（魂遊）
    m.blade(D.GOLD, [P(.020, .712), P(.044, .724), P(.064, .738), P(.072, .752)], .010)
    m.leaf(D.GOLD, P(.034, .714), P(.070, .716), .008)
    m.line(D.GOLD, [P(.068, .716), P(.066, .690)], .0028)
    m.spot("red_concrete", P(.066, .686), .0075, 45)
    m.leaf(TEAL, P(-.040, .704), P(-.066, .732), .011)
    m.disc(LIGHT, P(-.030, .748), .016)
    # 帧首小字，后头和诗：只有行气，认不出字
    for c, (x, y, n, ink) in enumerate(((.330, 1.215, 7, D.INK), (.302, 1.215, 7, D.INK), (.274, 1.215, 7, D.INK), (.246, 1.215, 7, D.INK), (.216, 1.180, 4, D.INK),
                                        (.590, .640, 7, D.DARK), (.566, .640, 7, D.DARK), (.542, .640, 7, D.DARK), (.518, .640, 7, D.DARK))):
        for i in range(n):
            u, v = x + r.normal(0, .0008), y - .0172 * i
            m.strip(ink, (u - .0050, v + .0030), (u + .0050, v + .0038), .0020)
            m.strip(ink, (u + r.uniform(-.002, .002), v + .0060), (u + r.uniform(-.003, .003), v - .0045), .0020)
            if (i + c) % 3:
                m.strip(ink, (u - .0042, v - .0030), (u + .0046, v - .0034), .0018)
    D.seal(m, .200, 1.105, .014)
    D.seal(m, .494, .530, .013)
    return m


def hang(s, m, w, h, k, cloth="brown_terracotta", fleck=GILT, pool="smooth_sandstone"):
    """把一幅画裱成轴挂起来：锦边、玉池、牙轴头。原点是挂钉，往下垂"""
    b = D.Board.of(s, 0, 0)
    pw, ph = m.w * k, m.h * k
    foot = (h - ph) * .38
    c = -h + foot + ph / 2 - .10
    y0, y1 = -.10, -.10 - h
    b.slab(cloth, (0, (y0 + y1) / 2), (w, h), .010, .017)
    e, f = w - .016, h - .05                                                 # 锦地上的折枝小花，一行错一行
    n, q = max(3, round(w / .085)), max(6, round(h / .085))
    for j in range(q):
        for i in range(n - j % 2):
            u, v = -e / 2 + e * (i + .5 + .5 * (j % 2)) / n, y0 - .025 - f * (j + .5) / q
            if abs(u) < pw / 2 + .030 and abs(v - c) < ph / 2 + .045:
                continue
            b.slab(fleck, (u, v), (.017, .017), .017, .0182, 45)
    b.slab(pool, (0, c), (pw + .052, ph + .080), .0170, .0195)
    b.slab(GILT, (0, c), (pw + .014, ph + .014), .0195, .0212)
    b.slab(D.SILK, (0, c), (pw, ph), .0212, .0235)
    b.paint(m, (0, c), .0235, k)
    for a in (-1, 1):
        b.slab(pool, (a * w * .19, (y0 + c + ph / 2 + .04) / 2), (.024, y0 - c - ph / 2 - .04), .0182, .0205)        # 惊燕
        b.slab(CREAM, (a * (w / 2 + .024), y1), (.044, .052), -.002, .052)                                                  # 牙轴头
        b.slab("brown_terracotta", (a * w * .20, -.052), (w * .43, .007), .014, .021, -a * math.degrees(math.atan2(.090, w * .40)))
    b.slab(DARK, (0, y0), (w + .010, .028), .004, .034)
    b.slab(DARK, (0, y1), (w + .010, .044), .002, .046)
    s.on(0, 0, .018, pitch=90).round(BRONZE, (0, 0, 0), .024, .036, 3)


def paper_bed(s, w=2.0, d=.94, h=2.10):
    """梅花纸帐：「再住這梅花帳」（魂遊）「紙帳書生」（冥誓）。

    照《遵生八牋》：榻外立四根黑漆柱，柱上挂瓶，插梅几枝；上头一顶，细白楮纸罩下来，前头分开两幅；榻上布衾、菊枕、蒲席，角上挂一柄白拂
    """
    lacq, paper = "black_terracotta", "smooth_quartz"
    x, z, g = w / 2 - .030, d / 2 - .030, .43
    U.couch(s, w - .07, d - .07, g, wood=DARK)
    for a in (-1, 1):
        for b in (-1, 1):
            s.box(lacq, (a * x, h / 4, b * z), (.040, h / 2, .040))
            s.box(lacq, (a * x, h * .75, b * z), (.038, h / 2, .038))
            s.box(GILT, (a * x, h + .010, b * z), (.050, .030, .050))
    s.rim(lacq, (0, h - .020, 0), w + .02, d + .02, .046, .040)
    s.box(paper, (0, h - .008, 0), (w - .06, .008, d - .06))
    # 三面纸屏，后面一幅淡墨梅
    s.box(paper, (0, (g + h) / 2, -z + .006), (w - .08, h - g - .04, .008))
    m = D.Sheet(w - .10, h - g - .08, "帐梅")
    limb = D._curve([(.02, .30), (.36, .52), (.62, .46), (.98, .78), (1.30, .82), (1.72, 1.18)], 1)
    m.line(D.PALE, limb, .050, .014)
    m.line(D.MID, limb, .022, .008)
    tw = [[(.40, .50), (.52, .84), (.46, 1.18), (.58, 1.44)], [(.98, .78), (1.02, 1.06), (.92, 1.34)],
          [(1.24, .82), (1.52, .70), (1.78, .74)], [(.62, .47), (.86, .30), (1.12, .34)]]
    for t in tw:
        m.line(D.MID, t, .014, .005)
    r = rand("帐梅", 2)
    for t in (*tw, limb):
        for i in range(5 if t is not limb else 7):
            q = .30 + .68 * i / (4 if t is not limb else 6)
            j = min(int(q * (len(t) - 1)), len(t) - 2)
            u, v = (t[j][e] + (t[j + 1][e] - t[j][e]) * (q * (len(t) - 1) - j) + r.normal(0, .022) for e in (0, 1))
            for e in range(5):
                a = math.radians(72 * e + 40 * i)
                m.disc((D.PINK, "white_concrete")[(i + e) % 2], (u + .024 * math.cos(a), v + .024 * math.sin(a)), .030)
            m.disc("red_terracotta", (u, v), .015)
    D.Board.of(s, (g + h) / 2, -z + .010).paint(m, (0, 0), 0)
    for a in (-1, 1):
        s.box(paper, (a * (x - .006), (g + h) / 2, 0), (.008, h - g - .04, d - .10))
        U.cloth(s.on(a * (x - .012), 0, 0, 90), d - .10, h - g - .06, paper, 7, .010, top=h - .04, seed=20 + a)
        U.cloth(s.on(a * (x - .215), 0, z - .012), .39, .86, paper, 5, .018, top=h - .04, gather=.42, seed=5 + a)             # 前头两幅，拿带子束着
        U.cloth(s.on(a * (x - .118), 0, z - .012), .20, .66, paper, 4, .018, top=h - .90, gather=-.35, seed=9 + a)
        s.box("clay", (a * (x - .118), h - .895, z - .012), (.22, .030, .050))
        v = s.on(a * x, 1.34, z + .062)                                      # 柱上挂的锡瓶，插着梅
        U._pot(v, ((0, .012, .050), (.012, .060, .074), (.060, .110, .060), (.110, .165, .036), (.165, .180, .050)), BRONZE)
        s.bar("brown_terracotta", (a * x, 1.60, z + .020), (a * x, 1.50, z + .060), .008, up=(1, 0, 0))
        U.sprig(v, .18, .30, .55 * a, 6, ("white_concrete", "stripped_cherry_wood[axis=x]"), leaf="brown_terracotta", seed=31 + a, size=.024, twigs=2)
    U.cloth(s.on(0, 0, z - .012), w - .10, .16, paper, 13, .012, top=h - .04, seed=3)                                       # 帐额
    # 褥、布衾、菊枕、竹书、白拂
    s.box("white_concrete", (0, g + .042, 0), (w - .15, .060, d - .15))
    s.box("clay", (x - .60, g + .098, .01), (.98, .055, d - .17))
    s.box("blue_terracotta", (x - .56, g + .130, .01), (.90, .022, d - .19))
    s.box("clay", (x - 1.02, g + .148, .01), (.14, .026, d - .17), roll=-4)
    U.bolster(s.on(-x + .26, g + .072, -.02, 90), ln=.46, d=.12, cloth="cherry_planks", end="yellow_terracotta")
    U.books(s.on(-x + .56, g + .074, .24, 14), .15, .22, 2, rand("枕边", 1), "blue_terracotta")
    s.bar(DARK, (x + .010, 1.86, z + .03), (x - .020, 1.62, z + .050), .012, up=(1, 0, 0))                          # 白麈
    s.bar("white_concrete", (x - .020, 1.62, z + .050), (x - .045, 1.36, z + .060), .046, up=(1, 0, 0))


def umbrella(s, ln=.98, lean=9):
    """收拢的一把油纸伞，靠墙立着：「傘、袱」是柳夢梅上场时带的（旅寄）"""
    e = s.on(0, 0, 0, 0, pitch=-lean)
    e.bar(DARK, (0, 0, 0), (0, ln, 0), .018, up=(1, 0, 0))
    for y0, y1, d in ((.10, .20, .052), (.20, .42, .072), (.42, .64, .090), (.64, .74, .100)):
        e.round("brown_terracotta", (0, (y0 + y1) / 2, 0), d, y1 - y0, 4, 11)
    for i in range(8):
        a = math.radians(45 * i)
        e.bar("yellow_terracotta", (.026 * math.cos(a), .10, .026 * math.sin(a)), (.049 * math.cos(a), .74, .049 * math.sin(a)), .007, up=(-math.sin(a), 0, math.cos(a)))
    e.round("black_terracotta", (0, .752, 0), .060, .030, 4, 11)
    e.bend("stripped_bamboo_block[axis=x]", [(0, ln - .02, 0), (0, ln + .05, 0), (.03, ln + .085, 0), (.062, ln + .060, 0)], .020, .016, up=(0, 0, 1))


def bundle(s, state="cyan_terracotta", w=.40):
    """一个包袱，布角在上头打了结"""
    for y, k, h in ((.050, .92, .10), (.120, 1., .08), (.180, .84, .06), (.215, .55, .03)):
        s.round(state, (0, y, 0), w * k, h, 4, 11)
    for a, t in ((-1, 32), (1, -26)):
        s.bar(state, (0, .230, 0), (a * .105, .285, .02 * a), .030, .052)
        s.bar(state, (a * .105, .285, .02 * a), (a * .150, .250, .03 * a), .022, .060)
    s.box(state, (0, .238, 0), (.055, .045, .050), 45)


def trunk(s, w=.72, d=.42, h=.40, wood="stripped_spruce_wood[axis=x]"):
    """书箱：铜包角，前头一片面叶。「牀兒裏窩？箱兒裏那？」（懽撓）"""
    s.box(wood, (0, h * .38, 0), (w, h * .70, d))
    s.box(wood, (0, h * .87, 0), (w + .012, h * .22, d + .012))
    s.box("brown_terracotta", (0, h * .752, 0), (w + .002, .010, d + .002))
    for a in (-1, 1):
        for b in (-1, 1):
            for y in (.05, h - .040):
                s.box(U.BRASS, (a * (w / 2 - .022), y, b * (d / 2 - .022)), (.066, .062, .066))
        s.bend(U.BRASS, [(a * (w / 2 + k), h * y, t) for k, y, t in ((.012, .52, -.06), (.030, .44, -.05), (.030, .44, .05), (.012, .52, .06))], .012, .012)
    s.on(0, h * .76, d / 2 + .008, pitch=90).round(U.BRASS, (0, 0, 0), .105, .010, 4)
    s.box(BRONZE, (0, h * .70, d / 2 + .020), (.040, .060, .016))


def stove(s):
    """小泥炉上坐着药罐：「喜得陳友知醫，調理痊可」（拾畫）"""
    U._pot(s, ((0, .030, .20), (.030, .070, .17), (.070, .170, .23), (.170, .215, .255)), "terracotta")
    s.box("black_concrete", (0, .105, .104), (.085, .060, .030))
    s.box("shroomlight", (0, .092, .106), (.060, .018, .028))
    s.round("black_concrete", (0, .2165, 0), .205, .004, 4, 11)
    q = s.on(0, .222, 0)
    U._pot(q, ((0, .020, .13), (.020, .085, .185), (.085, .125, .155), (.125, .140, .165)), "brown_terracotta")
    U._pot(q, ((.140, .152, .135), (.152, .175, .040)), "packed_mud")
    q.bar("brown_terracotta", (.085, .080, 0), (.185, .115, 0), .030)
    q.bar("brown_terracotta", (-.040, .090, .075), (-.055, .120, .115), .028)
    s.on(.25, 0, .10, 30).bar("stripped_bamboo_block[axis=x]", (-.11, .012, 0), (.04, .012, 0), .012)      # 蒲扇
    s.on(.25, 0, .10, 30).round("birch_planks", (.14, .010, 0), .22, .008, 4, 11)


def jug(s, state="weathered_copper"):
    """酒壶"""
    U._pot(s, ((0, .012, .075), (.012, .055, .110), (.055, .100, .125), (.100, .130, .090), (.130, .185, .044), (.185, .200, .058)), state)
    s.bend(state, [(.055, .075, 0), (.105, .110, 0), (.128, .165, 0)], .018, .012)
    s.bend(state, [(-.024, .175, 0), (-.085, .160, 0), (-.092, .090, 0), (-.055, .065, 0)], .013, .013)


# ─────────────────────────── 山门外：「早已門外豎立招旛」「莊嚴旛引，榜示道場」（魂遊） ───────────────────────────

def lotus(s, w=.92, h=.46, stone="smooth_stone", dark="polished_andesite"):
    """旛竿脚下的石莲座：《長物志》說庭中旛竿一根，「下用古石蓮座」"""
    s.round(dark, (0, .05, 0), w, .10, 4, 22.5)
    s.round(stone, (0, .13, 0), w * .86, .06, 4, 22.5)
    s.round(dark, (0, .20, 0), w * .56, .09, 4, 22.5)
    for k, (y, r, n, t) in enumerate(((.285, .235, 8, 34), (.335, .215, 8, 18))):                      # 两层仰莲瓣
        for i in range(n):
            q = s.on(0, y, 0, 45 * i + 22.5 * k)
            q.on(0, 0, w * r / .92, pitch=t).box((stone, "calcite")[k], (0, .035, 0), (w * .235, .15, .045))
            q.on(0, .100, w * (r + .048 - .018 * k) / .92, pitch=t).box((stone, "calcite")[k], (0, 0, 0), (w * .140, w * .140, .040), roll=45)
    s.round(stone, (0, h - .035, 0), w * .60, .070, 4, 22.5)


def flag(s, h=9.6, text="東嶽夫人南斗真妃", w=.64, ln=6.3, field="yellow_terracotta", trim="red_terracotta", wind=.55):
    """招旛：朱竿、石莲座、葫芦顶，挑一根弯头横木，垂下一条长旛，旛头三角、旛手两条、旛足三条，被风掀起一点。

    旛上的字是补的，用的是殿里供的两位神名（秘議）；字两面都有。s 立在竿脚，旛面朝 +t，横木往 +u 挑出去
    """
    lotus(s)
    pole = [(0, .30 + (h - .30) * i / 10, 0) for i in range(11)]
    s.bend(LACQ, pole, .150, .085, ext=.02, up=(0, 0, 1))
    s.bend(LACQ, pole, .108, .062, flat=1.0, ext=.02, up=(1, 0, 1))
    for y, d in ((.62, .20), (1.9, .165), (h - .12, .13)):
        s.round(GILT, (0, y, 0), d, .050, 4, 22.5)
    for y, d, t in ((h + .02, .15, .05), (h + .13, .20, .17), (h + .25, .09, .08), (h + .33, .135, .11), (h + .42, .045, .10)):      # 葫芦
        s.round(GOLD, (0, y, 0), d, t, 4, 22.5)
    x, top = .14 + w / 2 + .10, h - .52
    s.bend(LACQ, [(-.16, top - .02, 0), (.30, top, 0), (x + .10, top + .02, 0), (x + .34, top + .13, 0), (x + .38, top + .25, 0)], .075, .060)
    s.bar(LACQ, (.03, top - .42, 0), (.36, top - .04, 0), .050)
    s.box(GOLD, (x + .385, top + .30, 0), (.075, .075, .075), 45)
    e = s.on(x, top - .05, 0)
    e.bar(BRONZE, (0, .05, 0), (0, -.12, 0), .016, up=(1, 0, 0))
    e.on(0, -.10, 0, pitch=90).round(GILT, (0, 0, 0), .12, .020, 4, 22.5)
    for i in range(4):                                                       # 旛头
        k = w * (.30 + .235 * i)
        e.box(trim if i % 2 == 0 else TEAL, (0, -.205 - .078 * i, 0), (k, .080, .030 - .003 * i))
        e.box(GILT, (0, -.240 - .078 * i, 0), (k + .012, .010, .032 - .003 * i))
    e.box(DARK, (0, -.505, 0), (w + .22, .040, .044))
    for a in (-1, 1):
        e.box(GOLD, (a * (w / 2 + .115), -.505, 0), (.030, .060, .060))
        e.bend(GILT, [(a * (w / 2 + .10), -.52, 0), (a * (w / 2 + .10), -.64, 0)], .012)                    # 角上小铃
        e.box(BRONZE, (a * (w / 2 + .10), -.68, 0), (.060, .080, .060), 45)
    n, y0 = 11, -.525
    L = ln - .52 - 1.05
    lift = lambda v: wind * (max(v, 0) / ln) ** 2.2 + .055 * math.sin(v * 1.9) * min(1, v)                                  # 离竿远的那头掀得高
    P = [(y0 - L * i / n, lift(L * i / n)) for i in range(n + 1)]
    at = lambda v, u=0., o=0.: (u, y0 - v, lift(v) + o)
    for (a, p), (b, q) in zip(P, P[1:]):
        e.bar(field, (0, a, p), (0, b, q), w, .016, ext=.010, up=(1, 0, 0))
        for c in (-1, 1):
            e.bar(trim, (c * (w / 2 - .035), a, p), (c * (w / 2 - .035), b, q), .070, .024, ext=.010, up=(1, 0, 0))
    m = len(text)
    size = min(w * .66, L / (m + .9) * .92)
    for i, ch in enumerate(text):
        v = L * (i + .75) / (m + .5)
        tilt = math.degrees(math.atan2(lift(v + .1) - lift(v - .1), .2))
        for turn in (0, 180):
            c = e.on(*at(v), turn=0, pitch=-tilt)
            c = c.on(0, 0, 0, turn)
            script(c, ch, (0, 0, .009), size, INK)
    for v in (.02, L - .02):                                                 # 上下两道锦边
        e.box(TEAL, at(v), (w + .010, .130, .028), pitch=-math.degrees(math.atan2(lift(v + .1) - lift(v - .1), .2)))
        for c in (-1, 0, 1):
            e.box(GILT, at(v, c * w * .30), (.062, .062, .034), roll=45)
    for a in (-1, 1):                                                        # 旛手：贴着旛身两边，比旛身飘得高
        pts = [(a * (w / 2 + .070 + .035 * math.sin(i * 1.1 + a)), y0 - 2.9 * i / 6, .10 * math.sin(i * .9 + a) + .16 * (i / 6) ** 2) for i in range(7)]
        for p, q in zip(pts, pts[1:]):
            e.bar(trim, p, q, .100, .014, ext=.008, up=(1, 0, 0))
        u, y, t = pts[-1]
        e.box(GILT, (u, y - .02, t), (.112, .030, .022))
        for c in (-1, 0, 1):
            e.bar(GILT, (u + c * .034, y - .02, t), (u + c * .040, y - .17, t + .02), .018)
    for a in (-1, 0, 1):                                                     # 旛足
        k, st = .235 * w, (TEAL, trim, TEAL)[a + 1]
        ln2 = .82 + .16 * (a == 0)
        pts = [(a * w * .335 + .03 * a * i / 3, y0 - L - ln2 * i / 4, lift(L) + (.26 + .05 * a) * (i / 4) ** 1.3 + .05 * math.sin(i * 1.4 + a)) for i in range(5)]
        for p, q in zip(pts, pts[1:]):
            e.bar(st, p, q, k, .014, ext=.010, up=(1, 0, 0))
        u, y, t = pts[-1]
        e.box(GILT, (u, y, t), (k + .012, .034, .024))
        for c in (-1, 0, 1):
            e.bar(GILT, (u + c * k * .34, y, t), (u + c * k * .40, y - .16, t + .04), .020)


def notice(s, w=.64, h=.98):
    """榜：「榜示道場」（魂遊）。黄纸一张贴在门边，上头两个大字，下面几行细墨线，不拟文字；末了一方朱印"""
    r = rand("榜", 1)
    s.box("birch_planks", (0, h / 2, .006), (w, h, .006))
    s.rim_up("red_terracotta", (0, h / 2, .0095), w - .030, h - .030, .020, .004)
    script(s, "道場", (.115, h - .165, .0105), .205, INK, down=False, gap=1.12)
    s.box("red_terracotta", (0, h - .300, .010), (w - .09, .008, .003))
    for i in range(9):
        u, n = w / 2 - .075 - .0615 * i, (9, 12, 11, 12, 9, 12, 10, 6, 4)[i]
        for j in range(n):
            v = h - .345 - .046 * j - (.09 if i in (7, 8) else 0)
            s.box(INK, (u + r.normal(0, .002), v, .0102), (r.uniform(.018, .026), .0052, .0022), roll=r.uniform(-4, 8))
            s.box(INK, (u + r.uniform(-.006, .006), v - .004, .0102), (.0052, r.uniform(.018, .028), .0024), roll=r.uniform(-8, 8))
            s.box(INK, (u + r.uniform(-.003, .003), v - .013, .0102), (r.uniform(.014, .024), .0048, .0022), roll=r.uniform(-6, 10))
    s.box("red_concrete", (-w / 2 + .125, .185, .0105), (.080, .080, .003))
    s.rim_up("birch_planks", (-w / 2 + .125, .185, .0125), .058, .058, .008, .003)
    for a, b in ((-1, 1), (1, 1), (-1, -1)):                                 # 四角的糨糊印，有一角翘着
        s.box("smooth_sandstone", (a * (w / 2 - .020), h / 2 + b * (h / 2 - .020), .0095), (.055, .055, .003))
    s.on(w / 2 - .02, .02, .010, pitch=0, roll=45).box("smooth_sandstone", (0, 0, .010), (.060, .075, .003), pitch=-24)


# ─────────────────────────── 西廊：石道姑的房门、画墙 ───────────────────────────

def pane(s, w, h, kind="lozenge", wood=DARK, mesh="stripped_spruce_wood[axis=x]", paper="mushroom_stem", skirt=0., t=.045):
    """一扇槅扇：s 在下沿正中，朝前。skirt 是裙板占多高，0 是半窗"""
    s.rim_up(wood, (0, h / 2, 0), w, h, .052, t)
    b0 = .045
    if skirt:
        for y in (skirt, skirt + .150):
            s.box(wood, (0, y, 0), (w - .10, .044, t - .004))
        s.box(wood, (0, skirt / 2 + .012, -.004), (w - .10, skirt - .06, .014))
        s.rim_up(mesh, (0, skirt / 2 + .012, .006), w - .17, skirt - .13, .018, .010)
        s.on(0, skirt / 2 + .012, .006, pitch=90).round(mesh, (0, 0, 0), min(w, skirt) * .30, .010, 4, 22.5)
        s.box(wood, (0, skirt + .075, -.004), (w - .10, .110, .014))
        s.box(mesh, (0, skirt + .075, .006), (w - .22, .030, .010))
        b0 = skirt + .172
    w1, h1 = w - .096, h - .050 - b0
    s.box(paper, (0, b0 + h1 / 2, -.012), (w1, h1, .005))
    for x0, y0, x1, y1, *_ in F.LATTICE[kind](w1, h1, 0):
        s.bar(mesh, (x0 - w1 / 2, b0 + y0, .003), (x1 - w1 / 2, b0 + y1, .003), .017, .022)


def west_room(s, w=2.94, h=2.62):
    """西房的门脸：「待俺西房瞧瞧」（駭變）。石道姑住的那一间，两扇旧槅扇虚掩着，两边槛窗，门边挂一柄拂尘。

    院子西边一口池、一条三格宽的西廊，屋子搭不下；这里只做贴在画墙上的一层门脸，凸出来不到一掌，不占走道
    """
    old, k = "stripped_spruce_wood[axis=x]", .66
    s.box("polished_andesite", (0, .045, .040), (w, .090, .080))
    for a in (-1, 1):                                                        # 青砖裙只在两边槛窗底下，当中门缝里是黑的
        s.box("stone_bricks", (a * (k + w / 2 - .04) / 2, .50, .012), (w / 2 - .04 - k, .82, .020))
    s.box("black_concrete", (0, h / 2, .004), (2 * k + .02, h - .20, .008))                                         # 门缝里是黑的
    for u, t in ((-w / 2 + .045, .090), (w / 2 - .045, .090), (-k - .045, .080), (k + .045, .080)):
        s.box(DARK, (u, h / 2, .040), (t, h, .074))
    for y, t, d in ((h - .040, .090, .086), (h - .390, .060, .070)):
        s.box(DARK, (0, y, .040), (w, t, d))
    for a in (-1, 1):                                                        # 两边的槛窗
        s.box(DARK, (a * (k + .09 + (w / 2 - k - .18) / 2), .930, .044), (w / 2 - k - .10, .060, .086))
        c = (k + w / 2) / 2
        pane(s.on(a * c, .965, .030), w / 2 - k - .16, h - .390 - .030 - .965, "lozenge")
        pane(s.on(a * c, h - .360, .030), w / 2 - k - .16, .275, "lozenge")
        s.on(a * k * .62, h - .360, .030).box("mushroom_stem", (0, .135, -.010), (k * .70, .20, .005))
    pane(s.on(0, h - .360, .030), 2 * k - .02, .275, "lozenge")
    s.box(DARK, (0, .125, .050), (2 * k, .080, .088))                        # 门槛
    ht = h - .390 - .030 - .175
    left, right = s.on(-k + .010, .170, .034, -7), s.on(k - .010, .170, .034, 1.5)                                  # 左扇推开一线，右扇掩着
    pane(left.on(.315, 0, 0), .60, ht, "lozenge", skirt=.62)
    pane(right.on(-.318, 0, 0), .60, ht, "lozenge", skirt=.62)
    for e, u in ((left, .565), (right, -.565)):
        e.on(u, 1.02, .030, pitch=90).round(U.BRASS, (0, 0, 0), .062, .010, 4)
        e.on(u, .985, .040, pitch=90).round(U.BRASS, (0, 0, 0), .046, .010, 3)
    q = s.on(k + .045, 2.02, .088)                                           # 拂尘
    q.box(BRONZE, (0, 0, 0), (.022, .022, .050))
    q.bar("brown_terracotta", (0, -.01, .016), (.012, -.36, .020), .022, up=(1, 0, 0))
    q.round(GILT, (.012, -.375, .020), .034, .030, 3)
    for i, (a, b) in enumerate(((-.028, .012), (0, .020), (.028, .010), (-.012, .028), (.014, .030))):
        q.bar(("white_concrete", "smooth_quartz")[i % 2], (.012 + a * .4, -.385, b), (.014 + a, -.80 + .02 * i, b), .026, .020, up=(1, 0, 0))
    s.box(old, (0, h + .012, .030), (w + .06, .020, .060))


def crane(m, c, k, flip=1, down=False):
    """飞鹤一只：白身、黑翅尖，伸颈直脚"""
    P = D._turn(c, k, 8, flip)
    for st, g in ((D.UMBER, .022 * k), ("smooth_quartz", 0)):                # 先垫一层淡赭，白鹤在旧墙上才看得见
        m.leaf(st, P(-.42, -.02), P(.36, .05), .17 * k + g)
        m.line(st, [P(.24, .05), P(.46, .13), P(.62, .11)], .050 * k + g, .034 * k + g)
        for q, lift in ((1, .52), (-1, .34)):
            t = lift * (-.5 if down else 1)
            m.blade(st, [P(.10 - .06 * (q < 0), .05), P(-.10 - .10 * (q < 0), t * .75), P(-.42 - .16 * (q < 0), t)], .15 * k + g)
    m.leaf(D.INK, P(.34, .10), P(.56, .135), .020 * k)
    m.leaf(D.DARK, P(.60, .115), P(.80, .10), .022 * k)
    m.disc("red_terracotta", P(.605, .142), .036 * k)
    for q, lift in ((1, .52), (-1, .34)):                                    # 翅尖
        t = lift * (-.5 if down else 1)
        for j in range(3):
            m.leaf(D.INK, P(-.18 - .09 * j - .13 * (q < 0), t * (.80 + .07 * j)), P(-.40 - .10 * j - .16 * (q < 0), t * (.78 + .10 * j) - .07), .034 * k)
    m.line(D.DARK, [P(-.38, -.02), P(-.60, -.045), P(-.82, -.03)], .018 * k, .010 * k)


def haze(m, c, ln, k, ink="smooth_quartz", line="cyan_terracotta", flip=1):
    """一带云：底边平，头上鼓三四个包，两头拖尖。先画大一圈的墨，再盖上白的，只在外沿留一道线"""
    ln = min(ln, (c[0] - .02) / .8, (m.w - .02 - c[0]) / .8)                 # 尾巴不许拖出画框
    P = D._turn(c, 1, 0, flip)
    lobes = (-.33, .10, .30), (-.13, .22, .44), (.10, .16, .38), (.27, .07, .26)
    for st, g in ((line, .011), (ink, 0)):
        m.leaf(st, P(-ln * .62, 0), P(ln * .62, .004), .22 * k + 2 * g)
        m.leaf(st, P(-ln * .80, -.05 * k), P(ln * .16, -.04 * k), .10 * k + 2 * g)
        for u, v, d in lobes:
            m.disc(st, P(u * ln, v * k), d * k + 2 * g)
    for u, v, d in lobes[1:3]:                                               # 包里一道回旋
        q = [P(u * ln + d * k * .28 * math.cos(math.radians(a)), v * k + d * k * .28 * math.sin(math.radians(a))) for a in range(-30, 211, 48)]
        m.line(line, q, .011 * k + .002, .007 * k + .001)


def _peak(m, a, b, pk, foot, tones, n=18):
    """画墙上的一座山：上青、中绿、下赭，墨线勾边，几笔皴"""
    r, top = m.r, D._ridge(m, a, b, pk, .010, n)
    f = lambda u: foot + .02 * math.sin(u * 7)
    m.fill(tones[2], top, [(u, f(u)) for u, _ in top])
    m.band(tones[1], top, [max(.004, (v - f(u)) * (.58 + .05 * math.sin(9 * u))) for u, v in top])
    m.band(tones[0], top, [max(.003, (v - f(u)) * (.24 + .05 * math.sin(13 * u + 1))) for u, v in top])
    m.line(D.DARK, top, .010)
    for i in range(1, n):
        (u, v), k = top[i], .06 + .16 * r.random()
        m.leaf(D.DARK if i % 3 == 0 else D.UMBER, (u, v - .008), (u + r.uniform(-.045, .045), v - .01 - k), .010)
        if i % 4 == 1:
            m.spot(D.INK, (u + .01, v + .006), .013, 40)


def _tower(m, u, v, k):
    """画墙上的一座楼：白台、朱柱、青瓦两重檐"""
    m.quad(D.WHITE, (u, v), (k * 1.0, 0), (0, k * .10))
    for y, wd, h in ((.05, .74, .34), (.55, .46, .20)):
        m.quad("packed_mud", (u, v + k * (y + h / 2)), (k * wd, 0), (0, k * h))
        for q in (-.5, -.17, .17, .5):
            m.strip("red_terracotta", (u + q * k * wd, v + k * y), (u + q * k * wd, v + k * (y + h)), .040 * k)
    for y, wd in ((.38, 1.16), (.74, .80)):
        e = [(-.62, .14), (-.44, .03), (-.18, .13), (0, .17), (.18, .13), (.44, .03), (.62, .14)]
        m.fill("cyan_terracotta", [(u + a * k * wd, v + k * (y + b + .02)) for a, b in e], [(u + a * k * wd, v + k * (y + (.10 if abs(a) > .5 else -.02))) for a, _ in e])
        m.line(D.INK, [(u + a * k * wd, v + k * (y + (.13 if abs(a) > .5 else 0))) for a, _ in e], .020 * k)
    m.disc(GILT, (u, v + k * .96), .07 * k)


def mural(n):
    """画墙：「從西廊轉畫牆而去」（拾畫）。原文没说墙上画什么，补的是道观里常见的仙山楼阁、云海飞鹤；颜色都褪了，只剩淡青、灰绿、赭。n 是第几幅"""
    m = D.Sheet(2.70, 1.52, ("仙山", "云海")[n])
    r, tones = m.r, ("cyan_terracotta", "pale_moss_block", "light_gray_terracotta")
    ones = lambda k, a, b: [a + b * math.sin(math.pi * i / k) for i in range(k + 1)]
    if n == 0:
        far = D._ridge(m, .10, 2.60, ((.10, .78), (.42, 1.00), (.66, .92), (1.02, 1.22), (1.30, 1.02), (1.66, 1.12), (2.04, .90), (2.60, .80)), .008, 26)
        m.band(D.MIST, far, ones(26, .10, .30))
        m.band("clay", far, ones(26, .02, .10))
        _peak(m, 0, .98, ((0, .62), (.20, .84), (.38, 1.00), (.56, .82), (.78, .62), (.98, .40)), .14, tones)
        _peak(m, 1.50, 2.70, ((1.50, .40), (1.76, .66), (2.00, .74), (2.22, 1.04), (2.44, .92), (2.70, .98)), .14, tones)
        _peak(m, .72, 1.86, ((.72, .28), (1.00, .48), (1.22, .60), (1.46, .50), (1.66, .38), (1.86, .24)), .10, ("pale_moss_block", "light_gray_terracotta", "packed_mud"))
        for u, v, k in ((1.17, .575, .34), (2.02, .735, .27), (.40, .985, .20)):
            _tower(m, u, v, k)
        for x, y, tufts in ((.84, .42, ((.50, 1, .13), (.74, -1, .16), (1., 1, .14))), (2.52, .72, ((.45, -1, .14), (.72, 1, .12), (1., -1, .16)))):
            D._pine(m, ((x, y), (x + .02, y + .14), (x - .03, y + .27), (x + .03, y + .42)), tufts, .026)
        for x, y, ln, k, q in ((.34, .24, .62, .50, 1), (1.02, .17, .70, .46, -1), (1.72, .25, .66, .52, 1), (2.36, .20, .60, .50, -1), (.70, .70, .36, .26, 1), (1.62, .72, .34, .24, -1),
                               (.24, 1.28, .30, .26, 1), (1.56, 1.38, .34, .24, -1)):
            haze(m, (x, y), ln, k, ("smooth_quartz", "smooth_sandstone")[q < 0], flip=q)
        for x, y, k, q, down in ((.78, 1.26, .24, 1, False), (1.36, 1.24, .17, -1, False), (2.10, 1.34, .22, 1, True)):
            crane(m, (x, y), k, q, down)
    else:
        m.disc("pink_terracotta", (2.14, 1.16), .19)                         # 海日
        haze(m, (2.20, 1.09), .30, .20, "smooth_sandstone")
        for j, (y, ink) in enumerate(((.62, "clay"), (.47, "cyan_terracotta"), (.32, "clay"), (.17, "cyan_terracotta"))):              # 水：一层层鱼鳞浪
            for i in range(-1, 14):
                x = .11 + .21 * i + .105 * (j % 2)
                k = min(.215, 2 * x, 2 * (2.70 - x))
                if k > .05:
                    for d, t, n_ in ((k * .90, .022, 6), (k * .50, .018, 4)):
                        m.line(ink, [(x - d / 2 * math.cos(math.pi * e / n_), y + d * .56 * math.sin(math.pi * e / n_) - .10) for e in range(n_ + 1)], t, t)
        _peak(m, .16, 1.06, ((.16, .50), (.34, .84), (.48, .78), (.66, 1.16), (.84, .80), (1.06, .50)), .48, tones, 16)
        _peak(m, 1.32, 1.84, ((1.32, .48), (1.48, .70), (1.62, .84), (1.84, .50)), .47, tones, 12)
        _tower(m, .86, .72, .22)
        D._pine(m, ((.42, .74), (.39, .88), (.44, 1.00), (.36, 1.12)), ((.50, -1, .13), (.74, 1, .13), (1., -1, .15)), .026)
        for x, y, ln, k, q in ((.20, .47, .56, .44, 1), (.92, .45, .60, .46, -1), (1.58, .47, .62, .46, 1), (2.36, .56, .62, .50, -1), (1.20, 1.28, .46, .34, 1), (.18, 1.30, .30, .24, -1)):
            haze(m, (x, y), ln, k, ("smooth_quartz", "smooth_sandstone")[q < 0], flip=q)
        for x, y, k, q, down in ((1.62, 1.08, .30, 1, False), (1.10, .90, .20, 1, False), (2.40, .86, .21, 1, True), (.98, 1.40, .16, 1, False)):
            crane(m, (x, y), k, q, down)
    for _ in range(22):                                                      # 颜色掉了的地方露出粉底
        x, y = r.uniform(.05, 2.5), r.uniform(.05, 1.42)
        m.leaf("smooth_quartz", (x, y), (x + r.uniform(.04, .15), y + r.uniform(-.04, .05)), r.uniform(.010, .028))
    return m


def fresco(s, n, w=2.70, h=1.52):
    """画墙上的一幅，四边一道赭线、一道青边"""
    b = D.Board.of(s, h / 2, .004)
    b.slab("smooth_sandstone", (0, 0), (w + .14, h + .14), 0, .005)
    b.paint(mural(n), (0, 0), .005)
    s.rim_up("light_gray_terracotta", (0, h / 2, .015), w + .14, h + .14, .046, .010)
    s.rim_up("brown_terracotta", (0, h / 2, .015), w + .036, h + .036, .012, .012)


# ─────────────────────────── 院里的日用 ───────────────────────────

def laundry(s, w=2.20, h=1.72):
    """晒衾：「今日晴和，晒衾單兀自有殘雲涴」（拾畫）。两副竹叉架一根竹竿，搭着一床被单、一床夹被；单子上一抹洗不掉的云样的印子"""
    cane = "stripped_bamboo_block[axis=x]"
    for a in (-1, 1):
        x = a * (w / 2 - .06)
        for t in (-1, 1):
            s.bar(cane, (x, 0, t * .30), (x, h + .10, -t * .040), .034, up=(1, 0, 0))
        s.box("brown_terracotta", (x, h - .02, 0), (.050, .050, .075))
    s.bend(cane, [(-w / 2 - .16, h + .030, 0), (-w * .2, h + .010, 0), (w * .2, h + .010, 0), (w / 2 + .16, h + .030, 0)], .042, .034)
    e = s.on(-w * .205, h + .034, 0)
    for q in (-1, 1):                                                        # 素单
        U.cloth(e.on(0, 0, q * .028), 1.00, (1.24, .92)[q < 0], "smooth_quartz", 10, .008, seed=41 + q)
    e.box("smooth_quartz", (0, .003, 0), (1.00, .010, .078))
    m = D.Sheet(.60, .34, "残云涴")                                          # 残云涴：水印子干了，只剩云头样的一圈边
    for st, g in (("light_gray_concrete_powder", .012), ("calcite", 0)):
        for x, y, d in ((.16, .15, .15), (.28, .20, .19), (.41, .15, .14)):
            m.disc(st, (x, y), d + g, .72)
        m.leaf(st, (.02, .12), (.58, .11), .07 + g)
    D.Board.of(e, -.62, .042).paint(m, (.06, 0), 0)
    f = s.on(w * .285, h + .034, 0)
    for q in (-1, 1):                                                        # 夹被，洗旧了的淡青面、白里
        U.cloth(f.on(0, 0, q * .034), .66, (.86, 1.10)[q < 0], "clay", 5, .020, seed=47 + q, hem="smooth_quartz")
    f.box("clay", (0, .005, 0), (.66, .014, .094))
    for i in range(5):                                                       # 印的小青花
        for j in range(4):
            f.box("cyan_terracotta", (-.264 + .132 * i, -.14 - .18 * j - .08 * (i % 2), .034 + .020 * (1 if i % 2 else -1) * (.5 + .16 * j) + .012), (.030, .030, .004), roll=45)


def broom(s, ln=1.36, lean=11):
    """竹扫帚，靠墙立着"""
    e = s.on(0, 0, 0, 0, pitch=-lean)
    e.bar("stripped_bamboo_block[axis=x]", (0, .40, 0), (.02, ln, 0), .030, up=(0, 0, 1))
    for i in range(9):
        a = (i - 4) / 4
        k, st = i % 3 - 1, ("stripped_oak_wood[axis=x]", "stripped_spruce_wood[axis=x]")[i % 2]
        e.bar(st, (a * .035, .52, .006 * k), (a * .175, .02 * abs(a), .022 * k), .040, .026, up=(1, 0, 0))
    for y in (.46, .38):
        e.box("brown_terracotta", (0, y, 0), (.115 + .25 * (.46 - y), .022, .060))


def jar(s, h=.72):
    """水缸，盖半边木盖，搁一只葫芦瓢：「日逐添香換水」（秘議）"""
    U.crock(s, h)
    for a in (-1, 1):                                                        # 半边木盖：两块板
        s.box("stripped_spruce_wood[axis=x]", (-.085 - .062 * (1 - a), h + .014, 0), (.120, .024, .52 - .10 * (1 - a) / 2))
    s.box("stripped_spruce_wood[axis=x]", (-.140, h + .034, 0), (.200, .020, .045))
    q = s.on(-.12, h + .046, .13, 34)
    q.round("yellow_terracotta", (0, .040, 0), .180, .060, 4, 11)
    q.round("packed_mud", (0, .072, 0), .145, .006, 4, 11)
    q.bar("yellow_terracotta", (.080, .050, 0), (.250, .062, 0), .036)


def candlestick(s, h=.34, state=BRONZE):
    """烛台：喇叭座、两道节、承盘，插一支红烛，点着"""
    U._pot(s, ((0, .018, .130), (.018, .045, .090), (.045, h * .50, .036), (h * .50, h * .58, .070), (h * .58, h - .03, .032), (h - .03, h, .120)), state)
    s.round("red_terracotta", (0, h + .085, 0), .046, .17, 3)
    s.round("pink_terracotta", (0, h + .172, 0), .040, .006, 3)
    flame(s, 0, h + .176, 0, 1.25)


def green_memorial(s, w=.30, d=.40):
    """青词：青藤纸，朱书几行，摊在一只小架上。「再看這青詞上，原來就是石道姑在此住持」（魂遊）"""
    q = s.on(0, .060, 0, 0, 18)
    q.box(DARK, (0, 0, 0), (w + .05, .020, d + .04))
    q.box(DARK, (0, .018, d / 2 + .012), (w + .05, .040, .018))
    for a in (-1, 1):
        s.box(DARK, (a * w * .36, .045, -d * .34), (.030, .090, .030))
    q.box("weathered_copper", (0, .013, 0), (w, .006, d))
    for a in (-1, 1):
        q.box(GILT, (0, .0166, a * (d / 2 - .016)), (w, .0014, .006))
    for i in range(6):
        u, n = w / 2 - .034 - .046 * i, (.30, .33, .31, .33, .20, .11)[i]
        for j in range(int(n / .034)):
            q.box("red_concrete", (u, .0168, -d / 2 + .040 + .034 * j), (.019, .0016, .017), 6 * (j % 3 - 1))


def pouf(s, d=.62, h=.15):
    """蒲团：蒲草盘的，一圈压一圈"""
    s.round("stripped_oak_wood[axis=x]", (0, h * .42, 0), d, h * .84, 6)
    s.round("birch_planks", (0, h * .86, 0), d * .92, h * .10, 6)
    s.round("stripped_oak_wood[axis=x]", (0, h * .90, 0), d * .66, h * .10, 6)
    s.round("birch_planks", (0, h * .94, 0), d * .42, h * .10, 4)
    for y in (h * .25, h * .62):
        s.round("stripped_spruce_wood[axis=x]", (0, y, 0), d + .008, .012, 6)


def drapes(s, w, h, state="smooth_quartz", tie="cyan_terracotta", seed=0):
    """一架素幔：上头一道短檐，两幅往两边束。原点在后墙脚下正中"""
    s.box(DARK, (0, h, .06), (w + .08, .045, .045))
    U.cloth(s.on(0, 0, .075), w, .22, state, max(6, round(w / .10)), .014, top=h - .010, seed=seed)
    for i in range(max(4, round(w / .16))):
        n = max(4, round(w / .16))
        s.box(tie, (-w / 2 + w * (i + .5) / n, h - .250, .085), (.012, .060, .012))
    for a in (-1, 1):
        U.cloth(s.on(a * (w / 2 - w * .16), 0, .055), w * .32, h * .50, state, 6, .020, top=h - .02, gather=.46, seed=seed + 2 + a)
        U.cloth(s.on(a * (w / 2 - w * .085), 0, .055), w * .17, h * .36, state, 4, .020, top=h * .50, gather=-.30, seed=seed + 5 + a)
        s.box(tie, (a * (w / 2 - w * .085), h * .50, .058), (w * .18, .040, .064))


def bamboo(w, feet, high, lean, seed=0, leaf=("green_terracotta", "moss_block", "green_concrete_powder")):
    """窗外几竿细竹：一节一节收细，竹叶三片一束往下披，都是两头尖的薄片。「敲彈翠竹窗櫳下」（幽媾）。

    feet 是竿脚的世界坐标 (x, y, z)，high 是（最矮, 最高），lean 是竿梢往哪边斜的 (dx, dz)；檐下长不直，所以往外探
    """
    r = rand("细竹", seed, len(feet))
    for i, (x, y, z) in enumerate(feet):
        h, t = r.uniform(*high), r.uniform(.034, .048)
        dx, dz = lean[0] * r.uniform(.7, 1.25), lean[1] * r.uniform(.4, 1.3) + r.normal(0, .06)
        n = int(h / .34)
        at = lambda k: np.array((x + dx * k ** 1.7, y + h * k, z + dz * k ** 1.7))
        stem = ("bamboo_block[axis=x]", "green_terracotta", "bamboo_block[axis=x]")[i % 3]
        for j in range(n):
            a, b = at(j / n), at((j + 1) / n)
            q = t * (1 - .60 * j / n)
            for e in ((0, 0, 1), (.7, 0, .7))[:2 if j < n / 2 else 1]:       # 下半截两根叠成八角，上半截细，一根就够
                F.bar(w, a, b, q, q * .62, stem, up=e, anchor=b + (0, .2, 0), ext=.004)
            F.bar(w, b - (0, .010, 0), b + (0, .010, 0), q * 1.32, q * 1.32, "green_terracotta" if i % 3 != 1 else "moss_block", up=(1, 0, .3), anchor=b)
            if j < n * .42:
                continue
            for _ in range(1 + int(r.integers(1, 3))):                       # 一枝小杈，三五片叶
                g = r.uniform(0, 6.28)
                d = np.array((math.cos(g), r.uniform(.25, .65), math.sin(g)))
                e = b + d * r.uniform(.16, .30)
                F.bar(w, b, e, .010, .010, "green_terracotta", up=(0, 1, .1), anchor=e)
                for _ in range(int(r.integers(3, 5))):
                    v = d * r.uniform(.3, .9) + (r.normal(0, .5), r.uniform(-1.0, -.25), r.normal(0, .5))
                    v = v / np.linalg.norm(v)
                    F.blade(w, e, v, (v[2], .6, -v[0]), r.uniform(.19, .31), r.uniform(.038, .056), leaf[int(r.integers(len(leaf)))], .006, e + (0, .1, 0))
