"""小品：秋千、断井、护花铃、雕阑花台、园门、篱门、竹篱、踏步、方桌、纱灯、燕窠、石桌、盆景。屋里的家具、插屏、竹帘在 kit/furniture.py。

大件用方块（要能走、能挡），细处用细件。除特别说明外，fr 的 y=0 是地面那层方块，地面顶在 y=1.0。
"""

import math
from functools import partial

import numpy as np

from core import noise
from core import states as S
from core.rand import pick
from core.rand import rng as rand
from core.world import GROUND, Frame
from kit import afar
from kit import bloom as B
from kit import fine as F
from kit import furniture as U
from kit import timber as T
from kit import wall as W

GOLD, GREEN = "yellow_terracotta", "green_terracotta"                         # 描金、石绿，都褪了

# ─────────────────────────── 剧中之物 ───────────────────────────

def rope(w, a, b, core, strands, t=.030, turn=.26, anchor=None):
    """一根绳：当中一根芯子，外头几股细的拧着绕上去，turn 米一圈。五格以外看不出拧，换成芯子上一截一截的色；再远只剩芯子，隔着湖也在"""
    a, b, n0 = np.array(a, float), np.array(b, float), len(w.displays)
    F.bar(w, a, b, t, t, core, anchor=anchor)
    F.whole(w.displays[n0:], 60, one=n0 + 1)
    u = (b - a) / np.linalg.norm(b - a)
    e = F.unit(np.cross(u, (0, 0, 1)))
    f, n = np.cross(u, e), max(4, round(np.linalg.norm(b - a) / turn * 5))
    for k, ink in enumerate(strands):
        P = [a + (b - a) * i / n + (e * math.cos(q) + f * math.sin(q)) * t * .52 for i in range(n + 1) for q in (2 * math.pi * (i / 5 + k / len(strands)),)]
        for p, q in zip(P, P[1:]):
            F.bar(w, p, q, t * .52, t * .52, ink, up=(e + f), anchor=anchor, ext=.003)
    m, s = round(np.linalg.norm(b - a) / turn), len(strands)
    afar.twin(w, n0 + 1, 5, 16, lambda one: [F.bar(one, p - u * turn * .14, p + u * turn * .14, t * 1.2, t * 1.2, strands[k % s], up=(e + f), anchor=anchor)
                                            for k in range(m * s) for p in (a + (b - a) * (k + .5) / m / s,)])


def skirt(fr, x, ys, z, tilt):
    """「冷鞦韆尚挂下裙拖」（拾畫）：一角旧裙搭过踏板，软软地垂到草上，裙拖铺开。原是红裙（「紅裙綠襖」，魂遊），日晒雨淋褪了；
    只有一个颜色，深浅全在褶子里，裙脚一道没褪尽的襕边，裙腰是一条白布。(x, z) 是踏板当中，ys 是板心的高"""
    r, top = rand("裙拖", 3), ys + .046
    # 顺着裙子走：离板心多远 z、多高 y、收成多宽、褶子压扁几成、往旁边偏多少
    way = np.array(((-.225, top - .33, .33, .10, -.05), (-.196, top - .14, .31, .30, -.03), (-.156, top - .006, .30, .16, -.01), (0, top, .29, .12, 0), (.152, top - .004, .30, .16, 0),
                    (.200, top - .09, .32, .46, .01), (.212, top - .24, .36, .66, .02), (.224, 1.20, .43, .66, .04), (.258, 1.075, .51, .52, .06), (.35, 1.024, .59, .32, .09),
                    (.50, 1.018, .67, .24, .13), (.68, 1.016, .75, .22, .18), (.92, 1.012, .84, .18, .25)))
    m, n, full = 28, 5, 1.10
    k = np.linspace(0, len(way) - 1, m + 1)
    W = np.array([np.interp(k, range(len(way)), way[:, c]) for c in range(5)]).T
    W[1:-1] = (W[:-2] + 2 * W[1:-1] + W[2:]) / 4                              # 转弯处揉圆
    lean, (p1, p2, p3) = math.tan(math.radians(tilt)), r.uniform(0, 6.28, 3)

    def q(a, t):
        i = round(t * m)
        z0, y0, wide, press, side = W[i]
        d = W[min(i + 1, m), :2] - W[max(i - 1, 0), :2]
        d = d / np.linalg.norm(d)
        far = max(z0 - .24, 0) / .68                                         # 铺在草上的那一截：一头短、一头拖得长，斜斜的一个角
        out = U.crease(a, n, full, wide) * press * (1 + .45 * math.sin(5.1 * a + p1 + 2.2 * t))                # 褶子有深有浅、有宽有窄
        u = (a + .030 * math.sin(2 * math.pi * 1.7 * a + p2 + 2.5 * t) + .016 * math.sin(2 * math.pi * 3.1 * a + p3) - .5) * wide
        rest = max(min(far * 6, 1), min(1, max(0, (.215 - abs(z0)) / .03)) if y0 > ys - .10 else 0)
        up = out + (abs(out) + .010 * min(far * 6, 1) * (1 + math.sin(11 * far + 4 * a))) * rest               # 贴着板、落了地，褶子只往外拱；草上还有几道横的皱
        z0, y0 = z0 - d[1] * up, y0 + d[0] * up
        z0 -= far * .68 * (.50 * (1 - a) ** 1.3 + .05 * math.sin(9 * a + 1) + .035 * math.sin(23 * a + p1))
        return fr.pt(x + u + side, y0 + lean * u * max(0, min(1, (y0 - 1.05) / .4)), z + z0)
    short = r.integers(0, 2, 4 * n)                                          # 裙脚磨毛了，一条长一条短

    def ink(i, j):
        if j >= m - short[i] * (i % 4 > 1):
            return None
        return "white_terracotta" if j < 3 else "red_terracotta" if j in (m - 4, m - 3) else "pink_terracotta"
    U.drape(fr.w, q, 4 * n, m, ink, fr.pt(x + .1, ys + .7, z + .75), far=(8, 14, 60), then=(3, 9, 14))     # 曲水边、断垣缺口都要望得见（拾畫）


def swing(fr, x=0, z=0, h=5.7, half=1.9, seat=.5, wood="mangrove_planks", tilt=-9):
    """秋千：两根朱漆立柱、一根横梁，照明人画里仕女荡秋千的那种架子；梁嵌在两柱当中，不出头，柱头各一粒莲苞。
    「畫板」「彩繩」是老说法：两股彩绳从梁上垂下来，踏板歪着，搭一角裙裾——「冷鞦韆尚挂下裙拖」（拾畫）。梁沿 x，向 z 荡"""
    w, cx, cz, top = fr.w, x + .5, z + .5, 1 + h
    red, B, R = "stripped_mangrove_wood[axis=x]", partial(F.box, fr), partial(F.prism8, fr)
    beam = top - .36
    for s in (-1, 1):
        px = cx + s * half
        R(wood, (px, 1 + h / 2, cz), .21, h)
        for st, y, d, tall in ((GOLD, top - .60, .235, .030), (GREEN, top - .52, .228, .13), (GOLD, top - .44, .235, .030), (GOLD, top - .015, .250, .035),
                               (GREEN, top + .020, .205, .040), (wood, top + .085, .225, .100), (wood, top + .160, .165, .060), (GOLD, top + .205, .080, .050)):
            R(st, (px, y, cz), d, tall)
        R("polished_andesite", (px, 1.07, cz), .50, .20)
        R("andesite", (px, 1.20, cz), .40, .07)
        for t in (-1, 1):                                                    # 前后荡，力在前后：两根戗木，脚下各垫一块石头
            F.bar(w, fr.pt(px, 2.55, cz + t * .06), fr.pt(px, .98, cz + t * .78), .115, .115, red, up=(1, 0, 0), anchor=fr.pt(px + s * .4, 1.8, cz + t * .5))
            B("andesite", (px, 1.01, cz + t * .80), (.26, .12, .24), t * 11 + s * 7)
    B(wood, (cx, beam, cz), (2 * half - .19, .20, .17))
    for s in (-1, 1):                                                        # 箍头：一道绿、两道金，漆剥得差不多了
        for st, u, wide in ((GREEN, 1.52, .20), (GOLD, 1.395, .030), (GOLD, 1.645, .030)):
            B(st, (cx + s * u, beam, cz), (wide, .208, .178))
        o, across = np.array(fr.pt(cx + s * (half - .10), beam - .10, cz), float), np.array(fr.pt(-s, 0, 0), float) - fr.pt(0, 0, 0)
        F.cut(w, _spandrel, (0, .46, -.34, 0), o, across, (0., 1., 0.), .045, red, px=.022, anchor=fr.pt(cx + s * 1.5, beam - .5, cz + .4))
    ys, wd = 1 + seat, .80
    for s in (-1, 1):
        yb, u = ys + s * wd / 2 * math.sin(math.radians(tilt)), cx + s * wd / 2
        rope(w, fr.pt(u, beam, cz), fr.pt(u, yb + .06, cz), "red_terracotta", ("yellow_terracotta", "cyan_terracotta"))
        for i in range(4):                                                   # 梁上绕几道，踏板底下兜过去打个结
            B(("red_terracotta", "yellow_terracotta")[i % 2], (u + (i - 1.5) * .034, beam, cz), (.032, .226, .196), 0, 0, 4)
        for i in range(2):
            B(("red_terracotta", "yellow_terracotta")[i], (u + (i - .5) * .034, yb, cz), (.032, .105, .352), 0, 0, tilt)
        R("red_terracotta", (u, yb + .10, cz), .062, .07)
    B(wood, (cx, ys, cz), (wd + .14, .052, .30), 0, 0, tilt)
    F.whole(w.displays[-1:], 60, one=len(w.displays))
    for t in (-1, 1):
        B(GOLD, (cx, ys, cz + t * .1505), (wd + .10, .018, .004), 0, 0, tilt)
    skirt(fr, cx + .05, ys, cz, tilt)
    for s in (-1, 1):                                      # 立柱是细件，给两格隐形的实体，免得人从柱子里穿过去
        fr.box(x + s * 2, 1, z, x + s * 2, 2, z, "barrier")
    fr.keep_clear(x - 1, 1, z - 3, x + 1, 6, z + 3)


def _spandrel(a, b):
    """梁柱交角的一片花牙：一条卷草的轮廓"""
    k = a / .46
    return b > -.34 * (1 - k) ** 1.7 - .045 * math.sin(math.pi * min(1, 2.6 * k)) * (1 - k) and not math.hypot(a - .105, b + .085) < .040


def well(fr, x=0, z=0, broken=True):
    """断井：八角井栏倒了两片，井水还在"""
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            fr.set(x + a, 0, z + b, "mossy_cobblestone" if a and b else "polished_andesite")
            if (a, b) != (0, 0):
                fr.set(x + a, -1, z + b, "mossy_stone_bricks")
    fr.set(x, 0, z, "water")
    fr.set(x, -1, z, "water")
    fr.set(x, -2, z, "mossy_cobblestone")
    c = (x + .5, 1.0, z + .5)
    out = dict(skip=(1, 2) if broken else (), anchor=(x + .5, 1.6, z + .5))
    F.ring8(fr, c, .56, .14, .5, "andesite", alt={3: "mossy_cobblestone", 6: "mossy_cobblestone"}, **out)
    for y, ri, t, h, st in ((0, .55, .20, .09, "polished_andesite"), (.09, .55, .175, .025, "andesite"), (.41, .55, .175, .025, "andesite"), (.435, .53, .22, .085, "polished_andesite")):
        F.ring8(fr, (c[0], c[1] + y, c[2]), ri, t, h, st, alt={3: "mossy_cobblestone"}, **out)      # 上下两道边，当中让出一圈素面
    for k in range(8):                                     # 每面一方起线的池子
        a = math.radians(45 * k)
        for b, y, wd, h in ((0, .145, .40, .018), (0, .375, .40, .018), (-.19, .26, .018, .23), (.19, .26, .018, .23)):
            if k not in out["skip"]:
                p = np.array((math.cos(a), 0, math.sin(a))) * .702 + np.array((-math.sin(a), 0, math.cos(a))) * b
                F.box(fr, "polished_andesite", (c[0] + p[0], c[1] + y, c[2] + p[2]), (.02, h, wd), -45 * k, anchor=out["anchor"])
    fr.set(x, 1, z, "barrier")                             # 井栏要拦得住人：细件没有碰撞，免得掉下去
    if broken:
        F.box(fr, "andesite", (c[0] + 1.25, 1.08, c[2] + .75), (.5, .14, .58), -28, 0, 4)
        F.box(fr, "mossy_stone_bricks", (c[0] + .85, 1.1, c[2] + 1.35), (.35, .14, .46), 50, 8, 0)


def bell(fr, x, y, z, drop=.5):
    """护花铃：一缕红丝系一枚小金铃，铃舌下垂一点红穗，有鸟雀来就掣绳惊它（《開元天寶遺事》）。(x, y, z) 是系绳的那一点，红丝长 drop"""
    y -= drop
    a = (x, y + .03, z)
    F.box(fr, "red_wool", (x, y + drop / 2, z), (.025, drop, .025), anchor=a)
    F.box(fr, "raw_gold_block", (x, y - .07, z), (.13, .13, .13), 20, anchor=a)
    F.box(fr, "raw_gold_block", (x, y - .14, z), (.17, .04, .17), 20, anchor=a)
    F.box(fr, "red_wool", (x, y - .24, z), (.03, .16, .03), anchor=a)


def terrace(w, cells, ground, low, wood=None, gaps=(), stone=(("polished_andesite", .72), ("stone_bricks", .18), ("mossy_stone_bricks", .10)), seed=0):
    """层层跌落的花台：台沿露土的一面换成条石，沿台口立雕阑（wood 为 None 就不立）；靠山的一面，坡土切出来的坎也用条石挡住。

    cells 是台地的世界格子，高低看 ground；low 是园里平地的高度，脚踩平地的石脚潮；gaps 不设栏。返回能种花的格子
    """
    r = rand("花台", seed, len(cells))
    cells = set(cells)
    lines, edge = {}, set()
    for x, z in cells:
        g = ground(x, z)
        for d, (dx, dz) in S.DIRS.items():
            n = ground(x + dx, z + dz)
            if n is None or n >= g:
                continue
            edge.add((x, z))
            for y in range(n + 1, g + 1):
                w.set(x, y, z, pick(r, stone))
            if (x, z) not in gaps:
                lines.setdefault((d, z if dz else x, g), []).append(x if dz else z)
    w.later.append(lambda: _dress_terrace(w, cells, ground, low, seed))
    bank = {(x + dx, z + dz) for x, z in cells for dx, dz in S.DIRS.values()} - cells
    w.later.append(lambda: _dress_terrace(w, bank, ground, low, seed + 50, cells))
    if wood:
        for (d, at, g), run in sorted(lines.items()):
            fr = Frame(w, 0, g, 0, "south")
            for a, v in T.spans(run):
                if v > a:
                    ends = ((a, at), (v, at)) if d in ("north", "south") else ((at, a), (at, v))
                    (T.carved_rail if wood is T.STONE else T.fine_rail)(fr, *ends, 1, *(() if wood is T.STONE else (wood,)))
    return sorted(cells - edge)


def _dress_terrace(w, cells, ground, low, seed, onto=None):
    """花台的脸面：条石两三尺一段，上下错缝，台口压一道挑出来的石沿，沿里头一直是土。

    方块逐格有白边，像贴瓷砖；贴上长料才是「用文石為欄，參差數級」（《長物志》卷二）。潮的一头成片返苔，苔从石脚往上爬。条石、压面石、苔脚都照 kit/wall.revet。
    onto：只贴挨着这些格子的土坎（花台靠山的一面）；压面石占着的地方记进 w.kerb，坡皮铺到那里收住
    """
    r, wet = rand("花台贴面", seed, len(cells)), noise.point(("花台苔", seed), 3.0)
    open_ = lambda x, y, z: not S.is_full(w.get(x, y, z))
    for d, (dx, dz) in S.DIRS.items():
        rows = {}
        for x, z in cells:
            g, n = ground(x, z), ground(x + dx, z + dz)
            if onto is not None and (g is None or not any((x + a, z + b) in onto and ground(x + a, z + b) < g for a, b in S.DIRS.values())      # 收头的一格，拐过去的一面也贴
                                     or w.kind[w.own[w.at_idx(x, g, z)]] != GROUND or not S.is_full(w.get(x, g, z))):
                continue
            if n is not None and n < g and open_(x + dx, g, z + dz):
                if onto is not None:
                    w.kerb.setdefault((x, z), []).append((dx, dz))
                rows.setdefault((z if dz else x, g, n), []).append(x if dz else z)
        for (at, g, n), run in sorted(rows.items()):
            for a, b in T.spans(run):
                cell = lambda u, y: (u, y, at) if dz else (at, y, u)
                out = at + .5 + (dx + dz) * .5                                # 台帮这一面的坐标
                P = lambda u, y, o: (u, y, out + (dx + dz) * o) if dz else (out + (dx + dz) * o, y, u)
                lo, hi = a - .05 * open_(*cell(a - 1, g)), b + 1 + .05 * open_(*cell(b + 1, g))
                damp = lambda u: wet(*cell(u, 0)[::2])
                W.revet(w, P, lo, hi, n + 1, g + 1, r, cope=.70, wet=damp, dry=n > low + 1)
                for u in np.arange(a + .25, b + 1, .5):
                    if onto is None and lo + .8 < u < hi - .8 and S.is_full(w.get(*cell(math.floor(u), g))) and open_(*cell(math.floor(u), g + 1)):      # 沿里是土
                        for f in (-.13, .13):
                            q = P(u + f + r.normal(0, .03), g + 1.002, -.80 + r.normal(0, .03))
                            size, yaw = (r.uniform(.30, .42), .012, r.uniform(.30, .42)), float(r.uniform(0, 90))
                            F.box(F._World(w), pick(r, B.EARTH), q, size, yaw, float(r.normal(0, 1)), anchor=P(u, g + 1.3, -.7))
                    k = max(1, round((g - n - .1) / .30))
                    if damp(u) < .42:                                        # 再潮一点，苔就顺着石缝往上走：细细一条，不是一块一块贴在石面上
                        for i in range(1, k):
                            if r.random() < .62 - .2 * i:
                                B.felt(w, *P(u + r.uniform(-.2, .2), n + 1 + (g - n - .108) / k * i - .01, .048), r.uniform(.06, .10), r, (dx, 0, dz), 4.5)


# ─────────────────────────── 门 ───────────────────────────

def double_door(fr, x=0, y=1, z=0, open=(68, 17), leaf="black_terracotta"):
    """黑漆双扇园门，装在 3 宽 3 高的门洞里（洞占 x-1..x+1、y..y+2）：一扇开着，一扇半掩"""
    X, Y = x - 1, y - 1                                    # 考证脚本以洞口左缘为 0、地面顶为 1
    P = lambda a, b, c: (X + a, Y + b, z + c)
    for c, s in (((1.5, 3.88, .5), (3.0, .24, .5)), ((.1, 2.5, .5), (.2, 3.0, .4)), ((2.9, 2.5, .5), (.2, 3.0, .4))):
        F.box(fr, "dark_oak_planks", P(*c), s)
    F.box(fr, "polished_andesite", P(1.5, 1.05, .5), (2.7, .1, .3))
    for hx, side, yaw in ((.2, 1, open[0]), (2.8, -1, open[1])):
        w, h, y0 = 1.28, 2.62, 1.06
        a, yy = math.radians(yaw), -side * yaw
        cx, cz = hx + side * w / 2 * math.cos(a), .5 + w / 2 * math.sin(a)
        F.box(fr, leaf, P(cx, y0 + h / 2, cz), (w, h, .09), yy)
        ux, uz = math.cos(math.radians(yy)), -math.sin(math.radians(yy))
        nx, nz = math.sin(math.radians(yy)), math.cos(math.radians(yy))
        for sg in (1, -1):
            F.box(fr, "iron_block", P(cx + side * ux * (w / 2 - .22) + nx * .055 * sg, y0 + h * .47, cz + side * uz * (w / 2 - .22) + nz * .055 * sg), (.13, .2, .02), yy)
        for k in (.12, .5, .88):
            F.box(fr, "polished_blackstone", P(cx, y0 + h * k, cz), (w * .98, .07, .1), yy)


CANE = ("stripped_oak_log", "spruce_planks", "oak_log", "stripped_spruce_log")          # 篱上的细竹条，新旧相杂


def wicket(fr, x=0, z=0, seed=2, fallen=True):
    """篱门：「倒了半架」——左扇还歪歪立着，右扇躺在地上。门洞占 x-1..x+1"""
    r = rand("篱门", seed)
    cx, cz = x + .5, z + .5
    for s in (-1, 1):
        F.box(fr, "spruce_log", (cx + s * 1.55, 2.15, cz), (.2, 2.3 + .2 * (s > 0), .2), 0, 0, -3 * s)
    F.box(fr, "spruce_log", (cx - .1, 3.2, cz), (3.5, .14, .14), 0, 0, 3.5)

    def panel(c, w, h, yaw, pitch, roll, n=8):
        M = F._rot(yaw, pitch, roll)
        for i in range(n):
            hh = h * r.uniform(.8, 1.05)
            o = M @ (-w / 2 + w * (i + .5) / n, (hh - h) / 2, 0)
            F.box(fr, CANE[int(r.integers(4))], tuple(a + b for a, b in zip(c, o)), (.055, hh, .055), yaw, pitch, roll)
        for t in (-.36, 0, .36):
            o = M @ (0, h * t, .045)
            F.box(fr, "spruce_planks", tuple(a + b for a, b in zip(c, o)), (w, .05, .045), yaw, pitch, roll)
    panel((cx - .8, 1.95, cz + .05), 1.35, 1.75, -14, -6, 4)
    panel((cx + .95, 1.12, cz + 1.0) if fallen else (cx + .8, 1.95, cz + .05), 1.35, 1.75, 24 if fallen else 12, -84 if fallen else 0, 0)


# ─────────────────────────── 踏步 ───────────────────────────

def steps(fr, x, z, w=3, h=2, y=0, stairs="polished_andesite_stairs", side="stone_brick_stairs", core="stone_bricks"):
    """垂带踏跺：台面在 y，往外（+z）往下 h 级；两侧各一格垂带"""
    hw = w // 2
    for k in range(h):
        yy, b = y - k, z + k
        for a in range(x - hw - 1, x + hw + 2):
            fr.set(a, yy, b, f"{side if abs(a - x) > hw else stairs}[facing=north]")
            for j in range(y - h + 1, yy):
                fr.set(a, j, b, core)


# ─────────────────────────── 室内 ───────────────────────────

def _wood(name):
    """旧的调用写的是木板名，换成顺纹的去皮木"""
    return U.DARK if "dark_oak" in name else U.WARM


def table(fr, x=0, z=0, w=1.6, d=1.0, h=.84, wood="dark_oak_planks", y=1):
    """方桌（占 x 一格）"""
    s = U.Spot(fr, x + .5, y, z + .5)
    U.square_table(s, w, d, h, _wood(wood))
    s.block((x, z))


def lamp4(fr, x, y, z, glow=True, lit=True):
    """四方纱灯，挂在 y+1 的梁下；同格放看不见的光源。

    lit=False 是三年没有人点的：骨架还在，纱黄了、脆了，一格一格地破，破口耷拉着几条，灯盏里剩一截残烛，挂歪了也没人扶正。
    留一点点微光，月色里看得见梁下有它，看不出有人点过
    """
    w, r, n0 = fr.w, rand("纱灯", *fr.pt(x, y, z)), len(fr.w.displays)
    s = U.Spot(fr, x + .5, y + .34, z + .5, 0 if lit else r.uniform(-17, 17), anchor=(x + .5, y + .5, z + .5))
    red, wood = "red_wool" if lit else "red_terracotta", U.DARK
    for v in (.028, .562):                                                   # 灯架：上下两道框、四根角柱、一块翘角的天盖
        s.rim(wood, (0, v, 0), .400, .400, .036, .034)
    s.box(wood, (0, .592, 0), (.470, .026, .470))
    s.box(wood, (0, .618, 0), (.270, .030, .270))
    s.bar(wood, (0, .63, 0), (0, .672, 0), .022, up=(1, 0, 0))
    F.hook(w, s.pt(0, .672, 0), wood, .022)
    for a, b in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        s.box(wood, (a * .176, .295, b * .176), (.030, .50, .030))
        s.bar(wood, (a * .205, .596, b * .205), (a * .262, .636, b * .262), .026)
        if lit or r.random() < .55:                                          # 四角的短穗子，旧灯掉了一半
            s.bar(red, (a * .250, .612, b * .250), (a * .250, .500, b * .250), .011, up=(1, 0, 0))
            s.box(red, (a * .250, .470, b * .250), (.022, .075, .022), 45)
            for d in w.displays[-2:]:                                        # 一盏灯的穗子要在一齐在，远处不剩孤零零一截红
                d["one"] = n0 + 1
    if lit:
        s.box("ochre_froglight", (0, .295, 0), (.336, .500, .336))
    else:
        s.round(U.PEWTER, (0, .056, 0), .130, .014, 3)
        s.box("bone_block[axis=x]", (.004, .084, 0), (.030, .046, .030), 20)
        s.box("bone_block[axis=x]", (-.006, .068, .010), (.052, .012, .044), -14)
        s.box("black_concrete", (.004, .113, 0), (.006, .018, .006))
    worst = int(r.integers(4))                                               # 迎风的一面破得最厉害
    for q in range(4):
        e = s.on(0, 0, 0, 90 * q)
        e.box(wood, (0, .295, .172), (.012, .50, .012))
        for v in (.190, .400):
            e.box(wood, (0, v, .172), (.326, .012, .012))
        for a, (v0, v1) in ((a, v) for a in (-1, 1) for v in ((.045, .184), (.196, .394), (.406, .545)) if not lit):
            _gauze(e, r, (a * .0845, (v0 + v1) / 2), (.157, v1 - v0), .25 if q == worst else .62)
    s.box(red, (0, -.012, 0), (.014, .06, .014))
    s.box(red, (0, -.050, 0), (.042, .042, .042), 45, 0, 45)
    for i in range(5):
        a = 72 * i + 10
        u, t = math.cos(math.radians(a)), math.sin(math.radians(a))
        s.bar(red, (u * .008, -.066, t * .008), (u * (.020 if lit else .012 + .02 * r.random()), -.250 + .05 * r.random(), t * .018), .015, up=(1, 0, 0))
    if lit:
        for d in w.displays[n0:]:                                            # 灯自己是亮的
            d["light"] = [15, 12]
    if glow:
        fr.set(x, y, z, f"light[level={13 if lit else 3}]")


def dusk(fr, cells):
    """没有人点灯的屋子，暗处补一点看不见的光，月色里认得出梁柱。七级，要摆匀：照在墙上四到六级，真机里和月下的粉墙一样亮，再亮就像有人点了灯"""
    for c in cells:
        fr.set(*c, "light[level=7]")


def _gauze(e, r, c, size, keep):
    """灯面上的一格旧纱：好的、撕开的、没了的。撕口是斜的，边上挂着一两条。e 是这一面，c、size 是格子的中心与宽高，keep 是好的占几成"""
    (u, v), (wide, tall), t, k = c, size, .172, r.random()
    ink = pick(r, (("smooth_sandstone", .55), ("stripped_birch_wood[axis=y]", .30), ("mushroom_stem", .15)))
    if k < keep:
        e.box(ink, (u, v, t), (wide, tall, .005))
        return
    if k < keep + (1 - keep) * .62:                                          # 上头还绷着，下头斜斜撕掉一角
        h0, h1 = sorted((r.uniform(.26, .42), r.uniform(.50, .80)), reverse=r.random() < .5)
        low, V = min(h0, h1) * tall, lambda *p: e.M @ np.array(p, float)
        e.box(ink, (u, v + tall / 2 - low / 2, t), (wide, low, .005))
        F.affine(e.w, e.pt(u - wide / 2, v + tall / 2 - h0 * tall, t - .003), V(wide, (h0 - h1) * tall, 0), V(0, low, 0), V(0, 0, .006), ink, anchor=e.at)
    for _ in range(int(r.integers(1, 3))):
        a, ln = u + r.uniform(-.4, .4) * wide, r.uniform(.35, .85) * tall
        e.on(a, v + tall / 2, t + .004, 0, -r.uniform(5, 30), r.uniform(-14, 14)).box(ink, (0, -ln / 2, 0), (r.uniform(.012, .030), ln, .004))


# ─────────────────────────── 庭院 ───────────────────────────

def bare(w, x, y, z, rx, rz, r):
    """一摊露着的湿土，两个半径 rx、rz：当中几片大的，往外越来越碎，草和苔从边上往里收。整格的地换成泥，就是一个直边的十字；全用碎片，纹路又挤成了一堆木屑"""
    i, size = 0, math.sqrt(rx * rz)
    for n, d, L in ((1, 0, 1.15), (7, .48, .82), (13, .80, .52), (26, 1.0, .28)):
        for k in range(n):
            a, q, i = 2 * math.pi * (k + r.uniform(-.3, .3)) / n, d * r.uniform(.90, 1.10), i + 1
            u, v, s = x + rx * q * math.cos(a), z + rz * q * math.sin(a), L * size * r.uniform(.80, 1.15)
            F.box(F._World(w), "soul_soil" if d < .9 else pick(r, B.EARTH), (u, y + .0015 * (i % 8), v), (s, .012, s * r.uniform(.60, .95)),
                  r.uniform(0, 180), r.normal(0, .4), r.normal(0, .4), anchor=(u, y + .3, v))
    for k in range(11):
        a = 2 * math.pi * (k + r.uniform(.1, .9)) / 11
        B.felt(w, x + rx * 1.10 * math.cos(a), y + .008, z + rz * 1.10 * math.sin(a), r.uniform(.22, .36), r)


def nest(fr, x, y, z, bird=0, mate=0):
    """檐下的燕窠：半只泥碗贴着枋子，口沿粘着草。bird 是燕子的朝向（度），衔着一点泥停在口沿上；mate 是它那一口子，在口沿另一头候着；0 是没有。

    z 是贴着的那个竖面，向 +z 挑出；y 是口沿。——「畫廊前，深深驀見銜泥燕」（尋夢），「成對兒鶯燕呵」（驚夢）
    """
    from kit.birds import swallow
    kw = dict(anchor=(x, y - .12, z + .5))
    for wide, h, deep, dy in ((.20, .08, .13, -.26), (.33, .09, .21, -.18), (.42, .09, .28, -.095), (.47, .05, .31, -.025)):
        F.box(fr, "packed_mud", (x, y + dy, z + deep / 2), (wide, h, deep), **kw)
    for dx, tilt in ((-.17, 14), (.03, -9)):
        F.box(fr, "hay_block", (x + dx, y - .1, z + .30), (.018, .2, .018), 0, 0, tilt, **kw)
    for yaw, (a, b, c) in ((bird, (.16 if mate else .07, 0, .235)), (mate, (-.13, -.02, .215))):        # 成对的一左一右，脸对着脸
        if yaw:
            p, q = fr.pt(0, 0, 0), fr.pt(math.sin(math.radians(yaw)), 0, math.cos(math.radians(yaw)))
            swallow(fr.w, fr.pt(x + a, y + b, z + c), math.degrees(math.atan2(q[0] - p[0], q[2] - p[2])), mud=yaw == bird, anchor=fr.pt(*kw["anchor"]))


def stone_table(fr, x=0, z=0, y=1, stools=4):
    """石桌石凳：八角桌面，四只石鼓凳"""
    cx, cz, g = x + .5, z + .5, float(y) - 1
    a = (cx, g + 2.3, cz)
    F.prism8(fr, "smooth_stone", (cx, g + 1.76, cz), 1.05, .1, anchor=a)
    F.prism8(fr, "andesite", (cx, g + 1.36, cz), .42, .71, anchor=a)
    for k in range(stools):
        t = math.radians(45 + 90 * k)
        F.prism8(fr, "andesite", (cx + 1.0 * math.cos(t), g + 1.23, cz + 1.0 * math.sin(t)), .4, .46, anchor=a)
    fr.set(x, y, z, "barrier")


def penzai(fr, x=0, z=0, stand="andesite"):
    """盆景：石墩、圆盆、一株三台的小松"""
    cx, cz = x + .5, z + .5
    a = (cx, 2.1, cz + .3)
    F.prism8(fr, stand, (cx, 1.28, cz), .62, .56, anchor=a)
    F.prism8(fr, "brown_terracotta", (cx, 1.68, cz), .62, .22, anchor=a)
    F.prism8(fr, "moss_block", (cx, 1.8, cz), .5, .02, anchor=a)
    for c, s, r in (((-.03, 1.97, 0), (.09, .38, .09), (0, 0, 14)), ((.02, 2.24, 0), (.07, .32, .07), (0, 8, -34)), ((-.13, 2.12, .02), (.045, .24, .045), (0, 0, 62))):
        F.box(fr, "spruce_log", (cx + c[0], c[1], cz + c[2]), s, *r, anchor=a)
    for dx, y, dz, s in ((-.28, 2.2, .04, .4), (.16, 2.40, -.03, .46), (-.02, 2.52, .04, .3)):
        F.box(fr, "azalea_leaves[persistent=true]", (cx + dx, y, cz + dz), (s, .13, s * .8), 20, anchor=a)
    fr.set(x, 1, z, "barrier")


def flat_rocks(fr, spots, seed=0):
    """平矮湖石，散放着当坐处；spots 里第一块立成靠背"""
    r = rand("坐石", fr.cx, fr.cz, seed)
    k = ("andesite", "tuff", "mossy_cobblestone")
    for i, (x, z) in enumerate(spots):
        if fr.is_air(x, 1, z):
            fr.set(x, 1, z, "andesite" if i == 0 else f"{k[int(r.integers(3))]}_slab[type=bottom]")


def hurdle(fr, x0, x1, z=0, h=1.75, seed=0):
    """一段竹篱：细竹条编的，三道横挡，高低不齐；走不过去，看得过去"""
    r = rand("竹篱", x0, x1, seed)
    n = round((x1 + 1 - x0) * 4.5)
    for i in range(n):
        t, x = h * r.uniform(.84, 1.06), x0 + (i + .5) * (x1 + 1 - x0) / n
        F.box(fr, CANE[int(r.integers(4))], (x, 1 + t / 2, z + .5 + .04 * (-1) ** i), (.06, t, .05), 0, 0, r.uniform(-3, 3))
    for y in (.3, .85, 1.4):
        F.box(fr, "spruce_planks", ((x0 + x1 + 1) / 2, 1 + y * h / 1.75, z + .5), (x1 + 1 - x0, .06, .05), 0, 0, r.uniform(-1, 1))
    fr.box(x0, 1, z, x1, 1, z, "barrier")


def creeper(fr, x0, x1, z=0, h=1.75, seed=0):
    """爬在篱上的藤：几根细茎从根上绕着竹条往上盘，翻过篱头垂下来一截；叶子一片一片，薄的，两面都披，上密下疏"""
    r, w = rand("爬藤", x0, x1, seed), fr.w
    at = lambda q: np.array(fr.pt(*q), float)
    out = at((0, 0, 1)) - at((0, 0, 0))                                       # 篱的正面朝哪边
    side = at((1, 0, 0)) - at((0, 0, 0))
    for _ in range(round((x1 + 1 - x0) * 2.4)):
        x, high, s, k = r.uniform(x0 + .1, x1 + .9), h * r.uniform(.86, 1.06), 1 if r.random() < .5 else -1, r.uniform(0, 6)
        run = r.uniform(-.5, .5)                                              # 往左右爬开多远
        stem = [(x + run * t + .13 * math.sin(5 * t + k), 1 + high * t, z + .5 + s * .085) for t in np.linspace(0, 1, 6)]
        stem += [(x + run + s * .05 * j, 1 + high - .02 - .13 * j * j, z + .5 - s * (.03 + .09 * j)) for j in (1, 2)]       # 翻过篱头，垂到那一面
        for a, b in zip(stem, stem[1:]):
            F.bar(w, at(a), at(b), .016, .016, "stripped_spruce_wood[axis=x]", anchor=at((a[0], a[1], z + .5 + s * .6)))
        for i in range(46):
            t = r.beta(1.7, 1.0) * (len(stem) - 1)
            a, b = np.array(stem[int(t)]), np.array(stem[min(int(t) + 1, len(stem) - 1)])
            q, face = a + (b - a) * (t % 1), (s if t < 5 else -s) * (1 if r.random() < .8 else -1)
            q = at((q[0] + r.normal(0, .15), q[1] + r.normal(0, .06), z + .5 + face * r.uniform(.075, .15)))
            n, turned = out * face, math.radians(r.uniform(-75, 75))
            if i % 3 == 0:                                                    # 三片里一片是整丛的薄叶，垫在后头，篱笆才盖得住
                a, b = r.uniform(.20, .36), math.degrees(math.atan2(out[0], out[2]))
                F.box(F._World(w), pick(r, B.IVY), tuple(q), (a, a * r.uniform(.8, 1.2), .012), b + r.normal(0, 9), r.normal(0, 9), r.uniform(0, 90), anchor=tuple(q + n * .5))
            else:
                u = B.unit(side * math.sin(turned) - B.UP * math.cos(turned) + n * r.uniform(.15, .5))
                B.blade(w, q, u, n, r.uniform(.10, .17), r.uniform(.07, .10), B.GREENS[int(r.integers(0, 4))], t=.005, anchor=tuple(q + n * .5))


