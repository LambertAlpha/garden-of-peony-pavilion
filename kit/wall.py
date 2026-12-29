"""粉墙黛瓦：院墙、云墙、叠落墙、颓垣、照壁，以及墙上的洞门与漏窗。末了一节是石作：挡土的条石墙、台帮。

墙身用平滑石英（有楼梯和半砖，能修圆洞门的弧角），墙脚用毛石（1617 年刻本里的院墙都是三段：下毛石、中粉壁、上瓦），
墙顶薄薄压一道瓦，瓦檐只挑出墙面三十八公分。旧墙从下往上朽：墙脚生苔，墙根返潮成一段一段的灰黄，再贴几处露砖的薄片与雨渍；不逐格撒胡椒。
"""

import math
from collections import defaultdict
from functools import partial
from itertools import pairwise

import numpy as np

from core import noise
from core import states as S
from core.rand import pick, share
from core.rand import rng as rand
from core.world import Frame
from kit import afar, bloom
from kit import fine as F
from kit.timber import spans

WHITE, WHITE_SLAB, WHITE_STAIRS = "smooth_quartz", "smooth_quartz_slab", "smooth_quartz_stairs"
DAMP = "mushroom_stem"
FOOT = "cobblestone"
FOOTS = (("cobblestone", .46), ("andesite", .24), ("mossy_cobblestone", .30))        # 毛石墙脚，按噪声成片
FOOT_STONES = ("cobblestone", "andesite", "mossy_cobblestone")
ROCKS = (("stone", 38), ("andesite", 34), ("tuff", 28))  # 近看的石头：贴图里不能自己画着小石子，不然缩到两拃长，一块石头就成了一片碎石子
JOINT = "cobbled_deepslate"                             # 石缝里的暗影
BRICK = ("stone_bricks", "stone_bricks", "cracked_stone_bricks", "mossy_stone_bricks")   # 断口露出的青砖
TILE, RIDGE = "deepslate_tiles", "gray_concrete_powder"  # 磨制深板岩带边框，两格一段拉开了，段段的头上一道白、一道黑
BODY = (WHITE, DAMP)


def _line(x1, z1, x2, z2):
    if x1 != x2 and z1 != z2:
        raise ValueError("墙只能沿东西或南北走；斜向请拆成折线")
    dx, dz = (x2 > x1) - (x2 < x1), (z2 > z1) - (z2 < z1)
    n = max(abs(x2 - x1), abs(z2 - z1))
    return [(x1 + dx * i, z1 + dz * i) for i in range(n + 1)], (abs(dz), abs(dx))


def steps(marks):
    """叠落墙（低就高来粉画垣）：marks = [(从第几格起, 高度半格数)]"""
    def f(s):
        h = marks[0][1]
        for a, v in marks:
            if s >= a:
                h = v
        return h
    return f


def run(w, x1, z1, x2, z2, foot_y, top=7, wear=.3, seed=0, coping=True, foot=1, heavy=None, skin=None, broken=None):
    """沿直线砌一段墙。

    foot_y  墙脚（第一层砌体）的 y，可以是数或 f(x,z)，随地形升降
    top     墙身高度（半格数，自墙脚算起），可以是数或 f(s)；默认 7，连墙帽共 4 格高
    heavy   墙头再加半格（5 格以上的外墙默认如此）
    skin    哪几面贴旧迹薄片：None 不贴；'south'、('south','north') 等是墙面朝向
    broken  颓垣：{s: 残高格数}，这些格子断到残高、没有墙帽
    """
    cells, (nx, _) = _line(x1, z1, x2, z2)
    fy = foot_y if callable(foot_y) else (lambda x, z: foot_y)
    tp = top if callable(top) else (lambda s: top)
    rng = rand("墙", seed, x1, z1, x2, z2)
    damp, lith = noise.grid(rng, len(cells), 4.5), noise.grid(rng, len(cells), 1.6)
    foots = [int(fy(x, z)) for x, z in cells]
    ref = max(foots) if not callable(foot_y) else None
    tall = []
    for s, (x, z) in enumerate(cells):
        y0 = foots[s]
        h2 = tp(s)
        ruin = (broken or {}).get(s)
        if ruin is not None:
            h2 = 2 * ruin
        base = ref if ref is not None else y0
        full = base + h2 // 2                      # 墙身整格到 full-1
        tall.append(full)
        for y in range(y0, full):
            if y < y0 + foot:
                q = min(max(lith[s] + rng.uniform(-.22, .22) + (.12 if wear > .4 else 0), 0), .999)
                st = share(q, FOOTS)
            else:
                st = WHITE
            if ruin is not None and y >= y0 + foot:
                st = BRICK[int(rng.integers(4))]
            w.set(x, y, z, st)
        if ruin is not None:
            continue
        if coping:
            cap(w, x, full, z, nx, h2 % 2, heavy if heavy is not None else h2 >= 9, wear)
    out = Run(cells)
    out.foots, out.tops, out.gone, out.wear, out.seed, out.foot, out.bare = foots, tall, set(broken or ()), wear, seed, foot, {}
    out.damp = [s for s in range(len(cells)) if damp[s] < .12 + .62 * wear]
    if skin:
        age(w, out, skin)
    return out


class Face:
    """墙的一面：s 是沿墙走了几格，y 是高低，out 是离墙面多远。贴在墙上的薄片都从这里量"""
    def __init__(self, w, wall, side):
        self.w, self.wall, (self.dx, self.dz) = w, wall, S.DIRS[side]
        self.along = np.array((abs(self.dz), 0, abs(self.dx)), float)
        self.first, self.turned = min(wall[0], wall[-1]), wall[0] > wall[-1]
        self.fr = F._World(w)

    def cell(self, s):
        """(第几格, x, z)"""
        i = min(max(math.floor(s), 0), len(self.wall) - 1)
        return (len(self.wall) - 1 - i if self.turned else i), self.first[0] + int(self.along[0]) * i, self.first[1] + int(self.along[2]) * i

    def behind(self, s, y):
        """贴在这里，背后是什么料；墙面前头叫别的东西占着就是 None"""
        _, x, z = self.cell(s)
        return self.w.name(x, math.floor(y), z) if self.w.is_air(x + self.dx, math.floor(y), z + self.dz) else None

    def at(self, s, y, out=0.):
        """墙面上的一点，离墙 out"""
        return np.array((self.first[0] + .5, y, self.first[1] + .5)) + self.along * (s - .5) + np.array((self.dx, 0, self.dz), float) * (.5 + out)

    def lay(self, st, s, y, wd, ht, t, out=0., roll=0., pitch=0.):
        """贴一片：宽 wd、高 ht、厚 t，背面离墙 out"""
        c = self.at(s, y, out + t / 2)
        F.box(self.fr, st, c, (wd, ht, t), 90 if self.dx else 0, pitch, roll, anchor=c + (self.dx * .3, 0, self.dz * .3))

    def lip(self, st, s, y, way, long, wide, out, lift, t=.007):
        """灰皮翘起来的一线：骑在灰皮的边 (s, y) 上，长 long、宽 wide，朝 way = (沿墙, 往上) 那边翘出去 lift 度，外皮从离墙 out 起"""
        n, up, q = np.array((self.dx, 0, self.dz), float), np.array((0, 1., 0)), math.radians(lift)
        v = (self.along * way[0] + up * way[1]) * math.cos(q) + n * math.sin(q)
        u = self.along * abs(way[1]) + up * abs(way[0])
        c = np.array((self.first[0] + .5, y, self.first[1] + .5)) + self.along * (s - .5) + n * (.5 + out + wide / 2 * math.sin(q) - t / 2)
        F.place(self.w, st, c, np.stack([u, v, np.cross(u, v)], 1), (long, wide, t), c + n * .3)


COURSE = .125                                           # 一皮青砖


def _brick(face, s, y, ln, deep, out, st="stone_brick", roll=0.):
    """断口上的一块整砖，横在墙里：长 ln、深 deep，外头那一面离墙面 out。借上半砖的贴图，四边正好各一道缝"""
    face.lay(f"{st}_slab[type=top]", s, y - COURSE / 2, ln, COURSE * 2, deep, out - deep, roll)


def crumble(w, wall):
    """断口：墙头一皮一皮塌成参差的青砖，露出来的墙身是隔皮错缝的砖面，墙皮从完好的那头剥过来，边缘不成直线。门窗都开好了再做"""
    r = rand("断口", wall.seed, wall[0])
    sides = [k for k, d in S.DIRS.items() if (d[0] != 0) == (len(wall) > 1 and wall[0][0] == wall[1][0])]
    faces = [Face(w, wall, k) for k in sides]
    f, L = faces[0], len(wall)
    idx = [f.cell(i + .5)[0] for i in range(L)]                              # 沿墙走的次序 → 砌的次序
    gone = [k in wall.gone for k in idx]
    foot, top = [wall.foots[k] for k in idx], [wall.tops[k] for k in idx]
    high = lambda i: top[i] - foot[i] if 0 <= i < L else 0
    wear = lambda q: ("mossy_stone_brick" if q < .24 else "stone_brick")

    def crest(s):
        """断口的顶线：往高的那边垒上去，低处只剩一两皮"""
        i, t = math.floor(s), s % 1
        up = .16 + .30 * bump[int(s * 4)]
        for side, q in ((high(i - 1), 1 - t), (high(i + 1), t)):
            if side > high(i):
                up = max(up, .95 * q ** 1.4 + .22 * bump[int(s * 4)])
        return min(up, .98)
    bump = noise.grid(r, 4 * L + 4, 1.3)
    for i in range(L):
        if not gone[i] or not high(i):
            continue
        under = None
        for j in range(8):                                                  # 墙头：一皮一皮往上收，砖缝错开，边上自然成齿；底下至少垫着半块才放得住
            row = [m for m in (i + .25 + .25 * (j % 2), i + .75 + .25 * (j % 2)) if m < L and crest(min(m, i + .99)) > (j + .5) * COURSE
                   and (under is None or any(abs(m - q) < .3 for q in under))]
            for m in row:
                _brick(f, m, top[i] + (j + .5) * COURSE, .5, r.uniform(.90, 1.02), r.uniform(-.03, .015), wear(r.random()), r.normal(0, .5))
            under = row
        if r.random() < .6:                                                 # 墙头歪着一块松脱的砖
            s = i + r.uniform(.25, .75)
            at = np.array((f.first[0] + .5, top[i], f.first[1] + .5)) + f.along * (s - .5)
            F.box(f.fr, "stone_brick_slab[type=top]", at + (0, round(crest(s) / COURSE) * COURSE, 0), (.44, .26, .22), r.uniform(0, 180), 0, r.normal(0, 7), anchor=at + (0, 1.3, 0))
    for side, face in zip(sides, faces):
        ragged, skin, left = noise.grid(r, (4 * L + 4, 24), 1.5), noise.grid(r, (4 * L + 4, 24), 3.2), {}      # left：没掉完的灰 {(第几个四分之一格, 第几皮): 料}
        bare = wall.bare[side] = set()
        for i in range(L):
            if gone[i]:
                y0 = foot[i] + wall.foot
                for j in range(4 * (top[i] - y0)):                          # 墙身：两皮一片，隔片错半砖
                    for k in range(-1, 2):
                        a, b = max(i + .5 * k + .25 * (j % 2), i), min(i + .5 * k + .25 * (j % 2) + .5, i + 1)
                        if b - a > .1 and face.behind(i + .5, y0 + j * .25) in BRICK:
                            face.lay(BRICK[int(r.integers(4))] if r.random() < .5 else BRICK[0], (a + b) / 2, y0 + j * .25 + .125, b - a, .25, .010 + .004 * r.random())
                near = min(abs(i - q) for q in range(L) if not gone[q]) if not all(gone) else 3
                for j in range(4 * (top[i] - y0)):                          # 残皮：离完好的墙越近、位置越低，留得越多
                    for k in range(4):
                        worn = skin[4 * i + k, j] - .60 + .13 * near + .03 * j
                        if worn < 0 and face.behind(i + .5, y0 + j * .25) in BRICK:
                            left[4 * i + k, 4 * y0 + j] = WHITE if worn < -.10 else DAMP
            else:
                for q, e in ((-1, i), (1, i + 1)):                          # 完好的那头：墙皮沿断口剥开，一片两皮，退进去的深浅不一
                    if not (0 <= i + q < L and gone[i + q]):
                        continue
                    for j in range(4 * (top[i] - top[i + q])):
                        y = top[i + q] + j * .25 + .125
                        if face.behind(i + .5, y) in BODY:
                            n = 1 + int(3.2 * ragged[4 * i + 2, j % 24])
                            face.lay(BRICK[int(r.integers(4))], e - q * n / 8, y, n / 4, .25, .004)
                            bare.update((4 * top[i + q] + j, 4 * e + (k if q < 0 else -1 - k)) for k in range(n))
                            if r.random() < .7:                             # 好墙这一侧的灰皮也卷了边
                                face.lip(WHITE, e - q * n / 4, y, (q, 0), float(r.uniform(.14, .25)), float(r.uniform(.022, .036)), .010, float(r.uniform(9, 17)))
        while left:                                                         # 连成一片的才留；孤零零一小块，像贴上去的纸
            isle = edge = {next(iter(left))}
            while edge:
                edge = {(a + p, b + q) for a, b in edge for p, q in ((1, 0), (-1, 0), (0, 1), (0, -1))} & left.keys() - isle
                isle = isle | edge
            for a, b in sorted(isle):
                st = left.pop((a, b))
                if len(isle) < 6:
                    continue
                face.lay(st, (a + .5) / 4, (b + .5) / 4, .25, .25, .013, .015)
                for p, q in ((1, 0), (-1, 0), (0, 1), (0, -1)):             # 边上翘起一线
                    if (a + p, b + q) not in isle and r.random() < .6:
                        face.lip(st, (a + .5 + p / 2) / 4, (b + .5 + q / 2) / 4, (p, q), float(r.uniform(.12, .25)), float(r.uniform(.022, .038)), .030, float(r.uniform(9, 17)))
    for i in range(L):                                                      # 断面：露砖不露白。一皮四个丁头，一皮两头顺、当中丁，长长短短伸在外头；掉了的那块平着墙身
        for q, e in ((-1, i), (1, i + 1)):
            inner = 0 <= i + q < L
            low = top[i + q] if inner else foot[i]
            if not (gone[i] or inner and gone[i + q]) or low >= top[i]:
                continue
            _, x, z = f.cell(i + .5)
            x1, z1 = x + int(f.along[0]) * q, z + int(f.along[2]) * q
            end = w.caps.get((x, z, bool(f.dx)), (top[i], 0))[0]
            for j in range(round((end - low) / COURSE)):
                y = low + (j + .5) * COURSE
                if w.name(x, math.floor(min(y, top[i] - .01)), z) in (*BODY, *BRICK) and w.is_air(x1, math.floor(y), z1):
                    for a, b in pairwise((0, .25, .5, .75, 1) if j % 2 else (0, .25, .75, 1)):
                        out = float(r.uniform(.02, .14)) if r.random() < .9 else .006
                        _brick(f, e + q * (out / 2 - .02), y, out + .04, b - a - .010, -a - .005, wear(r.random()), float(r.normal(0, 1.4)) if out > .01 else 0.)
    for i in range(L):                                                      # 一格高的残墙一步就跨得上去，上头的散砖又是细件：放一格看不见的屏障，免得人站到砖里去
        _, x, z = f.cell(i + .5)
        if gone[i] and high(i) == 1 and w.is_air(x, top[i], z):
            w.set(x, top[i], z, "barrier")


def footing(w, wall, sides):
    """毛石脚：一块一块大小不等的石头挤着砌，缝里是暗的，上沿高低咬着，不是一刀切平。一块石头叠两片、错着角度，四角就缺了，不是方的。

    走近了（十八格以内）看这一层石头；再远只留上沿的一溜，当中露底下整格的毛石方块，隔远了是一个样子
    """
    for side in ((sides,) if isinstance(sides, str) else sides):
        face, r, L, bed = Face(w, wall, side), rand("石脚", wall.seed, side, wall[0]), len(wall), defaultdict(list)
        rise, way = noise.grid(r, 4 * L + 4, 5.), -1 if face.dx else 1        # 朝东朝西的面，贴片的左右是反的
        for i in range(L):                                                  # 背后真是墙、前头又空着的才贴
            k, y = face.cell(i + .5)[0], wall.foots[face.cell(i + .5)[0]] + wall.foot
            if face.behind(i + .5, y - .5) in FOOT_STONES:
                bed[y].append(i)
        for line, at in bed.items():
            for a, b in spans(at):
                a, b = a, b + 1
                open_ = [face.behind(i + .5, line + .5) in (*BODY, *BRICK) for i in range(a, b)]
                S, Y = (q.ravel() for q in np.meshgrid(np.arange(a + PX / 2, b, PX), np.arange(line - wall.foot + PX / 2, line + .4, PX)))
                ok = (Y < line) | (np.array(open_)[(S - a).astype(int)] & (Y < line + .05 + .30 * rise[(4 * S).astype(int)]))
                rocks, one = _rocks(S[ok], Y[ok], r), defaultdict(list)
                for q in rocks:
                    one[int(min(b - 1, max(a, q[0])) // 4)].append((pick(r, ROCKS), *q))
                for k, group in sorted(one.items()):
                    n0, lo, hi = len(w.displays), max(a, 4 * k), min(b, 4 * k + 4)
                    face.lay(JOINT, (lo + hi) / 2, line - wall.foot / 2, hi - lo, wall.foot, .012, -.003)
                    for st, s, y, wd, ht, q in group:
                        t, e = float(r.uniform(.045, .10)), float(r.uniform(3, 9)) * (1 if r.random() < .5 else -1)
                        face.lay(st, s, y, wd, ht * .68, t, -.003, way * q + e)
                        face.lay(st, s, y, wd * .70, ht, t + .009, -.003, way * q - e)
                        if face.behind(s, min(y, line - .1)) == "mossy_cobblestone" and r.random() < .5:
                            bloom.felt(w, *face.at(s, y - ht * .3, t + .012), float(r.uniform(.12, .24)), r, (face.dx, 0, face.dz), 1.7)
                    F.whole(w.displays[n0:], 18)

                    def rim(one, group=group, line=line):
                        for st, s, y, wd, ht, q in group:
                            if y + ht / 2 > line + .04:
                                Face(one, wall, side).lay(st, s, y, wd, ht * .86, .06, -.003, way * q)
                    afar.twin(w, n0, 18, 44, rim, whole=False)


def butts(w, wall):
    """断墙的端头、豁口的两边：石脚的横断面也照着贴。人从豁口里过，它就在手边，不能还是整格的大花点。好墙不用：端头接着别的墙，门洞有门框"""
    ways = ("east", "west") if wall[0][1] == wall[-1][1] else ("north", "south")
    for i, (x, z) in enumerate(wall):
        footing(w, Run.pier(x, z, wall.foots[i], wall.seed + i), ways)


PX = .04                                                # 分石头时一点多大


def _rocks(S, Y, r):
    """(S, Y) 是一条石脚上密密的点。先撒种子，各占近处的一片，再挪到那一片当中重占，匀几回；末了照那一片的长短、歪正定石头：[(沿墙, 高低, 长, 短, 斜几度)]。
    一行一行排出来的是砖，不是毛石
    """
    n = max(1, round(len(S) * PX * PX / .165))
    seed, big = r.choice(len(S), n, replace=False), r.uniform(.74, 1.3, n)
    c, who = np.stack([S[seed], Y[seed]], 1), np.zeros(len(S), int)
    for _ in range(4):
        for a in np.arange(S.min(), S.max() + PX, 4.):
            p, q = np.flatnonzero((S >= a) & (S < a + 4)), np.flatnonzero((c[:, 0] > a - 2) & (c[:, 0] < a + 6))
            who[p] = q[(np.hypot(S[p][:, None] - c[q, 0], 1.45 * (Y[p][:, None] - c[q, 1])) / big[q]).argmin(1)]
        m = np.bincount(who, minlength=n)
        mean = lambda v: np.bincount(who, v, n) / np.maximum(m, 1)
        c = np.where(m[:, None] > 0, np.stack([mean(S), mean(Y)], 1), c)
    xx, yy, xy = mean(S * S) - c[:, 0] ** 2, mean(Y * Y) - c[:, 1] ** 2, mean(S * Y) - c[:, 0] * c[:, 1]
    d = np.hypot((xx - yy) / 2, xy)
    long, short = (3.46 * np.sqrt(np.maximum((xx + yy) / 2 + k * d, 0)) + .012 for k in (1, -1))
    tilt = np.degrees(np.arctan2(2 * xy, xx - yy) / 2)
    return [(*c[k], long[k], short[k], tilt[k]) for k in np.flatnonzero((m > 8) & (short > .06)).tolist()]


def corbel(fr, x, z, top, out=.96, high=1.36, wide=1.0, way=1):
    """垛头：硬山墙到了檐下，一皮一皮挑出去接住檐口。(x, z) 是墙头那一格，朝 way 那一头（±z）挑；top 是接住檐底的高度。

    从下往上：一道起线，兜出来的混面，当中一方兜肚（三面起框，正面雕一朵如意），上头三皮飞砖，每皮高一寸、挑八分
    """
    z0, c, line = z + (way > 0), x + .5, "polished_andesite"
    air = (c, top - high - .2, z0 + way * (out + .4))

    def lay(y0, y1, q, st, more=0.):
        F.box(fr, st, (c, top - (y0 + y1) / 2, z0 + way * (q - .02) / 2), (wide + more, y1 - y0, q + .04), anchor=air)
    for i in range(3):
        lay(.10 * i, .10 * (i + 1) - .012, out - .08 * i, line if i % 2 else "light_gray_concrete_powder", .10 - .03 * i)
        lay(.10 * (i + 1) - .012, .10 * (i + 1), out - .08 * i - .03, "andesite", .02)
    q = out - .27
    lay(.30, .74, q, WHITE, .01)
    lay(.74, .80, q + .05, line, .06)
    n = 5
    for i in range(n):                                                       # 混面
        lay(high - (high - .80) * (i + 1) / n, high - (high - .80) * i / n + .003, q * ((i + 1) / n) ** 1.7, WHITE, .004 * (i % 2))
    lay(high, high + .06, .05, line, .06)
    f = z0 + way * (q + .004)
    for a, b, wd, ht in ((0, .335, wide - .10, .03), (0, .705, wide - .10, .03), (-wide / 2 + .06, .52, .03, .40), (wide / 2 - .06, .52, .03, .40)):
        F.box(fr, line, (c + a, top - b, f), (wd, ht, .03), anchor=air)
    for e in (-1, 1):                                                        # 两侧的框
        for a, b, wd, ht in ((q / 2, .335, q - .10, .03), (q / 2, .705, q - .10, .03), (.06, .52, .03, .40), (q - .06, .52, .03, .40)):
            F.box(fr, line, (c + e * (wide / 2 + .012), top - b, z0 + way * a), (.03, ht, wd), anchor=(c + e * (wide / 2 + .4), top - .6, z0 + way * .4))
    u, v = (np.array(fr.pt(*e), float) - fr.pt(0, 0, 0) for e in ((1, 0, 0), (0, 1, 0)))
    F.cut(fr.w, _ruyi, (-.21, .21, -.16, .15), fr.pt(c, top - .52, f), u, v, .035, "light_gray_concrete_powder", .025, fr.pt(*air))


def _ruyi(a, b):
    """横着的一朵如意：兜肚上的砖雕"""
    a = abs(a)
    q = math.hypot(a - .125, b - .005)
    return not .030 < q < .046 and (q < .075 or a * a + (b - .045) ** 2 < .085 ** 2 or a < .10 and -.075 < b < .02 or a < .03 * (b + .15) / .08 and b < -.07)


class Run(list):
    """砌好的一段墙：格子列表，外加每格的墙脚、墙顶，供开完门窗之后再上旧迹。
    bare：断口旁边灰皮已经剥开、露着砖的地方 {朝向: {(第几个四分之一格高, 沿墙第几个四分之一格)}}"""

    @classmethod
    def pier(cls, x, z, foot, seed=0):
        """单独一个墩子（垛头），只为给它压一圈骑石"""
        out = cls([(x, z)])
        out.foots, out.foot, out.seed = [foot], 1, seed
        return out

    def rest(self, n):
        """从第 n 格起的后半段，也只为给它压一溜骑石"""
        out = Run(self[n:])
        out.foots, out.foot, out.seed = self.foots[n:], self.foot, self.seed
        return out


def age(w, wall, sides, wear=None):
    """给墙面贴旧迹。要等门、窗都开好再贴，薄片才不会悬在洞口里"""
    for side in ((sides,) if isinstance(sides, str) else sides):
        aged(w, wall, wall.foots, wall.tops, side, wall.wear if wear is None else wear, wall.seed, wall.foot, wall.gone, wall.damp, wall.bare.get(side, ()))
    footing(w, wall, sides)


def cap(w, x, y, z, nx, half=0, heavy=False, wear=.3):
    """这一格墙顶要做瓦帽。先记下来，等全园盖完再连成一道一道地铺（见 _caps）。墙头不满一整格的，补半格白墙"""
    k = half + bool(heavy)
    if k:
        w.set(x, y, z, WHITE if k == 2 else f"{WHITE}_slab[type=bottom]")
    if not w.caps:
        w.later.append(partial(_caps, w))
    w.caps[(x, z, bool(nx))] = y + k / 2, wear


MOSS = "green_terracotta", "moss_block", "green_terracotta", "green_wool"      # 瓦沟里的苔，屋面上也用（kit/roof.py）
OVER, RISE = .88, .55                                   # 瓦檐离墙心多远（挑出墙面三十八公分）、坡度


def _caps(w):
    """薄薄一道瓦帽：墙头两条白线脚，上面两片斜瓦、一垄垄盖瓦、一条瘦脊；转角补一条斜脊。瓦垄走近了是一拃一垄，檐口有瓦头、有滴水；十六格以外换成稀一半、粗一倍的"""
    up, lines = np.array((0, 1., 0)), {}
    for (x, z, ew), (t, _) in w.caps.items():
        lines.setdefault((ew, x if ew else z, t), []).append(z if ew else x)
    ends = set()
    for (ew, line, t), at in sorted(lines.items()):
        n = np.array((1., 0, 0) if ew else (0, 0, 1.))
        P = lambda s, o, h: (line + .5 + o, t + h, s) if ew else (s, t + h, line + .5 + o)
        for a, b in spans(at):
            b += 1
            for s0 in range(a, b, 2):
                s1 = min(s0 + 2, b)
                m = (s0 + s1) / 2
                for k in (1, -1):
                    F.bar(w, P(s0, k * OVER / 2, .118), P(s1, k * OVER / 2, .118), .08, OVER * math.hypot(1, RISE), TILE, up=n * k * RISE + up, anchor=P(m, k * 1.2, -.3))
                    _rows(w, w.caps, lambda s, o, h, k=k: P(s, k * o, h), s0, s1, (line, ew, k), n * k)
                F.bar(w, P(s0, 0, .43), P(s1, 0, .43), .22, .16, RIDGE, anchor=P(m, .3, .9))
            for s0 in range(a, b, 4):
                s1 = min(s0 + 4, b)
                m = (s0 + s1) / 2
                F.bar(w, P(s0, 0, .10), P(s1, 0, .10), .20, .52, WHITE, anchor=P(m, 1.2, -.3))
                for k in (1, -1):
                    for h, o in ((-.17, .03), (-.07, .06)):
                        F.bar(w, P(s0, k * (.5 + o / 2 - .01), h), P(s1, k * (.5 + o / 2 - .01), h), .10, o + .02, WHITE, anchor=P(m, k * 1.2, -.3))
            for s, e in ((a, -1), (b - 1, 1)):
                ends.add(((line, s) if ew else (s, line), t, ew, e))
                if abs(w.caps.get(((line, s + e) if ew else (s + e, line)) + (not ew,), (99, 0))[0] - t) > .3:
                    continue
                s0 = s + (e > 0)                                             # 丁字碰上另一道一样高的墙：瓦帽接着伸到它的坡面底下，不露断头的白灰芯子
                F.bar(w, P(s0, 0, .43), P(s0 + e * .5, 0, .43), .22, .16, RIDGE, anchor=P(s0, .3, .9))
                for k in (1, -1):
                    air = P(s0 - e * .5, k * 1.2, -.3)
                    F.bar(w, P(s0, k * OVER / 2, .118), P(s0 + e * .5, k * OVER / 2, .118), .08, OVER * math.hypot(1, RISE), TILE, up=n * k * RISE + up, anchor=air)
                    for g in (.125, .375):
                        F.bar(w, P(s0 + e * g, k * .02, .405), P(s0 + e * g, k * (.60 - g), .405 - (.60 - g) * RISE), .085, .085, "gray_concrete_powder", anchor=air)
    for c, t, ew, e in sorted(ends):                                         # 转角：两道墙的端头碰在同一格
        for q in (1, -1) if ew else ():
            if (c, t, False, q) in ends:
                o, d = np.array((c[0] + .5, t, c[1] + .5)), np.array((q, 0, e), float)
                F.bar(w, o + (0, .40, 0), o + d * (OVER + .04) + (0, -.02, 0), .16, .16, RIDGE, anchor=o + d * 1.2)
                for side in ((q, 0, 0), (0, 0, e)):                          # 外角两小块斜瓦，把缺口补齐
                    v = np.array(side, float)
                    u = d - v
                    p = o + v * .44 + u * .69 + (0, .118, 0)
                    F.bar(w, p - u * .19, p + u * .19, .08, OVER * math.hypot(1, RISE), TILE, up=v * RISE + up, anchor=o + d * 1.2)


def _rows(w, caps, P, s0, s1, key, n):
    """瓦帽一面坡上从 s0 到 s1 的盖瓦。P(沿墙, 离墙心, 高)；n 是这面坡朝外的方向"""
    (line, ew, side), eave = key, .405 - (OVER + .03) * RISE
    fall, n0 = F.unit(n - (0, RISE, 0)), len(w.displays)

    def tile(s):
        c = (line, math.floor(s)) if ew else (math.floor(s), line)
        wear, luck = caps[(*c, ew)][1], (c[0] * 37 + c[1] * 101 + math.floor(4 * s) * 53 + side * 17) % 100
        return None if luck < 16 * wear else "cyan_terracotta" if luck % 5 == 0 else "gray_concrete_powder"

    def moss(s):
        """苔长在瓦沟里：两垄当中积了土的地方几小团，越近檐口越多。整垄瓦都绿了，像刷了一道漆"""
        c = (line, math.floor(s)) if ew else (math.floor(s), line)
        r, damp = rand("瓦沟苔", *c, side, math.floor(4 * s)), rand("瓦沟潮", *c, side).random() < .9 * caps[(*c, ew)][1]
        for o in .16 + .70 * r.beta(3, 1.6, int(r.integers(1, 4)) if damp and r.random() < .6 else 0):
            for _ in range(int(r.integers(3, 6))):                           # 一团三五小片，角度都错开，边才是毛的
                q, long, turn = float(np.clip(o + r.normal(0, .045), .12, OVER - .03)), float(r.uniform(.022, .05)), float(r.uniform(-.8, .8))
                a, b = (P(s + float(np.clip(m * turn * long, -.03, .03)), q + m * long, .405 - (q + m * long) * RISE + .004) for m in (-1, 1))
                F.bar(w, a, b, float(r.uniform(.025, .055)), float(r.uniform(.04, .075)), MOSS[int(r.integers(4))], anchor=P(s, 1.2, -.3))

    def rows(one, step, tall, wide):
        for s in np.arange(s0 + step / 2, s1, step):
            if st := tile(s):
                F.bar(one, P(s, .02, .405), P(s, OVER + .05, eave), tall, wide, st, anchor=P(s, 1.2, -.3))
    rows(w, .25, .085, .085)
    across = F.unit(F.cross(fall, (0, 1, 0)))
    for s in np.arange(s0 + .125, s1, .25):
        air = P(s, 1.2, -.3)
        if tile(s):
            c = np.array(P(s, OVER + .05, eave))
            for up in (across, across + F.cross(fall, across)):              # 瓦头：一枚小圆饼，两片方的错开四十五度
                F.bar(w, c, c + fall * .028, .10, .10, "cyan_terracotta", up=up, anchor=air)
        F.blade(w, P(s - .125, OVER + .035, eave + .06), (0, -1., 0), n, .19, .14, "gray_concrete_powder", t=.012, anchor=air)      # 滴水，挂在两垄当中
        if s - .125 > s0:
            moss(s - .125)
    F.whole(w.displays[n0:], 16)
    afar.twin(w, n0, 16, 40, lambda one: rows(one, .5, .09, .14), whole=False)


def aged(w, cells, foots, tops, side, wear=.3, seed=0, foot=1, skip=(), damp=(), bare=()):
    """旧迹：露砖的小薄片从墙根往上长，雨渍自檐下垂，潮气沿墙脚洇上来（damp 是返潮的几格，bare 是断口旁边已经露着砖的）。薄片贴在墙面外 .003"""
    r = rand("旧墙", seed, side, cells[0])
    dx, dz = S.DIRS[side]
    L = len(cells)
    along = (0, 1) if dx else (1, 0)
    first = min(cells[0], cells[-1])

    def put(st, s, y, wd, ht, lift, top=None):
        i = int(s)
        if not 0 <= i < L or any(math.floor(s + q * (wd / 2 - .01)) in skip or not 0 <= s + q * wd / 2 <= L for q in (-1, 1)):
            return                                    # 半格宽的砖片不许探出墙角或伸进门洞
        x, z = first[0] + along[0] * i, first[1] + along[1] * i
        k = i if cells[0] == first else L - 1 - i
        if y - ht / 2 < foots[k] or y + ht / 2 > (top or tops[k]):
            return
        for q in (-1, 1):                             # 两头都得贴在白墙上，不伸进门窗洞口
            e = math.floor(s + q * (wd / 2 - .01))
            if w.name(first[0] + along[0] * e, math.floor(y), first[1] + along[1] * e) not in (BODY if top is None else (*BODY, WHITE_SLAB)):
                return
        if not w.is_air(x + dx, math.floor(y), z + dz):
            return
        c = [first[0] + along[0] * s + (.5 if dx else 0), y, first[1] + along[1] * s + (.5 if dz else 0)]
        f = .5 + lift
        c[0] += dx * f
        c[2] += dz * f
        size = (.012, ht, wd) if dx else (wd, ht, .012)
        F.slab(w, c, size, st, anchor=(c[0] + dx * .3, c[1], c[2] + dz * .3))
    at = lambda i: i if cells[0] == first else L - 1 - i
    rise = noise.grid(r, 4 * L + 4, 5.0) * .55 + noise.grid(r, 4 * L + 4, 1.6) * .45
    wet, own = {at(i) for i in damp}, rand("返潮", seed, side, cells[0])
    for q in range(8 * L):                            # 返潮：一条两指宽，上沿毛毛的一道起伏，两头慢慢低到没有；贴着墙脚的一截颜色再深些
        i, s = q // 8, (q + .5) / 8
        if i in wet:
            far = min(s - next(k for k in range(i, -2, -1) if k not in wet) - 1, next(k for k in range(i, L + 1) if k not in wet) - s)      # 离干墙多远
            ht = max(.05, (.10 + .92 * float(np.interp(4 * s - .5, np.arange(len(rise)), rise))) * min(1, far / 1.1) ** .8 + own.normal(0, .028))
            put(DAMP, s, foots[at(i)] + foot + ht / 2, .127, ht, .0012)
            low = ht * float(np.clip(own.normal(.42, .10), .15, .7))
            put("light_gray_concrete_powder", s, foots[at(i)] + foot + low / 2, .127, low, .0017)
    laid = set(bare)                                  # (第几个四分之一格高, 第几个四分之一格)：几片旧迹挨着、叠着的地方不重贴

    def brick(st, row, q):
        k = [a for a in (q, q + 1) if (row, a) not in laid]
        laid.update((row, a) for a in k)
        if k:
            put(st, (k[0] + k[-1] + 1) / 8, row / 4 + .125, .25 * len(k), .25, .003)
    for _ in range(round(L * wear * .32)):
        s0, n = round(r.uniform(.5, max(L - 1, 1)) * 4) / 4, 8 + int(r.integers(0, 6 + int(16 * wear)))
        patch = {(0, 0)}
        while len(patch) < n:
            i, j = sorted(patch)[int(r.integers(len(patch)))]
            a, b = ((1, 0), (-1, 0), (0, 1), (0, 1), (0, -1))[int(r.integers(5))]
            if 0 <= j + b <= 8 and abs(i + a) <= 4:
                patch.add((i + a, j + b))
        ring = lambda i, j: sum((i + a, j + b) in patch for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        patch |= {(i, j) for i in range(-4, 5) for j in range(0, 9) if (i, j) not in patch and ring(i, j) >= 3}      # 不留孤零零一小块白皮
        y0 = foots[at(min(int(s0), L - 1))] + foot
        for i, j in sorted(patch):                    # 一片两皮砖，隔皮错缝，剥落的边才是砖齿
            q = r.random()
            brick("stone_bricks" if q < .67 else "cracked_stone_bricks" if q < .89 else "tuff_bricks", 4 * y0 + j, round(4 * s0) + 2 * i + j % 2)
    while left := ({(row, a + 1) for row, a in laid if (row, a + 2) in laid} | {(row + 1, a) for row, a in laid if (row + 2, a) in laid}) - laid:      # 夹在当中的一小块白皮也剥掉
        laid |= left
        for row, a in sorted(left):
            put("stone_bricks", (2 * a + 1) / 8, row / 4 + .125, .25, .25, .003)
    for _ in range(round(L * (.10 + .34 * wear))):    # 雨渍：瓦檐底下先洇开淡淡一片，下沿参差，里头再挂一两道深些的水痕，粗细长短都不一样；没有瓦帽的墙不挂
        s0, ln, wide = r.uniform(.4, max(L - .4, .5)), r.uniform(.7, 1.0 + 1.4 * wear), r.uniform(.40, .90)
        m = 5 + int(r.integers(4))
        edges = np.cumsum([0, *r.uniform(.6, 1.4, m)])
        edges = s0 + (edges / edges[-1] - .5) * wide
        marks = [((a + b) / 2, b - a + .004, .08 + ln * float(r.uniform(.35, .85)) * math.sin(math.pi * (q + .5) / m) ** .8, DAMP) for q, (a, b) in enumerate(pairwise(edges))]
        n = 1 + int(r.integers(3))
        for q in (np.arange(n) - (n - 1) / 2) * .30 + r.uniform(-.13, .13, n):
            st = "light_gray_concrete_powder" if r.random() < .6 else "light_gray_terracotta"
            marks.append((s0 + q * wide, r.uniform(.03, .08), .14 + ln * float(r.uniform(.25, 1)) ** 1.5 * (1 - abs(q)), st))
        for j, (c, wd, h, st) in enumerate(marks):
            c = float(c)
            i = int(min(max(c, 0), L - 1))
            t = w.caps.get((first[0] + along[0] * i, first[1] + along[1] * i, bool(dx)))
            if t is None:
                continue
            y1, low, ends = t[0] - .20, t[0] - .20 - h, {math.floor(c + q * wd / 2) for q in (-1, 1)}
            low = max([low, *((row + 1) / 4 for row, a in laid if (row + 1) / 4 < y1 and abs((a + .5) / 4 - c) < .125 + wd / 2)])      # 流到露砖的地方就收住：砖吸水，不挂痕
            full = lambda y, ends=ends: all(w.name(first[0] + along[0] * e, math.floor(y), first[1] + along[1] * e) in BODY and
                                            w.is_air(first[0] + along[0] * e + dx, math.floor(y), first[1] + along[1] * e + dz) for e in ends)
            while y1 > low + .02:                     # 整块的墙上一根到底，碰到半砖的墙头、门窗才断开
                y0 = max(low, math.ceil(y1 - 1e-6) - 1)
                while y0 > low and full(y1 - .01) and full(y0 - .01):
                    y0 = max(low, y0 - 1)
                put(st, c, (y0 + y1) / 2, wd, y1 - y0, .0020 + .0009 * j, top=t[0] - .19)
                y1 = y0


def rubble(w, cells, ground, seed=0, n=5):
    """断墙脚下的碎砖落瓦与荒草：一堆六七块，横七竖八"""
    r, cells = rand("碎砖", seed, len(cells)), list(cells)
    for i in r.permutation(len(cells))[:n]:
        x, z = cells[int(i)]
        g = ground(x, z)
        if g is None or not w.is_air(x, g + 1, z):
            continue
        if r.random() < .3:
            w.set(x, g + 1, z, "fern" if r.random() < .6 else "short_grass")
            continue
        for k in range(6 + int(r.integers(3))):
            tile = r.random() < .4
            size = np.array((.36, .05, .24) if tile else (.31, .12, .16)) * r.uniform(.6, 1.05, 3)
            c = (x + r.uniform(.1, .9), g + 1 + size[1] * .5 + (.09 if k > 4 else .01), z + r.uniform(.1, .9))
            F.box(F._World(w), TILE if tile else BRICK[int(r.integers(4))], c, size, r.uniform(0, 180), r.normal(0, 9), r.normal(0, 14), anchor=(x + .5, g + 1.6, z + .5))


# ─────────────────────────── 洞门与漏窗 ───────────────────────────

FRAME, MOULD = "polished_andesite", "light_gray_concrete_powder"             # 砖细的面砖；凸出来的线脚浅一档

LEGEND = {
    " ": "air",
    "t": f"{WHITE_SLAB}[type=top]",                    # 门头压下来半格
    "5": f"{WHITE_STAIRS}[facing=west,half=top]",       # 左上角留一个缺，圆框盖住台阶
    "6": f"{WHITE_STAIRS}[facing=east,half=top]",
    "7": f"{WHITE_STAIRS}[facing=west,half=bottom]",
    "8": f"{WHITE_STAIRS}[facing=east,half=bottom]",
}


def _gui(x0, x1, top, c):
    """圭角门：上端收成尖角"""
    return [(x1, -.2), (x1, top - c), ((x0 + x1) / 2, top), (x0, top - c), (x0, -.2)]


# 洞口的方块（从上到下，最后一行是人站立的那一层）、砖框内沿、框厚、框是否闭合
GATES = {
    "moon": (["5  6", "    ", "    ", "7  8"], F.ring(2, 2, 1.81, 24), .46, True),                         # 常用月洞，净径 3.7
    # 六角：脚下三格全通，斜边六十度，正好压住转角的半砖
    "hex": (["5 6", "   ", "   ", "   ", "   "], [(2.88, -.2), (2.88, 3.16), (1.76, 4.86), (1.24, 4.86), (.12, 3.16), (.12, -.2)], .59, False),
    "gui": (["5 6", "   ", "   ", "   "], _gui(.12, 2.88, 3.9, 1.3), .47, False),
    "plain": (["   ", "   ", "   "], [(2.96, -.2), (2.96, 2.96), (.04, 2.96), (.04, -.2)], .28, False),
    "slim": (["t", " ", " "], [(.96, -.2), (.96, 2.46), (.04, 2.46), (.04, -.2)], .15, False),            # 廊头、夹弄里一人宽的小门
}


def stamp(fr, rows):
    """按字符图在墙面上开洞；最后一行是人站立的那一层"""
    for i, row in enumerate(rows):
        for j, ch in enumerate(row):
            fr.set(j - max(map(len, rows)) // 2, len(rows) - 1 - i, 0, LEGEND[ch])


def gate(w, x, y, z, kind="moon", facing="south", sill=True, state=FRAME, clear=2):
    """洞门。y 是人站立的那一层；门框用细件拼成真正的圆和斜边；连同门前门后的净空一起预留。

    洞口从 x-W//2 起共 W 格（四格宽的月洞偏向 x 小的一边半格）。墙身净高要比洞口高至少半格：moon 要 top>=9，5 格高的洞要 top>=11
    """
    fr = Frame(w, x, y, z, facing)
    rows, P, t, shut = GATES[kind]
    W, H = len(rows[0]), len(rows)
    x0 = -(W // 2)
    stamp(fr, rows)
    for j, ch in enumerate(rows[-1]):                  # 洞脚落在石勒脚那一排，弧角也用石
        if ch in "78":
            fr.set(x0 + j, 0, 0, f"cobblestone_stairs[facing={'west' if ch == '7' else 'east'},half=bottom]")
    surround(fr, [(px + x0, py) for px, py in P], t, (x0 + W / 2, H / 2), shut, state)
    if sill:
        for dx in range(x0, x0 + W):
            if rows[-1][dx - x0] == " ":
                fr.set(dx, -1, 0, state)
    free = [j for j in range(W) if rows[-1][j] == " "]
    fr.keep_clear(x0 + free[0], 0, -clear, x0 + free[-1], 2, clear)
    return fr


def _spread(P, q, closed=True):
    """把一圈洞口（逆时针）往外放大 q：每个角沿着两边的分角线走"""
    n, out = len(P), []
    for i, p in enumerate(P):
        N = []
        for a, b in ((P[i - 1], p), (p, P[(i + 1) % n])):
            ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            N.append(np.array((b[1] - a[1], a[0] - b[0])) / ln)
        if not closed and i in (0, n - 1):
            m = N[1] if i == 0 else N[0]
        else:
            m = (N[0] + N[1]) / max(1 + float(N[0] @ N[1]), .3)
        out.append((p[0] + m[0] * q, p[1] + m[1] * q))
    return out


SLIM = .15                                              # 砖细的框只一掌宽


def surround(fr, P, t, mid, closed=False, state=FRAME):
    """一圈砖细的洞门边：薄薄一道青砖框，框外补墙皮盖住洞口转角的台阶。敞着脚的洞，P 要从右脚起、左脚止"""
    F.border(fr, P, SLIM, state, deep=1.06, anchor=(*mid, .5), closed=closed)
    if t > SLIM + .05:
        _backing(fr, P, SLIM - .02, t, mid, closed)
    moulding(fr, P, SLIM, mid, closed)


def _backing(fr, P, t0, t, mid, closed):
    """框外那一圈墙皮：挨着粉壁补白，挨着石脚补石；直上直下的门边本来就齐，不用补"""
    n = len(P)
    near, far = _spread(P, t0, closed), _spread(P, t, closed)
    for i in range(n if closed else n - 1):
        a, b, c, d = (np.array(q) for q in (near[i], near[(i + 1) % n], far[i], far[(i + 1) % n]))
        u = (b - a) / np.linalg.norm(b - a)
        if min(abs(u)) < 1e-6:
            continue
        p, q, out = (a + c) / 2, (b + d) / 2, np.array((u[1], -u[0]))
        grow = max(0, (np.linalg.norm(d - c) - np.linalg.norm(q - p)) / 2) + .004
        p, q = p - u * grow, q + u * grow
        up = np.array(fr.pt(-u[1], u[0], 0), float) - fr.pt(0, 0, 0)
        cut = (1 - p[1]) / (q[1] - p[1])                                      # 跨着石脚那条线的一段，在线上断开换料
        for s0, s1 in ((0, cut), (cut, 1)) if .05 < cut < .95 else ((0, 1),):
            o = p + (q - p) * (s0 + s1) / 2 + out * .3
            st = fr.w.name(*fr.xyz(math.floor(o[0]), math.floor(o[1]), 0))
            st = st if st in FOOT_STONES else FOOT if o[1] < 1 and st != WHITE else WHITE
            F.bar(fr.w, fr.pt(*(p + (q - p) * s0), .5), fr.pt(*(p + (q - p) * s1), .5), t - t0, 1.008 + .005 * (i % 2), st, up=up, anchor=fr.pt(*mid, .5))


def moulding(fr, P, t, mid, closed=True, deep=1.06, step=.42):
    """砖细门框的讲究：里口一道圆线、外口一道挑线，都比面砖凸出一指；面砖一块一块对着缝，缝是磨过的，只有一丝"""
    if sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))) < 0:
        P = P[::-1]
    for q, wide, out in ((.004, .034, .034), (t - .036, .040, .050)):         # 与面砖错开四毫米，两种料不同面，不闪
        F.border(fr, _spread(P, q, closed), wide, MOULD, deep=deep + 2 * out, anchor=(*mid, .5), closed=closed)
    Q = _spread(P, t - .04, closed)
    for i in range(len(P) if closed else len(P) - 1):
        j = (i + 1) % len(P)
        n = max(1, round(math.hypot(P[j][0] - P[i][0], P[j][1] - P[i][1]) / step))
        for k in range(n):
            if not closed and i == 0 and k == 0:
                continue
            a, b = (np.array(p[i]) + (np.array(p[j]) - p[i]) * k / n for p in (P, Q))
            u = (b - a) / np.linalg.norm(b - a)
            up = np.array(fr.pt(-u[1], u[0], 0), float) - fr.pt(0, 0, 0)
            for z in (-1, 1):
                c = .5 + z * (deep / 2 + .006)
                F.bar(fr.w, fr.pt(*(a + u * .04), c), fr.pt(*b, c), .012, .006, "gray_concrete_powder", up=up, anchor=fr.pt(*mid, .5))


def head(fr, x0, x1, y, z, way=1, sign=None):
    """墙门上头的一副砖细（补建）：下枋、字碑连两旁的兜肚、上枋、三皮飞砖，一皮比一皮挑得远，托着檐。

    x0..x1 是左右边，y 是下皮，z 是墙面，way 是朝外的方向；sign=(左, 右) 是中间留给匾的一段，不给就斜铺方砖
    """
    a, w = ((x0 + x1) / 2, y + 1.2, z + way * .5), fr.w

    def band(p, q, h, tall, out, st=FRAME):
        n = max(1, math.ceil((q - p) / .8))
        for i in range(n):
            u0, u1 = p + (q - p) * i / n, p + (q - p) * (i + 1) / n
            F.box(fr, st, ((u0 + u1) / 2, y + h + tall / 2, z + way * (out / 2 - .02)), (u1 - u0, tall, out + .04 + .001 * (i % 2)), anchor=a)

    def line(p, q, wide, out, st):
        up = np.array(fr.pt(p[1] - q[1], q[0] - p[0], 0), float) - fr.pt(0, 0, 0)
        F.bar(w, fr.pt(*p, z + way * out), fr.pt(*q, z + way * out), wide, .02, st, up=up / np.linalg.norm(up), anchor=fr.pt(*a))
    for h, tall, out, st in ((0, .15, .085, FRAME), (.15, .035, .11, MOULD), (.185, .035, .05, FRAME), (1.04, .035, .05, FRAME), (1.075, .035, .11, MOULD), (1.11, .17, .085, FRAME),
                             (1.28, .07, .14, MOULD), (1.35, .07, .20, FRAME), (1.42, .07, .26, MOULD), (1.49, .10, .32, FRAME)):
        band(x0, x1, h, tall, out, st)
    band(x0, x1, .22, .82, .03, MOULD)                                       # 字碑的底子
    n = round((x1 - x0) / .21)
    for i in range(n):                                                       # 上枋底下一溜小椽头
        F.box(fr, MOULD, (x0 + (x1 - x0) * (i + .5) / n, y + 1.545, z + way * .335), (.09, .07, .09), anchor=a)
    s0, s1 = sign or (x0 + .56, x1 - .56)
    for p, q in ((x0 + .05, s0 - .05), (s1 + .05, x1 - .05)):                 # 兜肚：起一圈线，当中一朵如意，上下各一卷
        c, r = (p + q) / 2, (q - p) / 2
        for e, f in (((p, .28), (q, .28)), ((q, .28), (q, .98)), ((q, .98), (p, .98)), ((p, .98), (p, .28))):
            line((e[0], y + e[1]), (f[0], y + f[1]), .035, .045, FRAME)
        k, u = min(1, r / .20), np.array(fr.pt(1, 0, 0), float) - fr.pt(0, 0, 0)
        F.cut(w, lambda i, j, k=k: _ruyi(i / k, j / k), (-.21 * k, .21 * k, -.16 * k, .16 * k), fr.pt(c, y + .62, z + way * .045), u, (0, 1, 0), .03, FRAME, .02, fr.pt(*a))
        for s in (-1, 1):
            for t in (-1, 1):
                pts = [(c + t * (.015 + i), y + .62 + s * (.235 + j)) for i, j in F.spiral(.055, 0, .05, .012, 180, -160, 7)]
                F.stroke(w, [fr.pt(*q_, z + way * .042) for q_ in pts], (.022, .012), .024, FRAME, np.array(fr.pt(0, 0, way), float) - fr.pt(0, 0, 0), anchor=fr.pt(*a))
    if sign is None:                                                         # 方砖斜铺，磨砖对缝
        lo, hi, b0, b1, d = s0, s1, y + .24, y + 1.02, .36
        band(lo, hi, .235, .79, .045, FRAME)
        for k in range(-8, 9):
            for t in (-1, 1):
                c0 = (lo + hi) / 2 + k * d
                q = [(c0 + t * (v - (b0 + b1) / 2), v) for v in np.linspace(b0, b1, 40)]
                q = [e for e in q if lo < e[0] < hi]
                if len(q) > 3:
                    line(q[0], q[-1], .012, .037 + .0004 * (t > 0), "gray_concrete_powder")


def window(w, x, y, z, W=2, H=2, kind="ice", facing="south", seed=0, block=True, **kw):
    """漏窗；(x, y) 是窗洞左下角那一格（面向墙正面时的左边），W×H 格"""
    fr = Frame(w, x, y, z, facing)
    for i in range(W):
        for j in range(H):
            fr.set(i, j, 0, "barrier" if block else "air")
    F.lattice(fr, 0, 0, W, H, kind, seed=seed, **kw)
    return fr


def bare(w, x, y, z, W=2, H=2, facing="south", n=16):
    """海棠形的空窗：砖细框，不装花格，专框窗后的一景。(x, y) 同 window。洞外的四个角一皮一皮拿墙灰补平，补到框子底下"""
    fr, mid, lobe, d = Frame(w, x, y, z, facing), (W / 2, H / 2), W * .25, W * .18      # 四瓣：半径 lobe，瓣心离窗心 d
    for i in range(W):
        for j in range(H):
            fr.set(i, j, 0, "barrier")
    a0 = math.acos((math.sqrt(2 * lobe ** 2 - d ** 2) - d) / (2 * lobe))                  # 相邻两瓣在斜角上碰头，每瓣从 -a0 画到 a0
    P_ = [(mid[0] + d * math.cos(q) + lobe * math.cos(q + a), mid[1] + d * math.sin(q) + lobe * math.sin(q + a))
          for q in (0, math.pi / 2, math.pi, math.pi * 1.5) for a in np.linspace(-a0, a0, 7)[:-1]]
    reach = lambda v: d + math.sqrt(lobe ** 2 - v ** 2) if v < lobe * math.sin(a0) else math.sqrt(max(lobe ** 2 - (v - d) ** 2, 0))
    for j in range(n):
        half = max(reach(abs(H * (j + k / 6) / n - mid[1])) for k in range(7))            # 照这一皮里洞口最宽的地方收，不然灰的棱角会从框子里面戳出来
        gap = W / 2 - half - (.012 if half else 0)                                        # 收在框子背后；上下两头整条都是墙
        for s in (-1, 1):
            F.box(fr, WHITE, (mid[0] + s * (W - gap) / 2, H * (j + .5) / n, .5), (gap, H / n, .998), anchor=(*mid, .5))
    F.border(fr, P_, SLIM, FRAME, deep=1.06, anchor=(*mid, .5))
    moulding(fr, P_, SLIM, mid)
    return fr


def blind(fr, cx, y, W=1.7, H=1.7, kind="ice", seed=0):
    """盲窗：窗心不透，仍是白墙，砖细框和花格都浮在墙面上。墙后是屋里、开不得窗，又不想一片白到底的地方用。fr 的 z=1 是墙面，cx 是窗心"""
    x0, at = cx - W / 2, (cx, y + H / 2, 1.4)
    P = [(x0, y), (x0 + W, y), (x0 + W, y + H), (x0, y + H)]
    F.border(fr, P, SLIM, FRAME, z=1, deep=.10, anchor=at)
    for q, wide, deep in ((.004, .034, .16), (SLIM - .036, .040, .19)):
        F.border(fr, _spread(P, q), wide, MOULD, z=1, deep=deep, anchor=at)
    F.lattice(fr, x0, y, W, H, kind, z=1.012, thick=.045, deep=.06, state=MOULD, frame=None, seed=seed)


def plinth(fr, x0, x1, y, high=.75, seed=0):
    """屋子的山墙脚：几皮青砖勒脚，顶上收一道线。砖有裂的、有长苔的。fr 的 z=1 是墙面"""
    r = rand("勒脚", seed, x0)
    n = max(1, round((x1 - x0) / 1.0))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        st = ("stone_bricks", "stone_bricks", "cracked_stone_bricks", "mossy_stone_bricks")[int(r.integers(4))]
        F.box(fr, st, ((a + b) / 2, y + high / 2, 1.022), (b - a, high, .05), anchor=((a + b) / 2, y + high + .3, 1.4))
    F.box(fr, FRAME, ((x0 + x1) / 2, y + high + .03, 1.03), (x1 - x0 + .04, .07, .09), anchor=((x0 + x1) / 2, y + high + .4, 1.4))


# ─────────────────────────── 条石墙 ───────────────────────────

#  条石三档：石脚潮、色深，越往上越浅。没有带边框的贴图（光滑石头、磨制安山岩）：拉长了两头会现出白边，像贴瓷砖
ASHLAR = ((("tuff", 5), ("andesite", 3), ("stone", 2)), (("andesite", 4), ("stone", 4), ("tuff", 1)), (("stone", 6), ("andesite", 5)))
COPE = (("light_gray_concrete_powder", 6), ("andesite", 2))


def cuts(lo, hi, short, long, r):
    """从 lo 到 hi 一块挨一块：[(起, 止)]。末了剩下的一小截并进最后一块"""
    out = []
    while lo < hi - .01:
        v = lo + float(r.uniform(short, long))
        v = hi if hi - v < short * .6 else v
        out.append((lo, v))
        lo = v
    return out


def course(w, P, lo, hi, y, h, tier, r, out=.022, odd=False, long=(1.1, 2.0)):
    """一皮条石，从 lo 铺到 hi，下口在 y，高 h。P(u, y, o)：沿墙 u、高 y、离墙面 o 的那一点。tier 是 ASHLAR 里的第几档；odd 的一皮从短料起头，上下才错得开缝；long 是一块多长。

    一块长料分成半米上下的几节来贴，贴图才不拉成丝；半砖的侧面只有八行像素，正好配三寸来高的一皮，所以按两倍高摆，露出来的是上半截，下半截是空的
    """
    first = lo + float(r.uniform(.6, 1.1)) if odd and hi - lo > 1.8 else lo
    for u, v in ([(lo, first)] if first > lo else []) + cuts(first, hi, *long, r):
        stone, o, m = pick(r, ASHLAR[min(2, tier)]), out + float(r.normal(0, .003)), max(1, round((v - u) / .56))
        for s in range(m):
            c, e = (u + .004 + (v - u - .008) * f / m for f in (s, s + 1))
            F.bar(w, P(c, y, o), P(e, y, o), (h - .008) * 2, .05, f"{stone}_slab[type=top]", anchor=P((c + e) / 2, y + h / 2, .5))


def revet(w, P, lo, hi, y0, y1, r, cope=.36, wet=None, foot=None, dry=False):
    """一面条石墙：从 y0 砌到 y1，三十公分一皮，上下错缝，上头压一道挑出来的压面石，深 cope。wet(u)：这一处有多干（0 最潮），潮的石脚成片返苔；临水的从水面 foot 往上长。
    dry：墙脚不挨着平地，头一皮就用干的石头。

    挡土的、临水的、踏步两旁的都用它，全园的石作才是一家，接在一起看不出缝
    """
    top, k = y1 + .012, max(1, round((y1 - y0 - .1) / .30))
    h = (top - .12 - y0) / k
    for i in range(k):
        course(w, P, lo, hi, y0 + h * i, h, i + dry, r, odd=bool(i % 2))
    for u, v in cuts(lo, hi, 1.4, 2.4, r):
        stone, m = pick(r, COPE), max(1, round((v - u) / .7))
        for s in range(m):
            c, e = (u + .003 + (v - u - .006) * f / m for f in (s, s + 1))
            F.bar(w, P(c, top - .06, .07 - cope / 2), P(e, top - .06, .07 - cope / 2), .12, cope, stone, anchor=P((c + e) / 2, top + .3, .1))
    if wet:
        face = np.subtract(P(0, 0, 1), P(0, 0, 0))
        for u in np.arange(lo + .25, hi, .5):
            q = wet(u)
            if q < .58:
                s = .10 + .75 * max(0, .56 - q) + float(r.uniform(0, .12))
                bloom.felt(w, *P(u + float(r.normal(0, .13)), (foot or y0) + s * .28, .047), s, r, face, float(r.uniform(1.6, 2.6)))
            if q < .48 and r.random() < .6:                                  # 压面石上，从里口往外漫
                bloom.felt(w, *P(u + float(r.uniform(-.2, .2)), top, float(r.uniform(.12 - cope, -.06))), float(r.uniform(.12, .30)), r, long=1.5)


def pier(w, x, z, y0, y1, r, out=(0, 1), wide=.74):
    """一座立在水里的条石墩，从 y0 砌到 y1：三十公分一皮，一皮一整块，长短边一皮一换，转角上看得出是咬着砌的；顶上一方托石接梁。(x, z) 是当中，out 是朝外的那一边。

    只管好看：撞得到、踩得住的是里头的石柱（andesite_wall）
    """
    k = max(1, round((y1 - .15 - y0) / .30))
    h = (y1 - .15 - y0) / k
    at = lambda y: (x + out[0] * .8, y, z + out[1] * .8)
    for i in range(k):
        q, a, b = y0 + h * i, wide, wide * float(r.uniform(.88, .93))
        a, b = (a, b) if i % 2 else (b, a)
        F.slab(w, (x, q, z), (a, (h - .008) * 2, b), f"{pick(r, ASHLAR[int(q > y0 + 1.2)])}_slab[type=top]", float(r.normal(0, .5)), anchor=at(q + h / 2))      # 半砖按两倍高摆，见 course
    F.slab(w, (x, y1 - .07, z), (wide + .14, .14, wide + .14), "andesite", anchor=at(y1 - .07))
