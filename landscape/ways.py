"""路、桥、廊。廊用「让开」的方式进场：碰到已有的房子和墙就不写，接头处自然收住。"""

import math

import numpy as np

from config import site_plan as P
from core import states as S
from core.rand import rng as rand
from core.world import Frame
from kit import bloom, stone
from kit import corridor as C
from kit import fine as F
from kit import floor as FL
from kit import furniture as U
from kit import path as K
from kit import roof as R
from kit import shrine as Y
from kit import things as H
from kit import timber as T
from kit import wall as W

DY = P.GRASS                                          # 廊、桥的地面层
LEAF = ("green_terracotta", "moss_block", "green_terracotta", "green_wool")
(_X, _Z), (_X2, _Z2) = P.CLOISTER[1:3]
EYES = [(_X - 2, _Z + k) for k in (-1, 0, 1)], [(_X2 + k, _Z2 - 2) for k in (-1, 0, 1)]       # 回廊两个拐角上的小天井：廊檐空出来的几格


def trails():
    return {k: K.trail(v[0], v[1]) for k, v in P.PATHS.items()}


def corridors(w):
    """返回 {名字: Corridor}"""
    out = {}

    def one(name, **kw):
        pts, half = P.WALKS[name]
        with w.part(name, polite=True):
            out[name] = C.corridor(w, pts, DY, half=half, gaps=P.WALK_DOORS[name], seed=len(out), **kw)
    # 回廊：素木，两折，外侧贴墙、内侧朝小天井设坐槛；北臂开口正对园门
    one("回廊", sides=("open", "seat"), wood=T.PLAIN, lanterns=(4, 20), roof_gap=EYES[0] + EYES[1])
    corners(w)
    # 画廊：五格宽，额枋上残着彩画（「畫廊金粉半零星」）。南段从流水边起，北段尾端跨溪接池馆
    one("画廊南段", sides=("seat", "seat"), painted=.6, lanterns=(5,), lit=False)
    one("画廊北段", sides=("open", "seat"), painted=.6, water=P.YMIN, lanterns=(2, 8), lit=False)
    with w.part("画廊燕窠", polite=True):                  # 「畫廊前，深深驀見銜泥燕」（尋夢）：檐下枋子外侧，北段那一窠正在进廊的口上，抬头就见
        x, z = P.GALLERY[1]
        H.nest(Frame(w, x - 2, DY, z, "west"), -.55, 4.22, .585, bird=-62, mate=70)
        x, z = P.GALLERY_S[1]
        H.nest(Frame(w, x - 2, DY, z + 3, "west"), .5, 4.24, .585, bird=-48)
    one("爬山廊", sides=("open", "seat"))
    west_gallery(w)
    beside = lambda p: [(p[0] - 2, p[1]), (p[0] + 2, p[1])]                # 东廊的末一间、廊桥的头一间都搭在曲廊亭的柱上，不另立柱；亭柱外面那两格檐口不做
    one("东廊", sides=("seat", "rail"), lanterns=(5,), lit=False, roof_gap=beside(P.EAST_WALK[-1]))
    one("廊桥", sides=("rail", "rail"), water=P.YMIN, roof_gap=beside(P.BRIDGE_WALK[0]))
    return out


def corners(w):
    """回廊两个拐角的对景（补建，原文没有）：走到头迎面是一堵素墙，廊檐在这里空出三格，开一眼小天井，光从上头落在粉壁上；

    墙根嵌半峰小石、配三竿细竹，「藉以粉壁為紙，以石為繪也」（《園冶·掇山》）；往北那一头只放一块卧石、几撮书带草。都不开漏窗：进园门之前不漏春色
    """
    with w.part("回廊拐角", polite=True):
        for (x, z), wall in zip(EYES[0] + EYES[1], [(-1, 0)] * 3 + [(0, -1)] * 3):
            w.repaint(x, DY, z, "moss_block")
            for k in (-1, 0, 1):                                             # 石勒脚只留最下一皮，往上全是白的
                for y in (DY + 2, DY + 3):
                    c = (x + wall[0] + wall[1] * k, y, z + wall[1] + wall[0] * k)
                    if w.name(*c) in W.FOOT_STONES:
                        w.repaint(*c, W.WHITE)
        x, z = P.CLOISTER[1]
        stone.peak(w, x - 2.45, DY + 1, z + .55, "小峰", "east", scale=.66, sink=.12, mix=stone.PALE, seed=3)
        canes(w, x - 1.62, DY + 1, z - .32, 3, 3.3, seed=5)
        x, z = P.CLOISTER[2]
        stone.peak(w, x - .75, DY + 1, z - 2.42, "小峰", "south", True, .42, sink=.36, mix=stone.PALE, seed=8)
        for a in (x + .42, x + .85, x - .15, x + 1.3):
            tuft(w, a, DY + 1, z - 1.72 + .1 * (a - x), seed=int(a * 10))


def canes(w, x, y, z, n=3, high=2.1, seed=0):
    """几竿细竹：指头粗，一节一节，梢头微微外倒，节上生「个」字叶。种在墙根檐下，方块的竹子太粗也太高"""
    r, up = rand("细竹", seed), np.array((0, 1., 0))
    for k in range(n):
        p = np.array((x + r.uniform(-.12, .12), y - .05, z + (k - (n - 1) / 2) * .34 + r.uniform(-.06, .06)))
        a, h = r.uniform(0, 2 * math.pi), high * (1 - .17 * k * r.uniform(.6, 1.1))
        lean, m = np.array((math.cos(a) * .10, 0, math.sin(a) * .17)), 7
        pts = [p + up * h * i / m + lean * (i / m) ** 2 * h for i in range(m + 1)]
        for i, (u, v) in enumerate(zip(pts, pts[1:])):
            t = .042 - .0035 * i
            F.bar(w, u, v, t, t, "bamboo_block[axis=x]", up=(1, 0, 0), anchor=(u + v) / 2 + (.3, 0, 0), ext=.004)
            if i < 2:
                continue
            for _ in range(2 + (i > 3)):                                     # 一处两三簇，每簇三片往下垂的叶
                b = r.uniform(0, 2 * math.pi)
                out = np.array((math.cos(b), 0, math.sin(b)))
                q = v + out * r.uniform(.10, .22) + up * r.uniform(-.02, .08)
                F.bar(w, v, q, .012, .012, "green_terracotta", anchor=v + (.3, 0, 0))
                for d in (-.75, 0, .75):
                    c, s_ = math.cos(d), math.sin(d)
                    e = np.array((out[0] * c - out[2] * s_, -.55 - .25 * (d == 0), out[0] * s_ + out[2] * c))
                    F.bar(w, q, q + e * r.uniform(.17, .25), .006, .034, LEAF[int(r.integers(len(LEAF)))], up=up + out * .5, anchor=q + (.3, .1, 0))


def tuft(w, x, y, z, seed=0):
    """一撮书带草：墙根石边，细叶披下来"""
    r = rand("书带草", seed)
    for i in range(13):
        b, ln = 2 * math.pi * i / 13 + r.uniform(-.2, .2), r.uniform(.20, .30)
        o, out = np.array((x, y, z)), np.array((math.cos(b), 0, math.sin(b)))
        m = o + out * ln * .45 + (0, ln * .8, 0)
        for p, q in ((o, m), (m, m + out * ln * .55 - (0, ln * .28, 0))):
            F.bar(w, p, q, .008, .024, LEAF[i % 2], up=(0, 1, 0) + out * .4, anchor=o + (0, .5, 0) + out * .3)


def west_gallery(w):
    """庵西廊：贴着画墙的一条单坡廊，「從西廊轉畫牆而去」（拾畫）。局部 z=0 靠墙，z=2 立柱，z=3 是檐口。

    四间：最里一间是石道姑西房的门脸（「待俺西房瞧瞧」，駭變），靠外两间墙上各一幅壁画，画的什么原文没说，补的是仙山与云海
    """
    with w.part("庵西廊", polite=True):
        x0, z0 = P.WEST_GALLERY[0]
        x1, z1 = P.WEST_GALLERY[-1]
        mid = (z0 + z1) // 2
        fr = Frame(w, x0, DY, mid, "east")
        lo, hi = mid - z1, mid - z0
        for x, z in P.WEST_GALLERY:
            w.set(x, DY, z, "polished_andesite" if x == x1 else "light_gray_concrete_powder")
            w.keep_clear(x, DY + 1, z, x, DY + 2, z)
        FL.tiles(fr, lo, 0, hi + 1, 2, tones=(("stone", .06),))
        T.posts(fr, [(k, 2) for k in range(lo, hi + 1, 3)], 1, 3, T.JADE, d=.30)
        for h, tall, deep in ((3.66, .22, .13), (3.42, .10, .09)):          # 廊子矮，只用一道瘦枋，底下一条随枋
            F.bar(w, fr.pt(lo + .5, h, 2.5), fr.pt(hi + .5, h, 2.5), tall, deep, "stripped_dark_oak_wood[axis=x]", anchor=fr.pt((lo + hi + 1) / 2, 3.2, 2.5))
        R.lean(fr, lo, hi, 0, 4, 4, code="SFS=", bare=(-1,))                 # 南头顶着院墙
        S = lambda k, y: U.Spot(fr, lo + 3 * k + 2, y, .035, anchor=(lo + 3 * k + 2, y + 1.2, 1.2))          # 第 k 间正中的墙面，从外头数
        Y.west_room(S(3, 1))
        Y.fresco(S(0, 1.98), 0)
        Y.fresco(S(1, 1.98), 1)
        for k in range(4):
            fr.set(lo + 3 * k + 2, 3, 1, "light[level=13]")


def bridges(w):
    out = {}
    for name, (pts, r, kind) in P.BRIDGES.items():
        with w.part(name, polite=True):
            out[name] = K.deck(w, pts, DY, r, kind, bed=P.YMIN)
        with w.part(name, joins=("画船",)):                      # 船四周留着空，斜着走的桥擦过那一圈的角：桥面让开一格，人就掉进水里
            for x, z in out[name][0]:
                if w.is_air(x, DY, z):
                    w.set(x, DY, z, "barrier")
    return out


def paths(w, land, routes):
    """园路。遇到曲水的几格只留出净空，水里的汀步由 waterside.crossing 来做"""
    with w.part("园路", polite=True):
        for name, cells in routes.items():
            _, _, kind, edge = P.PATHS[name]
            K.walk(w, cells, land.ground, kind, edge=edge, ragged={"earth": .5, "moss": .3}.get(kind, 0))      # 土径、苔径没人修，边缘让草吃进来
            for x, z in cells:
                if (x, z) in land.brook:
                    w.keep_clear(x, DY + 1, z, x, DY + 3, z)


def climbs(g, kind):
    """这一等园路上的踏步 {(x, y, z)}"""
    cells = set().union(*(g.routes[name] for name, (*_, k, _) in P.PATHS.items() if k == kind))
    at = {(x, y + 1, z) for x, z in cells if (y := g.ground(x, z)) is not None}
    return {q for q in at if "stairs" in g.w.get(*q) and g.w.parts[g.w.own[g.w.at_idx(*q)]] == "园路"}


def _stairs(w):
    """园里所有的石踏步：[(x, y, z, 归哪一处)]"""
    kinds = [i for i, s in enumerate(w.pal) if S.name_of(s).endswith(("andesite_stairs", "stone_brick_stairs")) and "half=top" not in s]
    return [(*(int(v) + o for v, o in zip(q, w.o)), w.parts[w.own[tuple(q)]]) for q in np.argwhere(np.isin(w.g, kinds))]


def stoops(w):
    """各座房子台口下来的石踏步 {(x, y, z)}。湖石山的蹬道见 ledges，石舫里的是木梯，都不算"""
    stand = {s.name: s.stand for s in P.SITES + P.EXTRAS if s.key != "tai_hu"}
    return {(x, y, z) for x, y, z, part in _stairs(w) if y <= stand.get(part, P.YMIN) and not S.is_full(w.get(x, y + 1, z))}


def ledges(w):
    """太湖石山背后上平台的蹬道 {(x, y, z)}：石皮揉得圆，楼梯方块从里头只露出一线刃，不压上毛石看不出是石级"""
    return {(x, y, z) for x, y, z, part in _stairs(w) if part == P.BY_KEY["tai_hu"].name}


def slip(w):
    """断垣缺口的苔：「蒼苔滑擦，倚逗著斷垣低垜」（拾畫），柳梦梅从庵里过来，在这里滑了一跤。底下的方块换成苔，石面上一摊叠一摊，盖过六成；
    当中一道苔蹭掉了，露出潮的石面，蹭下来的苔堆在尽头"""
    x, z, tall = P.DUAN
    gap, r, y = [z + i for i, h in enumerate(tall) if not h], rand("滑擦"), P.GRASS + 1
    c = np.array((x + .7, (gap[0] + gap[-1] + 1) / 2))
    for a in range(x - 1, x + 3):
        for b in range(gap[0] - 1, gap[-1] + 2):
            if w.name(a, P.GRASS, b) == K.BASE["moss"]:
                w.soil(a, P.GRASS, b, "moss_block")
    a, b = c + (1.10, -.36), c + (-.42, .24)                                 # 从篱门这一头踩上来，往西滑出去
    ln = float(np.linalg.norm(b - a))
    u, yaw = (b - a) / ln, math.degrees(math.atan2(a[1] - b[1], b[0] - a[0]))
    v, fr, at = np.array((-u[1], u[0])), F._World(w), lambda s, o=0.: a + u * s + v * o
    for s, long, wide, st, q in ((.42, .92, .66, "andesite", 3), (1.26, .80, .60, "stone", -5)):      # 蹭出来的两块石板
        p = at(s)
        F.box(fr, st, (p[0], y + .022, p[1]), (long, .07, wide), yaw + q, anchor=(p[0], y + .4, p[1]))
    for i in range(26):                                                      # 一摊一摊的苔，让开那一道
        q = c + (float(r.uniform(-1.75, 1.75)), float(r.uniform(-1.05, 1.05)))
        s, o = float((q - a) @ u), float((q - a) @ v)
        size = float(r.uniform(.42, .86))
        if -.1 < s < ln + .1 and abs(o) < .16 + size * .40:
            q = q + v * ((.16 + size * .40) * (1 if o > 0 else -1) - o)
        bloom.felt(w, q[0], y + .056 + .0015 * (i % 5), q[1], size, r, long=float(r.uniform(1., 1.5)))
        if i % 4 == 0:                                                       # 夹几点发白的，一色的苔像一块绒布
            for k in range(3):
                d = float(r.uniform(0, 2 * math.pi))
                d, e = np.array((math.cos(d), 0, math.sin(d))), np.array((q[0], y + .066 + .002 * k, q[1])) + (r.normal(0, size * .16), 0, r.normal(0, size * .16))
                F.blade(w, e - d * size * .2, d, (0, 1, 0), size * .4, size * .28, "pale_moss_block", t=.006, anchor=e + (0, .35, 0))
    for side in (1, -1):                                                     # 两边挤出来一道苔棱
        p = at(.05, side * .19)
        K.creep(w, (p[0], y + .066, p[1]), (u[0], 0, u[1]), (0, 1, 0), ln - .1, .13, r)
    for _ in range(9):                                                       # 石面上留着几丝没蹭干净的
        p, k = at(float(r.uniform(.1, ln - .3)), float(r.uniform(-.10, .10))), float(r.uniform(.12, .34))
        F.blade(w, (p[0], y + .0585, p[1]), (u[0], 0, u[1]), (0, 1, 0), k, float(r.uniform(.012, .03)), "green_terracotta", t=.004, anchor=(p[0], y + .4, p[1]))
    for _ in range(11):                                                      # 卷起来的一堆
        p = at(ln + float(r.normal(.05, .07)), float(r.normal(0, .12)))
        F.box(fr, "moss_block", (p[0], y + .075 + float(r.uniform(0, .02)), p[1]), (float(r.uniform(.08, .16)), .035, float(r.uniform(.05, .10))), float(r.uniform(0, 180)),
              float(r.normal(0, 16)), float(r.normal(0, 16)), anchor=(p[0], y + .4, p[1]))
