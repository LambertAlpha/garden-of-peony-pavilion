"""廊：沿折线走的有顶步道。空廊、画廊、水廊、爬山廊、廊桥是同一个构件，只是宽窄、地面高低和两侧做法不同。

    corridor(w, [(58, 80), (58, 70), (64, 70)], y=-60 - 1)
    corridor(w, [(43, 25, 0), (50, 25, 0), (50, 14, 6), (56, 14, 6)], y=-61)     # 第三个数是抬高（半格），爬山廊

折线只走东西、南北；要「曲廊」的味道就多拐几个小弯，不走斜线。
half=1 是园中常见的窄廊：总宽 3，两边各一列细柱；half=2 是画廊：总宽 5，走道 3 格，有额枋、挂落。
屋面全用半砖叠出缓坡，檐口薄；爬山廊一间升一格，屋面随之叠落。枋、椽、望砖、瓦垄是细件，等全园盖完再铺（见 _dress）。
"""


import math
from functools import partial
from itertools import pairwise

import numpy as np

from core import states as S
from core.rand import rng as rand
from core.world import Frame
from kit import fine as F
from kit import shan
from kit import timber as T
from kit import wall as W
from kit.things import lamp4

TILE = "deepslate_tile_slab"
# 廊脊：立瓦筑的脊身、一道线、一垄盖头瓦。(离两坡瓦面的交点多高, 厚, 宽, 料)
SPINE = (.11, .26, .46, "polished_basalt[axis=y]"), (.27, .06, .60, "gray_concrete_powder"), (.355, .11, .28, "gray_concrete_powder")


def _sgn(v):
    return (v > 0) - (v < 0)


def trace(pts, half=1):
    """折线 → 逐格中心线 [(x, z, 地面抬高（半格）, 屋面抬高（格）, 是否必须立柱)]"""
    P = [(p[0], p[1], p[2] if len(p) > 2 else 0) for p in pts]
    out = [(P[0][0], P[0][1], P[0][2], (P[0][2] + 1) // 2, True)]
    for a, b in zip(P, P[1:]):
        dx, dz = _sgn(b[0] - a[0]), _sgn(b[1] - a[1])
        if dx and dz:
            raise ValueError(f"廊子不走斜线：{a[:2]} → {b[:2]}")
        n, up = abs(b[0] - a[0]) + abs(b[1] - a[1]), b[2] - a[2]
        s, bays = _sgn(up), abs(up) // 2
        lead = (n - 3 * bays) // 2
        for i in range(1, n + 1):
            x, z = a[0] + dx * i, a[1] + dz * i
            if up and up % 2 == 0 and lead >= half:         # 叠落：三格一间，一间升一格
                j = i - lead - 1
                if j < 0:
                    h, r, joint = a[2], a[2] // 2, False
                elif j >= 3 * bays:
                    h, r, joint = b[2], b[2] // 2, j == 3 * bays and s > 0
                else:
                    k, q = divmod(j, 3)
                    h = a[2] + s * (2 * k + q)
                    r = a[2] // 2 + (k + 1 if s > 0 else -k)
                    joint = q == (0 if s > 0 else 2)
            else:                                           # 坡太急或只抬半格：均匀起步
                t = min(max((i - half) / max(n - 2 * half, 1), 0), 1)
                h = round(a[2] + up * t)
                r, joint = (h + 1) // 2, False
            out.append((x, z, h, r, joint))
    return out


def ribbon(line, r):
    """中心线加宽 r 格 → {(x,z): 中心线上最近一格的序号}；两端切平，不越过端点"""
    cells = {(c[0] + i, c[1] + k) for c in line for i in range(-r, r + 1) for k in range(-r, r + 1)}
    for a, b in ((line[0], line[1]), (line[-1], line[-2])):
        dx, dz = a[0] - b[0], a[1] - b[1]
        for d in range(1, r + 1):
            for i in range(-r, r + 1):
                cells.discard((a[0] + dx * d + (i if dz else 0), a[1] + dz * d + (i if dx else 0)))
    L = np.array([c[:2] for c in line])
    return {c: int(np.argmin((L[:, 0] - c[0]) ** 2 + (L[:, 1] - c[1]) ** 2)) for c in cells}


def direction(line, i):
    """中心线第 i 格的走向"""
    a, b = line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)]
    dx, dz = b[0] - a[0], b[1] - a[1]
    return (_sgn(dx), 0) if abs(dx) >= abs(dz) else (0, _sgn(dz))


def _turn(line, i):
    a, b, c = line[i - 1], line[i], line[i + 1]
    return (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1])


class Corridor:
    """廊的几何：先算清楚哪格是走道、哪格是柱、哪格是檐，再往世界里写"""

    def __init__(self, pts, half=1, gaps=()):
        self.half, self.gaps = half, set(gaps)
        self.line = trace(pts, half)
        self.floor = ribbon(self.line, half)
        self.lane = set(ribbon(self.line, half - 1))
        self.roof = ribbon(self.line, half + 1)
        self.over = self._over()
        self.edge = {c for c in self.floor if c not in self.lane}
        if lost := self.gaps - self.edge:
            raise ValueError(f"廊口不在廊沿上：{sorted(lost)}")
        self.post = self._posts()
        self.sides = self._sides()

    def _over(self):
        """叠落的地方紧挨着折角时，高的那一间的檐角伸到了低的那一段上头，同一格里上下两层瓦：{(x, z): (高的那一间在中心线上的序号, 离檐口几格, 朝哪边落水)}"""
        L, r, out = self.line, self.half + 1, {}
        for i, (x, z, _, up, _) in enumerate(L):
            if any(L[j][3] < up for j in (i - 1, i + 1) if 0 <= j < len(L)):
                dx, dz = direction(L, i)
                for k in range(-r, r + 1):
                    c = x + dz * k, z + dx * k
                    if L[self.roof[c]][3] < up:
                        out[c] = i, r - abs(k), (dz * _sgn(k), dx * _sgn(k))
        return out

    def _posts(self):
        L, h, out = self.line, self.half, {}
        bay = 3 if h == 1 else 4                                 # 窄廊三格一间，画廊四格
        corner = [i for i in range(1, len(L) - 1) if _turn(L, i)]
        keys = [0, *corner, len(L) - 1]
        for a, b in zip(keys, keys[1:]):
            a2, b2 = a + (h if a in corner else 0), b - (h if b in corner else 0)
            marks = {a2, b2} | {i for i in range(a2, b2 + 1) if L[i][4]}
            for s, e in zip(sorted(marks), sorted(marks)[1:]):
                k = max(1, round((e - s) / bay))
                marks |= {s + round((e - s) * j / k) for j in range(k)}
            dx, dz = _sgn(L[b][0] - L[a][0]), _sgn(L[b][1] - L[a][1])
            for i in marks:
                for s in (-h, h):
                    out[(L[i][0] + dz * s, L[i][1] + dx * s)] = i
        for i in corner:
            for s in (-h, h):
                for t in (-h, h):
                    c = (L[i][0] + s, L[i][1] + t)
                    if sum((c[0] + dx, c[1] + dz) not in self.floor for dx, dz in S.DIRS.values()) >= 2:
                        out[c] = i
        out = {c: i for c, i in out.items() if c in self.edge and c not in self.gaps}
        # 紧挨着叠落柱的就不再立：两柱相贴，栅栏会连成梯子
        return {c: i for c, i in out.items() if L[i][4] or not any(L[out[q]][4] for dx, dz in S.DIRS.values() if (q := (c[0] + dx, c[1] + dz)) in out)}

    def _sides(self):
        """左右两条边：[(x, z, 序号, 朝外方向)]，沿行进方向排好"""
        out = ([], [])
        for c in self.edge:
            i = self.floor[c]
            dx, dz = direction(self.line, i)
            cross = dx * (c[1] - self.line[i][1]) - dz * (c[0] - self.line[i][0])
            face = [d for d, (ax, az) in S.DIRS.items() if (c[0] + ax, c[1] + az) not in self.floor]
            along = dx * (c[0] - self.line[i][0]) + dz * (c[1] - self.line[i][1])
            side = min(face, key=lambda d: abs(S.DIRS[d][0] * dx + S.DIRS[d][1] * dz), default=None)      # 端头的格子两面朝外，要的是廊侧那一面
            out[1 if cross > 0 else 0].append((i, along, c, side))
        return [[(c[0], c[1], i, f) for i, _, c, f in sorted(s)] for s in out]

    def spans(self, side):
        """一侧的柱间：[([格子...], 朝外方向)]，只含两柱之间的直段"""
        cur, out = [], []
        for x, z, i, f in self.sides[side] + [(None, None, None, None)]:
            if x is None or (x, z) in self.post or (cur and (abs(x - cur[-1][0]) + abs(z - cur[-1][1]) != 1)):
                if cur:
                    out.append((cur, next((c[3] for c in cur if c[3]), None)))
                cur = []
            if x is not None and (x, z) not in self.post:
                cur.append((x, z, i, f))
        return out

    def depth(self):
        """每格到檐口的格数；两端不算檐口，所以端头是山面"""
        r, ghost = self.half + 1, set(self.roof)
        for a, b in ((self.line[0], self.line[1]), (self.line[-1], self.line[-2])):
            dx, dz = a[0] - b[0], a[1] - b[1]
            for d in range(1, r + 3):
                for i in range(-r, r + 1):
                    ghost.add((a[0] + dx * d + (i if dz else 0), a[1] + dz * d + (i if dx else 0)))
        out = {}
        for x, z in self.roof:
            d = 0
            while d < r and all((x + i, z + k) in ghost for i in range(-d - 1, d + 2) for k in range(-d - 1, d + 2)):
                d += 1
            out[(x, z)] = d
        self.ghost = ghost
        return out


def corridor(w, pts, y, half=1, sides=("seat", "rail"), gaps=(), water=None, wood=T.RED, painted=0., lanterns=(), lit=True, roof_gap=(), seed=0):
    """铺一条廊；y 是地面那一层方块。返回 Corridor。

    sides   左右两侧柱间：seat 坐槛 / rail 朱栏 / open 敞开（沿行进方向分左右）
    gaps    不设栏、不立柱的格子（接门、接路）
    water   给定水底 y 时，柱下立石墩到底，廊面架在水上：廊沿只有半格厚，外头包通长的石梁（_beams），梁下是空的
    painted 残彩的多少（「畫廊金粉半零星」），0 为素梁
    """
    C = Corridor(pts, half, gaps)
    C.skip = set(roof_gap)
    if lost := C.skip - set(C.roof):
        raise ValueError(f"檐口空出来的几格不在屋面上：{sorted(lost)}")
    L, H = C.line, 3 if half == 1 else 4                     # H：檐口所在层
    r = rand("廊", seed, L[0][:2])
    fr = Frame(w, 0, 0, 0)
    wet = {(x, z) for x, z in C.floor if water is not None and w.name(x, y - 1, z) == "water"}
    # 地面
    for (x, z), i in C.floor.items():
        dx, dz = direction(L, i)
        h = L[i][2]
        top = y + (h + 1) // 2
        for yy in range(top, top + H + 1):                   # 廊身范围内的土挖掉
            if w.name(x, yy, z) not in ("air",) and w.kind[w.own[w.at_idx(x, yy, z)]] != "建筑":
                w.set(x, yy, z, "air")
        if (x, z) not in C.lane:
            w.set(x, top, z, "andesite" + "_slab[type=top]" * ((x, z) in wet))
        elif h % 2:
            w.set(x, top, z, "polished_andesite_slab[type=bottom]")
            w.set(x, top - 1, z, "stone_bricks")
        else:
            w.set(x, top, z, f"polished_basalt[axis={'x' if dx else 'z'}]")
        if water is None:
            _found(w, x, top - 1, z)
        if (x, z) in C.lane:
            w.keep_clear(x, top + 1, z, x, top + 3, z)
    for (x, z), i in C.post.items() if water is not None else ():
        for yy in range(water, y + (L[i][2] + 1) // 2):
            w.set(x, yy, z, "stone_bricks" if (x, z) not in wet else "andesite_wall[waterlogged=true]" if yy < y else "andesite_wall")
    # 柱
    for (x, z), i in C.post.items():
        for yy in range(y + (L[i][2] + 1) // 2 + 1, y + L[i][3] + 4):
            w.set(x, yy, z, wood.post)
    # 柱间
    for s, kind in enumerate(sides):
        for cells, out in C.spans(s):
            _span(w, fr, C, cells, out, kind, y, H, wood, painted, r)
    for (x, z), i in C.post.items() if half > 1 else ():     # 柱头
        if w.is_air(x, y + L[i][3] + H, z):
            w.set(x, y + L[i][3] + H, z, T.HOLLOW)
    for side in C.sides:
        for top in {y + L[i][3] + 3 for i in C.post.values()}:                     # 同高的柱一起包
            at = [c[:2] for c in side if c[:2] in C.post and y + L[C.post[c[:2]]][3] + 3 == top]
            for low in {y + (L[C.post[c]][2] + 1) // 2 + 1 for c in at}:
                w.later.append(partial(T._dress_posts, fr, [c for c in at if y + (L[C.post[c]][2] + 1) // 2 + 1 == low], low, top, wood, True, .30))
    for i in sorted(set(C.post.values())):
        dx, dz = direction(L, i)
        if 0 < i < len(L) - 1 and _turn(L, i):
            continue
        for k in range(-half + 1, half):
            c = (L[i][0] + dz * k, L[i][1] + dx * k)
            w.set(c[0], y + L[i][3] + H, c[1], T.HOLLOW)
    _roof(w, C, y, H, C.skip, wood)
    w.later.append(partial(_kerb, fr, C, y))
    w.later.append(partial(_beams, w, C, y, wet))
    w.later.append(partial(_steps, w, C, y))
    for i in lanterns:
        marks = sorted({*C.post.values(), len(L) - 1})                       # 末一间可以搭在别处的柱上
        j = min(marks, key=lambda q: abs(q - i))
        if half > 1:
            lamp4(Frame(w, L[j][0], 0, L[j][1], "south"), 0, y + L[j][3] + H - 1, 0, lit=lit)
        else:
            _lamp(w, L, max(q for q in marks if q <= i), min(q for q in marks if q > i), y + H, lit)
    return C


def _lamp(w, L, i, j, y, lit):
    """窄廊的灯：柱位上有一根横梁，挂在那里正好打脸；挪到两柱正中，从脊桁上直接垂下来，坠子底离地两米出头"""
    x, z, up = (L[i][0] + L[j][0]) / 2, (L[i][1] + L[j][1]) / 2, L[i][3]
    lamp4(F._World(w), x, y + up, z, glow=False, lit=lit)
    at = (int(x + .5), y + up, int(z + .5))
    if w.is_air(*at):
        w.set(*at, f"light[level={13 if lit else 3}]")


def _span(w, fr, C, cells, out, kind, y, H, wood, painted, r):
    """两柱之间的一间：枋、挂落、坐槛或栏杆。中间开了过道口的，口子两边剩下几格照样有栏有槛，做到口子边上为止"""
    if out is None:
        return
    L, k, i0 = C.line, int(out in ("east", "west")), cells[0][2]
    line, feet = cells[0][1 - k], {}                                         # feet：栏脚多高 → 哪几格；叠落廊一间一个高度
    for x, z, i, _ in cells:
        w.set(x, y + L[i][3] + H, z, T.HOLLOW)
        if (x, z) not in C.gaps:
            feet.setdefault(y + (L[i][2] + 1) // 2 + 1, []).append((x, z)[k])
    rail = {"seat": T.sill, "rail": partial(T.balustrade, wood=wood)}.get(kind)
    for foot, at in feet.items() if rail else ():
        for a, b in T.spans(at):
            rail(fr, line, a, b, out, foot)
    s0, s1 = min(c[k] for c in cells) - .5, max(c[k] for c in cells) + 1.5                      # 两柱的中心
    end = lambda s: (line + .5, s) if k else (s, line + .5)
    T._eave(fr, line, s0, s1, out, y + L[i0][3] + H, wood, low=H == 3)
    if len(cells) > 1:
        F.frieze(w, end(s0 + .15), end(s1 - .15), y + L[i0][3] + H + (.03 if H == 4 else .56), .62 if H == 4 else .46)
    if H == 4 and painted:
        for face in (1, -1):
            F.painted(w, end(s0), end(s1), y + L[i0][3] + H, S.DIRS[out], face, r, painted)


def _kerb(fr, C, y):
    """廊沿的阶沿石；有墙的那一侧不压"""
    lines = {}
    for x, z, i, f in (c for side in C.sides for c in side):
        h = y + (C.line[i][2] + 1) // 2
        if f and not S.is_full(fr.get(x, h + 1, z)):
            ew = bool(S.DIRS[f][0])
            lines.setdefault((f, x if ew else z, h), []).append(z if ew else x)
    for (f, line, h), at in sorted(lines.items()):
        for a, b in T.spans(at):
            T.curb(fr, line, f, h, a, b + 1)


def _beams(w, C, y, wet):
    """架在水上的廊沿：外头包一道通长的石梁，接缝落在柱位上，挑出来的阶沿石压在它上头，梁下是空的。廊面抬一格的坎，两皮条石砌到底。柱底下是条石墩"""
    r, lines, top = rand("廊下石梁", C.line[0][:2]), {}, lambda i: y + (C.line[i][2] + 1) // 2
    for x, z, i, f in (c for side in C.sides for c in side):
        if f and (x, z) in wet:
            lines.setdefault((f, x if S.DIRS[f][0] else z, top(i), ((.46, .40),)), []).append(z if S.DIRS[f][0] else x)
            for d, (dx, dz) in S.DIRS.items():
                n = x + dx, z + dz
                if n in C.floor and n not in C.lane and top(C.floor[n]) < top(i):
                    lines.setdefault((d, x if dx else z, top(i), ((0, .50), (.50, .492))), []).append(z if dx else x)
            if (x, z) in C.post:
                W.pier(w, x + .5, z + .5, y - 1.3, top(i) + .46, r, S.DIRS[f])
    for (f, line, h, rows), at in sorted(lines.items()):
        dx, dz = S.DIRS[f]
        face, go = line + .5 + .5 * (dx + dz), dx + dz
        P = (lambda u, v, o, face=face, go=go: (face + go * o, v, u)) if dx else (lambda u, v, o, face=face, go=go: (u, v, face + go * o))
        for a, b in T.spans(at):
            joint = [s + .5 for s in range(a, b + 1) if ((line, s) if dx else (s, line)) in C.post and a < s < b]
            for u, v in pairwise([a - .02, *joint, b + 1.02]):
                for low, tall in rows:
                    W.course(w, P, u, v, h + low, tall, 1, r, long=(9, 9))


def _steps(w, C, y):
    """爬坡处的踏步。方块半格一级，太陡，露出来的侧面又是铺地料的横头：每级当中加半级，踏面压一条石板，挑出一线。多的那半级没有碰撞，走上去脚陷进去一点"""
    L, wide = C.line, 2 * C.half - 1.01
    for i, (x, z, h, *_) in enumerate(L):
        near = [L[j] for j in (i - 1, i + 1) if 0 <= j < len(L)]
        if all(n[2] == h for n in near):
            continue
        hi = next((n for n in near if n[2] > h), None)
        lo = next((n for n in near if n[2] < h), None)
        q = hi or lo
        dx, dz = (q[0] - x, q[1] - z) if hi else (x - q[0], z - q[1])        # 往上走的方向
        ry, top = 90 if dx else 0, y + 1 + h / 2
        P = lambda s, v: (x + .5 + dx * s, top + v, z + .5 + dz * s)
        edge = -.53 if lo else -.5                                           # 前口挑出一线
        for s0, s1, v in ((edge, 0, 0), (-.03, .5, .25)) if hi else ((edge, .5, 0),):
            if v:
                F.box(F._World(w), "andesite", P((s0 + s1) / 2 + .015, v / 2), (wide - .02, v, s1 - s0 - .03), ry, anchor=P(0, 1))
            F.box(F._World(w), "smooth_stone", P((s0 + s1) / 2, v + .008), (wide, .05, s1 - s0), ry, anchor=P(0, 1))
        if lo:                                                               # 这一级的立面
            F.box(F._World(w), "andesite", P(-.507, -.13), (wide - .02, .25, .02), ry, anchor=P(-.6, .6))


def _found(w, x, y, z):
    """地基：从地面填到土里，廊子不悬空"""
    for yy in range(y, y - 9, -1):
        n = w.name(x, yy, z)
        if S.is_full(w.get(x, yy, z)) and n not in ("grass_block",):
            return
        w.set(x, yy, z, "stone_bricks" if n != "grass_block" else "dirt")


def _under(s):
    """椽子的上皮，从檐枋那一格的脚底算起；s 是离檐口多远。檐口一格放平，往里顺坡"""
    return .44 + .06 * s if s < 1 else s / 2


def _dress(w, C, D, y, wood, pitch=3):
    """廊顶的细件：上面盖瓦垄、滴水，檐口一道里口木，底下椽子、望砖、桁条，断头处封山板。y 是檐枋那一格"""
    L, h = C.line, C.half
    dark, log = "dark_oak_planks", T._log(wood)
    level = lambda c: L[C.roof[c]][3]
    tiled = lambda c: w.name(c[0], (2 * (y + level(c)) + 1 + D[c]) // 2, c[1]).startswith("deepslate_tile")
    under = _under                                                           # 椽子的上皮
    C.skip |= {c for c in D if D[c] == 0 and w.is_air(c[0], y + level(c), c[1])}      # 檐口底下要过人的几格没有盖瓦（留了头顶的净空），一样当作断口收头
    blind = C.skip | {c for c in D if D[c] == 0 and not tiled(c)}            # 檐口那一格叫别人占了（园门的垛头、房子的墙）：里面几格的瓦、椽、望砖照铺，从占着的地方往里起头

    def downhill(c):
        near = lambda dx, dz: D.get(q := (c[0] + dx, c[1] + dz), D[c] if q in C.ghost else -1)
        return [v for v in S.DIRS.values() if near(*v) < D[c] <= near(-v[0], -v[1])]
    strips = {}                                                              # (坡向, 哪一条檐口线, 高低, 铺几格, 斜脊朝哪边, 从第几格起) → 沿檐口的各格
    for c in D:
        for dx, dz in downhill(c) if c not in blind else ():
            if D[c] and (c[0] + dx, c[1] + dz) not in blind:                 # 檐口空出来的地方（接亭子、开天井），从里面一格起头
                continue
            n, extra, at = D[c], None, c
            while at in D and D[at] == n <= h and level(at) == level(c) and tiled(at):
                ways = downhill(at)
                if ways != [(dx, dz)]:                                       # 斜脊从这一格当中穿过
                    extra = next((v for v in ways if v != (dx, dz)), None) if (dx, dz) in ways else None
                    break
                n, at = n + 1, (at[0] - dx, at[1] - dz)
            if n > D[c] or extra:
                strips.setdefault((dx, dz, c[0] if dx else c[1], level(c), n, extra, D[c]), []).append(c[1] if dx else c[0])
    for c, (i, d, (dx, dz)) in C.over.items():
        if d == 0:
            strips.setdefault((dx, dz, c[0] if dx else c[1], L[i][3], h + 1, None, 0), []).append(c[1] if dx else c[0])
    for (dx, dz, line, up, n, extra, n0), cells in strips.items():
        Y = y + up
        P = lambda s, q, v: (line + (dx > 0) - dx * (s - n0), Y + v, q) if dx else (q, Y + v, line + (dz > 0) - dz * (s - n0))
        lay = lambda a, b, *k, dy=-.4, **kw: F.bar(w, a, b, *k, anchor=((a[0] + b[0]) / 2, (Y + dy) if dy < 0 else (a[1] + b[1]) / 2 + dy, (a[2] + b[2]) / 2), **kw)
        ends = lambda q: n + (((1 - q) if sum(extra) > 0 else q) if extra else 0)
        crest = .5 if not extra and n == h + 1 else 0                        # 坡面到脊边为止，底下的椽子要搭到脊桁
        for c in cells:
            for k in range(pitch):
                q = (k + .5) / pitch
                run, up_to = ends(q), ends(q) + (.27 if crest else 0)        # 瓦垄一直铺到脊身底下
                if run > n0 + .3:
                    tile = "cyan_terracotta" if (c * 7 + k * 5 + line * 3) % 9 < 2 else "gray_concrete_powder"
                    lay(P(n0 - .07, c + q, 1.03 + n0 / 2 - .035), P(up_to, c + q, 1.03 + up_to / 2), .10, .15, tile, dy=.6)
                    for a, b in ((n0 - .05, min(1, run)), (max(1, n0 - .05), run + crest)):
                        if b - a > .1:
                            lay(P(a, c + q, under(a) - .065), P(b, c + q, under(b - 1e-6) - .065), .07, .07, dark)
                o = P(n0 - .03, c + k / pitch, .93 + n0 / 2)
                F.box(F._World(w), "gray_concrete_powder", o, (.17, .17, .03), 90 if dx else 0, 0, 45, anchor=(o[0] + dx * .5, Y + .6, o[2] + dz * .5))
        for a, b in T.spans(cells):
            for c0 in range(a, b + 1, 9) if n0 == 0 else ():                 # 里口木：压在椽头上、封檐板后面，把瓦底下那一道黑缝填实
                lay(P(.045, c0, .51), P(.045, min(c0 + 9, b + 1), .51), .21, .11, dark)
            for c0 in range(a, b + 1, 4):
                c1 = min(c0 + 4, b + 1)
                lo, hi = (.61 if n0 == 0 else under(n0) - .12), .91 + n0 / 2           # 封檐板紧贴在滴水底下，窄窄一条；底下露出椽头
                lay(P(n0 - .027, c0, (lo + hi) / 2), P(n0 - .027, c1, (lo + hi) / 2), hi - lo, .05, dark)
                for s0, s1 in ((0, 1), (max(1, n0), n + bool(extra) + crest)):
                    if s1 > s0 >= n0 and n + bool(extra) + crest >= s1:
                        s = max(s0, .08)                                     # 望砖缩进椽头里面，檐口不露白边
                        o, e, i = (np.array(P(*v)) for v in ((s, c0, under(s) - .03), (s, c1, under(s) - .03), (s1, c0, under(s1 - 1e-6) - .03)))
                        F.affine(w, o, e - o, (0, .03, 0), i - o, "light_gray_concrete_powder", anchor=((e + i) / 2 * (1, 0, 1) + (0, Y - .4, 0)))
                if not extra and n == h + 1:                                 # 桁条：脊下一根，画廊坡当中再各一根
                    for s in ((h + 1.5,) if dx + dz > 0 else ()) + ((2.5,) if h > 1 else ()):
                        lay(P(s, c0, s / 2 - .20), P(s, c1, s / 2 - .20), .17, .17, log)
    for c in sorted(C.skip & set(D)):                                        # 檐口断开的两头，各封一块随坡的板
        for dx, dz in downhill(c) if D[c] == 0 else ():
            for k in (-1, 1):
                q = (c[0] + dz * k, c[1] + dx * k)
                if q in D and q not in C.skip and D[q] == 0 and tiled(q) and (dx, dz) in downhill(q):
                    o = np.array((c[0] + .5 + dx * .55 + dz * k * .49, y + level(c) + .27, c[1] + .5 + dz * .55 + dx * k * .49))
                    air = o + (-dx * .5 - dz * k * .3, .3, -dz * .5 - dx * k * .3)
                    F.affine(w, o, (-dx * 1.05, .40, -dz * 1.05), (0, .80, 0), (-dz * k * .05, 0, -dx * k * .05), dark, anchor=air)
    for i in range(1, len(L) - 1):
        if _turn(L, i):
            _elbow(w, C, y, i, dark, log)
    _spine(w, C, y)
    for i in sorted(set(C.post.values())):                                   # 每对柱上一根双步梁，画廊正中再立童柱
        if 0 < i < len(L) - 1 and _turn(L, i):
            continue
        dx, dz = direction(L, i)
        P = lambda s, v: (L[i][0] + .5 + dz * s, y + L[i][3] + v, L[i][1] + .5 + dx * s)
        F.bar(w, P(-h, .80), P(h, .80), .24, .17, log, anchor=P(.1, -.4))
        if h > 1:
            F.bar(w, P(0, .9), P(0, (h + 1.5) / 2 - .28), .13, .13, log, anchor=P(.1, -.4))
    for a, b in zip([*L, *L[::-1]], [*L[1:], None, *L[-2::-1]]):              # 叠落处，高的一间朝低的一间
        if b and a[3] > b[3]:
            _end(w, a, (b[0] - a[0], b[1] - a[1]), h, y + a[3], dark, wood, True)
    for a, b in ((L[0], L[1]), (L[-1], L[-2])):
        dx, dz = a[0] - b[0], a[1] - b[1]
        by = [w.get(a[0] + dx + dz * i, y + a[3] + k, a[1] + dz + dx * i) for i in range(-h, h + 1) for k in (0, 1)]
        if w.is_air(a[0], (2 * (y + a[3]) + 1 + D[a[:2]]) // 2, a[1]):
            continue
        if by.count("air") > 1.2 * (2 * h + 1):
            _end(w, a, (dx, dz), h, y + a[3], dark, wood)
        elif not any(map(S.is_full, by)):
            _butt(w, a, (dx, dz), h, y + a[3], dark, wood, h + 1.5 - ((a[0] + dz * (h + 1), a[1] + dx * (h + 1)) in C.skip))


def _elbow(w, C, y, i, dark, log):
    """折角。凹的那一面，两坡交在一条斜沟上；凸的那一面，交在一条斜脊上。

    直段是从檐口往里一条一条铺的，凹角里的瓦面没有檐口，轮不到，在这里从斜沟往脊上补齐：上面瓦垄和沟瓦，底下望砖、椽子、桁条和一根窝角梁
    """
    L, h = C.line, C.half
    x, z, _, up = L[i][:4]
    e, O, R = h + 1.5, np.array((x + .5, y + up, z + .5)), np.array((x, 0, z))                 # e：檐口离脊多远
    a, b = (np.array((L[j][0] - x, 0, L[j][1] - z)) for j in (i - 1, i + 1))                   # 两臂从折角往哪边去；凹角就在这两个方向当中
    under = _under
    brick = "light_gray_concrete_powder"

    def here(v):
        c = int(v[0]), int(v[2])
        return c in C.roof and c not in C.skip and L[C.roof[c]][3] == up

    def lay(p, q, *k, dy=-.4, **kw):
        F.bar(w, p, q, *k, anchor=((p[0] + q[0]) / 2, O[1] + dy if dy < 0 else (p[1] + q[1]) / 2 + dy, (p[2] + q[2]) / 2), **kw)

    def sheet(o, side, slope):
        F.affine(w, o, side - o, (0, .03, 0), slope - o, brick, anchor=((side[0] + slope[0]) / 2, O[1] - .4, (side[2] + slope[2]) / 2))

    for turn, (p, d) in enumerate(((a, b), (b, a))):                         # 顺着 p 走的那一臂，朝 d 落水的那一坡
        Q = lambda t, s, v, p=p, d=d: O + p * t + d * (e - s) + (0, v, 0)    # t 离折角多远，s 离檐口多远
        for j in range(h + 2):
            whole = all(here(R + p * j + d * k) for k in range(j + 1))       # 叠落紧挨着折角的，坡的上半截叫高的那一间占了，只剩檐口一格
            if not whole and not here(R + (p + d) * j):
                break
            for k in (-1, 0, 1):
                t = j + k / 3
                s0 = e - t
                if t <= .3:
                    continue
                tile = "cyan_terracotta" if (j * 5 + k * 7 + turn * 4) % 9 < 2 else "gray_concrete_powder"
                top = h + 1.27 if whole else 1
                if top - s0 > .3:
                    lay(Q(t, s0 + .15, 1.105 + s0 / 2), Q(t, top, 1.03 + top / 2), .10, .15, tile, dy=.6)
                for s, r in ((s0, 1), (max(1, s0), e if whole else 1)):
                    if r - s > .1:
                        lay(Q(t, s, under(s) - .065), Q(t, r, under(r - 1e-6) - .065), .07, .07, dark)
            if not whole:
                sheet(Q(j - .5, 0, .466), Q(j + .5, 0, .466), Q(j - .5, 1, .466))
                for u, v in ((Q(j - .5, 1.02, .73), Q(j + .5, 1.02, .73)), (Q(j + .5, .02, .73), Q(j + .5, 1.02, .73))):      # 朝高的那一间、朝上坡的那一头都露着瓦块的侧边，各封一条窄板
                    lay(u, v, .56, .04, dark)
                break
            for t0 in (j - .5, j) if j else (0,):                            # 望砖：下口照着斜沟斜切，上口伸进脊里
                t1 = t0 + .5
                lo, hi = e - t0, e - t1
                if hi >= 1:
                    sheet(Q(t0, lo, lo / 2 - .03), Q(t1, hi, hi / 2 - .03), Q(t0, lo + t1, (lo + t1) / 2 - .03))
                else:
                    sheet(Q(t0, 1, .47), Q(t1, 1, .47), Q(t0, e, e / 2 - .03))
        if j == h + 1 and whole:                                             # 檐口那一格是平的，剩一只三角：接着直段的，拿一张平行四边形伸到直段望砖背后；不接的，切成八条
            on = here(R + p * (h + 2) + d * (h + 1))
            for t0, t1 in ((e - 1, e),) if on else ((e - 1 + i / 8, e - 1 + (i + 1) / 8) for i in range(8)):
                lo, hi = e - t0, e - t1
                sheet(Q(t0, lo, .414 + .06 * lo), Q(t1, hi, .414 + .06 * hi), Q(t1, 1, .474) if on else Q(t0, lo + 1 - hi, .414 + .06 * (lo + 1 - hi)))
        off = .085 if turn else -.085                                        # 两臂的桁条在折角上相碰，后一根让前一根
        if sum(d) > 0:
            lay(Q(off, e, e / 2 - .20), Q(e, e, e / 2 - .20), .17, .17, log)
        if h > 1:                                                            # 画廊坡当中那根，凹面凸面都要转过来
            lay(Q(1 + off, e - 1, 1.05), Q(e, e - 1, 1.05), .17, .17, log)
            lay(Q(off - 1, e + 1, 1.05), Q(-.5, e + 1, 1.05), .17, .17, log)
    V = lambda s, v, sg=1: O + (a + b) * (e - s) * sg + (0, v, 0)
    for s, r in ((-.02, 1), (1, e)):                                         # 窝角梁，压住两坡望砖的接缝
        lay(V(s, under(max(s, 0)) - .10), V(r, under(r - 1e-6) - .10), .15, .12, dark)
    lay(V(.02, 1.035), V(e - .1, 1.035 + (e - .1) / 2), .04, .30, "deepslate_tiles", dy=.6)                   # 沟底瓦
    s = max([h + 2 - k for k in range(h + 2) if not here(R - (a + b) * k)], default=0)                        # 斜脊；檐角上空着的几格不铺
    if s < h + 1:
        lay(V(s - .04, 1.09 + s / 2, -1), V(e - .2, 1.09 + (e - .2) / 2, -1), .16, .22, "gray_concrete_powder", dy=.6)
        lay(V(s - .10, 1.20 + s / 2, -1), V(e - .2, 1.20 + (e - .2) / 2, -1), .08, .12, "gray_concrete_powder", dy=.6)


def _spine(w, C, y):
    """廊脊。一段直廊一条，折角处后一条顶着前一条；爬山廊叠落，脊跟着断开，高的那一头收一方回纹"""
    L, h = C.line, C.half
    peak, cut = (h + 1.5) / 2 + 1, [0, *(i for i in range(1, len(L) - 1) if _turn(L, i)), len(L) - 1]
    for a, b in zip(cut, cut[1:]):
        dx, dz = _sgn(L[b][0] - L[a][0]), _sgn(L[b][1] - L[a][1])
        s = a
        while s <= b:
            e = s
            while e < b and L[e + 1][3] == L[s][3]:
                e += 1
            Y = y + L[s][3] + peak
            P = lambda t, v, n=0.: (L[a][0] + .5 + dx * t + dz * n, Y + v, L[a][1] + .5 + dz * t + dx * n)
            for v, tall, deep, m in SPINE:
                foot = .23 if v == SPINE[0][0] else 0                        # 脊身往下伸到半砖面上
                t0 = s - a + (deep / 2 if s == a and a else -.5)
                t1 = e - a + (deep / 2 if e == b and b < len(L) - 1 else .5)
                k = max(1, math.ceil((t1 - t0) / 4))
                for j in range(k):
                    p, q = (t0 + (t1 - t0) * i / k for i in (j, j + 1))
                    F.bar(w, P(p, v - foot / 2), P(q, v - foot / 2), tall + foot, deep, m, anchor=P((p + q) / 2, 1))
            for i, j, t, sg in ((s, s - 1, s - a - .5, -1), (e, e + 1, e - a + .5, 1)):          # 断头：比外面那一间高才看得见
                if 0 <= j < len(L) and L[j][3] < L[i][3]:
                    F.cut(w, shan._ganzhe, (0, .39, 0, .34), P(t + sg * .03, -.02, -.195), (dz, 0, dx), (0, 1, 0), .05, "polished_deepslate", .03, P(t + sg * .5, .5))
            s = e + 1


def _end(w, a, d, h, Y, dark, wood, step=False):
    """不接屋的廊头。瓦坡多挑出半格，盖住一级一级的断面；底下竖板封山，外面压一副人字博风，尖上挂悬鱼，脊头收一节甘蔗。

    挑出去的那半格要是碰着墙，就不挑，博风贴着廊头走。step：爬山廊叠落的地方，高的那一间朝低处也是一面小山，山板直落到下一间的瓦面上，不挂悬鱼
    """
    dx, dz = d
    P = lambda s, v, o=0.: (a[0] + .5 + dx * (.5 + o) + dz * s, Y + v, a[1] + .5 + dz * (.5 + o) + dx * s)
    V = lambda s, v, o=0.: np.array(P(s, v, o)) - np.array(P(0, 0, 0))
    e, peak, out = h + 1.5, (h + 1.5) / 2 + 1, V(0, 0, 1)                  # e：檐口离脊多远；瓦面从檐口的 1.0 升到脊下的 peak
    top = lambda s: peak - abs(s) / 2
    over = .5 if not step and all(w.is_air(a[0] + dx + dz * i, Y + k, a[1] + dz + dx * i) for i in range(-h - 1, h + 2) for k in range(1 if abs(i) > h else 0, 3)) else 0.
    at = P(0, .9, over + .6)
    log, slope = T._log(wood), math.hypot(1, .5)
    m = round(2 * (e - .25) / .31)
    for i in range(m):                                                       # 山板
        s = (e - .25) * (2 * (i + .5) / m - 1)
        b = 2 * (e - .25) / m
        F.bar(w, P(s, top(s) - 1.5 if step else .74, .03), P(s, top(s) - .17, .03), b - .015, .04 + .003 * (i % 2), dark, up=V(1, 0), anchor=P(s, top(s) + .1, .5))
        if i:                                                                # 板缝后头各衬一条，不漏天光
            c = s - b / 2
            F.bar(w, P(c, top(c) - 1.4 if step else .76, .004), P(c, top(c) - .24, .004), .10, .012, dark, up=V(1, 0), anchor=P(c, top(c) + .1, .5))
        if step:                                                             # 朝里那一面也封一层，从低的那间望砖封到高的这间
            v = _under(e - abs(s))
            F.bar(w, P(s, v - 1.05, -.035), P(s, v - .03, -.035), b - .015, .04 + .003 * (i % 2), dark, up=V(1, 0), anchor=P(s, -.4, -.5))
    if not step:
        F.bar(w, P(-e + .12, .80, .06), P(e - .12, .80, .06), .22, .10, log, anchor=at)                         # 山板脚下一道枋
        for q in (-1, 1):                                                    # 枋和望砖当中露着瓦的断面，再封一条：檐口那一格平着，往里随望砖的坡
            F.bar(w, P(q * (h + .46), .585, .035), P(q * (e - .01), .585, .035), .25, .04, dark, anchor=at)
            F.bar(w, P(q * (h + .52), .59, .033), P(q * (h + .08), .81, .033), .21, .04, dark, anchor=at)
    else:
        for q in (-1, 1):                                                    # 山板只到离檐口四分之一格，剩下的檐角另封一块
            F.bar(w, P(q * (e - .27), .66, .032), P(q * (e - .012), .66, .032), .46, .04, dark, anchor=P(q * (e - .2), .5, .6))
    for q in (-1, 1):
        u = V(-q * 1, .5) / slope                                            # 顺坡往上
        n = V(q * .5, 1) / slope                                             # 离开瓦面
        if over:
            for s0, s1 in ((e, e / 2), (e / 2, 0)):                          # 瓦坡与望砖
                o, ex, ez = np.array(P(q * s0, top(s0) - .13, -.02)), V(q * (s1 - s0), top(s1) - top(s0)), out * (over + .02)
                F.affine(w, o, ex, (0, .13, 0), ez, "deepslate_tiles", anchor=P(q * (s0 + s1) / 2, top((s0 + s1) / 2) + .6, over / 2))
                F.affine(w, o - (0, .035, 0), ex, (0, .03, 0), ez, "light_gray_concrete_powder", anchor=P(q * (s0 + s1) / 2, .5, over / 2))
            for s0, s1 in ((e + .07, e / 2), (e / 2, .30)):                  # 一垄盖瓦
                F.bar(w, P(q * s0, top(s0) + .03, .20), P(q * s1, top(s1) + .03, .20), .10, .15, "gray_concrete_powder", anchor=P(q * (s0 + s1) / 2, peak + .5, .2))
            for o in (.12, .36):
                F.bar(w, P(q * (e + .03), top(e) - .24, o), P(q * .05, top(.05) - .24, o), .07, .07, dark, anchor=P(q * e / 2, .4, .3))
            F.bar(w, P(q * (e + .027), .76, -.02), P(q * (e + .027), .76, over + .02), .30, .05, dark, anchor=P(q * (e + .4), .5, .3))      # 檐口的里口木接过来
            m = round((e - .15) * slope / .15)
            for k in range(1, m):                                            # 排山：瓦头、滴水相间
                s = e - (e - .15) * k / m
                c = np.array(P(q * s, top(s) + .02, over))
                shan.drip(w, k, c, u, n, out, "cyan_terracotta" if k % 14 == 1 else "gray_concrete_powder", c + (n if k % 2 else out) * .4, (.22, .10, .07))
        wide, o = (.42 if h > 1 else .32), over + .045                       # 博风：上缘盖过瓦边，下端收成一朵云头
        f = lambda s: top(s) + .01 - wide / 2
        for k in range(3 if h > 1 else 2):
            c = 3 if h > 1 else 2
            s0, s1 = (e + .08) * (1 - k / c), (e + .08) * (1 - (k + 1) / c)
            F.bar(w, P(q * s0, f(s0), o + .002 * (k % 2)), P(q * s1, f(s1), o + .002 * (k % 2)), wide * .9, .08, shan.WOOD, up=n, anchor=at, ext=.012)
            F.bar(w, P(q * s0, f(s0) + wide * .47, o + .03), P(q * s1, f(s1) + wide * .47, o + .03), .05, .10, shan.WOOD, up=n, anchor=at, ext=.012)
        F.cut(w, shan.nub, (0, .32, -.38, 0), np.array(P(q * (e + .07), top(e) + .02, o)), -u, n, .08, shan.WOOD, .03, at)
        if not step:
            F.box(F._World(w), dark, P(q * h, .80, .13), (.22, .30, .05), 90 if dx else 0, anchor=at)             # 枋头贴一方深色的板
    if step:
        return
    k = .82 if h > 1 else .62
    F.cut(w, shan._sized(shan.fish, k), (-.26 * k, .26 * k, -.81 * k, 0), P(0, peak - (.30 if h > 1 else .22), over + .10), V(1, 0), (0, 1, 0), .05, shan.WOOD, .03, at)
    y0 = peak - .02                                                          # 脊接出来一截，迎面一方回纹
    for v, tall, deep, m in SPINE:
        F.bar(w, P(0, peak + v, -.001), P(0, peak + v, over + .08), tall, deep, m, anchor=P(0, y0 + 1, .3))
    F.cut(w, shan._ganzhe, (0, .39, 0, .34), P(-.195, y0 + .02, over + .10), V(1, 0), (0, 1, 0), .05, "polished_deepslate", .03, P(0, y0 + .3, over + .6))


def _butt(w, a, d, h, Y, dark, wood, e):
    """顶在别人枋子上的廊头：从望砖到瓦面封一层竖板，上下两缘各压一根随坡的木条。亭里抬头正对着这一面，不封就看见一格一格的瓦块。e 是断面有多宽（离脊多远）"""
    dx, dz = d
    P = lambda s, v, o=0.: (a[0] + .5 + dx * (.5 + o) + dz * s, Y + v, a[1] + .5 + dz * (.5 + o) + dx * s)
    V = lambda s, v: np.array(P(s, v)) - np.array(P(0, 0))
    low, top, m = lambda s: _under(h + 1.5 - abs(s)) - .04, lambda s: (h + 1.5) / 2 + 1 - abs(s) / 2, 2 * round(e / .3)
    for i in range(m):
        s = e * (2 * (i + .5) / m - 1)
        F.bar(w, P(s, low(s), .03), P(s, top(s) - .02, .03), 2 * e / m - .012, .04 + .003 * (i % 2), dark, up=V(1, 0), anchor=P(s, .5, .5))
    for q in (-1, 1):
        F.affine(w, P(0, low(0) + .02, .001 + .001 * q), V(q * e, -e / 2), (0, 1.0, 0), np.multiply((dx, 0, dz), .008), dark, anchor=P(q * e / 2, .5, .5))      # 板缝后头再衬一层
        for y in (low, lambda s: top(s) - .06):
            F.bar(w, P(q * e, y(e), .075), P(0, y(0), .075 + .001 * q), .12, .07, T._log(wood), up=V(q * .5, 1), anchor=P(q * e / 2, .5, .5), ext=.03)


def _roof(w, C, y, H, skip, wood):
    """半砖屋面。每往里一格升半格；爬山廊逐间叠落，落差处封一道博风板"""
    L, D = C.line, C.depth()
    slab = lambda k, m: (k // 2, f"{m}[type={'top' if k % 2 else 'bottom'}]")
    for c, d in D.items():
        if c in skip:
            continue
        i = C.roof[c]
        k = 2 * (y + L[i][3] + H) + 1 + d
        yy, s = slab(k, TILE)
        w.set(c[0], yy, c[1], s)
    for c, (i, d, _) in C.over.items():
        yy, s = slab(2 * (y + L[i][3] + H) + 1 + d, TILE)
        w.set(c[0], yy, c[1], s)
    w.later.append(partial(_dress, w, C, D, y + H, wood))
