"""全园的花木：大树、竹、杜鹃坡、荷、地被、落瓣，以及园外青山。各处贴身的花木写在各自的 sites/*.py 里。

季节钉在农历三月上中旬。次序：先大树，再竹与灌木，再地被；后种的碰到先种的自动让开。
"""

import math
from functools import lru_cache

import numpy as np

from config import site_plan as P
from core import noise
from core import states as S
from core.rand import rng as rand
from core.world import SOFT
from kit import bloom as B
from kit import path as K
from kit import plant as G
from kit import stone
from landscape import bank, fauna, hills
from landscape import terrain as T

FEET = P.GRASS + 1


def build(g):
    w, land = g.w, g.land
    gy = land.ground
    feet = lambda x, z: (gy(x, z) if gy(x, z) is not None else P.WATER) + 1
    roads = set().union(*g.routes.values())

    def over(x, z):
        """枝条最低垂到哪：路上留三格净空，水面垂到水，草地留出人眼的高度，免得把后面的景全挡了"""
        return feet(x, z) + 3 if (x, z) in roads else P.WATER + 1 if land.wet(x, z) else feet(x, z) + 2

    inner = lambda x, z: P.GARDEN[0] < x < P.GARDEN[2] and P.GARDEN[1] < z < P.GARDEN[3]
    n0 = len(w.displays)
    with w.part("乔木", SOFT):
        for i, (x, z, h, lean) in enumerate(P.WILLOWS):
            G.willow(w, x, feet(x, z), z, h, R=h * .55, lean=lean, floor=over, seed=i)
        for i, (x, z, h, R) in enumerate(P.ELMS):
            G.elm(w, x, feet(x, z), z, h, R, seed=i)
        for i, (x, z, kind, v) in enumerate(P.BACK_TREES + P.GATE_TREES):
            if kind == "pine":
                G.pine(w, x, feet(x, z), z, k=v, seed=i)
            elif kind == "sophora":
                G.elm(w, x, feet(x, z), z, v, 4.4, mix=G.SOPHORA, seed=i)
            else:
                G.elm(w, x, feet(x, z), z, v, 4.6, seed=i)
        for i, (x, z, kind) in enumerate(P.FLOWER_TREES):
            x, z = round(x), round(z)
            if gy(x, z) is None:
                g.unsown.append(f"花树 {kind} {x, z}")
                continue
            toward = [(a, b) for a in range(-4, 5) for b in range(-4, 5) if land.wet(x + a, z + b)]      # 枝探水面
            k = max(1., math.hypot(*np.mean(toward, axis=0))) if toward else 1.
            lean = tuple(1.3 * v / k for v in np.mean(toward, axis=0)) if toward else (0, 0)
            (G.crab if kind == "crab" else G.peach)(w, x, feet(x, z), z, lean=lean, seed=i)
            G.petals(w, x, z, gy, n=26, seed=i)
    w.trees = w.displays[n0:]                                 # 收尾修枝时要认得哪些细件是树上的
    with w.part("落荚", SOFT):
        w.later.append(lambda: fallen(g, roads))
    with w.part("障景", SOFT):
        x, z, kind, face, k = P.SCREEN_ROCK
        stone.peak(w, x, FEET, z, kind, face, scale=k, mix=stone.PALE, seed=5)
        for i, (_, at) in enumerate(P.SCREENS):
            bosk(w, P.SCREEN_HILLS[i], gy, roads, seed=i, blooms=(74, 64, 36)[i], sprays=(15, 14, 4)[i], face=((0, 1), None, None)[i], reach=(1, 1, .5)[i])      # 湖口那丛矮，看得过去
            G.footing(w, at[0] + .5, FEET, at[1] + .5, *P.SCREEN_FEET[i])
        for (x, z), span in P.THICKETS["桂"].items():         # 压到一格高的几柱顶上垫一格屏障：不然人踩着它们一级级跳上东廊的屋顶
            if span == (0, 1):
                w.set(x, FEET + 1, z, "barrier")
    near = distance(roads)
    close = lambda x, z: (x, z) in near
    with w.part("题名竹", SOFT):                              # 「題名在竹林之上」「刻畫盡琅玕千箇」（拾畫）
        tall = [G.carved(w, x, feet(x, z), z, face, text, seed=i) for i, (x, z, face, text) in enumerate(P.CARVED)]
    with w.part("竹", SOFT):
        for i, ((x, z, face, _), h) in enumerate(zip(P.CARVED, tall, strict=True)):      # 梢头的叶算在「竹」里：「题名竹」这个名下只有刻了字的竿，验收照它认
            G.crest(w, x, feet(x, z), z, face, h, seed=i)
        clear = lambda x, z: not any((x + a, z + b) in roads for a in (-1, 0, 1) for b in (-1, 0, 1))
        cut = lambda x, z: near.get((x, z), 9) < 3.2 and any(a <= x <= c and b <= z <= e for a, b, c, e in P.OLD_CUTS)      # 留一竿够粗的，好刻旧题名
        lanes, z0 = P.BAMBOO_LANES
        for i, name in enumerate(lanes):                      # 竹径两旁先种一溜，走进去两边都是竹
            side = [c for c, d in distance(g.routes[name]).items() if 1.9 < d < 3.7 and inner(*c) and c[1] > z0 and gy(*c) is not None and clear(*c)]
            G.grove(w, side, gy, gap=2.0, seed=60 + i, lo=7, hi=11, near=close, cut=cut)
        for i, (name, cells) in enumerate(P.BAMBOO.items()):
            m = T._signed(T.fill(T.closed(cells), *land.o, land.shape)) + T.noise(("竹", name), land.shape, 3.5) * 1.5 > 0
            cells = [(int(a) + land.o[0], int(b) + land.o[1]) for a, b in np.argwhere(m)]
            G.grove(w, [c for c in cells if inner(*c) and clear(*c)], gy, seed=i, lo=6, hi=10, near=close, cut=cut)
        for i, (name, cells) in enumerate(P.GROVES.items()):
            keep = [c for c in cells if gy(*c) is not None and c not in roads]
            got = G.grove(w, keep, gy, gap=2.7 if name == "石后" else 1.5, seed=30 + i, lo=6, hi=9, near=close, each=7, least=3, bar=P.CANE_FREE, cut=cut)
            g.unsown += [f"竹窠 {name} {c}" for c in cells if name != "石后" and not any(math.dist(c, q) < 3 for q in got)]      # 指定了窠心的，一窠不落
    with w.part("旧刻", SOFT):                                # 路旁别的竹子也留着旧题名，都认不出了；断垣以东、来路上先碰到的那几竿不刻
        G.graffiti(w, [c for box in P.OLD_CUTS for c in P.rect(*box)], gy, roads, skip={(x, z) for x, z, *_ in P.CARVED})
    with w.part("杜鹃坡", SOFT):
        slope = [c for c in P.rect(*P.AZALEA_HILL) if gy(*c) is not None and gy(*c) > P.GRASS and c not in roads]
        g.perch += G.azaleas(w, slope, gy, seed=1, per=1.9, gap=6)
    with w.part("地被", SOFT):
        x0, z0, x1, z1 = P.GARDEN
        cells = [(x, z) for x in range(x0 + 1, x1) for z in range(z0 + 1, z1) if gy(x, z) is not None and (x, z) not in roads and not land.low[x - land.o[0], z - land.o[1]]]
        meadow(g, cells, near)
    koi(g)
    far(g)


def fallen(g, roads):
    """落了的榆荚：树下的土台上、亭阑之间的石板上。土坡的皮铺好了才撒，皮鼓起来的地方不撒，撒了也埋在底下；路面的石片比土高出半寸，照石片的面放"""
    w = g.w
    for i, (x, z, n, s) in enumerate(P.PODS):
        r, spots = rand("落荚", i), []
        for _ in range(n):
            a, b = x + r.normal(0, s), z + r.normal(0, s * 1.3)
            u, v = math.floor(a), math.floor(b)
            y = g.land.ground(u, v)
            if y is not None and S.is_full(w.get(u, y, v)) and w.is_air(u, y + 1, v) and w.rise(a, b) < .05:
                spots.append((a, y + (1.045 if (u, v) in roads else 1), b))
        B.litter(w, spots, r, G.POD, (.05, .07), thin=.95, tilt=4., least=10)


def koi(g):
    """锦鲤：红白、橙白、金黄、墨斑几种，三五尾一群。只在游戏里看得见，离线渲染不画"""
    r = np.random.default_rng(13)
    # 一律用小体形、斑点纹（1280）：别的体形和条纹一看就是海里的小丑鱼。(底色, 纹色)：白底红斑、白底橙斑、橙底白斑、通身橙、通身金黄、白底黑斑
    coats = [1280 | a << 16 | b << 24 for a, b in ((0, 14), (0, 14), (0, 1), (1, 0), (1, 1), (4, 4), (0, 15))]

    def free(x, z):
        a, b = x + r.uniform(-1.5, 1.5), z + r.uniform(-1.5, 1.5)
        wet = g.w.name(int(a // 1), P.WATER, int(b // 1)) == "water"
        if wet:
            g.w.beasts.append(("tropical_fish", (round(a, 2), P.WATER, round(b, 2)), f"Variant:{coats[int(r.integers(len(coats)))]}"))
        return wet
    dry = []
    for x, z, n in P.KOI:
        dry += [(x, z) for _ in range(n) if not free(x, z)]
    for c in dry:                                            # 落在岸上的再放，放到水里为止
        if not any(free(*c) for _ in range(20)):
            g.unsown.append(f"锦鲤 {c}")


def bosk(w, hills, ground, roads, seed=0, blooms=30, sprays=8, face=None, reach=1):
    """障景的一丛：几座叶丘叠成，边上低、里面高，高过人眼就看不见水面。整叶只管挡视线，外面披一层薄叶片把方角盖掉，叶上开 blooms 簇杜鹃，间着几枝花条探出来。
    face 是人从哪边看它（一个方向），叶与花多半长在那一面；reach 是花条抽多长
    """
    r, hue, lump, cells = rand("障景", seed), noise.point(("障景", seed), 1.6), noise.point(("障景高低", seed), 1.3), {}
    for x in range(math.floor(min(c[0] - c[2] for c in hills)), math.ceil(max(c[0] + c[2] for c in hills)) + 1):
        for z in range(math.floor(min(c[1] - c[2] for c in hills)), math.ceil(max(c[1] + c[2] for c in hills)) + 1):
            h, g = max(H * (1 - ((x + .5 - a) ** 2 + (z + .5 - b) ** 2) / R ** 2) for a, b, R, H in hills), ground(x, z)
            if h > .35 and g is not None and (x, z) not in roads:
                cells[(x, z)] = max(1, round(h + (max(0, lump(x, z) - .5) * 2.4 if h > 1.5 else 0)))      # 有几处窜上去一格
    done = []
    for (x, z), h in sorted(cells.items()):
        rim = any((x + a, z + b) not in cells for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        kind = "azalea_leaves" if hue(x, z) < .28 else "oak_leaves"
        for y in range(ground(x, z) + 1, FEET + h):
            if not (rim and h == 1 and r.random() < .5) and w.set(x, y, z, G.leaf(kind)):
                done.append((x, y, z))
    tight = set(done)
    away = lambda x, y, z: face and (x - face[0], y, z - face[1]) not in tight and (x, y - 1, z) not in tight and r.random() < .6
    G.shingle(w, r, done, 4, skip=away)
    G.flowered(w, r, done, blooms, "粉", skip=away)
    tops = [c for c in done if w.is_air(c[0], c[1] + 1, c[2]) and (face is None or (c[0] + face[0], c[1], c[2] + face[1]) not in tight or r.random() < .4)]
    turn = None if face is None else math.atan2(face[1], face[0])
    def walk(x, z):
        """路上、廊里是人走的，花条不往那边伸"""
        x, z = math.floor(x), math.floor(z)
        n = w.name(x, FEET - 1, z)
        return (x, z) in roads or not (n in G.SOILS or n in ("air", "water") or n.endswith("_leaves"))
    for i in r.permutation(len(tops))[:sprays]:               # 花条：从丛里斜着抽出来，越往梢花越密
        c, a, n = tops[int(i)], r.uniform(0, 6.28) if turn is None else turn + r.normal(0, .8), r.uniform(.8, 1.7) * reach
        s = np.array(c, float) + (.5, .7, .5)
        a = next((b for b in (a + .7 * k for k in range(9)) if not any(walk(s[0] + math.cos(b) * n * t, s[2] + math.sin(b) * n * t) for t in (.4, .7, 1.1))), None)
        if a is None:
            continue
        v = np.array((math.cos(a), 0, math.sin(a)))
        up = np.array((0, n * r.uniform(.35, .85), 0))
        at = G.stem(w, [s, s + v * n * .30 + up * .62, s + v * n * .70 + up * .85, s + v * n + up * .70], .05, .02, "mangrove_wood", core=False)
        for t in (.45, .62, .78, .90, 1.):
            q, d = G.along(at, t)
            B.truss(w, q + r.normal(0, .04, 3), d + r.normal(0, .5, 3), r, "粉")
    return done


def distance(roads):
    """到最近一格路的距离（6 格以内）"""
    out = {}
    for x, z in roads:
        for a in range(-6, 7):
            for b in range(-6, 7):
                d = math.hypot(a, b)
                if d <= 6 and d < out.get((x + a, z + b), 99):
                    out[(x + a, z + b)] = d
    return out


def meadow(g, cells, near):
    """野花、荒草、书带草。「草花不可繁雜，隨處植之」（《長物志》卷二）：一片只一种花，贴着石脚墙根；草成片地高，不逐格撒点"""
    w, gy = g.w, g.land.ground
    within = lambda x, z, *boxes: any(a <= x <= c and b <= z <= e for a, b, c, e in boxes)
    bare = lambda x, z: w.name(x, gy(x, z), z) in G.SOILS and w.is_air(x, gy(x, z) + 1, z) and (within(x, z, *P.TANGLE) or not w.clear_by[w.at_idx(x, gy(x, z) + 1, z)])
    ok, flowers, shore = {c for c in cells if bare(*c)}, set(), []
    for i, (x, z, R, kind) in enumerate(P.WILDFLOWERS):
        if not B.patch(w, x, z, R, kind, gy, lambda a, b: (a, b) in ok, seed=i):
            g.unsown.append(f"野花 {kind} {x, z}")
        flowers |= {c for c in P.rect(int(x - R), int(z - R), int(x + R), int(z + R)) if math.hypot(c[0] + .5 - x, c[1] + .5 - z) < R + .3}
    for i, (x, z) in enumerate(P.IRIS):
        c = (int(x), int(z))
        if c in ok:
            B.iris(w, x, gy(*c) + 1, z, seed=i)
            flowers.add(c)
        else:
            shore.append((i, x, z))
    w.later.append(lambda: (ashore(g, shore), overrun(g)))
    r, tuft = rand("荒草"), noise.point("荒草", 2.6)
    for x, z in cells:
        if (x, z) not in ok or (x, z) in flowers:
            continue
        d, y, q = near.get((x, z), 9), gy(x, z) + 1, r.random()
        waste, low, k = within(x, z, P.WASTE), within(x, z, *P.LOW), r.random()
        if within(x, z, P.RANK) and not low and q < (.60 if d < 1.6 else .95) * np.clip(2.6 * tuft(x, z) - .30, .10, 1):      # 东头：过膝的草一窠挨着一窠
            for i in range(int(r.integers(3, 6))):
                B.rank(w, x + r.uniform(0, 1), y, z + r.uniform(0, 1), r, h=r.uniform(.52, .84) if i < 2 else r.uniform(.26, .50))
            if k > .72:
                B.withered(w, x + r.uniform(0, 1), y, z + r.uniform(0, 1), r, h=r.uniform(.50, .85))
            continue
        p = ((.60, .70, .78) if waste else (.07, .14, .24))[(d >= 1.6) + (d >= 4)] * (.45 + 1.1 * tuft(x, z))      # 一片深一片浅
        if q >= p * (1.5 if low else 1):
            continue
        if waste and k > .78:                                                # 去年的枯秆掺在青草里
            for _ in range(int(r.integers(2, 5))):
                B.withered(w, x + r.uniform(0, 1), y, z + r.uniform(0, 1), r, h=r.uniform(.35, .75))
        if waste:                                                            # 齐膝的荒草，一丛一丛披散着；要一眼望过去的地方矮些
            tall = int(r.integers(2, 4)) if k < .80 and not low else 0
            for i in range(tall + int(r.integers(2, 5))):
                B.rank(w, x + r.uniform(0, 1), y, z + r.uniform(0, 1), r, h=r.uniform(.46, .76) if i < tall else r.uniform(.20, .44))
            continue
        w.set(x, y, z, "short_grass" if k < .82 else "fern")
    lie = P.rect(*P.off(P.LIE, -1, -1, 1, 0))
    for x, z in P.rect(*P.WASTE):                                            # 没长高的地方也不是修过的草坪：齐脚踝一层乱草，秋千前后也长到了
        y = gy(x, z)
        if y is None or w.name(x, y, z) not in G.SOILS or not w.is_air(x, y + 1, z) or (x, z) in lie:
            continue
        for _ in range(int(r.integers(1, 5))):
            B.sedge(w, x + r.uniform(0, 1), y + 1, z + r.uniform(0, 1), r, h=r.uniform(.09, .22))
    for i, (x, z, s) in enumerate(P.BRAMBLES):                               # 荆条没有屏障，人拨得开，路却不许占
        c = math.floor(x), math.floor(z)
        if near.get(c, 9) and w.name(c[0], gy(*c), c[1]) in G.SOILS:
            B.bramble(w, x, gy(*c) + 1, z, rand("荆条", i), s)
        else:
            g.unsown.append(f"荆条 {x, z}")
    verge(g, ok, near)
    lawn(w)


@lru_cache
def _decks():
    """几座桥的桥面占着的格子"""
    return frozenset().union(*(K.deck_cells(pts, r)[0] for pts, r, _ in P.BRIDGES.values()))


def aground(g, x, z):
    """岸坡在这一点的高；淹在水里的、路上、石头和台基占着的、搭在坡上的桥板底下的，给 None"""
    w, s = g.w, g.land.slope
    y = float(s.at(x, z))
    dry = y > bank.FACE + .1 and g.land.spring.off(x, z) >= 0 and not s.cell(s.road, x, z) and not s.cell(s.built, x, z)
    dry = dry and not any((math.floor(x + a), math.floor(z + b)) in _decks() for a in (-.35, .35) for b in (-.35, .35))
    return y if dry and w.name(int(x), math.floor(y + .45), int(z)) in ("air", "pink_petals") else None      # 落了花的地方照样长


def ashore(g, beds):
    """岸坡上的蝴蝶花：坡面铺好了（waterside.py）才种，根脚照坡面的高"""
    for i, x, z in beds:
        y = aground(g, x, z)
        if y is None:
            g.unsown.append(f"蝴蝶花 {x, z}")
        else:
            B.iris(g.w, x, y - .03, z, seed=i)


def overrun(g):
    """北岸坡上的荒草，也在坡面铺好以后：亭前阑前到水边是一张坡皮，土上还垫着屏障，meadow 种不到，不另种就是修过的草坪。隔湖望亭的当中一条让出来"""
    r, tuft, (x0, _, x1, z1) = rand("岸草"), noise.point("荒草", 2.6), P.WASTE
    for x, z in P.rect(x0, P.LAKESIDE, x1, z1):
        y = g.land.ground(x, z)
        if y is not None and g.w.is_air(x, y + 1, z) or any(a <= x <= c and b <= z <= d for a, b, c, d in P.LOW) or r.random() > 1.5 * tuft(x, z) - .10:
            continue
        for i in range(int(r.integers(2, 5))):
            a, b = x + r.uniform(0, 1), z + r.uniform(0, 1)
            y = aground(g, a, b)
            if y is not None:
                B.rank(g.w, a, y - .02, b, r, h=r.uniform(.46, .74) if i < 2 else r.uniform(.20, .42))


def verge(g, ok, near):
    """路边、墙根的细草：路是一格一格的硬边，草从边上披过来就看不见了；墙根下书带草一段有一段无"""
    w, gy = g.w, g.land.ground
    r, run = rand("路边草"), noise.point("墙根草", 3.4)
    walls = {i for i, n in enumerate(w.parts) if n.endswith("墙") or n == "断垣"}
    for x, z in sorted(ok):
        y = gy(x, z) + 1
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = x + dx, z + dz
            if near.get((a, b)) == 0 and gy(a, b) == y - 1:
                n, lo, hi = int(r.random() < .5) + int(r.random() < .25), .12, .24
            elif w.inside(a, y, b) and int(w.own[w.at_idx(a, y, b)]) in walls and run(x, z) > .47:
                n, lo, hi = int(r.integers(1, 4)), .22, .38
            else:
                continue
            for _ in range(n):
                u, v = r.uniform(-.5, .5), r.uniform(.30, .50)
                B.sedge(w, x + .5 + dx * v + abs(dz) * u, y, z + .5 + dz * v + abs(dx) * u, r, h=r.uniform(lo, hi))


def lawn(w):
    """石前草地上的落红：「夢到正好時節，甚花片兒弔下來也！」「忑一片撒花心的紅影兒弔將來半天」（尋夢）。当中空出一个人躺下的地方"""
    r, y, spots, (a, b) = rand("撒花心"), P.GRASS + 1., [], P.LIE
    turf = lambda x, z: w.name(int(x), P.GRASS, int(z)) in G.SOILS and w.name(int(x), P.GRASS + 1, int(z)) in ("air", "light", "short_grass", "pink_petals")
    for _ in range(300):
        x, z = a + .2 + r.normal(0, 1.4), b - .1 + r.normal(0, 1.5)
        if -2.7 <= x - a < 2.3 and -2.8 <= z - b < 3.2 and not (abs(x - a) < .95 and abs(z - b) < .42) and turf(x, z):
            spots.append((x, y, z))
    B.litter(w, spots, r, size=(.07, .13))
    for x, z in ((-1.5, -1.4), (1.3, 1.3), (-1.2, 1.6), (1.5, -1.3), (-1.9, .3), (.2, -1.7), (.5, 2.1)):
        if turf(a + x, b + z):
            B.drift(w, a + x, y, b + z, .5, r)


def far(g):
    """园外：四面青山、贴墙的山脚、大门外那片地（hills.py）；花间四友要等花木都长好了再落（fauna.py）"""
    hills.build(g)
    g.w.later.append(lambda: fauna.build(g))
