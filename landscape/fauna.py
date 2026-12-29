"""花间四友各落在哪里：两对黄莺停在柳、海棠的横枝上，蝴蝶停在开着的花上，蜜蜂在闺塾的瓶花边。燕子在画廊的窠上（ways.py）。

「成對兒鶯燕呵」（驚夢）、「那花間四友你差排，叫鶯窺燕猜，倩蜂媒蝶採」（冥判）。
落脚处不写坐标：哪一株树从总平面取，枝子从长好的细件里找，花头从细件、方块里找，树挪了、换了画法，鸟也跟着挪。
要等全园都建完才找得到，所以登记在 w.later（planting.far）。
"""

import math

import numpy as np

from config import site_plan as P
from core import states as S
from core.shape import shape
from core.turn import affine
from core.world import SOFT
from kit import birds as B
from kit import fine as F

EYE = 1.62
LEAFY = ("_leaves", "cave_vines", "cave_vines_plant", "azalea", "pink_petals")
#            细件的花瓣                                                                                                       方块的花
MOUTAN = (("cherry_planks", "pink_terracotta", "pink_concrete_powder", "magenta_terracotta", "stripped_crimson_hyphae", "smooth_quartz", "bone_block"), ("peony",))
SHOOTS = (("red_terracotta", "mangrove_planks", "crimson_planks", "stripped_mangrove_wood"), ("sweet_berry_bush",))
TUMI = (("bone_block", "smooth_quartz", "white_wool"), ("flowering_azalea_leaves", "azalea_leaves"))
PALE = ("smooth_quartz", "bone_block", "white_wool", "white_concrete", "calcite")
SPRIG = (("pink_terracotta", "cherry_planks", "magenta_terracotta", "pink_concrete_powder"), ())


def build(g):
    """g.friends 记下每一只：(是什么, 落脚处, 路上看得最清楚的一双眼)，验收照它数"""
    see, g.friends = Look(g), []
    with g.w.part("花间四友", SOFT):
        near = lambda trees, c: sorted((t[:2] for t in trees), key=lambda t: math.dist(t, c))
        orioles(g, see, near(P.WILLOWS, P.BY_KEY["cui_xuan"].c))                                       # 翠轩一带的垂柳
        orioles(g, see, near([t for t in P.FLOWER_TREES if t[2] == "crab"], P.GALLERY[-1]))            # 画廊尽头的海棠
        beds = [("shao_yao", SHOOTS, 1), ("mu_dan", MOUTAN, 3), ("tu_mi", TUMI, 7)]
        for clear in (.35, .05):                                                                       # 先挑看得清的；不够六只，再将就些
            for key, what, most in beds:
                n = sum(q[0] == "蝶" for q in g.friends)
                if n < (7 if clear > .3 else 6):
                    butterflies(g, see, P.BY_KEY[key].rect, what, min(most, 7 - n), clear)
        bees(g, see, P.BY_KEY["gui_shu"].rect)


# ─────────────────────────── 找 ───────────────────────────
class Look:
    """在建好的园子里找东西：细件逐件记下中心与三条半棱，方块照格子看"""

    def __init__(self, g):
        w = self.w = g.w
        self.name = np.array([S.name_of(d["state"]) for d in w.displays])
        M, o = affine(w.displays)
        self.half = M / 2                                                                                  # 三条半棱（按列）
        self.inv = np.linalg.inv(self.half + 1e-7 * np.eye(3))                                             # 换到方料自己的坐标：盒子是 -1..1
        self.mid = o + M @ (.5, .5, .5)
        size = np.sort(np.linalg.norm(self.half, axis=1), axis=1)
        leafy = np.array([n.endswith(LEAFY) for n in self.name])
        self.veil = np.where(leafy | (size[:, 1] < .03), .6, .12)                                          # 花叶、细枝隔一层打六折；树干、石头、栏板只剩一成二
        self.wide = size[:, 2] > np.where(leafy, .05, .025)                                                # 碎叶细须挡不住什么
        self.clear = np.array([shape(s) is None or S.name_of(s) in ("barrier", "chain") for s in w.pal])      # 挡不住视线的方块
        floors = [(x, g.ground(x, z), z) for cells in g.routes.values() for x, z in cells] + [(x, P.GRASS, z) for c in g.walks.values() for x, z in c.floor]
        self.eyes = np.array([(x + .5, y + 1 + EYE, z + .5) for x, y, z in floors if y is not None])[::2]      # 人走得到的路和廊，隔一格取一双眼

    def pieces(self, lo, hi, want):
        """盒子里的细件：[(中心, 三条半棱, 料)]"""
        return [(self.mid[i], self.half[i], self.name[i]) for i in np.flatnonzero(((self.mid > lo) & (self.mid < hi)).all(1)) if want(self.name[i])]

    def cells(self, lo, hi, want):
        """盒子里的方块：[(x, y, z, 状态)]"""
        o = self.w.o
        a, b = [int(math.floor(v)) - k for v, k in zip(lo, o)], [int(math.ceil(v)) - k for v, k in zip(hi, o)]
        g = self.w.g[a[0]:b[0], a[1]:b[1], a[2]:b[2]]
        good = np.array([s != "air" and want(S.name_of(s)) for s in self.w.pal])
        return [(int(i) + a[0] + o[0], int(j) + a[1] + o[1], int(k) + a[2] + o[2], self.w.pal[g[i, j, k]]) for i, j, k in np.argwhere(good[g])]

    def sight(self, spots, near, far, best, below=None, tall=.12):
        """落脚处与人眼之间看得清几成：[落脚处, 眼] 一张表，外加这些眼。近 near 到远 far 米的路上一双双眼连线过去，方块挡住算零，细件按 veil 打折；

        脚下和高 tall 处各看一次，取差的那次：只从栏板的花孔里漏出一点的不算看见。离得 best 米最好，below 是落脚处最好比眼睛低多少
        """
        spots = np.array(spots, float)
        E = self.eyes[((self.eyes > spots.min(0) - far) & (self.eyes < spots.max(0) + far)).all(1)]
        T = np.zeros((len(spots), len(E)))
        by = np.flatnonzero(((self.mid > spots.min(0) - far) & (self.mid < spots.max(0) + far)).all(1) & self.wide)
        C, B_, veil = self.mid[by], self.inv[by], np.log(self.veil[by])
        for i, p in enumerate(spots):
            flat = np.hypot(E[:, 0] - p[0], E[:, 2] - p[2])
            t = np.exp(-((flat - best) / 2.6) ** 2) * (flat > near) * (flat < far)
            if below is not None:
                t *= np.exp(-((E[:, 1] - p[1] - below) / .55) ** 2)
            for e in np.flatnonzero(t > .02):
                v = E[e] - p
                n = float(np.linalg.norm(v))
                q = np.floor(p + v * np.arange(.3, n, .3)[:, None] / n).astype(int) - self.w.o
                if not self.clear[self.w.g[q[:, 0], q[:, 1], q[:, 2]]].all():
                    t[e] = 0
            some = np.flatnonzero(t > .02)
            m = np.linalg.norm(C - p, axis=1) < far
            for c in (p, p + (0, tall, 0)):
                a, b = np.einsum("nij,nj->ni", B_[m], c - C[m])[None], np.einsum("nij,ej->eni", B_[m], E[some] - c)
                b = np.where(np.abs(b) < 1e-9, 1e-9, b)
                u, v = (-1 - a) / b, (1 - a) / b
                u, v = np.minimum(u, v).max(2), np.maximum(u, v).min(2)
                hit = (u < v) & (u < 1) & (v * np.linalg.norm(E[some] - c, axis=1)[:, None] > .10)
                T[i, some] = np.minimum(T[i, some] if c is not p else np.inf, t[some] * np.exp(hit @ veil[m]))
        return T, E


# ─────────────────────────── 莺 ───────────────────────────
def boughs(see, x, z, ground, reach=5.5):
    """一株树上站得住的枝：[(枝面上一点, 枝的走向, 料)]。高过人头，离地 2.7 到 6 格；先找斜不过二十度的横枝，一根也没有才将就斜些的"""
    lo, hi = (x + .5 - reach, ground + 3.7, z + .5 - reach), (x + .5 + reach, ground + 7, z + .5 + reach)
    tree = lambda n: n.endswith("_wood") and not n.startswith("stripped")                  # 木作用的是去皮原木和板，树枝带皮
    out, bars = [], see.pieces(lo, hi, tree)
    for steep in (.36, .64):
        for c, m, n in bars:
            L, tall, deep = 2 * np.linalg.norm(m, axis=0)
            if L > .2 and .045 < min(tall, deep) and max(tall, deep) < .46 and abs(m[1, 0]) * 2 < steep * L:
                up = abs(m[1, 1]) + abs(m[1, 2]) - .006
                out += [(c + m[:, 0] * k + (0, up, 0), m[:, 0] * 2 / L, n) for k in np.linspace(-1, 1, 2 * int(L / 1.2) + 3)[1:-1]]
        if out:
            break
    return out


def perches(see, x, z, ground):
    """停得下一对鸟的地方：[(甲的脚下, 乙的脚下, 枝的走向, 新添的细枝或空)]。

    现成的横枝多半埋在花叶里，停了也没人看见；所以再从枝上挑一根细条，伸到树冠外头，鸟停在梢上——画里的黄鹂也都停在这种地方
    """
    at, roots, out = boughs(see, x, z, ground), [], []
    for p, u, n in at:
        out.append((p, p + u * .46, u, None))
        if all(np.linalg.norm(p - q) > .9 for q, _ in roots):
            roots.append((p, n))
    for p, n in roots[:16]:
        for a in np.arange(12) * math.pi / 6:
            for L in (1.0, 1.6, 2.3):
                d = np.array((math.cos(a), .12, math.sin(a)))
                tip = p + d * L
                out.append((tip - d * .10 + (0, .028, 0), tip - d * .58 + (0, .028, 0), d, (p - (0, .05, 0), tip, n)))
    body = np.array([(q[0] + (0, .14, 0), q[1] + (0, .14, 0)) for q in out]).reshape(-1, 2, 3)
    if not len(body):
        return []
    lo, hi = body.min((0, 1)) - .8, body.max((0, 1)) + .8
    m = np.flatnonzero(((see.mid > lo) & (see.mid < hi)).all(1) & (see.veil > .5) & see.wide)          # 四周的花叶
    C, B_ = see.mid[m], see.inv[m]
    keep = []
    for k, (q, two) in enumerate(zip(out, body)):
        if not ground + 3.4 < two[0][1] < ground + 7.4 or not all(see.w.name(*(math.floor(v) for v in b)) in ("air", "barrier") for b in two):
            continue
        near = [np.linalg.norm(C - b, axis=1) for b in two]
        if any((np.abs(np.einsum("nij,nj->ni", B_[d < 1], b - C[d < 1])).max(1) < 1.3).any() for b, d in zip(two, near)):      # 扎在叶子里
            continue
        keep.append((sum((d < .55).sum() for d in near) + 2 * bool(q[3]) * np.linalg.norm(q[0] - q[3][0] if q[3] else 0), k))
    return [out[k] for _, k in sorted(keep)[:28]]


def orioles(g, see, trees):
    """一对黄莺：挑路上同一双眼睛把两只都看得清的一处，一只仰头叫，一只偏过头听。从近的树找起，找到够清楚的就停"""
    best = .02, None
    for x, z in trees:
        at = perches(see, x, z, g.ground(math.floor(x), math.floor(z)))
        if not at:
            continue
        body = np.array([(p + (0, .16, 0), q + (0, .16, 0)) for p, q, *_ in at])
        T0, E = see.sight(body[:, 0], 3.0, 8.5, 4.5)
        for i in np.argsort(-T0.sum(1))[:8]:
            T1, F_ = see.sight(body[i, 1:], 3.0, 8.5, 4.5)
            row = {tuple(e): t for e, t in zip(F_, T1[0])}
            v = (E - body[i, 0]) / np.linalg.norm(E - body[i, 0], axis=1)[:, None]
            d = body[i, 1] - body[i, 0]
            apart = np.linalg.norm(d - (v @ d)[:, None] * v, axis=1)                           # 从那双眼看过去两只错开多少：叠在一起就只见一只
            k = T0[i] * [row.get(tuple(e), 0.) for e in E] * np.clip((apart - .2) / .22, 0, 1)
            if k.sum() > best[0]:
                best = k.sum(), (*at[i], E[int(k.argmax())])
        if best[0] > 1.5:
            break
    if best[1] is None:
        return
    p0, p1, u, twig, eye = best[1]
    if twig:
        a, b, n = twig
        c = a + (b - a) * .55 - (0, .03, 0)                                                # 细条略往下弯一弯
        for q, e, t in ((a, c, .075), (c, b, .055)):
            F.bar(see.w, q, e, t, t, f"{n}[axis=x]", anchor=b + (0, .2, 0), ext=.02)
    for n, (p, q) in enumerate(((p0, p1), (p1, p0))):
        mate, look = q - p, (eye - p) / np.linalg.norm(eye - p)
        across = math.degrees(math.atan2(-u[2], u[0]))                                # 爪子扣着枝，身子横着枝
        face = lambda yaw: np.array((math.sin(math.radians(yaw)), 0, math.cos(math.radians(yaw))))
        yaw = min((across + a + b for a in (0, 180) for b in (-32, 0, 32)), key=lambda q: abs(float(face(q) @ look) - .35) - .25 * float(face(q) @ mate) / max(np.linalg.norm(mate), 1e-6))
        turn = (math.degrees(math.atan2(mate[0], mate[2])) - yaw + 180) % 360 - 180
        B.oriole(see.w, p, yaw, sing=n == 0, turn=max(-55, min(55, turn)) * (.9 if n else .3))
        g.friends.append(("莺", tuple(p), tuple(eye)))


# ─────────────────────────── 蝶、蜂 ───────────────────────────
def blooms(see, lo, hi, what, least=3):
    """开着的花、出土的芽：[(花面上一点, 开了几成, 是不是浅花)]。细件的花瓣几片聚在一处算一朵，落在最高那一片上；花瓣越多开得越满"""
    names, blocks = what
    P_ = [(c, m, n) for c, m, n in see.pieces(lo, hi, lambda n: n in names) if .018 < np.linalg.norm(m, axis=0).max() < .20]
    out = []
    if P_:
        C, top = np.array([c for c, _, _ in P_]), np.array([c[1] + np.abs(m[1]).sum() for c, m, _ in P_])
        left, pale = np.ones(len(C), bool), np.array([n in PALE for _, _, n in P_])
        for i in np.argsort(-top):
            if left[i]:
                d = np.linalg.norm(C - C[i], axis=1)
                q = d < .15
                if (q & left).sum() >= least:
                    out.append((np.array((*C[i][:1], top[i] - .004, C[i][2])), min((d < .22).sum() / 14, 1.), pale[d < .22].mean() > .5))
                left &= ~q
    if not out:
        for x, y, z, st in see.cells(lo, hi, lambda n: n in blocks):
            if see.w.is_air(x, y + 1, z) and "half=lower" not in st:
                full = st.split("[")[0].endswith("_leaves")
                out.append((np.array((x + .5, y + 1.002, z + .5) if full else (x + .68, y + .72, z + .68)), 1., True))                      # 方块的牡丹是淡粉的，也算浅花
    return out


def butterflies(g, see, rect, what, most, clear):
    """落在开得满、比眼睛低一尺多、路上看得清的花上。浅花上落深色的，深花上落白的、黄的"""
    x0, z0, x1, z1 = rect
    y = min(g.ground(a, b) or P.GRASS for a in range(x0, x1 + 1) for b in range(z0, z1 + 1)) + 1
    at = blooms(see, (x0 - 2, y + .1, z0 - 2), (x1 + 3, y + 4.6, z1 + 9 if what is MOUTAN else z1 + 3), what, least=1 if what is SHOOTS else 3)
    if not at:
        return
    T, E = see.sight([p + (0, .04, 0) for p, _, _ in at], .6, 5, 1.8, below=.45, tall=.08)
    score = T.sum(1) * np.array([q for _, q, _ in at]) ** 2
    for i in np.argsort(-score):
        if not most:
            break
        p, _, pale = at[i]
        if T[i].max() > clear and all(np.linalg.norm(p - q[1]) > 1.4 for q in g.friends):              # 路上看不清的不放，两只不挤在一处
            k, e = len(g.friends), E[int(T[i].argmax())]
            v = math.degrees(math.atan2(e[0] - p[0], e[2] - p[2])) + (70, -115, 25, 160)[k % 4]
            B.butterfly(see.w, p, v, ("黑褐黄" if pale else "粉黄粉")[k % 3], lift=(46, 62, 38, 70)[(k * 3) % 4], pitch=(-14, 8, -4)[k % 3], roll=(6, -9, 3)[k % 3])
            g.friends.append(("蝶", tuple(p), tuple(e)))
            most -= 1


def bees(g, see, rect):
    """「蜂穿窗眼咂瓶花」（閨塾）：三只，绕着瓶里那几朵"""
    x0, z0, x1, z1 = rect
    lo, hi = (x0, P.GRASS + 1.7, z0), (x1 + 1, P.GRASS + 3.2, z1 + 1)
    at = [p for p, *_ in blooms(see, lo, hi, SPRIG)]
    at = [p for p in at if np.linalg.norm(p - max(at, key=lambda q: q[1])) < .55]    # 只要瓶里那一枝，不要桌上的花笺
    if not at:                                                                       # 瓶里还没插花：落在瓶口上
        vase = [(c, m) for c, m, n in see.pieces(lo, hi, lambda n: n == "light_blue_terracotta")]
        at = [c + (dx, np.abs(m[1]).sum() + .001, .02) for c, m in vase[:1] for dx in (-.04, .045)]
    for k, p in enumerate(at[:3]):
        B.bee(see.w, p, 40 + 130 * k, pitch=(-10, 16, 4)[k])
        g.friends.append(("蜂", tuple(p), None))
