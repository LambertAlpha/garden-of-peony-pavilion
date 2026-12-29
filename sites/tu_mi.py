"""荼蘼花架：「荼蘼外煙絲醉軟」（《驚夢》）；「睡荼䕷抓住裙衩線，恰便是花似人心好處牽」（《尋夢》）。

进园门第一眼就是它。门里先空出两格，亮一下，再入荫；走到头，架口框住溪边那两株垂柳，就是「荼蘼外」的「煙絲」。
1617 年刻本里荼蘼扎在竹屏上；《長物志》卷二说薔薇一类「必以竹為屏」，又嫌「縛精整者，愈入惡道」：
所以两边是竹篱，绑得不必太齐，叶子盖六七成，花初开，一簇一簇。三间架子，当中一间朝西敞着，正对断井颓垣；
东边留几道缝，先听见溪声，再从叶缝里看见水。架上系两只护花铃（「惜花疼煞小金鈴」）。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core import states as S
from core.rand import rng as rand
from core.world import SOFT
from kit import bloom as B
from kit import fine as F
from kit import plant as G
from kit import things as H

# 平面上的数都从架子当中量起
ROWS = (-2, 2)                                          # 两排柱
ZS = (-5, -2, 2, 5)                                     # 柱位：3-4-3 三间
FOOT, TOP = -60, -56                                    # 柱脚；叶层（架下净空四格）
FIR = "stripped_spruce_wood"
WEST = [(-5, -2), (2, 5)]                               # 有屏的开间；西面当中一间空着
EAST = [(-5, -2), (-2, 2), (2, 5)]
PEEP = {(2, -4): (-59, -58), (2, -3): (-58,), (2, -1): (-59, -58), (2, 0): (-59,)}           # 东屏上看得见溪水的缝
LOW = [(-1, -4, 2), (1, -2, 1), (-1, 3, 1), (1, 4, 2)]                                       # 垂到裙边的几缕：(x, z, 离地几格)
MOSS = [(-1, 4), (0, 0), (-1, 0), (1, 2), (-1, -3), (1, -5)]                                 # 路缝里的苔
#  垂到裙边的长条：(起 x, 起 y, 起 z, 往哪边, 长)。都贴着两屏，中间一格半的路留着；人从旁边过，刺就挂上来
BRIARS = [(-1.3, -57.3, 4.3, 20, 1.5), (2.3, -57.5, 3.6, 160, 1.6), (-1.3, -57.6, -2.8, -15, 1.7), (2.3, -57.2, -1.4, 200, 1.5), (2.3, -57.7, -4.2, 170, 1.4),
          (-1.3, -57.2, -4.6, 30, 1.5), (-1.4, -57.5, 2.6, -30, 1.4), (2.3, -57.4, 1.2, 215, 1.5)]


def build(g):
    w, (cx, cz) = g.w, g.site.c
    r, mid = rand("荼蘼架"), cx + .5
    for a in ROWS:
        for b in ZS:
            w.box(cx + a, FOOT, cz + b, cx + a, TOP - 1, cz + b, "chain[axis=y]")              # 杉木柱：去了皮的圆木，根脚埋在土里，一根一根略有歪斜
            p, q = r.normal(0, .03, 2), r.normal(0, .04, 2)
            G.stem(w, [(mid + a + p[0], FOOT - .3, cz + b + .5 + p[1]), (mid + a + q[0], TOP - .06, cz + b + .5 + q[1])], .275, .262, FIR, core=False)
        F.bar(w, (mid + a, TOP - .1, cz - 5.8), (mid + a, TOP - .06, cz + 6.5), .2, .2, f"{FIR}[axis=x]", anchor=(mid, TOP - 1.5, cz + .5))
    for k in range(11):                                  # 横棂：竹竿随手搁上去的
        z = cz - 5.2 + k * 1.08
        F.bar(w, (cx - 2.4 - r.random() * .5, TOP + .03, z + r.normal(0, .1)), (cx + 3.4 + r.random() * .5, TOP + .05, z + r.normal(0, .1)), .1, .1, cane(r), anchor=(mid, TOP - 1.5, z))
    for a, bays in zip(ROWS, (WEST, EAST)):
        for p, q in bays:
            screen(w, r, mid + a, cz + p + .5, cz + q + .5, -a * .4)
    for a, b in MOSS:                                    # 落花落在石板上就被踩没了，只在苔上积得住
        w.set(cx + a, FOOT - 1, cz + b, "moss_block")
    with w.part(g.site.name + "·花木", SOFT):            # 先替那几缕低藤占住位置
        for a, b, k in LOW:
            w.keep_clear(cx + a, FOOT + k, cz + b, cx + a, TOP - 1, cz + b)


def cane(r):
    """竹竿：多半晒黄了，间或一根还青"""
    return "stripped_bamboo_block[axis=x]" if r.random() < .75 else "bamboo_block[axis=x]"


def screen(w, r, x, z0, z1, off):
    """竹屏：竖横都是细竹竿，眼约半格见方；略有歪斜。off 是锚点往路上空挪多少，免得埋进叶子里"""
    n = round((z1 - z0) * 2)
    at = lambda y, z: (x + off, max(y, FOOT + 1.5), z)
    for i in range(1, n):
        z = z0 + (z1 - z0) * i / n
        F.bar(w, (x, FOOT, z + r.normal(0, .02)), (x, FOOT + 3.1 + r.random() * .5, z + r.normal(0, .04)), .055, .055, cane(r), up=(1, 0, 0), anchor=at(FOOT + 1.5, z))
    for k in range(6):
        y = FOOT + .35 + k * .52
        F.bar(w, (x + .05, y + r.normal(0, .03), z0), (x + .05, y + r.normal(0, .03), z1), .05, .05, cane(r), anchor=at(y, (z0 + z1) / 2))


def plant(g):
    w, (cx, cz) = g.w, g.site.c
    r = rand("荼蘼花")
    leaf = lambda: G.leaf("azalea_leaves" if r.random() < .75 else "oak_leaves")
    f = noise.point(("荼蘼", 3), 1.9)
    done = []

    def put(a, y, b, s=None):
        x, z = cx + a, cz + b
        if w.is_air(x, y, z) and w.set(x, y, z, s or leaf()):
            done.append((x, y, z))
            return True
    # 棚顶：一层叶，三成是漏光的洞，成片，多开在东半边——日头从东南来，光斑才落得到路上；
    # 中间鼓起几团，两边垂下来；架口当中缺一块，不压人
    inner = sorted(((a, b) for a in range(-2, 3) for b in range(-5, 5)), key=lambda c: -f(cx + c[0], cz + c[1]) - (.14 if c[0] > 0 else 0))
    holes = set(inner[:round(len(inner) * .32)]) - {(a, b) for a in ROWS for b in ZS}
    for a, b in inner:
        if (a, b) not in holes:
            put(a, TOP, b, "moss_block" if -2 < a < 2 and r.random() < .12 else None)
    for a, b in inner[-12:]:
        put(a, TOP + 1, b)
    for b in range(-6, 6):
        for a in (-3, 3):
            if r.random() < (.66 if a < 0 else .5) and not (a < 0 and -1 <= b <= 1) and (a + 1 if a < 0 else a - 1, b) not in holes:
                put(a, TOP, b)
                if r.random() < .45:
                    put(a, TOP - 1, b)
    for a, b in ((-2, 5), (2, 5), (-1, 5), (-2, -6), (2, -6), (1, -6)):
        put(a, TOP, b)
    for a, bays, out in zip(ROWS, (WEST, EAST), (-1, 1)):    # 两屏：每间盖六成五，上密下疏，外侧鼓出几团；棚顶有洞的地方上头也空着，让光斜进来
        for p, q in bays:
            cells = [(y, b) for b in range(p + 1, q) for y in range(FOOT, TOP) if y not in PEEP.get((a, b), ())]
            cells.sort(key=lambda c: -(.25 * c[0] + r.random() - .6 * (c[0] == TOP - 1 and (a, c[1]) in holes)))
            for y, b in cells[:round((q - p - 1) * 4 * .65)]:
                if put(a, y, b) and y >= -58 and r.random() < .3:
                    put(a + out, y, b)
    low = {(cx + a, cz + b): FOOT + k for a, b, k in LOW}
    G.strands(w, r, done, lambda x, z: low.get((x, z), FOOT + 1), .42, 1, 4, skip=lambda x, z: x < cx and abs(z - cz) <= 1)
    blossom(w, r, done, cx, cz)
    # 路边几丛带刺的矮枝：从旁边走过会绊一下，「抓住裙衩線」
    briars(w, r, cx, cz)
    fall(g, r)
    for a, y, b in ((-.95, TOP - .45, 3.2), (1.95, TOP - .5, -2.6)):
        H.bell(F._World(w), cx + a, y + .27, cz + b)


def briars(w, r, cx, cz):
    """「睡荼䕷抓住裙衩線，恰便是花似人心好處牽」（尋夢）：几根带刺的长条从屏上探出来，垂到膝边，刺尖上还挂着一缕线"""
    for i, (a, y, b, yaw, L) in enumerate(BRIARS):
        d, z = B.ray(yaw, 24), cz + b
        pts = B.spray(w, (cx + a, y, z), d, L, r, flowers=3 + i % 3, R=.070, leaves=6, droop=.62, thorns=14, anchor=(cx + .5, y - .4, z + .4 * d[2]))
        if i in (0, 3):                                      # 挂住的一缕裙线
            p = pts[-3]
            F.bar(w, p, p + (.02, -.17, .03), .008, .008, "red_wool", anchor=(cx + .5, p[1], p[2]))


def fall(g, r):
    """「則這殘紅滿地呵！」（尋夢）「一徑落花隨水入」（驚夢）：守花的都不在，也就没有人扫、没有人踩。

    红的是西墙外和溪边那两树海棠吹进来的，白的是架上落的；聚在路边、石缝和架口，风从西边来，东边厚。站在园门口就看得见，往里渐多。
    溪口那一湾水面上也漂着，顺水往画船去
    """
    w, y, (cx, cz) = g.w, float(FOOT), g.site.c
    soft = lambda a, s: float(r.normal(a, s))
    sill = [(cx + .5 + r.normal(0, .85), y, r.uniform(P.GATE[1] - 1.9, P.GATE[1] + 2.9)) for _ in range(150)]      # 风吹过门槛来的：门里密，门外只有几瓣，门还没进就看见了
    bare = lambda x, z: w.is_air(math.floor(x), FOOT, math.floor(z)) and S.is_full(w.get(math.floor(x), FOOT - 1, math.floor(z)))
    B.litter(w, [p for p in sill if bare(p[0], p[2]) and r.random() < 1.05 - .30 * max(0, p[2] - P.GATE[1] + 1)], r, size=(.07, .13), tilt=20, least=12)
    for a, b, s in ((-.8, 6.2, .8), (1.7, 5.6, .9), (1.8, 3.6, 1.0), (-.9, 3.0, .7), (1.8, 1.6, 1.0), (-.8, .4, .9), (1.7, -.4, .8),
                    (1.9, -2.2, 1.0), (-.9, -3.2, .7), (1.6, -4.4, .9), (.4, -5.8, .7), (.9, 4.3, .5), (.1, -1.4, .5)):
        x, z, k = cx + a, cz + b, 13 if b > 1 else 0          # 架子南头的几摊，站在门口也一瓣不少
        B.drift(w, x + soft(0, .1), y, z + soft(0, .2), s * .62, r, least=k)
        B.drift(w, x + soft(0, .22), y, z + soft(0, .35), s * .45, r, lift=.003)
        B.litter(w, [(min(cx + 2.4, max(cx - 1.4, x + soft(0, .42))), y, z + soft(0, .55)) for _ in range(int(17 * s))], r, tilt=14, least=k)
    B.litter(w, [(cx - 1 + 3 * r.random(), y, cz - 6 + 13.6 * r.random()) for _ in range(90)], r)
    B.litter(w, [(cx - 1 + 3 * r.random(), y, cz - 5.5 + 12 * r.random()) for _ in range(70)], r, B.WHITES, (.05, .09))
    G.petals(w, cx, cz, g.ground, n=70, wind=(0, 0), seed=3, sig=(1.6, 3.5))
    afloat(w, r)


def afloat(w, r):
    """落花顺着水流下去：一绺有一两步宽，三五片聚作一处，越往外的几绺越稀"""
    for i, line in enumerate(P.FLOAT):
        spots = []
        for (ax, az), (bx, bz) in zip(line, line[1:]):
            L = float(np.hypot(bx - ax, bz - az))
            u, v = (bx - ax) / L, (bz - az) / L
            for _ in range(round(2.8 * L * (1 - .15 * i))):
                s, o = r.uniform(0, L), r.normal(0, .46)
                for _ in range(1 + min(6, int(r.geometric(.35)))):
                    p, q = s + r.normal(0, .19), o + r.normal(0, .12)
                    x, z = float(ax + u * p - v * q), float(az + v * p + u * q)
                    if w.name(int(x), P.WATER, int(z)) == "water" and w.is_air(int(x), P.GRASS, int(z)):
                        spots.append((x, -61.108, z))
        B.litter(w, spots, r, size=(.08, .15), tilt=1.)


def blossom(w, r, cells, cx, cz):
    """花与碎枝都用细件：一条条花枝从叶面上探出来，被花坠弯，白花重瓣，三五朵一穗；外头披一层薄叶片，破掉方块的直边。

    「荼蘼外煙絲醉軟」（驚夢）：花初开，多朝着人看得见的方向
    """
    cells = sorted(set(cells))
    faces = []
    for x, y, z in cells:
        for d, (dx, dy, dz) in S.SIX.items():
            if w.is_air(x + dx, y + dy, z + dz):
                near = abs(x + dx - cx) <= 1 or not -6 < z - cz < 4
                faces.append(((x, y, z), (dx, dy, dz), {"down": 1.0 if near else .4, "up": .7 if abs(x - cx) in (2, 3) else .25}.get(d, 1.6 if near else .8)))
    total = sum(v[2] for v in faces)
    mouth = [f for f in faces if f[0][2] >= cz + 4 and (f[1] == (0, 0, 1) or abs(f[0][0] + f[1][0] - cx) <= 1) and f[0][1] >= -58]

    def pick(pool=None):
        return pool[int(r.integers(len(pool)))] if pool else faces[int(r.choice(len(faces), p=[v[2] / total for v in faces]))]

    def spot(c, n, spread, out):
        """叶面上随手一点；out 是离开叶面多远"""
        return [b + .5 + k * (.5 + out) if k else b + .5 + float(r.uniform(-spread, spread)) for b, k in zip(c, n)]
    for i in range(230 if G.FULL else 150):              # 头几枝开在架口，对着园门
        c, n, _ = pick(mouth if i < 34 else None)
        p, L = spot(c, n, .45, -.06), r.uniform(.45, .95)
        if p[1] - L * .5 < FOOT + .25:                   # 最低的几枝别栽进土里
            continue
        d = np.array(n, float) + r.normal(0, .42, 3) + ((0, .25, 0) if not n[1] else (0, 0, 0))
        over = not n[1] and abs(c[0] + n[0] - cx) <= 1 and c[1] < TOP - 1    # 人头上下、路的两旁：短一点，不扫到脸
        B.spray(w, p, d, L * (.55 if over else 1), r, flowers=int(r.integers(4, 8)), R=r.uniform(.074, .094), leaves=2 + i % 2, petals=4 if i < 34 or over else 2,
                anchor=[q + k * .45 for q, k in zip(p, n)])
    skip = lambda x, y, z: -5 <= z - cz < 5 and y <= TOP and (abs(x - cx) < 2 or y in PEEP.get((x - cx, z - cz), ()))
    G.shingle(w, r, cells, 2, s=(.34, .62), skip=skip)
    # 两屏朝外的一面、往外挑出去的叶团离人最近，抬眼就看见它的底，再披一遍
    G.shingle(w, r, [c for c in cells if abs(c[0] - cx) >= 2 and c[1] < TOP], 5, s=(.26, .46), skip=lambda *q: q in cells or skip(*q))
    # 架子外头、顶上、两屏的豁口里都披；人走的里头、棚顶漏光的洞、看得见溪水的缝留着


STOP = (0, 0, 2.3, 180, -2)                                 # 导览站在架下：花枝正伸到裙边
VIEWS = [
    (24.5, -58.38, 76.2, 180, -3, 72),                 # 园门里第一眼
    (24.5, -58.38, 73.8, 180, -6, 80),                 # 出门那两格亮处
    (24.5, -58.38, 68.8, 180, -2, 80),                 # 架下
    (30.5, -58.0, 60.5, 55, -4, 75),                   # 溪边回看竹屏
]
