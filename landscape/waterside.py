"""水边的活计：坡皮、岸边零石、曲水的跌水与汀步、溪的来处、水草。都是照着建完的样子铺，所以最后进场（garden.make 里登记在 w.later）。

原文写到水的有「遶的流觴曲水，面著太湖山石」（閨塾）、「這一灣流水」（尋夢）、「諸餘拋散池塘裏去」（回生）几句；
跌水、汀步、水窦、石罅泉、菖蒲都是照明人园书补建的。
"""

import math
from itertools import pairwise

import numpy as np

from config import site_plan as P
from core import states as S
from core.rand import pick
from core.rand import rng as rand
from core.world import SOFT, WATER
from kit import fine as F
from kit import path as K
from kit import stone
from kit import wall as W
from landscape import bank as B
from landscape import ways, weeds
from landscape.terrain import SOAKED, SURFACE

FACE, BRIM = B.FACE, B.BRIM


def build(g):
    w, land = g.w, g.land
    roads = set().union(*g.routes.values())
    slope = land.slope.settle(w, roads)
    for x, z in sorted(slope.edge):                                                               # 路沿一半悬在坡上的格子：方块的角会从坡里戳出来，换成看不见的，人照样踩得住
        K.weed(w, x, P.GRASS + 1, z)
        if w.is_air(x, P.GRASS + 1, z):
            w.soil(x, P.GRASS, z, "barrier")
        low = min(float(slope.at(x + a, z + b)) for a in (.05, .5, .95) for b in (.05, .5, .95))      # 坡面在这一格里已经落到水线，水面那一层的石头也别露方角
        if low < P.GRASS + .02 and any(w.name(x + a, SURFACE, z + b) in B.WET for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            w.soil(x, SURFACE, z, SOAKED)
    for x, z in land.brook:                                                                       # 曲水上段的岸：侧面露着，先铺成苔，收尾时就不会花一块石一块泥
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + a, z + b) not in land.brook and w.name(x + a, P.GRASS, z + b) in ("grass_block", "dirt"):
                w.soil(x + a, P.GRASS, z + b, "moss_block")
    for i, j in np.argwhere(land.half):                                                           # 坡腰是半砖，落瓣和野花站不住
        K.weed(w, int(i) + land.o[0], P.GRASS + 1, int(j) + land.o[1])
    with w.part("岸脚", WATER):                                                                    # 坡皮底下是水的格子：垫实了，人踩上去不会掉进湖里
        for i, j in np.argwhere(slope.shelf):
            x, z = int(i) + slope.box[0], int(j) + slope.box[1]
            if w.name(x, SURFACE, z) in B.WET and w.is_air(x, P.GRASS, z):
                w.set(x, SURFACE, z, SOAKED)
    with w.part("坡皮", SOFT):
        beds(w, slope)
        B.skin(w, slope)
        B.tuck(w, slope.at, [(int(i) + land.o[0], B.TOP - .5, int(j) + land.o[1]) for i, j in np.argwhere(land.half)])
        dry, road, px, pz = slope.built & ~slope.rill | slope.wet, slope.road.copy(), *P.SPRING
        head = [c for c in roads - set(land.brook) if any((c[0] + a, c[1] + b) in land.brook for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        paved = K.laid(P.PATHS, g.routes)
        for c in head:                                                                            # 汀步两头的路：石板没盖住的小格让苔铺过来，路头不是一座方台
            if (m := paved.get(c)) is not None:
                i, j = (v * B.N for v in (c[0] - slope.box[0], c[1] - slope.box[1]))
                road[i:i + B.N, j:j + B.N] = m
        shut = lambda x, z: (slope.cell(road, x, z) | slope.cell(dry, x, z) | (np.abs(x - P.RILL_LIP[0][0] - 1) < 2.4) & (np.asarray(z) > P.RILL_LIP[0][1] + .86)
                             | (np.hypot(x - px + .24, z - pz - .14) < .34))                       # 泉落下来的那一掌水面空着
        B.lip(w, slope, shut)
        B.shoulder(w, slope, [(T, hw) for _, T, hw in flags(g)])
    fall(g)
    spring(g)
    crossing(g)
    watergate(g)
    with w.part("岸边零石", SOFT):
        shoals(g, slope)
    weeds.build(g, slope)
    decks(g)
    pave(g)
    tidy(g)


def beds(w, slope):
    """临坡的路沿，方块换成了看不见的，坡皮又让开路面：路面底下垫一层实心的苔土，石缝里、石头底下才不露空。路面盖着的几小格要垫，
    路沿外头还没往下斜的几小格也要垫：坡皮只管斜的，平的两不管，就剩一个一米深的黑窟窿。并成几块长方"""
    n, (x0, z0, *_) = B.N, slope.box
    for x, z in sorted(slope.edge):
        if w.name(x, P.GRASS, z) != "barrier":
            continue
        q = slice((x - x0) * n, (x - x0 + 1) * n), slice((z - z0) * n, (z - z0 + 1) * n)
        m = slope.road[q] | (slope.H[q] > B.TOP - .03)
        while m.any():
            i, j = np.argwhere(m)[0]
            k = next((k for k in range(j, n) if not m[i, k]), n)                                  # 先往南伸到头，再整条往东推
            e = next((e for e in range(i, n) if not m[e, j:k].all()), n)
            m[i:e, j:k] = False
            F.slab(w, (x + (i + e) / 2 / n, P.GRASS + .76, z + (j + k) / 2 / n), ((e - i) / n, .47, (k - j) / n), "moss_block", anchor=(x + .5, P.GRASS + 1.4, z + .5))


def flags(g):
    """石板路：(格子, 中线, 立砖的外皮离中线多远)"""
    return [(g.routes[name], K.Trace(pts), K.half(wide) + .07) for name, (pts, wide, kind, _) in P.PATHS.items() if kind == "flag"]


def pave(g):
    """园路的面子。先铺石板大路，再苔径，再荒径：相交处小路从大路边上生出来"""
    taken, order, roads = laps(), {"flag": 0, "moss": 1, "earth": 2}, set().union(*g.routes.values())
    over = set().union(*(K.deck_cells(pts, r)[0] for pts, r, _ in P.BRIDGES.values()))
    with g.w.part("路面", SOFT):
        for i, (name, (pts, wide, kind, _)) in enumerate(sorted(P.PATHS.items(), key=lambda q: order[q[1][2]])):
            K.dress(g.w, pts, wide, kind, g.ground, g.routes[name], taken, (roads | over) - g.routes[name], seed=i)
        for cells, T, hw in flags(g):                                # 垫底的石头有一角戳在立砖外面、又临着坡的，换成苔，和坡上的草接得上
            for x, z in cells:
                if g.w.name(x, P.GRASS, z) == K.BASE["flag"] and any(T.off(a, b) > hw and g.land.slope.at(a, b) < B.TOP - .08 for a in (x, x + 1) for b in (z, z + 1)):
                    g.w.soil(x, P.GRASS, z, "moss_block")
        ways.slip(g.w)
    with g.w.part("踏步", SOFT):                                      # 石板路和各处房基上的是一种石头，山径上的是毛石
        neat = ways.stoops(g.w) | ways.climbs(g, "flag")
        K.treads(g.w, neat, True)
        K.treads(g.w, (ways.climbs(g, "moss") | ways.climbs(g, "earth") | ways.ledges(g.w)) - neat | {(P.STEPS[0], P.GRASS + 1, P.STEPS[1])}, False)


# ─────────────────────────── 曲水 ───────────────────────────

def threads(w, a, b, c, n, r, wide=(.010, .040), reach=(.05, .13)):
    """一挂水里的几丝白：从石唇 a→b 上滑出来，落到 c 那么高。每一丝两节，先弯出去再垂下。站在唇外看，a 在右、b 在左。

    粗细悬殊、三两丝挨成一缕、小半在半空就散了，才是水；一样宽、一样长、隔得一样远的是琴键
    """
    a, b = np.array(a, float), np.array(b, float)
    out = np.cross((b - a) / np.linalg.norm(b - a), (0, 1, 0)) * -1
    for i in range(n):
        g = i // 3 * 3 + 1.5
        p = a + (b - a) * min(max((g + (i + .5 - g) * r.uniform(.25, .95) + r.normal(0, .22)) / n, .01), .99)
        ln, k = wide[0] + (wide[1] - wide[0]) * r.random() ** 2.2, r.uniform(*reach)
        m = "white_stained_glass" if r.random() < .38 else "light_gray_stained_glass"
        q = p + out * k - (0, .16 + .08 * r.random(), 0)
        e = np.array((q[0] + r.normal(0, .012), c + (.10 + .34 * r.random() if r.random() < .42 else 0), q[2])) + out * k * .3
        for u, v in ((p - out * .10 + (0, .014, 0), q), (q, e)):
            F.bar(w, u, v, .010, ln, m, up=out, anchor=q + out * .3 + (0, .1, 0), ext=.004)


def fall(g):
    """石坎上的一挂小跌水：「口如瀑布」（《園冶·曲水》）。

    坎上两格是真的水源，靠看不见的屏障兜住，水朝外的那一面客户端自己会画成往下流的样子，不用流水方块，也不会漫开。
    水面底下紧贴着一道石唇，水只薄薄一层滑过去；两边卧石把口子收窄，当中一块露头的石把水分成一宽一窄两股
    """
    w, r = g.w, rand("跌水")
    (x0, z), (x1, _) = P.RILL_LIP[0], P.RILL_LIP[-1]
    with w.part("曲水石坎", polite=True):
        for x, _ in P.RILL_LIP:
            for q in (z, z + 1):
                K.weed(w, x, P.GRASS + 1, q)
            w.set(x, P.GRASS, z, "water")
            w.set(x, P.GRASS, z + 1, "barrier")
    lip = {(x, q) for x, _ in P.RILL_LIP for q in (z, z + 1)}                # 先前当岸种下的草和笋，铺了水就立在水里了
    w.displays[:] = [d for d in w.displays if not (d["part"] in ("地被", "竹") and d["pos"][1] < P.GRASS + 3.5 and (math.floor(d["pos"][0]), math.floor(d["pos"][2])) in lip)]
    with w.part("跌水", SOFT):
        mid, front = (x0 + x1 + 1) / 2, z + 1.0
        for c, ln, top, m, yaw in ((mid - .52, 1.0, -60.27, "cobbled_deepslate", 2), (mid + .50, .98, -60.22, "tuff", -3)):      # 水下的石唇与石壁：离水的外皮不到一拃
            F.slab(w, (c, (top - 61.04) / 2, front - .30), (ln, top + 61.04, .44), m, yaw, anchor=(c, -60.05, front - .3))
            F.slab(w, (c + .06, (top - 61.30) / 2, front - .10), (ln * .8, top + 61.02, .12), "tuff" if m != "tuff" else "cobbled_deepslate", -yaw, anchor=(c, -60.05, front - .1))
        F.slab(w, (mid, -61.10, front - .05), (2.1, .26, .16), "cobbled_deepslate", 0, anchor=(mid, FACE + .3, front + .4))
        for x, y, q, kind, yaw, s in ((mid - 1.20, -60.44, z + .84, "墩", 24, 1.22), (mid + 1.22, -60.46, z + .82, "方", -18, 1.34), (mid - 1.08, -60.98, z + 1.50, "扁", 60, .85),
                                      (mid + 1.12, -61.02, z + 1.62, "小", 10, 1.15), (mid - 1.85, -60.30, z + .20, "小", 80, 1.2), (mid + 1.95, -60.32, z + .30, "扁", 100, .8),
                                      (mid - 1.95, -60.72, z + 1.10, "墩", 70, 1.15), (mid + 2.05, -60.70, z + 1.15, "方", 40, 1.1),
                                      (mid + .36, -60.62, front + .06, "尖", 12, .62), (mid - .30, -61.16, front + .42, "片", 20, .52), (mid + .30, -61.20, front + .56, "小", -30, .7)):
            B.rock(w, x, y, q, kind, yaw, s, seed=int(q * 10 + x), moss=.6)
        threads(w, (mid + .16, BRIM - .02, front + .012), (mid - .62, BRIM - .02, front + .012), FACE - .02, 17, r)
        threads(w, (mid + .74, BRIM - .02, front + .012), (mid + .54, BRIM - .02, front + .012), FACE - .02, 4, r)
        for _ in range(20):                                                                       # 落水处的几点白沫
            x, q = mid - .22 + r.normal(0, .36), front + .14 + abs(r.normal(0, .13))
            s = r.uniform(.03, .09)
            F.slab(w, (x, FACE + .006, q), (s, .012, s * r.uniform(.5, .9)), "white_wool" if r.random() < .5 else "light_gray_wool", r.uniform(0, 90), anchor=(x, FACE + .4, q + .1))


def spring(g):
    """坟前潭的来水：东北角两块石夹着一道黑缝，缝里渗出一线泉，跌进潭里"""
    w, r = g.w, rand("泉")
    x, z = P.SPRING
    with w.part("石罅泉", SOFT):
        for a, y, b, kind, yaw, s in ((-.62, -59.72, -.38, "墩", 40, 1.30), (.42, -59.62, .30, "尖", -30, 1.45), (.30, -59.55, -.75, "方", 10, 1.5),
                                      (-1.35, -59.95, -.10, "扁", 20, .95), (.55, -59.98, 1.30, "扁", 95, 1.0)):
            B.rock(w, x + a, y, z + b, kind, yaw, s, seed=int(a * 100), moss=.6, face=BRIM)
        F.box(F._World(w), "black_concrete", (x - .10, -59.72, z - .08), (.20, .62, .10), 45, anchor=(x - .5, -59.4, z + .5))
        threads(w, (x - .16, -59.60, z + .22), (x - .32, -59.60, z + .06), BRIM, 5, r, wide=(.010, .021))
        for _ in range(9):                                                                        # 落处溅起的几点白
            a, b, s = x - .24 + r.normal(0, .10), z + .16 + r.normal(0, .10), r.uniform(.02, .05)
            F.slab(w, (a, BRIM + .006, b), (s, .010, s * r.uniform(.5, .9)), "white_wool" if r.random() < .5 else "light_gray_wool", r.uniform(0, 90), anchor=(a, BRIM + .4, b))


def crossing(g):
    """竹径残亭跨过曲水的那几格是汀步：一步一石，石面刚刚出水。石是细件，脚下垫看不见的实块"""
    w, land = g.w, g.land
    cells = [c for c in g.routes["竹径残亭"] if c in land.brook]
    if not cells:
        return
    with w.part("园路", polite=True):
        for x, z in cells:
            w.set(x, P.GRASS, z, "barrier[waterlogged=true]")
            w.keep_clear(x, P.GRASS + 1, z, x, P.GRASS + 3, z)
    line = [p for p in K.curve(P.PATHS["竹径残亭"][0], .1) if (round(p[0]), round(p[1])) in land.brook and land.spring.off(p[0] + .5, p[1] + .5) < .1]
    d = np.r_[0, np.cumsum([np.linalg.norm(b - a) for a, b in zip(line, line[1:])])]
    n = max(2, round((d[-1] + .25) / .74))
    r = rand("汀步")
    with w.part("汀步", SOFT):
        for i in range(n):
            p = line[int(np.argmin(abs(d - d[-1] * (i + .5) / n)))]
            pad(w, r, p[0] + .5 + (.24 if i % 2 else -.20), p[1] + .5, r.uniform(.54, .66), r.uniform(.38, .45), r.normal(0, 14), P.GRASS + 1.02, BRIM)


def pad(w, r, x, z, a, b, yaw, top, face):
    """一块踏石：石头库里的扁石，照 a×b 裁小，顶面刚刚出水；底下垫着发黑的石脚，落到渠底"""
    wide, high, deep = stone.extent("扁")
    stone.lay(w, "扁", x, top - high * .82, z, yaw, (a * .56 / wide, .82, b * .58 / deep), bool(r.integers(2)), seed=int(r.integers(97)), wet=face, moss=.10, low=face, core=False)
    for i, (t, k) in enumerate(((8, .74), (-27, .66))):
        F.slab(w, (x, (face + top - .75) / 2 - .05, z), (a * k, .69 + face - top, b * k), "cobbled_deepslate" if i % 2 else "tuff", yaw + t, anchor=(x, top + .4, z))


def watergate(g):
    """南溪的来处：园墙脚下一孔水窦，低低的石券，里头是黑的，水从暗处出来"""
    w, r = g.w, rand("水窦")
    gx, gz = P.WATER_GATE
    x, z, a, b, y0 = gx + .5, gz - .02, .80, .86, FACE - .04                                       # 券心、半宽、券高、起券
    with w.part("水窦", SOFT):
        air = lambda p, q: (p, max(q, FACE + .3), gz - .4)
        F.box(F._World(w), "black_concrete", (x, -60.62, gz + .80), (2.9, 1.3, .06), anchor=(x, -60.5, gz + .5))
        n = 9
        for i in range(n):                                                                         # 券石：楔形不好做，用方料一块挨一块
            t = math.pi * (i + .5) / n
            c, u = np.array((x + (a + .13) * math.cos(t), y0 + (b + .10) * math.sin(t), z)), np.array((-math.sin(t) * a, math.cos(t) * b, 0))
            u /= np.linalg.norm(u)
            ln = .36 + r.uniform(-.02, .02)
            F.bar(w, c - u * ln / 2, c + u * ln / 2, .25, .34 + r.uniform(0, .05), ("tuff", "andesite", "stone")[int(r.integers(3))], up=(u[1], -u[0], 0), anchor=air(c[0], c[1]))
        for i in range(12):                                                                        # 券背上填实，一直顶到墙脚
            q = x + (i - 5.5) * .17
            lo = y0 + (b + .05) * math.sqrt(max(1 - ((abs(q - x) + .06) / (a + .10)) ** 2, 0)) - .02
            F.slab(w, (q, (lo - 59.99) / 2, z + .16), (.175, -59.99 - lo, .14), ("tuff", "mossy_cobblestone", "tuff", "cobbled_deepslate")[(i * 5 // 7) % 4], 0, anchor=air(q, -60.2))
        for s in (1, -1):                                                                          # 券肩与两边的护石
            F.slab(w, (x + s * 1.16, -60.28, z + .04), (.62, .56, .26), "mossy_cobblestone", 0, anchor=air(x + s * 1.1, -60.2))
            F.slab(w, (x + s * 1.36, -60.86, z + .02), (.50, .70, .30), "tuff", 0, anchor=air(x + s * 1.3, -60.7))
        for i in range(4):                                                                         # 券洞里四根木栅，挡漂来的枯枝
            q = x + (i - 1.5) * .36
            F.bar(w, (q, -61.9, gz + .34), (q, y0 + b * math.sqrt(max(1 - ((q - x) / a) ** 2, 0)) + .08, gz + .34), .05, .05, "dark_oak_planks", anchor=(q, -60.7, gz + .1))


# ─────────────────────────── 桥面 ───────────────────────────

LAP = .38                                                                                         # 石板两头搭上岸多少


def laps():
    """石板搭在岸上的那一截占着的地方（八分之一格一记），路铺到这里钻到它底下"""
    out = set()
    for pts, half, kind in P.BRIDGES.values():
        if kind == "stone":
            (x0, z), (x1, _) = pts
            out |= {(i, j, 0) for x in (x0 - LAP, x1 + 1) for i in range(round(8 * x), round(8 * (x + LAP))) for j in range(8 * (z - half), 8 * (z + half + 1))}
    return out


def decks(g):
    """桥的样子。石桥：一跨三条长石板并排，两头搭上岸，和路一平；木折桥：见 footbridge。人踩的仍是方块（kit/path.deck）"""
    for name, (pts, half, kind) in P.BRIDGES.items():
        if kind == "stone":
            with g.w.part(name + "·石板", SOFT):
                slabs(g.w, pts, half, kerb=name == "南溪桥")
                abut(g.w, K.deck_cells(pts, half)[0])
        elif kind == "wood":
            with g.w.part(name + "·板", SOFT):
                footbridge(g.w, pts, set().union(*g.routes.values()))


def slabs(w, pts, half, kerb=False):
    (x0, z), (x1, _) = pts
    r, top, L = rand("石板桥", x0, z), P.GRASS + 1, x1 - x0 + 1 + 2 * LAP
    n = max(1, round(L / 2.9))
    rows = np.array((-half - .07, -half + .92, half + .05, half + 1.07))                              # 三条石板的边线
    mats = ("stone", "andesite", "stone", "tuff", "andesite", "stone")
    for i in range(n):
        a, b = x0 - LAP + L * i / n, x0 - LAP + L * (i + 1) / n
        for k in range(3):
            m, h, w_ = mats[(i * 2 + k) % len(mats)], top + .055 + r.uniform(0, .012), rows[k + 1] - rows[k]
            edge, c = k != 1, z + (rows[k] + rows[k + 1]) / 2
            for q in (0, 1):                                                                       # 一条石板两件拼，中缝极细，看着是一整条
                x = a + (b - a) * (q + .5) / 2
                F.slab(w, (x, h - (.17 if edge else .03), c), ((b - a) / 2 - (.012 if q else .010), .34 if edge else .06, w_ - .026), m, anchor=(x, top + .5, c))
    if kerb:                                                                                       # 两边一道低石牙，两头敞着
        m = 5
        a, b = x0 + 1.05, x1 - .05
        for c in (rows[0] + .15, rows[3] - .15):
            for i in range(m):
                p, q = a + (b - a) * i / m, a + (b - a) * (i + 1) / m
                m_ = "andesite" if (i + (c > 0)) % 3 else "stone"
                F.slab(w, ((p + q) / 2, top + .185, z + c), (q - p - .02, .27, .22), m_, r.normal(0, .5), anchor=((p + q) / 2, top + .6, z + c))


def abut(w, cells):
    """石桥的桥台：桥面底下露着的岸壁，贴几皮条石，石板就架在它上头"""
    r, y, edge = rand("桥台", *min(cells)), P.GRASS, {}
    for x, z in cells:
        for dx, dz in S.DIRS.values():
            if (x - dx, z - dz) in cells and w.name(x, y - 1, z) == "water" and S.is_full(w.get(x - dx, y - 1, z - dz)):
                edge.setdefault((dx, dz, (x if dx else z) + (dx + dz < 0)), []).append(z if dx else x)
    for (dx, dz, at), run in sorted(edge.items()):
        face = lambda u, h, o, at=at, go=dx + dz, ew=dx: (at + go * o, h, u) if ew else (u, h, at + go * o)
        for a, b in K.spans(run):
            for i in range(3):
                W.course(w, face, a, b + 1, y - .4 + .3 * i, .3, i, r, odd=bool(i % 2))


HALF, SILL = .80, .36                                                                            # 木折桥的桥面往两边各多宽：底下踩得住的是一格，人站到板边上还有半只脚踩着；桥头石多宽


def zigzag(pts, roads):
    """木折桥的真折线，两头从路边算起：(折点, 每一段的左手边, 每个折点上离中线一米的边线在哪里)，转角处沿平分线伸出去"""
    unit = lambda v: np.array(v, float) / np.linalg.norm(v)
    q = [np.array(p, float) + .5 for p in pts]
    for k, j in ((0, 1), (-1, -2)):
        d = unit(q[j] - q[k])
        while (math.floor(q[k][0]), math.floor(q[k][1])) in roads:
            q[k] = q[k] + d
        q[k] = q[k] - d * .5
    left = [unit((b[1] - a[1], a[0] - b[0])) for a, b in pairwise(q)]
    return q, left, [left[0], *((a + b) / (1 + a @ b) for a, b in pairwise(left)), left[-1]]


def outline(pts, roads):
    """木折桥桥面的外圈，画园图用：底下踩的全是看不见的屏障，照方块量不出来"""
    q, _, turn = zigzag(pts, roads)
    return [p + t * HALF for p, t in zip(q, turn)] + [p - t * HALF for p, t in zip(q[::-1], turn[::-1])]


def footbridge(w, pts, roads):
    """木折桥：「板橋須三折，一木為欄」（《長物志》）。两边各一根通长的边梁顺着真折线走，旧木板横铺在上头；到了转折处，板子一块一块斜过去，对上转角的平分线，不留三角口。
    斜着的板头露在外面是一排锯齿，所以再压一道边木盖住，桥边只看见两条通长的线。
    梁搁在一排排木架上，一架两根圆木桩、一道横枋，两米来宽一跨；行进方向的左边立一道木栏，只一根寻杖。桥面和岸一平，两头各压一块桥头石，接着路面
    """
    r, top, (q, left, turn) = rand("桥板", pts[0]), P.GRASS + 1, zigzag(pts, roads)
    seg, nth = [(a, b, float(np.linalg.norm(b - a))) for a, b in pairwise(q)], 0
    at = lambda i, s, o: seg[i][0] + (seg[i][1] - seg[i][0]) * s + (turn[i] * (1 - s) + turn[i + 1] * s) * o      # 第 i 段走到几成处，离中线往左 o
    P3 = lambda p, h: (p[0], top + h, p[1])
    bar = lambda a, b, h, tall, deep, m, **kw: F.bar(w, P3(a, h), P3(b, h), tall, deep, m, anchor=P3((a + b) / 2, .5), **kw)
    for i, (_, _, ln) in enumerate(seg):
        s0, s1 = SILL / ln * (i == 0), 1 - SILL / ln * (i == len(seg) - 1)
        for s, on in ((s0 / 2, i == 0), ((1 + s1) / 2, i == len(seg) - 1)):
            if on:
                bar(at(i, s, .93), at(i, s, -.93), -.11, .30, SILL - .016, pick(r, W.ASHLAR[2]))
        cut = np.cumsum([0, *r.uniform(.8, 1.2, round(ln * (s1 - s0) / .22))])
        for k, (u, v) in enumerate(pairwise(s0 + (s1 - s0) * cut / cut[-1])):
            a, b = (at(i, (u + v) / 2, o * (HALF - .035)) for o in (1, -1))
            # 斜过去的几块照宽的那头裁，窄的那头一块压着一块
            wide = max(float(np.linalg.norm(at(i, v, o) - at(i, u, o))) for o in (HALF, -HALF)) * abs((a - b) @ left[i]) / float(np.linalg.norm(a - b))
            m = pick(r, (("stripped_dark_oak_wood[axis=x]", .60), ("dark_oak_planks", .22), ("spruce_wood[axis=x]", .10), ("spruce_planks", .08)))      # 雨水泡旧了的
            bar(a, b, .019 + .005 * (k % 2) + r.uniform(0, .003), .05, wide - .013, m)
        n = max(1, math.ceil(ln / 2.3))
        for j in range(n):
            u, v = j / n, (j + 1) / n
            nth += 1
            for o in (-1, 1):                                                                      # 梁头收在桥头石里；压边木一截一截接着，高低差一线，接头才不闪
                bar(at(i, max(u, s0 / 2), o * (HALF - .09)), at(i, min(v, (1 + s1) / 2), o * (HALF - .09)), -.125, .24, .14, "stripped_spruce_wood[axis=x]")
                bar(at(i, max(u, s0), o * (HALF - .02)), at(i, min(v, s1), o * (HALF - .02)), .017 + .003 * (nth % 2), .085, .10, "stripped_dark_oak_wood[axis=x]", ext=.018)
            a, b = max(u, s0 * 1.2), min(v, 1 - 1.2 * (1 - s1))
            bar(at(i, a, HALF - .02), at(i, b, HALF - .02), .47, .075, .075, "stripped_dark_oak_wood[axis=x]", ext=.05)
            for s in (a, (a + b) / 2, *([b] if v == 1 and s1 < 1 else [])):                        # 栏杆的短柱，立在压边木上
                p = at(i, s, HALF - .02)
                bar(p, p + left[i] * 1e-3, .25, .46, .078, "stripped_dark_oak_wood[axis=y]")
            if i or j:
                trestle(w, at(i, u, 0), at(i, u, 1) - at(i, u, 0), top - .245)


def trestle(w, c, m, y):
    """一排木架：c 是桥当中，m 是横过桥面的方向（一米宽折成多长），y 是边梁的底。一道横枋，底下两根圆木桩落到水里"""
    a, b = c - m * (HALF + .06), c + m * (HALF + .06)
    air = lambda p: (p[0], y + .8, p[1])
    F.bar(w, (a[0], y - .06, a[1]), (b[0], y - .06, b[1]), .13, .15, "stripped_dark_oak_wood[axis=x]", anchor=air(c))
    for s in (-1, 1):
        p = c + m * s * (HALF - .15)
        F.prism8(F._World(w), "spruce_log[axis=y]", (p[0], y - 1.5, p[1]), .17, 2.9, anchor=air(p))      # 打进湖泥里


def tidy(g):
    """几处小修补：曲水边两窠竹脚下的灰化土换成苔；远香堂水门底下露出来的基岩铺上泥"""
    w = g.w
    for x, z in P.GROVES.get("竹径西", ()):
        for a, b in B.disc(x, z, 2.5):
            if w.name(a, P.GRASS, b) == "podzol":
                w.soil(a, P.GRASS, b, "moss_block")
    x0, z0, x1, z1 = P.BY_KEY["yuan_xiang"].rect
    for x in range(x0, x1 + 1):
        for z in range(z0 - 6, z0):
            if w.name(x, -64, z) == "bedrock" and w.name(x, -63, z) == "water":
                w.soil(x, -64, z, "mud")


# ─────────────────────────── 岸边零石 ───────────────────────────

def shoals(g, slope):
    """零石三两块一组，一大两小，半埋在水边。湖岸疏、溪边密；厅堂的台帮、桥头、石矶附近不放"""
    w, land, r = g.w, g.land, rand("零石组")
    busy = [(x, z, stone.spread(kind, size) + 1.1) for kind, x, z, _, size, *_ in sum(P.SHORE_ROCKS.values(), [])]
    for pts, *_ in P.BRIDGES.values():
        busy += [(x + .5, z + .5, 2.6) for x, z in (pts[0], pts[-1])]
    busy.append((*P.SKIFF[:2], 2.6))
    x0, z0, *_ = slope.box
    gx, gz = np.gradient(slope.s, 1 / B.N)
    edge = np.argwhere(np.abs(slope.s - .10) < .13)
    keep, spots = r.permutation(len(edge)), []
    brook = {c for q in land.courses for c in q.cells}
    for i in keep:
        a, b = edge[i]
        x, z = x0 + (a + .5) / B.N, z0 + (b + .5) / B.N
        if any(math.hypot(x - p, z - q) < d for p, q, d in busy):
            continue
        if any(slope.cell(slope.built, x + p, z + q) for p in (-.9, 0, .9) for q in (-.9, 0, .9)):
            continue
        near = any((math.floor(x) + p, math.floor(z) + q) in brook for p in (-1, 0, 1) for q in (-1, 0, 1))
        if any(math.hypot(x - p, z - q) < (2.3 if near else 6.2) for p, q, _ in spots):
            continue
        spots.append((x, z, near))
        n = np.array((gx[a, b], gz[a, b]))
        n = n / max(np.linalg.norm(n), 1e-6)
        group(w, r, x, z, n, small=near)
    # 曲水上段两岸：石头一半在水里，把草岸咬断
    run = land.spring
    if run is None:
        return
    done = []
    roads = set().union(*g.routes.values())
    for k in range(6, len(run.line) - 1, 3):
        x, z, rad = run.line[k]
        d = run.line[min(k + 2, len(run.line) - 1), :2] - run.line[max(k - 2, 0), :2]
        if np.linalg.norm(d) < 1e-6 or np.linalg.norm(d) > 3:
            continue
        d = d / np.linalg.norm(d)
        for side in (1, -1):
            n = np.array((-d[1], d[0])) * side
            p = np.array((x + .5, z + .5)) + n * (rad + .06)
            if abs(run.off(*p) - .06) > .10 or any(math.hypot(*(p - q)) < 1.25 for q in done) or r.random() < .38:
                continue
            c = (math.floor(p[0]), math.floor(p[1]))
            if any((c[0] + i, c[1] + j) in roads for i in (-1, 0, 1) for j in (-1, 0, 1)) or any((c[0] + i, c[1] + j) in land.sill for i in (-1, 0, 1) for j in (-1, 0, 1)):
                continue
            done.append(p)
            yaw = -math.degrees(math.atan2(d[1], d[0])) + r.normal(0, 16)
            B.rock(w, p[0], BRIM + r.uniform(-.10, .02), p[1], ("扁", "长", "方", "片")[int(r.integers(4))], yaw, r.uniform(.42, .74), seed=k, moss=.35, face=BRIM)


def group(w, r, x, z, n, small=False):
    """一组岸石：n 指向岸上。大的横卧在水线上，小的一前一后"""
    t = np.array((-n[1], n[0]))
    yaw = -math.degrees(math.atan2(t[1], t[0]))
    k = r.uniform(.62, .95) if small else r.uniform(.95, 1.5)
    kind = ("扁", "长", "方", "墩")[int(r.integers(4))]
    B.rock(w, x, FACE + .10 * k, z, kind, yaw + r.normal(0, 14), k, seed=int(x * 7), moss=.4)
    side = 1 if r.random() < .5 else -1
    for i in range(int(r.integers(1, 3)) if small else 2):
        q = np.array((x, z)) + t * side * (k * (.62 + .42 * i) + .22) + n * r.uniform(-.38, .05)
        B.rock(w, q[0], FACE + r.uniform(-.08, .06), q[1], ("小", "扁", "片")[int(r.integers(3))], yaw + r.normal(0, 40), k * r.uniform(.42, .62), seed=i, moss=.2)
        side = -side if i else side
