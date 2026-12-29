"""必须成立的关系。

旧版的检查只写了「不许」（不许悬空、不许堵门），没写「必须」，于是四月十二日一次重排，亭阑相邻、石后独梅这些
当初想得最清楚的关系全散了，却没有一条检查报错。这里把它们写成可以算的话，一条一个函数：拿到 Case，交回 (成立?, 实测)。
要量的东西没建出来，就是不成立。
"""

import math
from functools import cached_property

import numpy as np
from numba import njit

from checks import sight as V
from checks import tour, walk
from checks.report import route
from config import site_plan as P
from core import states as S
from core.turn import corners

RULES = {}                                              # {名目: 怎么量}，照登记的次序报
Y = P.BY_KEY
HIDE = .05                                              # 梅冠露出不到半成，隔着枝叶认不出是梅
FEW = 40                                                # 一大片地方只剩这么几处站得住，就是量错了地方
KNEE = .45                                              # 过膝的草，梢头离地至少多高
GRASSY = ("grass_block", "dirt", "podzol", "moss_block", "rooted_dirt", "coarse_dirt")
PLUM = "大梅树·花木"
PODS = ("end_stone", "smooth_sandstone", "birch_planks")      # 榆荚用的料（kit/plant.py 的 POD）；树上别处不用


def rule(name):
    def put(f):
        RULES[name] = f
        return f
    return put


def check(g):
    """[(成立?, 名目, 实测)]，RULES 里有几条就报几条"""
    c = Case(g)
    return [(bool(ok), name, text) for name, f in RULES.items() for ok, text in (f(c),)]


class Case:
    """一座园子，和几条规矩都要用的量"""
    def __init__(self, g):
        self.g, self.w = g, g.w

    @cached_property
    def way(self):
        """从门厅出发：(Walk, 步数, 来路, 哪步要跳)"""
        return route(self.g)

    @cached_property
    def flat(self):
        """不用跳就走得到的地方：{站位: 步数}"""
        return route(self.g, jumps=False, W=self.way[0])[1]

    @cached_property
    def eaves(self):
        """大梅树朝南的檐口是小叶铺出来的（sites/da_mei.py），没有整格的叶：那几格一格二十几片，跟整格的叶一样算冠、一样挡视线"""
        return sorted({tuple(math.floor(v) for v in d["pos"]) for d in self.w.displays if d["part"] == "大梅树·檐叶"})

    @cached_property
    def see(self):
        s = V.Sight(self.w)
        for q in self.eaves:
            s.m[tuple(a - b for a, b in zip(q, self.w.o))] = True
        return s

    @cached_property
    def crown(self):
        """大梅树的树冠"""
        return sorted({*self.see.cells_of(PLUM, lambda n: "leaves" in n), *self.eaves})

    @cached_property
    def trunk(self):
        """大梅树的干是细件搭的，认树冠的正中：两格见方"""
        if not self.crown:
            return set()
        x, z = np.mean(self.crown, axis=0)[[0, 2]] + .5
        return {(int(x + a), int(z + b)) for a in (-.5, .5) for b in (-.5, .5)}

    @cached_property
    def lake(self):
        return V.lake(self.g)

    @cached_property
    def trip(self):
        """从门厅走到翠轩，每一步湖面占眼前几成"""
        return [self.see.fills(e, self.lake) for _, e in map(eye, self.go("cui_xuan"))]

    @cached_property
    def pond(self):
        """园墙以内哪几格是水面，[x, z] 从 P.GARDEN 的角上数起"""
        (x0, z0, x1, z1), (a, b) = P.GARDEN, self.g.land.o
        return self.g.land.water[x0 - a:x1 - a + 1, z0 - b:z1 - b + 1]

    def cells(self, *names):
        return cells(self.g, *names)

    def plot(self, key):
        """这一处真砌出来的格子，只取占地以内的：伸到外头的踏步、汀步不算"""
        return self.cells(Y[key].name) & set(P.rect(*Y[key].rect))

    def go(self, key):
        """从门厅走到这一处的每一格 (x, z, 脚底高×16)，走不到是空的"""
        n = walk.near(self.way[1], Y[key].at[0], Y[key].stand, Y[key].at[1], 1)
        return walk.path(self.way[2], n) if n else []

    def look(self, key, dx=0, dz=0):
        """站在这一处，眼睛在哪"""
        return V.eye(Y[key].at[0] + dx, Y[key].at[1] + dz, Y[key].stand)

    def eyes(self, area, easy=False):
        """这片格子里站得住的地方：[((x, z), 眼睛)]。藏东西的，跳上石头的那几处也要算；easy 是找好看的站位，只算走得到的"""
        return [eye(q) for q in (self.flat if easy else self.way[1]) if q[:2] in area]

    def plum(self, eyes):
        """这些站位里，梅冠露得最多的一处：(露几成, 站在哪)"""
        return max(((self.see.seen(e, self.crown), q) for q, e in eyes), default=(0, None))


def eye(q):
    """站在 q（x, z, 脚底高×16）：((x, z), 眼睛)"""
    x, z, h = q
    return (x, z), (x + .5, h / 16 + V.EYE, z + .5)


def tiers(w, part):
    """这个部件里分远近两档的东西，一样一样分开：[(从哪一点量起、几格以外换, 近的一档, 远的一档)]，两档各是几件的正中（kit/afar.py）"""
    out = {}
    for d in w.displays + w.afar:
        if d["part"] == part and "swap" in d:
            t, M = V.body(d)
            out.setdefault((*d["swap"][:3], abs(d["swap"][3])), ([], []))[d["swap"][3] < 0].append(tuple(t + M @ (.5, .5, .5)))
    return [(k, *q) for k, q in out.items()]


def on_duty(things, e):
    """眼睛在 e，各样东西该用的那一档：[[正中…]…]"""
    return [near if math.dist(e, (x, y, z)) <= r else far for (x, y, z, r), near, far in things]


def cells(g, *names):
    """这些部件占的平面格子。掏空的那些格也记在它名下，不算"""
    w = g.w
    m = (np.isin(w.own, [w._part_idx[n] for n in names if n in w._part_idx]) & (w.g > 0)).any(axis=1)
    return {(int(i) + w.o[0], int(k) + w.o[2]) for i, k in np.argwhere(m)}


def gap(a, b):
    """两片格子之间空着几格（相邻为 0，叠着是 -1）；缺了哪一片就当远在天边"""
    if not a or not b:
        return 99
    A, B = np.array(sorted(a)), np.array(sorted(b))
    d = np.maximum(np.abs(A[:, None, 0] - B[None, :, 0]), np.abs(A[:, None, 1] - B[None, :, 1]))
    return int(d.min()) - 1


# ── 《驚夢》：「轉過這芍藥欄前，緊靠著湖山石邊」 ──
@rule("亭阑相邻")
def _(c):
    n = gap(c.plot("mu_dan"), c.cells("芍药阑"))
    return 0 <= n <= 3, f"牡丹亭与芍药阑相隔 {n} 格（原文「牡丹亭畔，芍藥闌邊」，要 ≤3）"


@rule("阑石相靠")
def _(c):
    n = gap(c.cells("芍药阑"), c.cells("太湖石组"))
    return 0 <= n <= 3, f"芍药阑与太湖石相隔 {n} 格（原文「緊靠著湖山石邊」，要 ≤3）"


@rule("石前有草")
def _(c):
    a, b = Y["shao_yao"].rect, Y["tai_hu"].rect
    n = lawn(c.w, a[2] + 1, max(a[1], b[1]), b[0] - 1, min(a[3], b[3]) + 2, set().union(*c.g.routes.values()))
    return c.cells("芍药阑") and c.cells("太湖石组") and n >= 9, f"阑与石之间最大一方草地 {n} 格（原文「和你把領扣鬆，衣帶寬」处，要 ≥9）"


@rule("秋千在旁")
def _(c):
    a, b = (gap(c.cells("秋千"), q) for q in (c.plot("mu_dan"), c.cells("芍药阑")))
    return a <= 5 and b <= 5, f"离亭 {a} 格、离阑 {b} 格（原文「捱過雕闌，轉過鞦韆」，要都 ≤5）"


@rule("一处看全")
def _(c):
    """亭与阑之间能不能找到一处，四样都在 20 格以内、都露得出来"""
    want = [c.see.cells_of(n) for n in ("牡丹亭", "芍药阑", "太湖石组", "秋千")]
    best = (0, None)
    if all(want):
        mid, some = [np.mean(q, axis=0) for q in want], [q[::max(1, len(q) // 160)] for q in want]
        for q, e in c.eyes(set(P.rect(Y["mu_dan"].rect[2] - 2, Y["mu_dan"].rect[1], Y["tai_hu"].rect[0], Y["qiu_qian"].rect[3] + 4)), easy=True):
            if sum(q) % 2 == 0 and all(math.hypot(e[0] - m[0], e[2] - m[2]) <= 20 for m in mid):
                best = max(best, (min(c.see.seen(e, t) for t in some), q), key=lambda v: v[0])
    return best[0] >= .1, f"站在 {best[1]} 环顾，亭、阑、石、秋千都在 20 格内，最少的一件露出 {best[0]:.0%}（要 ≥10%）"


@rule("亭阑之间有柳有榆")
def _(c):
    """「一絲絲垂楊線，一丟丟榆莢錢」（尋夢）：一支曲里接着点下来的，站在亭与阑之间抬头就有"""
    x, y, z, *_ = tour.where("shao_yao")
    at = lambda names, r: [tuple(p) for p in (d["pos"] for d in c.w.displays if d["part"] == "乔木" and d["state"].startswith(names)) if math.dist(p, (x, y, z)) < r]
    silk, pods = ([round(c.see.sees((x, y + V.EYE, z), q) * len(q)), len(q)] for q in (at("cave_vines", 45), at(PODS, 25)))
    return silk[0] >= 100 and pods[0] >= 150, f"站在 {x:g}, {z:g}，望得见柳丝 {silk[0]} 节（四十五格以内共 {silk[1]}，要 ≥100）、榆荚 {pods[0]} 枚（二十五格以内共 {pods[1]}，要 ≥150）"


# ── 《尋夢》：「無人之處，忽然大梅樹一株」 ──
@rule("一树独梅")
def _(c):
    """梅子只长在大梅树上，树冠不过六格"""
    all_, (x, z) = plums(c.w), Y["da_mei"].c
    far = [tuple(int(v // 1) for v in q) for q in all_ if max(abs(q[0] - x), abs(q[2] - z)) > 6]
    if not all_:
        return False, "全园没有一颗梅子"
    return not far, f"全园 {len(all_)} 颗梅子，" + (f"{len(far)} 颗不在大梅树上，如 {far[0]}" if far else "都结在大梅树上")


@rule("转过石才见梅")
def _(c):
    x, z = P.GATE
    spots = {"园门": P.rect(x - 2, z - 5, x + 2, z - 1), "画廊": c.g.walks["画廊北段"].floor, **{Y[k].name: P.rect(*Y[k].rect) for k in ("chi_guan", "mu_dan", "shao_yao", "qiu_qian")}}
    eyes = {k: c.eyes(set(q)) for k, q in spots.items()}
    lost = [k for k, q in eyes.items() if not q]
    if lost:
        return False, f"{'、'.join(lost)}没有站得住的地方"
    top, at, name = max((*c.plum(q), k) for k, q in eyes.items())
    return c.crown and top <= HIDE, f"园门里、画廊、池馆、亭、阑、秋千 {sum(map(len, eyes.values()))} 处站位，梅冠最多露 {top:.1%}，在{name} {at}（要 ≤5%，认不出是梅）"


@rule("树下抬头是伞盖")
def _(c):
    v = c.see.seen(c.look("da_mei"), c.crown)
    return v > .2, f"站在梅边，树冠露出 {v:.0%}"


@rule("梅下有坟")
def _(c):
    """《鬧殤》《拾畫》：梅下有坟，坟近水"""
    tomb, o = c.cells("荒坟"), c.g.land.o
    a, b = gap(c.trunk, tomb), gap(tomb, {(int(i) + o[0], int(j) + o[1]) for i, j in np.argwhere(c.g.land.water)} | set(c.g.land.brook))
    return 0 <= a <= 3 and 1 <= b <= 6, f"坟离梅树 {a} 格、离水 {b} 格（「葬我梅樹之下」）"


@rule("一路不露梅")
def _(c):
    way = [eye(q) for q in c.go("da_mei") if q[0] < Y["da_mei"].rect[0] - 2]
    top, at = c.plum(way)
    return c.crown and way and top <= HIDE, f"从门厅走到湖石背后这 {len(way)} 步，树冠最多露 {top:.1%}，在 {at}（要 ≤5%）"


@rule("石前不露梅与坟")
def _(c):
    x0, _, x1, z1 = Y["tai_hu"].rect
    eyes, tomb = c.eyes(set(P.rect(x0, z1 + 5, x1 - 2, z1 + 15))), c.see.pieces_of("荒坟")
    top, at = c.plum(eyes)
    early = [q for q, e in eyes if c.see.sees(e, tomb) > .02]
    return c.crown and tomb and len(eyes) >= FEW and top <= HIDE and not early, (
        f"石前 {len(eyes)} 处站位，梅冠最多露 {top:.1%}，在 {at}（要 ≤5%），" + (f"{len(early)} 处看得见坟，如 {early[:3]}" if early else "坟与碑都望不见"))


@rule("水阁东廊也不露梅")
def _(c):
    a, b = Y["zhuo_ying"].rect, Y["qu_lang"].rect
    eyes = c.eyes(set(P.rect(a[0], a[1] - 1, b[2] - 2, b[3] + 3)))
    early = [q for q, e in eyes if c.see.seen(e, c.crown) > HIDE]
    return c.crown and len(eyes) >= FEW and len(early) <= .12 * len(eyes), (
        f"水阁、东廊一带 {len(eyes)} 处站位，{len(early)} 处望得见梅冠（要 ≤12%，「無人之處，忽然大梅樹一株」）")


# ── 《冥誓》：「記取太湖石梅樹一株」 ──
@rule("坟前认得出石与梅")
def _(c):
    e = c.look("huang_fen")
    a, b, d = c.see.seen(e, c.see.cells_of("太湖石组", lambda n: n != "barrier")), c.see.seen(e, c.crown), c.see.sees(e, c.see.pieces_of("荒坟"))
    return a > .05 and b > .1 and d > .5, f"站在坟前，石露 {a:.0%}、梅冠露 {b:.0%}、坟露 {d:.0%}"


# ── 《拾畫》柳梦梅走的那一路：西廊 → 篱门 → 断垣 → 竹 → 流水 → 湖石；《回生》掘坟那一夜：半亭 → 湖石 → 梅 ──
@rule("竹上有题名")
def _(c):
    n = len(c.cells("题名竹"))
    return n >= 3, f"刻了字的竹 {n} 竿（「題名在竹林之上」，要 ≥3）"


@rule("拾画的路")
def _(c):
    way = c.way[0].explore((P.WEST_GALLERY[0][0], P.WEST_GALLERY[-1][1] + 3, P.GRASS + 1), jumps=False)[0]

    def to(area, r):
        """走到这些格子旁边（r 格以内）最少几步"""
        near = {(x + a, z + b) for x, z in area for a in range(-r, r + 1) for b in range(-r, r + 1)}
        return min((d for (x, z, _), d in way.items() if (x, z) in near), default=None)
    steps = {"篱": to(c.cells("篱"), 1), "断垣": to(c.cells("断垣"), 1), "题名的竹": to(c.cells("题名竹"), 2), "流水": to(c.g.land.brook, 2), "湖石": to(c.cells("太湖石组"), 2)}
    n = list(steps.values())
    return None not in n and n == sorted(n), " → ".join(f"{k} {'到不了' if v is None else round(v)}" for k, v in steps.items()) + "（从西廊口起的步数，要依次经过）"


@rule("半亭近石近梅")
def _(c):
    rock = c.cells("太湖石组")
    a, b = gap(c.cells("半亭"), rock), gap(rock, c.trunk)
    return a <= 6 and b <= 6, f"半亭离湖石 {a} 格，湖石离梅树 {b} 格（「則記的太湖石邊，是俺拾畫之處」「梅樹下堆兒是了」）"


@rule("断烟中三样都在")
def _(c):
    want, (x, z, _), skirt, sail = [c.see.cells_of(n)[::3] for n in ("濯缨水阁", "画船", "秋千")], P.DUAN, tiers(c.w, "秋千"), tiers(c.w, "画船")
    most = lambda e, things: max([c.see.sees(e, q) for q in on_duty(things, e)], default=0)
    v, s, at, e = max(((min(c.see.seen(e, t) for t in want), most(e, skirt), q, e)
                       for q, e in c.eyes(set(P.rect(x - 16, z - 6, x - 1, z + 9)), easy=True) if sum(q) % 2), default=(0, 0, None, None), key=lambda q: (q[1] >= .5, q[0]))
    b = most(e, sail) if e else 0
    seen = f"站在 {at}，水阁、画船、秋千同时望得见，最少的一样露 {v:.0%}，秋千上的裙拖露 {s:.0%}，船上的帐幔露得最多的一幅 {b:.0%}"
    return v > .02 and s >= .5 and b >= .5, f"{seen}（「斷煙中見水閣摧殘，畫船拋躱，冷鞦韆尚挂下裙拖」）"


@rule("亭阑之间见芽")
def _(c):
    """「嵌雕闌芍藥芽兒淺」：从亭边走到阑前，隔着雕栏就望得见红芽，不是一片光土"""
    beds, a, b = tiers(c.w, Y["shao_yao"].name + "·花木"), Y["mu_dan"].rect[2], Y["shao_yao"].rect
    eyes = c.eyes(set(P.rect(a + 1, b[1] + 4, b[0] - 1, b[3] + 2)), easy=True)
    n = [sum(c.see.sees(e, q) >= .5 for q in on_duty(beds, e)) for _, e in eyes]
    good = sum(2 * k >= len(beds) for k in n)
    return len(beds) >= 12 and good >= .8 * len(n) > 0, f"还是芽的芍药 {len(beds)} 窠；亭与阑之间 {len(n)} 处站位，{good} 处望得见一半以上（要八成），最少的一处 {min(n, default=0)} 窠"


# ── 先藏后见：小庭、回廊、荼蘼架里望不见湖，出了架子才一步步放开 ──
@rule("先藏后见")
def _(c):
    n = next((i for i, v in enumerate(c.trip) if v > .01), len(c.trip))
    return n >= 60, f"从门厅出发第 {n} 步，湖面才占到眼前的百分之一（要 ≥60；全程 {max(len(c.trip) - 1, 0)} 步到翠轩）"


@rule("豁然开朗")
def _(c):
    v = max(c.trip, default=0)
    return v >= .15, f"走到最开阔处，湖面占眼前 {v:.0%}（要 ≥15%）"


def facing(key, dz):
    @rule(f"{Y[key].name}临水")
    def _(c):
        v = c.see.seen(c.look(key, 0, dz), [(x, y + 1, z) for x, y, z in c.lake[::3]])
        return c.plot(key) and v >= .5, f"站在檐下望见湖面 {v:.0%}（要 ≥50%）"


facing("chi_guan", 2)
facing("mu_dan", 4)


@rule("翠轩望画船")
def _(c):
    """「朝飛暮捲，雲霞翠軒；雨絲風片，煙波畫船」：轩中望船"""
    boat, s = c.see.cells_of("画船"), Y["cui_xuan"]
    e = V.eye(s.rect[2], s.at[1], s.stand)
    v, far = c.see.seen(e, boat), math.dist(e, np.mean(boat, axis=0)) if boat else 99
    return v > .1 and far <= 30, f"轩前望船：相距 {far:.0f} 格，露出 {v:.0%}"


@rule("断井颓垣在路旁")
def _(c):
    """「似這般都付與斷井頹垣」：井与残墙挨着荼蘼架，架里、架口都望得见。实块量墙，细件量井栏和落瓦"""
    s, wall, bits = Y["tu_mi"], c.see.cells_of("断井颓垣"), c.see.pieces_of("断井颓垣")
    n, eyes = gap(c.cells(s.name), c.cells("断井颓垣")), (c.look("tu_mi"), V.eye(s.at[0], s.rect[1] - 1, s.stand))
    a, b = ([f(e, q) for e in eyes] for f, q in ((c.see.seen, wall), (c.see.sees, bits)))
    return n <= 2 and min(a) >= .1 and min(b) >= .3, f"离荼蘼架 {n} 格（要 ≤2）；站在架里、架口，墙露 {a[0]:.0%}、{a[1]:.0%}（要 ≥10%），井栏落瓦露 {b[0]:.0%}、{b[1]:.0%}（要 ≥30%）"


@rule("架口有两株柳")
def _(c):
    """「荼蘼外煙絲醉軟」（驚夢）：架子北口外头、溪边上的两株，站在架里、架口都望得见垂下来的柳丝。隔着湖的不算"""
    s, here = Y["tu_mi"], {id(d) for d in c.w.displays}
    eyes = c.look("tu_mi"), V.eye(s.at[0], s.rect[1] - 1, s.stand)
    trees = [[d["pos"] for d in ds if id(d) in here and "cave_vines" in d["state"]] for make, *_, ds in c.g.made if make == "kit.plant:willow"]
    trees = [q for q in trees if q and math.dist(np.mean(q, axis=0)[[0, 2]], (eyes[1][0], eyes[1][2])) < 15]
    n = [sorted((round(c.see.sees(e, q) * len(q)) for q in trees), reverse=True) for e in eyes]
    return all(sum(v >= 50 for v in q) >= 2 for q in n), f"架口十五格以内有 {len(trees)} 株垂柳，站在架里望得见柳丝 {n[0]} 节，站在架口 {n[1]} 节（两处都要有两株 ≥50）"


@rule("画廊接池馆")
def _(c):
    n = gap(c.cells("画廊北段"), c.plot("chi_guan"))
    return n <= 1, f"廊尾离馆 {max(n, 0)} 格（要 ≤1）"


# ── 花木：隔着湖见得着花，进门见得着落红，流水边有一株垂花的树，越往东越荒 ──
@rule("隔湖见花")
def _(c):
    """花台上开着的牡丹，走到跟前是真花，隔远了是替身（kit/afar.py 的 twin），哪一档都要望得见"""
    heads, part = {}, Y["mu_dan"].name + "·花木"
    for d in c.w.displays + c.w.afar:
        if d["part"] == part and "one" in d and "swap" in d:
            heads.setdefault(d["one"] - (d["swap"][3] < 0), []).append(d)

    def shown(e, ds):
        *at, r = ds[0]["swap"]
        near = math.dist(e, at) <= abs(r)
        q = [d["pos"] for d in ds if (d["swap"][3] > 0) == near and d["least"] >= math.dist(e, d["pos"])]
        return c.see.sees(e, q) > 0
    heads = [ds for ds in heads.values() if len({d["swap"][3] for d in ds}) == 2]
    n = {k: sum(shown(e, ds) for ds in heads) for k, e in (("亭前路口", c.look("mu_dan", 6, 19)), ("湖北岸", c.look("mu_dan", 0, 22)), ("远香堂平台", c.look("mu_dan", -1, 43)))}
    return min(n.values()) >= 6, f"牡丹开了 {len(heads)} 朵；" + "，".join(f"{k}望得见 {v} 朵" for k, v in n.items()) + "（要 ≥6）"


@rule("进门见落红")
def _(c):
    """「則這殘紅滿地呵」：门还没进就看见几瓣，过了门槛一步比一步密"""
    (x, y, s, *_), z = tour.where("yuan_men"), P.GATE[1]
    e = (x, y + V.EYE, s)
    at = [d["pos"] for d in c.w.displays if d["part"] == Y["tu_mi"].name + "·花木" and d["pos"][1] < P.GRASS + 1.5 and d.get("least", 0) >= math.dist(d["pos"], e)]
    a, b, d = (round(c.see.sees(e, q) * len(q)) for q in ([p for p in at if lo <= p[2] < hi] for lo, hi in ((z + 1, z + 4), (z - 2, z + 1), (z - 5, z - 2))))
    return 5 <= a < b < d and b >= 40, f"站在园门外望得见的落红：门外 {a} 瓣，门槛里 {b} 瓣，再往里三格 {d} 瓣（要一处比一处多，门槛里 ≥40）"


@rule("水边有垂花的树")
def _(c):
    """「何意嬋娟，小立在垂垂花樹邊」：架口外的流水上，抬手够得着的地方有花垂下来"""
    x, z = Y["tu_mi"].at[0], Y["tu_mi"].rect[1] - 1
    at = {tuple(math.floor(v) for v in d["pos"]) for d in c.w.displays if d["part"] == "乔木" and ("cherry" in d["state"] or "pink" in d["state"])}
    n = sum(P.GRASS + 2 <= y <= P.GRASS + 4 and math.dist((a, b), (x, z)) < 9 and c.w.name(a, P.WATER, b) in walk.WATER for a, y, b in at)
    return n >= 8, f"离架口九格以内，水面上方两三格处有花的地方 {n} 格（要 ≥8）"


@rule("荒草没膝")
def _(c):
    """「荒草成窠」（拾畫）「滿地荊榛」（回生）「轉過牡丹亭、芍藥闌，都荒廢盡」（魂遊）：看得见的草面有几成长着过膝的草。留空的格子一样是草面，也算在里头；岸坡没有整格的土，照坡面的高算"""
    w, road, low = c.w, set().union(*c.g.routes.values()), {q for box in P.LOW for q in P.rect(*box)}
    x0, z0, x1, z1 = P.WASTE

    def turf(x, z):
        """这一格草面的高；不长草的地方给 None"""
        y, s = c.g.land.ground(x, z), c.g.land.slope
        if y is not None and (z < P.LAKESIDE or w.name(x, y + 1, z) != "barrier"):
            return y + 1 if w.name(x, y, z) in GRASSY and w.is_air(x, y + 1, z) else None
        h, at = float(s.at(x + .5, z + .5)), (x + .5, z + .5)
        dry = h > P.GRASS + .4 and w.name(x, math.floor(h + .45), z) in ("air", "pink_petals")
        return h if dry and not s.cell(s.road, *at) and not s.cell(s.built, *at) else None
    base = {q: y for q in P.rect(x0, z0, x1, z1) if q not in road | low and (y := turf(*q)) is not None}
    grass = [d for d in w.displays if d["part"] == "地被" and (math.floor(d["pos"][0]), math.floor(d["pos"][2])) in base]
    tall = {q for d, top in zip(grass, corners(grass)[:, :, 1].max(1) if grass else ()) for q in ((math.floor(d["pos"][0]), math.floor(d["pos"][2])),)
            if top - base[q] - float(w.rise(d["pos"][0], d["pos"][2])) >= KNEE}
    where = {"湖石前": (.4, lambda x, z: 79 <= x < 93 and z > 18), "荒坟左右": (.4, lambda x, z: x >= 93 and z <= 21), "断垣半亭": (.4, lambda x, z: x >= 93 and z > 21),
             "亭阑秋千前": (.3, lambda x, z: x < 79 and z > 24)}
    n = {k: (np.mean([q in tall for q in base if f(*q)] or [0]), least) for k, (least, f) in where.items()}
    ok, text = all(v >= least for v, least in n.values()), "，".join(f"{k} {v:.0%}（要 ≥{least:.0%}）" for k, (v, least) in n.items())
    return ok, f"草梢离地 {KNEE} 格以上的占几成（路上、只许长矮草的几块不算）：{text}"


# ── 园林的法度 ──
@rule("水面大小")
def _(c):
    x0, z0, x1, z1 = P.GARDEN
    n, real = int(c.pond.sum()), sum(c.w.name(x, P.WATER, z) in walk.WATER for x in range(x0, x1 + 1) for z in range(z0, z1 + 1))
    return 1950 <= n <= 2700 and real >= 1700, f"{n} 格，占全园 {n / c.pond.size:.0%}（大园水面约占两成）；去掉石头和台基，真是水的 {real} 格（要 ≥1700）"


@rule("水面有收有放")
def _(c):
    """最开阔处离最近的岸有多远"""
    shore = np.argwhere(~np.pad(c.pond, 1)) - 1
    d = 2 * max(math.sqrt(((shore - q) ** 2).sum(axis=1).min()) - .5 for q in np.argwhere(c.pond))
    return d <= 30, f"最大一片开阔水面直径 {d:.0f} 格（要 ≤30）"


@rule("岸线曲折")
def _(c):
    p = np.pad(c.pond, 1)
    edge = sum(int((c.pond & ~q).sum()) for q in (p[2:, 1:-1], p[:-2, 1:-1], p[1:-1, 2:], p[1:-1, :-2])) * .8      # 阶梯折线换算成曲线长
    v = edge / (2 * math.sqrt(math.pi * c.pond.sum()))
    return v >= 1.7, f"岸长是同面积圆的 {v:.1f} 倍（要 ≥1.7）"


@rule("岸不取直")
def _(c):
    """自然岸最长的直段；台基、路、桥边是砌直的，不算"""
    x0, z0, *_ = P.GARDEN
    n, at = straight(c.pond, {(x - x0, z - z0) for x, z in c.g.hard() | c.cells(*P.BY_NAME)})
    return n <= 7, f"最长一段自然岸 {n} 格不转弯" + (f"，在 {(at[0] + x0, at[1] + z0)}" if n > 7 else "")


@rule("水里有草有鱼")
def _(c):
    """「沉魚落雁鳥驚諠」（驚夢）。总平面里写了的每一群鱼、每一簇荷都要在，水草不能一棵不剩"""
    w, near = c.w, lambda x, z, ps: any(math.hypot(a - x, b - z) < 3 for a, _, b in ps)
    fish, leaf = [at for _, at, _ in w.beasts], [d["pos"] for d in w.displays if d["part"] == "浮叶"]
    weed = int(np.isin(w.g, [i for i, s in enumerate(w.pal) if S.name_of(s) in walk.WATER - {"water"}]).sum())
    none = [f"{(x, z)} 没有鱼" for x, z, _ in P.KOI if not near(x, z, fish)] + [f"{(x, z)} 没有浮叶" for x, z, _ in P.LOTUS if not near(x + .5, z + .5, leaf)]
    return weed and not none, f"水草 {weed} 格，锦鲤 {len(fish)} 尾，浮叶 {len(leaf)} 件" + "".join("；" + q for q in none)


ENDS = {"hua_chuan", "an_guan"}                         # 尽头：船只有一块跳板；庵的殿只有正面一道门，殿前一堵就进不去


@rule("处处有回路")
def _(c):
    """园子要成环，不走回头路：任意堵住一处 5×5，其余各处仍走得到。园门外的宅院不算在内；压在自己占地上、堵在自己跟前的，堵的就是它，也不算"""
    W, spot = c.way[0], lambda x, y, z: walk.near(c.flat, x, y, z, 1)
    goals = {s.name: (n, [s.rect, (s.at[0] - 2, s.at[1] - 2, s.at[0] + 2, s.at[1] + 2)]) for s in P.SITES + P.EXTRAS
             if s.key not in ENDS | {"men_ting", "gui_shu", "xiao_ting"} and (n := spot(s.at[0], s.stand, s.at[1]))}
    start = spot(P.GATE[0], P.GRASS + 1, P.GATE[1] - 3)
    if not start:
        return False, "从门厅走不到园门里"
    bad = cuts(W, c.flat, start, goals, P.GARDEN)
    return not bad, "；".join(f"堵住 {q[0]} 起的 5×5 就到不了{k}（这样的地方 {len(q)} 处）" for k, q in bad.items()) or "堵住任何一处 5×5，其余各处都还走得到"


def lawn(w, x0, z0, x1, z1, road):
    """这一块地方里最大的一方平草地（格数）：脚下是草，不在路上，身子那两格空着"""
    ok = lambda x, z: (x, z) not in road and w.name(x, P.GRASS, z) in ("grass_block", "moss_block", "podzol") and all(walk.shape(w.get(x, P.GRASS + k, z)) in (None, (0, 1)) for k in (1, 2))
    n = {}
    for x, z in P.rect(x0, z0, x1, z1):
        n[x, z] = 1 + min(n.get(q, 0) for q in ((x - 1, z), (x, z - 1), (x - 1, z - 1))) if ok(x, z) else 0
    return max(n.values()) ** 2


def plums(w):
    """梅子：长在枝上的可可果，或者用细件画的一颗颗青果"""
    ids = [i for i, s in enumerate(w.pal) if S.name_of(s) == "cocoa"]
    out = [tuple(int(v) + o for v, o in zip(c, w.o)) for c in np.argwhere(np.isin(w.g, ids))]
    fine = [tuple(map(float, d["pos"])) for d in w.displays if S.name_of(d["state"]).startswith("lime_") and max(map(abs, d["scale"])) < .3]
    return out + list(dict.fromkeys(fine))                                        # 一颗几件，都在一个点上取光，数一颗


def straight(m, hard):
    """水面 m 的岸，不挨着 hard 的，最长一段几格不转弯：(几格, 从哪起)"""
    best = (0, None)
    X, Z = m.shape
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for i in range(X):
            for j in range(Z):
                k = 0
                while True:
                    a, b = (i, j + k) if dx else (i + k, j)
                    if not (a < X and b < Z and m[a, b]):
                        break
                    x, z = a + dx, b + dz
                    if not (0 <= x < X and 0 <= z < Z) or m[x, z] or (x, z) in hard:
                        break
                    k += 1
                if k > best[0]:
                    best = (k, (i, j))
    return best


def cuts(W, dist, start, goals, box, size=5):
    """拿 size 见方的一块在 box 里一格一格挪着堵，每回从 start 重走一遍。goals 是 {名字: (要走到的站位, [它自己的地方])}；
    返回 {名字: [堵在哪儿就到不了，块的左上角]}，压着它自己地方的不算"""
    nodes = sorted(dist)
    at = {n: i for i, n in enumerate(nodes)}
    pairs = np.array(sorted((i, at[m]) for n, i in at.items() for m, jump in W.moves(*n) if m in at and not jump), np.int64).reshape(-1, 2)
    first = np.searchsorted(pairs[:, 0], np.arange(len(nodes) + 1))
    names, spot = list(goals), np.array(nodes, np.int64)
    ok = _block(first, pairs[:, 1], at[start], spot[:, 0], spot[:, 1], np.array(box, np.int64), size, np.array([at[goals[k][0]] for k in names], np.int64))
    out = {}
    for a, b, k in np.argwhere(~ok).tolist():
        x, z = box[0] + a, box[1] + b
        if all(x + size <= x0 or x > x1 or z + size <= z0 or z > z1 for x0, z0, x1, z1 in goals[names[k]][1]):
            out.setdefault(names[k], []).append((x, z))
    return out


@njit(cache=True)
def _block(first, to, start, x, z, box, size, goal):
    """[a, b, k]：左上角挪到 box 里第 (a, b) 格时，第 k 处还到不到得了"""
    ok = np.ones((box[2] - box[0] - size + 2, box[3] - box[1] - size + 2, len(goal)), np.bool_)
    todo = np.zeros(len(x), np.int64)
    for a in range(ok.shape[0]):
        for b in range(ok.shape[1]):
            shut = (x >= box[0] + a) & (x < box[0] + a + size) & (z >= box[1] + b) & (z < box[1] + b + size)
            if shut[start] or not shut.any():
                continue
            got, n = shut.copy(), 1
            got[start], todo[0] = True, start
            while n:
                n -= 1
                i = todo[n]
                for j in to[first[i]:first[i + 1]]:
                    if not got[j]:
                        got[j], todo[n] = True, j
                        n += 1
            for k in range(len(goal)):
                ok[a, b, k] = got[goal[k]] and not shut[goal[k]]
    return ok
