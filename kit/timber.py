"""小木作：柱、枋、挂落、栏杆、美人靠、长窗、匾额。

色：宋明制度里，宅园的梁柱不许用朱，所以柱枋门窗一律深木色；朱色只给栏杆（《长物志》许亭榭用朱栏），
梅花庵观是寺观，不受此限，用朱柱碧栏（「碧雕闌映帶銀塘」，《魂遊》）。
粗细：柱径约为柱高的十二分之一，外面包成八角，脚下一只石鼓磴；檐枋从下往上是廊枋、夹堂板、连机、桁条四层。
施工时先用栅栏、原木占住位置，别处照常往上接；全园盖完以后再由 _dress_* 换成细件，那时才知道哪一段底下是墙、哪一段被拆残了。
"""

import math
from dataclasses import dataclass
from functools import partial
from types import SimpleNamespace

import numpy as np

from core import noise
from core import states as S
from core.rand import pick
from core.rand import rng as rand
from kit import afar, letters
from kit import fine as F


@dataclass(frozen=True)
class Wood:
    post: str = "dark_oak_fence"              # 细柱
    pillar: str = "stripped_dark_oak_log"     # 粗柱
    beam_log: str = "stripped_dark_oak_wood"  # 用六面同纹的料，枋头不露一圈橙色年轮
    bar: str = "dark_oak_planks"              # 细栏的木料
    board: str = "dark_oak_planks"            # 夹堂板、蜀柱


CORE = "chain[axis=y]"                         # 柱芯：一根藏在里头的铁链，挡人，又不像栅栏那样朝旁边伸横杆
HOLLOW = "barrier"                             # 枋、梁原来占的格：看不见，挂灯、爬藤照样有依附
BEAMS = {"stripped_dark_oak_wood", HOLLOW}
PLASTER = "smooth_quartz"                      # 粉墙

PLAIN = Wood()                                                                           # 素木：厅堂、书斋、普通廊
RED = Wood(bar="mangrove_planks")                                                        # 朱栏：亭榭、画廊、水廊
JADE = Wood(post="mangrove_fence", pillar="stripped_mangrove_log", bar="warped_planks")  # 朱柱碧栏：只给庵观
STONE = Wood(bar="smooth_stone")                                                         # 文石为栏：芍药阑（《長物志·牡丹芍藥》）

SIDES = {"south": (0, 1), "north": (0, -1), "east": (1, 0), "west": (-1, 0)}


def ring(kx, kz):
    """矩形一圈的格子，带朝外方向：(x, z, 朝向)；转角归南北面"""
    for x in range(-kx, kx + 1):
        yield x, kz, "south"
        yield x, -kz, "north"
    for z in range(-kz + 1, kz):
        yield kx, z, "east"
        yield -kx, z, "west"


def base(fr, x0, x1, z0, z1, y=0, up=1, spread=0, edge="andesite", top="stone", core="stone_bricks", steps=(), step="andesite_stairs", tile=.5):
    """台基：台面在 y 这一层，往下共 up 层，每低一层向外放 spread 格。steps: [(朝向, 起, 止)] 踏步，每层一级。

    台口压一圈长阶沿石，侧面贴陡板石，台面划半米见方的方砖（tile=0 不划）；踏步的石阶和垂带由 kit/path.treads 统一铺
    """
    for k in range(up):
        e = spread * k
        fr.box(x0 - e, y - k, z0 - e, x1 + e, y - k, z1 + e, core if k else top)
        for x in range(x0 - e, x1 + e + 1):
            for z in range(z0 - e, z1 + e + 1):
                if x in (x0 - e, x1 + e) or z in (z0 - e, z1 + e):
                    fr.set(x, y - k, z, edge)
    for side, a, b in steps:
        dx, dz = SIDES[side]
        for k in range(up):
            d = 1 + k * max(spread, 1)
            for i in range(a, b + 1):
                if side in ("south", "north"):
                    x, z = i, (z1 if side == "south" else z0) + dz * d
                else:
                    x, z = (x1 if side == "east" else x0) + dx * d, i
                fr.set(x, y - k, z, f"{step}[facing={S.OPP[side]},half=bottom]")
                for j in range(k + 1, up):
                    fr.set(x, y - j, z, core)
    fr.w.later.append(partial(coping, fr, x0, x1, z0, z1, y))
    for k in range(up):
        e = spread * k
        fr.w.later.append(partial(risers, fr, x0 - e, x1 + e, z0 - e, z1 + e, y - k, not k))
    if tile:
        fr.w.later.append(partial(tiled, fr, x0, x1, z0, z1, y, top, tile))


def coping(fr, x0, x1, z0, z1, y):
    """台基四边的阶沿石；有墙有门的地方不压，转角处两条各伸出一线"""
    for side, line, lo, hi in (("south", z1, x0, x1), ("north", z0, x0, x1), ("east", x1, z0, z1), ("west", x0, z0, z1)):
        ew = bool(SIDES[side][0])
        for a, b in spans(i for i in range(lo, hi + 1) if not S.is_full(fr.get(*((line, y + 1, i) if ew else (i, y + 1, line))))):
            curb(fr, line, side, y, a - .05 * (a == lo), b + 1 + .05 * (b == hi))


PANELS = (("andesite", 5), ("stone", 3), ("tuff", 1))


def risers(fr, x0, x1, z0, z1, y, capped=True):
    """台基的侧面：一块块竖着的陡板石，长短不一；石脚一线返潮，苔从那里往上爬。只贴露在外头的；capped 上头压着阶沿石，石板就矮一截"""
    from kit import bloom
    w, r, wet = fr.w, rand("陡板石", *fr.xyz(x0, y, z0)), noise.point("陡板苔", 3.0)
    for side, line, lo, hi in (("south", z1, x0, x1), ("north", z0, x0, x1), ("east", x1, z0, z1), ("west", x0, z0, z1)):
        dx, dz = SIDES[side]
        cell, P = lambda i, o, h: (line + o * dx, h, i) if dx else (i, h, line + o * dz), _along(fr, line, side, y)
        out, rows = np.subtract(P(0, 1, 0), P(0, 0, 0)), {}
        for i in range(lo, hi + 1):
            by = fr.get(*cell(i, 1, y))
            if S.is_full(fr.get(*cell(i, 0, y))) and not S.is_full(by) and "stairs" not in by:
                rows.setdefault(.86 if capped and not S.is_full(fr.get(*cell(i, 0, y + 1))) else 1., []).append(i)
        for top, run in rows.items():
            for a, b in spans(run):
                u, end = a - .036 * (a == lo and not dx), b + 1 + .036 * (b == hi and not dx)
                while u < end - .01:
                    v = end if end - u < 2.0 else u + float(r.uniform(1.0, 1.6))
                    st, m = pick(r, PANELS), max(1, round((v - u) / .7))
                    for s in range(m):                                              # 一块石板分成半米上下的几节来贴，贴图才不拉成丝
                        c, e = (u + .006 + (v - u - .012) * f / m for f in (s, s + 1))
                        F.bar(w, P(c, .512, top / 2), P(e, .512, top / 2), top, .05, st, anchor=P((c + e) / 2, 1., .5))
                    u = v
                for u in np.arange(a + .25, b + 1, .5):
                    x, _, z = P(u, .5, 0)
                    if (q := wet(x, z)) < .56:
                        s = .10 + .70 * max(0, .54 - q) + float(r.uniform(0, .12))
                        bloom.felt(w, *P(u + float(r.normal(0, .13)), .543, s * .28), s, r, out, float(r.uniform(1.6, 2.6)))


def curb(fr, line, d, y, a, b):
    """阶沿石一道，从 a 到 b：三米来长一条，挑出一点"""
    P, n = _along(fr, line, d, y), max(1, round(int(b - a + 1e-6) / 3.2))            # 分几条照整格算，转角伸出去的一线不计
    for i in range(n):
        p, q = a + (b - a) * i / n + .004, a + (b - a) * (i + 1) / n - .004
        F.bar(fr.w, P(p, .335, .935), P(q, .335, .935), .15, .43, "smooth_stone", anchor=P((p + q) / 2, 0, 1.4))


def tiled(fr, x0, x1, z0, z1, y, mat, p=.5):
    """方砖地：在素面石料上划出细细的砖缝。只划在还露着的地面上"""
    def lines(n0, n1, m0, m1, cell, pt):
        for i in range(1, round((n1 + 1 - n0) / p)):
            u = n0 + i * p
            for a, b in spans(k for k in range(m0, m1 + 1) if S.name_of(fr.get(*cell(math.floor(u), k, y))) == mat and not S.is_full(fr.get(*cell(math.floor(u), k, y + 1)))):
                c = pt(u, (a + b + 1) / 2)
                F.bar(fr.w, fr.pt(*pt(u, a)), fr.pt(*pt(u, b + 1)), .006, .014, "polished_deepslate", anchor=fr.pt(c[0], y + 1.4, c[2]))
    lines(x0, x1, z0, z1, lambda u, k, h: (u, h, k), lambda u, v: (u, y + 1.002, v))
    lines(z0, z1, x0, x1, lambda u, k, h: (k, h, u), lambda u, v: (v, y + 1.0025, u))


def posts(fr, cells, y1, y2, wood=PLAIN, drum=True, d=.42):
    """柱。d 是柱径；drum 脚下有没有鼓磴"""
    cells = list(cells)
    for x, z in cells:
        fr.box(x, y1, z, x, y2, z, wood.post)
    fr.w.later.append(partial(_dress_posts, fr, cells, y1, y2, wood, drum, d))


def spans(ns):
    """一把整数（格子的号数）里连着的几段 → [(起, 止)]，从小到大"""
    out = []
    for n in sorted(set(ns)):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def _dress_posts(fr, cells, y1, y2, wood, drum, d):
    for x, z in cells:
        for a, b in spans(y for y in range(y1, y2 + 1) if S.name_of(fr.get(x, y, z)) == wood.post):
            for y in range(a, b + 1):
                fr.w.repaint(*fr.xyz(x, y, z), CORE)
            column(fr, x + .5, z + .5, a, b + (1.72 if b == y2 and S.name_of(fr.get(x, y2 + 1, z)) in BEAMS else 1), wood, d, drum and a == y1)


def column(fr, x, z, y0, y1, wood=PLAIN, d=.42, drum=True, anchor=None):
    """一根包成八角的柱，(x, z) 是柱心，y0..y1 是上下两头，都是连续坐标；脚下的鼓磴鼓着肚子"""
    F.prism8(fr, f"{wood.pillar}[axis=y]", (x, (y0 + y1) / 2, z), d, y1 - y0, anchor=anchor or (x, y0 + .5, z))
    if drum:
        for k, a, b in ((1.30, 0, .06), (1.62, .06, .20), (1.34, .20, .27)):
            F.prism8(fr, "smooth_stone", (x, y0 + (a + b) / 2, z), d * k, b - a, anchor=anchor or (x, y0 + .5, z))


def beams(fr, kx, kz, y, wood=PLAIN):
    """一圈檐枋"""
    lines = [("south", kz, -kx, kx), ("north", -kz, -kx, kx), ("east", kx, -kz, kz), ("west", -kx, -kz, kz)]
    for x, z, d in ring(kx, kz):
        fr.set(x, y, z, f"{wood.beam_log}[axis={'x' if d in ('south', 'north') else 'z'}]")
    fr.w.later.append(partial(_dress_beams, fr, lines, y, wood, True))


def beam(fr, x0, z0, x1, z1, y, wood=PLAIN, eave=False, drop=0.):
    """一根梁；eave=True 是檐枋。只有一格长的（檐柱与步柱之间的廊川），看哪两边有柱有枋，就朝哪边搭；drop：往下放多少，檐口望砖低的地方梁头不扎进去"""
    held = lambda x, z: S.name_of(fr.get(x, y, z)) == wood.beam_log or S.name_of(fr.get(x, y - 1, z)) == wood.post
    ew = z0 == z1 and (x0 != x1 or not (held(x0, z0 - 1) or held(x0, z0 + 1)))
    fr.box(x0, y, z0, x1, y, z1, f"{wood.beam_log}[axis={'x' if ew else 'z'}]")
    line = ("south" if z0 >= 0 else "north", z0, x0, x1) if ew else ("east" if x0 >= 0 else "west", x0, z0, z1)
    fr.w.later.append(partial(_dress_beams, fr, [line], y, wood, eave, drop))


def _dress_beams(fr, lines, y, wood, eave, drop=0.):
    """枋与梁换成细件；底下是实墙的那一段，墙一直砌到瓦下，两面各贴一道枋。两根梁相交，后架的一根断在人家两边，各伸进去搭上"""
    jobs = []
    for d, line, lo, hi in lines:
        ew = bool(SIDES[d][0])
        at = [(line, i) if ew else (i, line) for i in range(lo, hi + 1)]
        below = [fr.get(x, y - 1, z) for x, z in at]
        here, above = [S.name_of(fr.get(x, y, z)) for x, z in at], [S.name_of(fr.get(x, y + 1, z)) for x, z in at]
        mine = [n == wood.beam_log for n in here]
        solid = [S.is_full(b) and not S.has_tag(S.name_of(b), "logs") for b in below]
        met = lambda i, line=here: 0 <= i < len(line) and line[i] == HOLLOW
        post = lambda i, line=below: 0 <= i < len(line) and S.name_of(line[i]) in (wood.post, S.name_of(CORE))
        for a, b in spans(i for i, m in enumerate(mine) if m and not solid[i]):
            s, e = lo + a - .38 * met(a - 1), lo + b + 1 + .38 * met(b + 1)
            jobs.append((at[a:b + 1], [HOLLOW] * (b + 1 - a), partial(_eave if eave else _girder, fr, line, s, e, d, y - drop, wood, a == 0, b == hi - lo)))
        for a, b in spans(i for i, m in enumerate(mine) if m and not eave and S.name_of(below[i]) == HOLLOW):
            jobs.append(((), (), partial(_transom, fr, line, lo + a - .38 * (met(a - 1) or post(a - 1)), lo + b + 1 + .38 * (met(b + 1) or post(b + 1)), d, y, wood)))
        for a, b in spans(i for i, m in enumerate(mine) if m and not eave and above[i] == PLASTER):
            jobs.append(((), (), partial(_seat, fr, line, lo + a - .5 * met(a - 1), lo + b + 1 + .5 * met(b + 1), d, y, wood)))
        for a, b in spans(i for i, m in enumerate(mine) if m and solid[i]):
            jobs.append((at[a:b + 1], below[a:b + 1], partial(_wall_plate, fr, line, lo + a, lo + b + 1, d, y, wood)))
    for cells, states, draw in jobs:
        for (x, z), st in zip(cells, states):
            fr.w.repaint(*fr.xyz(x, y, z), st)
            if st == HOLLOW and S.name_of(under := fr.get(x, y - 1, z)) in ("chain", "lantern", "soul_lantern") and S.props_of(under).get("axis", "y") == "y":
                F.box(fr, wood.board, (x + .5, y + .25, z + .5), (.035, .52, .035))                    # 梁细了，灯接一截吊杆
        draw()


def _log(wood):
    return f"{wood.beam_log}[axis=x]"


def beam_ring(fr, cells, y, wood=PLAIN):
    """多角亭的一圈檐枋：cells 是挨个绕一圈的柱子（从东往南绕），一面一段，两头收在柱心里；斜着的几面与正面同样做法"""
    for (x0, z0), (x1, z1) in zip(cells, cells[1:] + cells[:1]):
        n, wide = max(abs(x1 - x0), abs(z1 - z0)), math.hypot(x1 - x0, z1 - z0)
        u, v = (x1 - x0) / wide, (z1 - z0) / wide
        for i in range(n + 1):
            fr.set(x0 + round((x1 - x0) * i / n), y, z0 + round((z1 - z0) * i / n), HOLLOW)
        _eaves(fr.w, lambda s, o, h: fr.pt(x0 + .5 + u * s + v * o, y + h, z0 + .5 + v * s - u * o), 0, wide, wood)


def _eave(fr, line, a, b, d, y, wood, end0=False, end1=False, low=False):
    """檐枋的一段。low 是窄廊：只有一枋一桁"""
    P, log = _along(fr, line, d, y), _log(wood)
    if low:
        F.bar(fr.w, P(a, 0, .66), P(b, 0, .66), .20, .12, log, anchor=P((a + b) / 2, 0, .3))
        F.bar(fr.w, P(a, 0, .88), P(b, 0, .88), .19, .19, log, anchor=P((a + b) / 2, 0, .3))
    else:
        _eaves(fr.w, P, a, b, wood, end0, end1)


def _eaves(w, P, a, b, wood, end0=False, end1=False):
    """廊枋、夹堂板（隔一米一根蜀柱）、连机、桁条，从下往上四层；到转角枋头出柱。远看少了哪一层，柱头都像顶着空气，所以四层望得见就一齐在"""
    n0 = len(w.displays)
    lay, log = np.array(P(1, 0, 0)) - np.array(P(0, 0, 0)), _log(wood)
    s0, s1, t0, t1 = (a + .5 if end0 else a), (b - .5 if end1 else b), (a + .06 if end0 else a), (b - .06 if end1 else b)
    at = P((a + b) / 2, .8, .4)
    F.bar(w, P(t0, 0, .18), P(t1, 0, .18), .30, .17, log, anchor=at)
    F.bar(w, P(s0, 0, .46), P(s1, 0, .46), .28, .03, wood.board, anchor=at)
    F.bar(w, P(s0, 0, .64), P(s1, 0, .64), .10, .11, log, anchor=at)
    for u in ((0, 1, 0), tuple(np.array((0, 1, 0)) + np.cross(lay, (0, 1, 0)))):
        F.bar(w, P(t0, 0, .84), P(t1, 0, .84), .22, .22, log, up=u, anchor=at)
    n = max(1, round((s1 - s0) / .9))
    for i in range(n + 1):
        F.bar(w, P(s0 + (s1 - s0) * i / n, 0, .32), P(s0 + (s1 - s0) * i / n, 0, .60), .07, .07, wood.board, up=lay, anchor=at)
    F.whole(w.displays[n0:n0 + 5])


def _girder(fr, line, a, b, d, y, wood, end0, end1):
    """大梁：断面立着，两头搁进柱头"""
    P = _along(fr, line, d, y)
    F.bar(fr.w, P(a - .4 if end0 else a, 0, .62), P(b + .4 if end1 else b, 0, .62), .42, .25, _log(wood), anchor=P((a + b) / 2, 0, .2))


def _transom(fr, line, a, b, d, y, wood):
    """梁底下是一排窗：窗头到梁底空着四成格，补一道上槛、一块夹堂板"""
    P = _along(fr, line, d, y)
    for h, tall, deep, st in ((.05, .10, .11, wood.bar), (.26, .34, .035, wood.board)):
        F.bar(fr.w, P(a, 0, h), P(b, 0, h), tall, deep, st, anchor=P((a + b) / 2, .8, .2))


def _seat(fr, line, a, b, d, y, wood):
    """梁上砌着粉墙：梁比墙窄，垫一条厚板托着，抬头不露墙底那一道白"""
    P = _along(fr, line, d, y)
    F.bar(fr.w, P(a, 0, .914), P(b, 0, .914), .18, 1.01, _log(wood), anchor=P((a + b) / 2, .8, .2))      # 比墙底高一线、宽一线，不留细缝


def _wall_plate(fr, line, a, b, d, y, wood):
    """墙砌到瓦下，贴着墙面露出一道枋"""
    P = _along(fr, line, d, y)
    for o in (.515, -.515):
        F.bar(fr.w, P(a, o, .83), P(b, o, .83), .26, .07, _log(wood), anchor=P((a + b) / 2, o * 1.9, .4))


def ceiling(fr, c, size, mid):
    """望板：窗头、墙头上面那一格抬头看得见瓦块的底，贴一层薄板挡住。mid 是屋子当中的 (x, z)，明暗取那里的光"""
    F.box(fr, "dark_oak_planks", c, size, anchor=(mid[0], c[1] - .6, mid[1]))


def _along(fr, line, d, y):
    """沿某一面走的连续坐标：s 顺着面走，o 是离柱心朝外的距离，h 离地"""
    dx, dz = SIDES[d]
    if dx:
        return lambda s, o, h: fr.pt(line + .5 + o * dx, y + h, s)
    return lambda s, o, h: fr.pt(s, y + h, line + .5 + o * dz)


def _fence(fr, line, lo, hi, d, y, high=2):
    """细件没有碰撞：两格高的隐形屏障挡住人，光照样透过去"""
    for i in range(lo, hi + 1):
        for k in range(high):
            c = (line, y + k, i) if SIDES[d][0] else (i, y + k, line)
            if fr.is_air(*c):
                fr.set(*c, "barrier")


def _held(fr, line, lo, hi, d, y):
    """一段栏杆的两头各挨不挨着柱子"""
    return [not fr.is_air(*((line, y, i) if SIDES[d][0] else (i, y, line))) for i in (lo - 1, hi + 1)]


def _newel(w, P, s, high, state, lay, at):
    """木栏的望柱，柱头雕一枚莲蕾。high 是寻杖的高度"""
    F.bar(w, P(s, 0, 0), P(s, 0, high + .07), .13, .13, state, up=lay, anchor=at)
    for up, t, h0, h1 in ((lay, .17, .07, .10), (lay, .12, .10, .21), (lay + np.cross(lay, (0, 1, 0)), .12, .10, .21), (lay, .07, .21, .27)):
        F.bar(w, P(s, 0, high + h0), P(s, 0, high + h1), t, t, state, up=up, anchor=at)


def balustrade(fr, line, lo, hi, d, y, wood=RED, high=.84):
    """雕阑：柱与柱之间的一段。寻杖、盆唇、地栿三道横木，当中一框框套方华板。挨着柱子的一头抵到柱身，断在过道口的一头立望柱"""
    P, w, post = _along(fr, line, d, y), fr.w, _held(fr, line, lo, hi, d, y)
    _fence(fr, line, lo, hi, d, y)
    a, b, at = lo - .37 if post[0] else lo + .09, hi + 1.37 if post[1] else hi + .91, P((lo + hi + 1) / 2, 0, 1.5)
    lay = np.array(P(1, 0, 0)) - np.array(P(0, 0, 0))
    for s, held in zip((a, b), post):
        if not held:
            _newel(w, P, s, high, wood.bar, lay, at)
    for h, t in ((high, .085), (high - .17, .05), (.09, .07)):
        F.bar(w, P(a, 0, h), P(b, 0, h), t, t + .01, wood.bar, anchor=at)
    n = max(1, round((b - a) / .82))
    top, low, u = high - .195, .125, (b - a) / n
    for i in range(n + 1):
        F.bar(w, P(a + u * i, 0, low), P(a + u * i, 0, high - .04), .06, .06, wood.bar, up=lay, anchor=at)
    for i in range(n):
        x0, x1, y0, y1 = a + u * i + .15, a + u * (i + 1) - .15, low + .11, top - .11
        m, c = (x0 + x1) / 2, (y0 + y1) / 2
        for q in ((x0, y0, x1, y0), (x0, y1, x1, y1)):
            F.bar(w, P(q[0] - .02, 0, q[1]), P(q[2] + .02, 0, q[3]), .04, .04, wood.bar, anchor=at)
        for q in ((x0, y0, x0, y1), (x1, y0, x1, y1), (m, low, m, y0), (m, y1, m, top)):
            F.bar(w, P(q[0], 0, q[1]), P(q[2], 0, q[3]), .04, .04, wood.bar, up=lay, anchor=at)
        for q in ((x0 - .13, c, x0, c), (x1, c, x1 + .13, c)):
            F.bar(w, P(q[0], 0, q[1]), P(q[2], 0, q[3]), .04, .04, wood.bar, anchor=at)


def _stretch(fr, a, b, y):
    """从 a 到 b 的一段栏杆：一路放上隐形的屏障挡人。返回 (几格长, 每格往东几步, 往南几步)"""
    (x0, z0), (x1, z1) = a, b
    n = max(abs(x1 - x0), abs(z1 - z0))
    dx, dz = (x1 > x0) - (x1 < x0), (z1 > z0) - (z1 < z0)
    for i in range(n + 1):
        if fr.is_air(x0 + dx * i, y, z0 + dz * i):
            fr.set(x0 + dx * i, y, z0 + dz * i, "barrier")
    return n, dx, dz


def fine_rail(fr, a, b, y, wood=RED, high=.86):
    """细栏：从 a 到 b（局部格坐标，含两端）的一段雕阑——寻杖、中枋、地栿三道横木，间以细棂。

    看得见栏后的花；挡人靠隐形的屏障方块，端头自带望柱
    """
    (x0, z0), (n, dx, dz) = a, _stretch(fr, a, b, y)
    p = lambda s, h: fr.pt(x0 + .5 + dx * s, y + h, z0 + .5 + dz * s)
    w = fr.w
    mid = p(n / 2, high + .5)
    for h, t in ((high, .10), (high - .26, .06), (.10, .08)):
        F.bar(w, p(-.06, h), p(n + .06, h), t, t + .02, wood.bar, anchor=mid)
    k = max(2, round(n * 1.6))
    for i in range(1, k):
        s = n * i / k
        F.bar(w, p(s, .10), p(s, high - .26), .05, .05, wood.bar, up=(1, 0, 0) if dx == 0 else (0, 0, 1), anchor=mid)
    for i in range(0, n + 1, 3) if n % 3 == 0 else (0, n):
        F.bar(w, p(i, 0), p(i, high + .16), .15, .15, wood.bar, up=(1, 0, 0), anchor=mid)


def wan_rail(fr, line, lo, hi, d, y, wood=RED, high=.68):
    """卍字低栏：两柱之间的一段，当中一根望柱，柱头雕莲蕾，两边各一格卍字。「卍字者宜閨閤中」（長物志），亭子上也常见"""
    P, w = _along(fr, line, d, y), fr.w
    _fence(fr, line, lo, hi, d, y, 1)
    a, b, at = lo - .29, hi + 1.29, P((lo + hi + 1) / 2, 0, 1.3)
    lay, m = np.array(P(1, 0, 0)) - np.array(P(0, 0, 0)), max(1, round((b - a) / 1.6))
    for h, t in ((high, .08), (high - .15, .045), (.08, .07)):
        F.bar(w, P(a, 0, h), P(b, 0, h), t, t + .01, wood.bar, anchor=at)
    for i in range(m):
        s0, s1 = a + (b - a) * i / m, a + (b - a) * (i + 1) / m
        c = (s0 + s1) / 2
        _newel(w, P, c, high, wood.bar, lay, at)
        for u0, u1 in ((s0, c - .065), (c + .065, s1)):
            for p, q, r, s in F.wan(u1 - u0, high - .29):
                F.bar(w, P(u0 + p, 0, .115 + q), P(u0 + r, 0, .115 + s), .042, .042, wood.bar, up=lay if abs(p - r) < abs(q - s) else (0, 1, 0), anchor=at, ext=.018)


MARBLE = ("light_gray_concrete_powder", "andesite", "smooth_stone", "andesite")                            # 文石：风吹雨打过，不白，也不匀
STAINED = ("mushroom_stem", "tuff")                                                    # 发黄的旧板
RAIL_H = .845                                                                                          # 寻杖的中线


SNAP = (complex(.688, .726), .0142), (complex(.934, .356), .0118)      # 裂板上的一道缝，(法向, 离板心多远)：从左上斜下来，到花心折一下，再往下陡
FALL = complex(.7071, -.7071), .100                                    # 右下角崩掉的那道断口：贴着花瓣过去，海棠洞口的两段弧跟着掉下来，躺在台上还认得出是雕花
BUD = ((.050, .945, .124, 1.040, .100), (.066, .945, .092, 1.085, .086), (.087, .985, .060, 1.160, .080), (.084, 1.050, .004, 1.235, .072))      # 莲苞四圈瓣：根的半径、高，尖的半径、高，宽
FAR_BUD = .078, .945, .010, 1.235, .150                                # 隔远了，上面三圈并成一圈


def stone_post(w, o, u, v, seed=0, bud=True, far=0):
    """望柱一根：柱身起池子线，柱头仰莲托一枚莲苞。far 是隔远了的样子：池子不起，莲苞只剩最底下一圈和当中一圈。

    o 是柱脚中心（世界坐标），u 顺着栏杆、v 朝上，都是单位向量：倒在地上的一根，换两根轴就行。《長物志》说石栏「不可雕鳥獸形」，所以只雕莲
    """
    o, u, v = (np.array(q, float) for q in (o, u, v))
    n, r = np.cross(u, v), rand("望柱", seed)
    st = MARBLE[int(r.integers(len(MARBLE)))]
    P = lambda s, h, t=0.: o + u * s + v * h + n * t
    air = P(0, .7) + n * .45 + (0, .5, 0)

    def col(h0, h1, d, turn=(0,), st=st):
        for t in turn:
            F.bar(w, P(0, h0), P(0, h1), d, d, st, up=u * math.cos(t) + n * math.sin(t), anchor=air)
    col(0, .09, .245)
    col(.09, .50, .19)
    col(.50, .895, .1905)
    col(.895, .932, .235)
    col(.932, .955, .15, (0, math.pi / 4))
    for q in () if far else (u, n):                                          # 柱身四面起池子：当中凸出一块心子
        F.bar(w, P(0, .165), P(0, .805), .118, .204, st, up=q, anchor=air)
    if not bud:                                                              # 莲苞断了，剩个茬
        return col(.955, 1.0, .11, (.3,))
    for i, (r0, h0, r1, h1, wide) in enumerate((BUD[0], FAR_BUD) if far else BUD):      # 莲苞：一圈一圈尖头的瓣，每圈八片，错开半瓣，下一圈的尖盖住上一圈的根；最底下一圈是张开的仰莲
        for k in range(8):
            t = math.pi / 4 * (k + i % 2 / 2)
            q = u * math.cos(t) + n * math.sin(t)
            a, b = P(0, h0) + q * r0, P(0, h1) + q * r1
            F.blade(w, a, b - a, q, np.linalg.norm(b - a), wide, st, .013, air)
    col(.955, 1.16 - .06 * far, .095 + .035 * far, (0, math.pi / 4))         # 瓣里一根芯，缝里不透光


def stone_bay(w, o, u, v, L, rough, seed=0, cracked=0):
    """石栏一间：地栿、透雕的华版、盆唇、云栱瘿项、寻杖。o 是起头那根望柱的柱脚中心，L 是两柱中心的距离；轴向同 stone_post。cracked 是 ±1 时有一块板裂了，掉下的一角落在哪一边。
    rough 里记下每块华版隔远了怎么画（_thin_out）
    """
    o, u, v = (np.array(q, float) for q in (o, u, v))
    n, r = np.cross(u, v), rand("石栏", seed)
    P = lambda s, h, t=0.: o + u * s + v * h + n * t
    air = lambda s: P(s, .75) + n * .45 + (0, .5, 0)
    pick = lambda: MARBLE[int(r.integers(len(MARBLE)))]
    carve = lambda: "light_gray_concrete_powder" if r.random() < .38 else "andesite"          # 雕花的地方是许多小件拼的：不用四边带框的石料，拼缝才不显
    m = max(1, round(L / .85))
    for i in range(m):                                                       # 长石料分几节，贴图不拉丝
        s0, s1, c, st = L * i / m, L * (i + 1) / m, air(L * (i + .5) / m), pick()
        for h, tall, deep in ((.06, .12, .215), (.138, .036, .150), (.540, .026, .125), (.576, .046, .185)):
            F.bar(w, P(s0, h), P(s1, h), tall, deep, st, up=v, anchor=c)
        for up in (v, v + n):                                                # 寻杖八角
            F.bar(w, P(s0, RAIL_H), P(s1, RAIL_H), .106, .106, st, up=up, anchor=c)
    for k in (1, 2) if L > 1.25 else (1,):
        s, st = L * k / (3 if L > 1.25 else 2), carve()
        B = lambda a, b, d, deep, up: F.bar(w, P(s - a, b), P(s + a, b), d, deep, st, up=up, anchor=air(s))
        for h0, h1, d in ((.598, .640, .104), (.628, .688, .136)):           # 瘿项是圆的，前后也要鼓
            for t in (0, math.pi / 4):
                F.bar(w, P(s, h0), P(s, h1), d, d, st, up=u * math.cos(t) + n * math.sin(t), anchor=air(s))
        B(.166, .782, .034, .086, v)                                         # 云头：上面一道平的托着寻杖，底下当中一瓣、两边各一瓣卷起来
        F.bar(w, P(s - .045, .738), P(s + .045, .738), .104, .088, st, up=v + u, anchor=air(s))
        for q in (-1, 1):
            c = P(s + q * .103, .748)
            F.bar(w, c - u * .040, c + u * .040, .080, .084, st, up=v, anchor=air(s))
            F.bar(w, c - (u + v) * .029, c + (u + v) * .029, .082, .090, st, up=v - u, anchor=air(s))
            F.bar(w, c - (u - v) * .010, c + (u - v) * .010, .028, .100, st, up=v + u, anchor=air(s))
    k = max(1, round((L - .19) / .47))
    wide = (L - .19) / k
    bad = int(r.integers(k)) if cracked else -1
    for j in range(k):
        s = .095 + wide * (j + .5)
        st = STAINED[int(r.integers(2))] if r.random() < .10 else carve()
        half = wide / 2 - (.0 if k == 1 else .012)
        if j == bad:
            _shattered(w, P(s, .342), half, st, u, v, n * cracked, air(s))
        else:
            n0, draw = len(w.displays), partial(_hai_tang, o=P(s, .342), half=half, st=st, u=u, v=v, n=n, anchor=air(s))
            draw(w)
            rough.append((w.displays[n0:], 14, partial(draw, far=1), (26, partial(draw, far=2))))
        if j:                                                                # 板与板之间的蜀柱
            F.bar(w, P(.095 + wide * j, .152), P(.095 + wide * j, .53), .05, .105, pick(), up=u, anchor=air(s))


def _tracery(half, far=0):
    """海棠透雕的一笔一笔：[(起, 止, 宽, 厚)]，点从板心起算，写成复数。上下左右四条围出一个方洞，四角各垫一块，洞就成了海棠；洞口起一圈线脚；
    洞里再留一朵海棠，四瓣都是八角的，和洞口一样圆；瓣凹处用短茎连着。far 是隔远了的样子：花并成一横一竖、两条斜茎，1 线脚少一折，2 线脚也不起
    """
    out, side = [], (.162 + half) / 2
    for q in (-1, 1):
        out += [(complex(-half, q * .176), complex(half, q * .176), .028, .068), (complex(q * side, -.163), complex(q * side, .163), half - .162, .0672)]
        out += [(complex(q * .080, e * .122), complex(q * .164, e * .122), .084, .0664) for e in (-1, 1)]
    if far:
        out += [(-e, e, wide, deep) for e, wide, deep in ((.105, .092, .080), (.105j, .092, .082), (.095 + .095j, .04, .060), (.095 - .095j, .04, .062))]
    for q in range(4 if far < 2 else 0):
        turn = 1j ** q
        arc = [turn * complex(.082 + .097 * math.cos(t), .097 * math.sin(t)) for t in np.linspace(-1.62, 1.62, 4 if far else 5)]
        out += [(f - (g - f) * .09, g + (g - f) * .09, .030, .110 + .002 * (i % 2) + .001 * (q % 2)) for i, (f, g) in enumerate(zip(arc, arc[1:]))]
        if not far:
            out.append((turn * complex(.025, .025), turn * complex(.092, .092), .024, .058))
            for i, a, thin in F.slices(.096):
                e = complex(math.cos(math.radians(a)), math.sin(math.radians(a))) * .048
                out.append((turn * .057 - e, turn * .057 + e, thin, .080 + .0014 * i))
    return out


def _chip(w, o, u, v, n, p, q, wide, deep, st, anchor, a=0., b=0.):
    """板上的一笔，从 p 到 q。a、b 是两头斜多少：离开中线一米，断口往前错几米。斜的一头另搭一片平行四边形"""
    L = abs(q - p)
    e = (q - p) / L
    to = lambda z: u * z.real + v * z.imag
    lo, hi = abs(a) * wide / 2, L - abs(b) * wide / 2
    if hi - lo > .008:
        F.bar(w, o + to(p + e * lo), o + to(p + e * hi), wide, deep, st, up=to(1j * e), anchor=anchor)
    for s, k, way in ((0, a, 1), (L, b, -1)):
        if k:
            f = e * complex(k, 1) * wide                                     # 断口这条边
            F.affine(w, o + to(p + e * s - f / 2) - n * (deep / 2 + .0008), to(e * way * min(abs(k) * wide + .006, L)), to(f), n * (deep + .0016), st, anchor)


def _hai_tang(w, o, half, st, u, v, n, anchor, far=0):
    """华版：一块石板透雕。o 是板心"""
    for stroke in _tracery(half, far):
        _chip(w, o, u, v, n, *stroke, st, anchor)
    for up in () if far else (v, u + v):                                     # 花心
        F.bar(w, o - u * .020, o + u * .020, .040, .104, st, up=up, anchor=anchor)


def _snap(p, q, N, c, a=0., b=0.):
    """一笔碰上一道断口：[(在不在断口外头, 起, 止, 两头斜多少)]"""
    s, t = ((z * N.conjugate()).real - c for z in (p, q))
    if s * t >= 0:
        return [(s + t > 0, p, q, a, b)]
    m, g = p + (q - p) * s / (s - t), 1j * N * abs(q - p) / (q - p)
    return [(s > 0, p, m, a, g.real / g.imag), (t > 0, m, q, g.real / g.imag, b)]


def _thin_out(w, rough):
    """石栏隔远了换少几笔的：望柱九格，华版十四格、二十六格。全园盖完才换，因为芍药阑倒了的两档是整件搬走的（sites/shao_yao.topple），原地已经没有了"""
    here = {id(d) for d in w.displays}
    for near, reach, coarse, then in rough:
        if here.issuperset(map(id, near)):
            afar.twin(SimpleNamespace(displays=near, afar=w.afar, parts=w.parts, cur=w.cur), 0, reach, 40, coarse, whole=False, then=then)


def _shattered(w, o, half, st, u, v, n, anchor):
    """裂了的一块：还是那块海棠透雕，一笔一笔照样雕，碰上断口就斜着断开。右上半边松了，歪出去三度、往外错半公分；右下一角掉在 n 那一边的台上，尖头搭着地栿、花纹朝外；缝口积着一线苔"""
    to = lambda z: u * z.real + v * z.imag
    spin = lambda a, b, deg: (a * math.cos(math.radians(deg)) + b * math.sin(math.radians(deg)), b * math.cos(math.radians(deg)) - a * math.sin(math.radians(deg)))
    top, foot, heart = complex(-.159, .19), complex(-half, -.19), complex(.135, -.115)         # 三块各绕哪一点歪：裂缝的上口、左下角、掉下来那一角的当中
    (a0, b0), (a1, b1), (down, n2) = spin(u, v, 1.), spin(u, v, 3.2), spin(n, v, -27)
    (b1, n1), (a2, b2) = spin(b1, n, -2.5), spin(u, down, -36)
    seat = [(at - a * c.real - b * c.imag, a, b, m) for at, c, a, b, m in (
        (o + to(foot), foot, a0, b0, n), (o + to(top + SNAP[0][0] * .004) + n * .005, top, a1, b1, n1), (o - v * .2505 + n * .215, heart, a2, b2, n2))]
    for p, q, wide, deep in _tracery(half):
        m = math.ceil(wide / .05)                                            # 宽的先顺着剖成两条，断口才贴得住那道斜线
        for i in range(m):
            d = 1j * (q - p) / abs(q - p) * wide * ((i + .5) / m - .5)
            for off, *bit in _snap(p + d, q + d, *FALL):
                for right, f, g, a, b in [(2, *bit)] if off else _snap(*bit[:2], *SNAP[(p + q).imag < .024], *bit[2:]):
                    if abs(g - f) > .012:
                        _chip(w, *seat[int(right)], f, g, wide / m, deep, st, anchor, a, b)
    for k, s in ((0, -1), (1, 1)):                                           # 花心裂成两半
        c, e = SNAP[0][0] * s * .011, 1j * SNAP[0][0] * .028
        _chip(w, *seat[k], c - e, c + e, .022, .100, st, anchor)
    for p, q, wide in ((-.174 + .185j, -.137 + .149j, .015), (-.130 + .141j, -.106 + .119j, .009), (-.095 + .108j, -.072 + .086j, .012), (-.044 - .186j, -.020 - .162j, .016)):
        _chip(w, *seat[0], p, q, wide, .075, "moss_block", anchor)
    for s, t, d in ((.03, .365, .026), (.12, .42, .017), (-.29, .24, .022)):   # 几粒碎渣
        c = o + u * s + n * t - v * (.342 - d / 3)
        F.bar(w, c - (u + n * s * 4) * d, c + (u + n * s * 4) * d, d, d * 1.3, st, up=v + n * t, anchor=anchor)


def carved_rail(fr, a, b, y):
    """石雕栏：从 a 到 b（局部格坐标，含两端），一根望柱一间栏板地排过去。「捱過雕闌」「嵌雕闌芍藥芽兒淺」（尋夢）。

    隔几间有一块板裂了，掉下的一角躺在外头的台沿上，尖头搭着地栿；一根柱歪了三度，柱脚积着苔
    """
    (x0, z0), (n, dx, dz) = a, _stretch(fr, a, b, y)
    w = fr.w
    m = min((k for k in range(1, n + 1) if 1.3 < n / k < 2.2), key=lambda k: (2 * n % k > 0, abs(n / k - 1.6)), default=1)      # 五尺上下一间，望柱尽量落在半格的整数倍上
    o = np.array(fr.pt(x0 + .5, y, z0 + .5), float)
    u, v = np.array(fr.pt(x0 + .5 + dx, y, z0 + .5 + dz), float) - o, np.array((0., 1, 0))
    side, L, key = np.cross(u, v), n / m, tuple(int(q) for q in o)
    r = rand("石栏杆", key)
    worst, lean = int(r.integers(m)), int(r.integers(m + 1))
    out = 1 if w.is_air(*(math.floor(q) for q in o + u * n / 2 + side * .9 - v * .5)) else -1                # 哪一边是台外，低一级
    stood, rough = w.__dict__.setdefault("stood", set()), []                 # 哪些地方已经立了望柱：两段栏杆在转角共用一根
    for i in range(m):
        stone_bay(w, o + u * L * i, u, v, L, rough, (*key, i), cracked=out * (m > 2 and i == worst))
    for i in range(m + 1):
        at = tuple(np.round(o + u * L * i, 2))
        if at in stood:
            continue
        stood.add(at)
        up = v + side * .052 * (1 if r.random() < .5 else -1) if m > 2 and i == lean else v
        n0, post = len(w.displays), partial(stone_post, o=o + u * L * i, u=u, v=up / np.linalg.norm(up), seed=(*key, i, "柱"), bud=not (m > 2 and i == (worst + 2) % (m + 1)))
        post(w)
        rough.append((w.displays[n0:], 9, partial(post, far=1), None))
        if r.random() < .55:                                                 # 柱脚、地栿上的苔
            for _ in range(2):
                s, f, d = min(max(L * i + r.uniform(-.28, .28), .1), n - .1), 1 if r.random() < .5 else -1, r.uniform(.10, .22)            # 不过两头的望柱：再出去就是一块绿砖搁在台上
                c = o + u * s + side * f * .125 + v * .02
                F.bar(w, c - u * d / 2, c + u * d / 2, r.uniform(.03, .07), .05, "moss_block", anchor=c + side * f * .3 + (0, .5, 0))
    w.later.append(partial(_thin_out, w, rough))


NECK = ((.29, .52), (.53, .74), (.64, 1.07))       # 鹅颈：(离柱心, 离地)——先往外弯，再立起来


def seat(fr, line, lo, hi, d, y, wood=RED, back=True, ends=(0, 0)):
    """鹅颈椅（美人靠、吴王靠）：坐板搁在柱间，底下一排疏棂；靠背是一根根弯成鹅颈的细棂，通长的扶手从柱子外侧绕过去。

    line 是柱子那一排的格坐标，lo..hi 是起止格（两头的柱子可以算在内）。ends 某头填 1，那头转角的另一面也有靠背，扶手在角上对缝
    """
    P, w = _along(fr, line, d, y), fr.w
    cell = lambda i: (line, y, i) if SIDES[d][0] else (i, y, line)
    free = [i for i in range(lo, hi + 1) if fr.is_air(*cell(i))]
    lay = np.array(P(1, 0, 0)) - np.array(P(0, 0, 0))
    for p, q in spans(free):
        a = p - (.37 if not fr.is_air(*cell(p - 1)) else 0)
        b = q + 1 + (.37 if not fr.is_air(*cell(q + 1)) else 0)
        _fence(fr, line, p, q, d, y)
        at = P((p + q + 1) / 2, 0, 1.5)
        F.bar(w, P(a, .03, .465), P(b, .03, .465), .07, .52, wood.bar, anchor=at)
        F.bar(w, P(a, -.13, .09), P(b, -.13, .09), .05, .05, wood.bar, anchor=at)
        n = max(2, round((b - a) * 4))
        for i in range(n + 1):
            x = a + .03 + (b - a - .06) * i / n
            F.bar(w, P(x, -.13, .02), P(x, -.13, .43), .045, .045, wood.bar, up=lay, anchor=at)
    if not back:
        return
    a = lo + (.5 - .14 if lo not in free else 0)
    b = hi + 1 - (.5 - .14 if hi not in free else 0)
    at = P((lo + hi + 1) / 2, 1.0, 1.5)
    for (o, h), t in ((NECK[0], .06), (NECK[2], .085)):
        e0, e1 = (lo + .5 - o if ends[0] else a), (hi + .5 + o if ends[1] else b)
        F.bar(w, P(e0, o, h), P(e1, o, h), t, t, wood.bar, anchor=at)
    n = max(2, round((b - a) * 5))
    xs = [a + .04 + (b - a - .08) * i / n for i in range(n + 1)]
    for x in xs:
        for (o0, h0), (o1, h1) in zip(NECK, NECK[1:]):
            F.bar(w, P(x, o0, h0), P(x, o1, h1), .045, .045, wood.bar, up=lay, anchor=at, ext=.012)
    for k, on in enumerate(ends):                          # 转角上斜出去的一根
        if on:
            c, g = (lo + .5, -1) if k == 0 else (hi + .5, 1)
            for (o0, h0), (o1, h1) in zip(NECK, NECK[1:]):
                F.bar(w, P(c + g * o0, o0, h0), P(c + g * o1, o1, h1), .05, .05, wood.bar, anchor=at, ext=.012)


def bench(fr, kx, kz, y, wood=PLAIN, gaps=(), back=True, sides=("south", "north", "east", "west")):
    """一圈鹅颈椅，gaps 是不设座的格子"""
    for d in sides:
        ew = bool(SIDES[d][0])
        line = {"south": kz, "north": -kz, "east": kx, "west": -kx}[d]
        lim = kz if ew else kx
        for lo, hi in spans(i for i in range(-lim, lim + 1) if ((line, i) if ew else (i, line)) not in gaps):
            turn = [False, False]
            for k, (e, inward) in enumerate(((lo, 1), (hi, -1))):
                if abs(e) != lim or (e > 0) == (inward > 0):
                    continue
                other = ("south" if e > 0 else "north") if ew else ("east" if e > 0 else "west")
                nxt = (line - (1 if line > 0 else -1), e) if ew else (e, line - (1 if line > 0 else -1))
                turn[k] = other in sides and nxt not in gaps
            seat(fr, line, lo, hi, d, y, wood, back, tuple(int(t) for t in turn))


def sill(fr, line, lo, hi, d, y, wood=PLAIN, base="smooth_quartz"):
    """半墙坐槛：柱间窄窄一道矮墙，上面压一块木板。挨着柱子的一头抵到柱身，断在过道口的一头齐格子边"""
    P, w, post = _along(fr, line, d, y), fr.w, _held(fr, line, lo, hi, d, y)
    a, b = lo - .37 * post[0], hi + 1 + .37 * post[1]
    _fence(fr, line, lo, hi, d, y)
    at = P((lo + hi + 1) / 2, 0, 1.5)
    F.bar(w, P(a, 0, .205), P(b, 0, .205), .41, .30, base, anchor=at)
    F.bar(w, P(a, 0, .445), P(b, 0, .445), .07, .48, wood.bar, anchor=at)


def leaf(fr, o, u, v, W, H, kind, foot=0., wood=PLAIN, anchor=None, seed=0, paper=None):
    """一扇格扇，可以立着、开着、撑着、倒着。o 是下角（局部连续坐标），u 是宽的方向，v 是高的方向，都是单位向量。

    foot > 0 是长窗，foot 是裙板的上沿：下面裙板，隔一道绦环板，上面格心；够高的上下各再添一道夹堂。
    foot = 0 是半窗、横披，只有格心。paper 给格心背后糊纸或纱。棂与边框同一种深木料
    """
    o, u, v, zero = np.array(o, float), np.array(u, float), np.array(v, float), np.array(fr.pt(0, 0, 0))
    Q = lambda a, b: fr.pt(*(o + u * a + v * b))
    U, V = np.array(fr.pt(*u)) - zero, np.array(fr.pt(*v)) - zero
    at = fr.pt(*anchor) if anchor is not None else Q(W / 2, H / 2)
    s = .06                                                                  # 边梃、抹头的看面

    def put(a0, b0, a1, b1, t, d, state=wood.bar):
        F.bar(fr.w, Q(a0, b0), Q(a1, b1), t, d, state, up=V if abs(a1 - a0) > abs(b1 - b0) else U, anchor=at)

    def rail(b):
        put(s, b, W - s, b, s, .066)

    def panel(b0, b1, raised):                                               # 一块夹堂或裙板，当中起一层
        put(s, (b0 + b1) / 2, W - s, (b0 + b1) / 2, b1 - b0 + .004, .028)
        m = min(.10, W * .14)
        if W > 4 * m:
            put(s + m, (b0 + b1) / 2, W - s - m, (b0 + b1) / 2, b1 - b0 - 2 * raised, .046)
    for a in (s / 2, W - s / 2):
        put(a, 0, a, H, s, .07)
    for b in (s / 2, H - s / 2):
        rail(b)
    b0, b1 = s, H - s
    if foot:
        c = s
        if foot > 1.1:                                                       # 下夹堂
            panel(s, s + .18, .055)
            rail(s * 1.5 + .18)
            c = s * 2 + .18
        panel(c, foot - s, .13)
        rail(foot - s / 2)
        panel(foot, min(foot + .20, b1), .055)                               # 中夹堂
        b0 = foot + .20 + s
        if b1 - b0 < .1:                                                     # 只有裙板的一截，上头没有格心
            return
        rail(foot + .20 + s / 2)
        if b1 - b0 > 1.7:                                                    # 上夹堂
            panel(b1 - .20, b1, .055)
            rail(b1 - .20 - s / 2)
            b1 -= .20 + s
    w1, h1 = W - 2 * s, b1 - b0
    if paper:
        put(s, (b0 + b1) / 2, W - s, (b0 + b1) / 2, h1, .008, paper)
    for i, (x0, y0, x1, y1, *k) in enumerate(F.LATTICE[kind](w1, h1, seed)):
        k = k[0] if k else 1.
        put(s + x0, b0 + y0, s + x1, b0 + y1, .028 * k, (.040 + .002 * (i % 4)) * (.7 + .3 * k))


def _jamb(fr, x, z, foot, tall, along, at, wood):
    """抱框：圆柱比一格瘦，窗扇的边到柱身还空着三成格，立一块板接上，不漏天光。旁边那一格不是柱子就不用"""
    if S.name_of(fr.get(x, int(foot[1]), z)) in (wood.post, S.name_of(CORE)):
        F.bar(fr.w, fr.pt(*foot), fr.pt(foot[0], foot[1] + tall, foot[2]), .31, .11, wood.bar, up=along, anchor=at)


def long_window(fr, cells, y1, y2, side, kind, wood=PLAIN, sill=0, paper=None, seed=0, jamb=True):
    """一排窗：连着的几格合成一间，每扇七十来厘米，三米一间就是四扇；单单一格的两边补一条余塞板；挨着柱子的一头补抱框（jamb）。

    长窗落地；sill > 0 时下面砌半墙，上面是半窗；高过一人半的，上头隔一道中槛另装横披。只有一格高的就是横披。
    细件没有碰撞，窗洞里放隐形屏障
    """
    ew, H = bool(SIDES[side][0]), y2 - y1 + 1 - sill
    for x, z in cells:
        for y in range(y1, y2 + 1):
            fr.set(x, y, z, "smooth_quartz" if y < y1 + sill else "barrier")
    rows, top = {}, H > 4.2
    for x, z in sorted(cells):
        rows.setdefault(x if ew else z, []).append(z if ew else x)
    for line, at in rows.items():
        P = lambda a, y, line=line: (line + .5, y, a) if ew else (a, y, line + .5)
        u, base = (0, 0, 1) if ew else (1, 0, 0), y1 + sill
        for lo, hi in spans(at):
            a, L = float(lo), hi - lo + 1.
            for e, q, k in ((lo - 1, a - .145, a + .3), (hi + 1, a + L + .145, a + L - .3)) if jamb else ():
                fr.w.later.append(partial(_jamb, fr, *((line, e) if ew else (e, line)), P(q, base), H, up_of(fr, u), fr.pt(*P(k, base + H / 2)), wood))
            if lo == hi:                                                     # 余塞板
                along, mid = up_of(fr, u), fr.pt(*P(a + .5, base + H / 2))
                for c in (a + .06, a + .94):
                    F.bar(fr.w, fr.pt(*P(c, base)), fr.pt(*P(c, base + H)), .12, .10, wood.bar, up=along, anchor=mid)
                a, L = a + .12, .76
            n, m = max(1, round(L / (.75 if H > 1.2 else 1.25))), max(1, round(L / 1.25))        # 横披比格扇宽，一间少一扇
            if top:                                                          # 中槛与横披
                F.bar(fr.w, fr.pt(*P(a, base + H - 1.03)), fr.pt(*P(a + L, base + H - 1.03)), .10, .11, wood.bar, anchor=fr.pt(*P(a + L / 2, base + H - 1)))
            for i in range(n):
                k = seed + line * 7 + lo + 31 * i
                leaf(fr, P(a + L * i / n, base), u, (0, 1, 0), L / n, H - 1.08 if top else H, kind, 1.14 if H > 3 else 0, wood, seed=k, paper=paper)
            for i in range(m if top else 0):
                leaf(fr, P(a + L * i / m, base + H - .98), u, (0, 1, 0), L / m, .98, kind, 0, wood, seed=seed + line * 7 + lo + 31 * i + 5, paper=paper)


INK, GREEN, GOLD = "black_concrete", "oxidized_copper", "raw_gold_block"      # 墨、石绿、泥金
BOARDS = {"金字": ("black_terracotta", "dark_oak_planks", GOLD), "素木": ("stripped_dark_oak_wood[axis=x]", "stripped_spruce_wood[axis=x]", GREEN),
          "粉地": ("white_concrete_powder", "stripped_dark_oak_wood[axis=x]", INK), "朱边": ("stripped_dark_oak_wood[axis=x]", "mangrove_planks", GOLD),
          "砖额": ("smooth_quartz", "polished_andesite", INK)}


def _board(fr, text, c, wd, ht, lean, style, scale, vertical):
    """一块牌子：底板、边框、字（行楷，凸刻）。c 是底边中点，牌面朝 +z；lean 是上缘往外倾几度"""
    back, rim, ink = BOARDS[style]
    t = math.radians(lean)
    up, out = np.array((0, math.cos(t), math.sin(t))), np.array((0, -math.sin(t), math.cos(t)))
    Q = lambda a, h, o: tuple(np.array(c, float) + (a, 0, 0) + up * h + out * o)
    at, look = fr.pt(*Q(0, ht / 2, .35)), up_of(fr, up)
    F.bar(fr.w, fr.pt(*Q(-wd / 2, ht / 2, .02)), fr.pt(*Q(wd / 2, ht / 2, .02)), ht - .01, .04, back, up=look, anchor=at)
    for h in (.03, ht - .03):
        F.bar(fr.w, fr.pt(*Q(-wd / 2 - .03, h, .035)), fr.pt(*Q(wd / 2 + .03, h, .035)), .06, .08, rim, up=look, anchor=at)
    for a in (-wd / 2, wd / 2):
        F.bar(fr.w, fr.pt(*Q(a, .06, .035)), fr.pt(*Q(a, ht - .06, .035)), .08, .06, rim, up=up_of(fr, out), anchor=at)
    n, size = (len(text) - 1) / 2, (.225 if vertical else .24) * scale
    first, step = (Q(0, ht / 2 + n * .25 * scale, .046), -.25 * scale * look) if vertical else (Q(n * size, ht / 2, .046), -size * up_of(fr, (1, 0, 0)))
    letters.write(fr.w, text, fr.pt(*first), step, up_of(fr, (1, 0, 0)), look, size, ink, anchor=at)


def up_of(fr, v):
    """局部方向 → 世界方向"""
    return np.array(fr.pt(*v)) - np.array(fr.pt(0, 0, 0))


def plaque(fr, text, x, y, z, scale=2.2, style="素木", lean=11):
    """匾额：(x, y, z) 是底边中点的连续坐标，匾面朝 +z（正面）、上缘往外倾。明代横匾自右向左读，头一个字在右端"""
    _board(fr, text, (x, y, z), .24 * scale * len(text) + .3, .25 * scale + .26, lean, style, scale, False)


def couplet(fr, right, left, x, z, y, scale=1.15, style="素木", mid=.5):
    """抱柱联：挂在明间两根檐柱的外皮上，竖排，右为上联。x 是柱心离中线 mid 多远。底色只用素木或黑漆：白底墨字竖挂在柱上像挽联"""
    n0 = len(fr.w.displays)
    for text, s in ((right, 1), (left, -1)):
        _board(fr, text, (mid + s * x, y, z), .225 * scale + .1, .25 * scale * len(text) + .22, 0, style, scale, True)
    for d in fr.w.displays[n0:]:                                             # 一副两块同一个号：不能一边是字、一边剩几笔（kit/letters.py）
        if "one" in d:
            d["one"] = (n0 + 1) * (1 if d["one"] > 0 else -1)

