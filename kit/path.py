"""铺地、园路、踏步、水上的台面、平桥。汀步在 landscape/waterside.py。

室内方砖一色，庭院石板勾冰裂缝，林下小径让苔成片地长，不逐格撒点。
园路贴着地形走：地面抬一格的地方自动换成踏步（楼梯朝上坡方向），玩家不用跳。
"""

import math

import numpy as np

from core import noise
from core import states as S
from core.rand import pick, share
from core.rand import rng as rand
from kit import bloom
from kit import fine as F
from kit.timber import spans
from kit.wall import ASHLAR, COPE, course, cuts


def _tile(rows, legend):
    H, W = len(rows), len(rows[0])
    return lambda x, z: legend[rows[z % H][x % W]]


def _mix(*items):
    return lambda x, z: pick(rand("铺", x, z), items)


def _patches(seed, base, spots, part=.05, cell=2.4):
    """底料 base，间以成片的 spots；part 是大致占比"""
    f = noise.point(("铺地", seed), cell)
    cut = .5 + .5 * (1 - part) ** 2.2 * .62
    return lambda x, z: (spots if isinstance(spots, str) else spots[int(rand("斑", x, z).integers(len(spots)))]) if f(x, z) > cut else base


def _blend(seed, layers, cell=2.8):
    """几种材料按噪声分片：layers = [(材料, 占比)]，相邻的材料挨着出现"""
    f = noise.point(("石皮", seed), cell)
    return lambda x, z: share(min(max((f(x, z) - .5) * 1.55 + .5 + rand("抖", x, z).uniform(-.1, .1), 0), .999), layers)


BRICK = {"A": "polished_basalt[axis=x]", "B": "polished_basalt[axis=z]", "c": "chiseled_tuff_bricks"}

PATTERNS = {
    "square": _patches(1, "polished_andesite", "polished_tuff", .05),                                         # 室内方砖
    "dou": _tile(["AAB", "BcB", "BAA"], BRICK),                                                                # 斗纹
    "ice": _blend(3, [("stone", .6), ("andesite", .4)], 2.6),                                                  # 冰裂地的石板，铺完用 ice_seams 勾缝
    "moss": lambda x, z: "tuff",                                                                               # 林下小径（底子，面上的石块见 dress）
    "flag": _blend(7, [("stone_bricks", 7), ("andesite", 3)], 3.6),                                            # 石板路的芯
    "verge": lambda x, z: "tuff",                                                                              # 石板路的边
    "earth": lambda x, z: "coarse_dirt",                                                                       # 荒径
    "plain": lambda x, z: "polished_andesite",
}
SOIL = _blend(181, [("moss_block", 5), ("pale_moss_block", 2), ("podzol", 2.4)], 3.0)      # 庭院里的素土，返了青；种子挑过，腐叶土正好落在门厅的槐、小庭的梧桐底下


def pattern(p):
    return PATTERNS[p] if isinstance(p, str) else p


def rect(x1, z1, x2, z2):
    return {(x, z) for x in range(min(x1, x2), max(x1, x2) + 1) for z in range(min(z1, z2), max(z1, z2) + 1)}


def rim(cells):
    """外圈的格子"""
    cells = set(cells)
    return {c for c in cells if any((c[0] + dx, c[1] + dz) not in cells for dx, dz in S.DIRS.values())}


def pave(w, cells, y, kind="square", border=None, origin=(0, 0)):
    """把一组格子铺成地面；border 是最外一圈的方块；origin 对齐花纹"""
    f = pattern(kind)
    cells = set(cells)
    edge = rim(cells) if border else ()
    for x, z in cells:
        w.set(x, y, z, border if (x, z) in edge else f(x - origin[0], z - origin[1]))


def ice_seams(w, x0, z0, x1, z1, y, seed=0, density=.4):
    """冰裂地的缝：四公分宽的一线磨光深板岩，比石板高出一公分；再宽，站着看就像铁条。

    (x0, z0)..(x1, z1) 是铺了 "ice" 的那一片，y 是地面方块；density 是一格平均裂成几块
    """
    W, H = x1 - x0 + 1, z1 - z0 + 1
    for i, (a, b, c, d) in enumerate(F.ice(W, H, int(W * H * density), seed)):
        m = (x0 + (a + c) / 2, y + 1.003 + .0004 * (i % 5), z0 + (b + d) / 2)
        F.box(F._World(w), "polished_deepslate", m, (math.hypot(c - a, d - b), .02, .04), -math.degrees(math.atan2(d - b, c - a)), anchor=(m[0], y + 1.3, m[2]))


def stage(fr, cells, piers, wet):
    """半在岸上、半在水上的台面：岸上满铺；水上换成半砖厚的石板，石柱落到水底，水一直进到岸壁跟前。柱头上的石梁由各处自己搁，临水的边另贴石料（brow）。

    cells = {(x, z): 石料}，局部坐标，料写不带 s 的名字（mossy_stone_brick）；piers 是底下立石柱的几格；wet(x, z) 说世界里这一格底下是不是水
    """
    w, whole = fr.w, {"mossy_stone_brick": "mossy_stone_bricks"}
    for (a, b), m in cells.items():
        x, y, z = fr.xyz(a, 0, b)
        over, pier = wet(x, z), (a, b) in piers
        fr.set(a, 0, b, f"{m}_slab[type=top]" if over else whole.get(m, m))
        if not over:
            continue
        k = 1
        while pier and w.name(x, y - k, z) == "water":
            fr.set(a, -k, b, "andesite_wall[waterlogged=true]")
            k += 1
        if pier:                                                            # 出水的一截柱身，顶上一方柱础似的托石，梁搁在它上头
            for h, tall, t in ((.19, .40, .50), (.44, .14, .64)):
                F.box(fr, "andesite", (a + .5, h, b + .5), (t, tall, t), anchor=(a + .5, .2, b + .5))
        for dx, dz in S.DIRS.values():                                      # 水边的土壁换成石头，露在台底看得见
            if not wet(x + dx, z + dz):
                w.soil(x + dx, y - 1, z + dz, "mossy_cobblestone" if (x + z) % 3 else "stone_bricks")


def girder(fr, side, line, lo, hi, joints=(), damp=None):
    """架在水上的台子，临水一边包一道通长的石梁，接缝落在柱头上（joints）；上头压着各处自己的阶沿石，梁下是空的，水从台底过去。

    side、line 是局部的朝向和哪一行，lo 到 hi 是连续坐标，转角上伸出去的一线也算在里头；damp(x, z)：世界里这一处有多干（0 最潮），潮的从梁脚返苔
    """
    w, r, dx = fr.w, rand("石梁", *fr.xyz(0, 0, 0), side, line), side in ("east", "west")
    go = 1 if side in ("east", "south") else -1
    face = line + .5 + go * .5
    P = (lambda u, h, o: fr.pt(face + go * o, h, u)) if dx else (lambda u, h, o: fr.pt(u, h, face + go * o))
    cut = [lo, *(q for q in sorted(joints) if lo + .4 < q < hi - .4), hi]
    for a, b in zip(cut, cut[1:]):
        course(w, P, a, b, .46, .43, 1, r, long=(9, 9))
    for u in np.arange(lo + .25, hi, .5) if damp else ():
        if (q := damp(*P(u, 0, 0)[::2])) < .58:
            s, k = .10 + .55 * max(0, .56 - q) + float(r.uniform(0, .10)), float(r.uniform(1.6, 2.6))
            u = min(max(u + float(r.normal(0, .13)), lo + s * k / 2), hi - s * k / 2)         # 到转角为止，不伸到梁头外面悬着
            bloom.felt(w, *P(u, .47 + s * .28, .048), s, r, np.subtract(P(0, 0, 1), P(0, 0, 0)), k)


def spline(a, b, c, d, t):
    """b 到 c 的一段平滑曲线（Catmull-Rom）上走到 t 成处的点；a、d 是前后两个控制点"""
    return .5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)


def curve(pts, step=.5):
    """过控制点的平滑曲线，给园路用"""
    P = [np.array(p, float) for p in pts]
    P = [P[0], *P, P[-1]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        n = max(2, int(np.linalg.norm(c - b) / step))
        out += [spline(a, b, c, d, i / n) for i in range(n)]
    out.append(P[-1])
    return out


def brush(line, radius):
    """沿曲线刷出一条带子"""
    out = set()
    k = math.ceil(radius)
    for p in line:
        for i in range(-k, k + 1):
            for j in range(-k, k + 1):
                x, z = round(p[0] + i), round(p[1] + j)
                if math.hypot(x - p[0], z - p[1]) <= radius:
                    out.add((x, z))
    return out


def trail(pts, width=3):
    """控制点 → 园路格子"""
    return brush(curve(pts, .3), {1: .6, 2: 1.05, 3: 1.45, 4: 1.95, 5: 2.4}.get(width, width / 2))


def walk(w, cells, ground, kind="flag", stairs="andesite_stairs", edge=None, ragged=0, head=3):
    """在地形上铺一条路。ground(x,z) 是地面方块的 y；遇到升高一格的邻格就放踏步"""
    f, g_edge = pattern(kind), pattern(edge) if edge else None
    cells = set(cells)
    out = rim(cells) if (edge or ragged) else ()
    done = set()
    for x, z in cells:
        g = ground(x, z)
        if g is None:
            continue
        on_edge = (x, z) in out
        if ragged and on_edge and rand("路边", x, z).random() < ragged:
            continue
        if not w.soil(x, g, z, (g_edge if on_edge and g_edge else f)(x, z)):
            continue
        done.add((x, z))
        w.keep_clear(x, g + 1, z, x, g + head, z)
    for x, z in cells:
        g = ground(x, z)
        if g is None or not w.is_air(x, g + 1, z):
            continue
        up = [d for d, (dx, dz) in S.DIRS.items() if (x + dx, z + dz) in cells and ground(x + dx, z + dz) == g + 1]
        if up:
            run = [d for d in up if ground(x - S.DIRS[d][0], z - S.DIRS[d][1]) in (g, g - 1)]
            w.set(x, g + 1, z, f"{stairs}[facing={(run or up)[0]}]")
    return done


FLAG = (("stone", .62), ("andesite", .38))                                      # 石板：灰青一路，两种料成段地换
KERB = "polished_andesite"                                                       # 石板路两边的立砖：比石板细一点的青石，和路面接得上
RUBBLE = (("andesite", .38), ("stone", .40), ("cobblestone", .22))
BURIED = (("tuff", .55), ("andesite", .45))                                       # 荒径土里半埋的
FULL = .84                                                                       # 一格被路面盖住这么多，就算占满了
BASE = {"flag": "cobbled_deepslate", "moss": "tuff", "earth": "coarse_dirt"}  # 石缝里、边角上露出来的底料，一条路一种


def weed(w, x, y, z):
    """拔掉这一格的花草（换了底料，它就没有土了）；树干（看不见的屏障）、竹、叶不动"""
    from core.world import SOFT
    for k in (y, y + 1):
        i = w.at_idx(x, k, z)
        n = S.name_of(w.pal[w.g[i]])
        if w.g[i] == 0 or w.kind[w.own[i]] != SOFT or S.is_full(w.pal[w.g[i]]) or n == "barrier" or n.startswith("bamboo") or S.has_tag(n, "leaves") or S.has_tag(n, "logs") or n == "vine":
            return
        w.g[i] = w.own[i] = 0


class Trace:
    """一条园路的中线：按弧长取点、取切线；off 给出一点离中线多远、在第几米"""

    def __init__(self, pts):
        q = np.array(curve(pts, .2), float) + .5
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
        keep = np.r_[True, np.diff(d) > 1e-6]
        self.d, self.q = d[keep], q[keep]
        self.n = float(self.d[-1])

    def at(self, s):
        """(点, 切线, 右法线)；两头之外顺着切线直着延出去"""
        f, u = lambda v: np.array([np.interp(v, self.d, self.q[:, i]) for i in (0, 1)]), min(max(s, 0), self.n)
        t = f(min(u + .3, self.n)) - f(max(u - .3, 0))                             # 先收回到线上再取切线：出了头还照 s 取，两头重合，切线就成了零
        t /= max(np.linalg.norm(t), 1e-9)
        return f(u) + t * (s - u), t, np.array((-t[1], t[0]))

    def off(self, x, z):
        return float(np.sqrt(((self.q - (x, z)) ** 2).sum(1).min()))

    def past(self, x, z):
        """这一点出了路头多远；还在路上的是 0"""
        i = int(((self.q - (x, z)) ** 2).sum(1).argmin())
        p, t, _ = self.at(self.n if i else 0)
        return 0. if 0 < i < len(self.q) - 1 else abs(float(((x, z) - p) @ t))


def half(width):
    """路面从中线到边石有多宽"""
    return {1: .55, 2: .92, 3: 1.24}.get(width, width / 2 - .25)


def cover(T, hw, cells):
    """{格子: 被路面盖住几成}"""
    q = (.125, .375, .625, .875)
    return {c: sum(T.off(c[0] + a, c[1] + b) < hw + .06 for a in q for b in q) / 16 for c in cells}


def trodden(pts, width, cells, least=.34):
    """一条路真正踩着的格子：照中线两边的实宽算，盖住三分之一以上才算。cells 是按格描出来的路，圆滑的路面和锯齿的格子对不上，差的在这里补上、去掉"""
    ring = {(x + a, z + b) for x, z in cells for a in (-1, 0, 1) for b in (-1, 0, 1)}
    return {c for c, v in cover(Trace(pts), half(width), ring).items() if v >= least}


def laid(paths, routes, n=4):
    """{格子: n×n 的小格，路面真盖着的是 True}。岸坡照它从路沿起坡，不从方格的边起；路头出去半格就齐齐收住，和石板一样，只有占满了的格子垫着整块"""
    q, out = (np.arange(n) + .5) / n, {}
    for name, cells in routes.items():
        T, hw = Trace(paths[name][0]), half(paths[name][1])
        for (x, z), v in cover(T, hw, cells).items():
            m = np.array([[T.off(x + a, z + b) < hw + .10 and T.past(x + a, z + b) < .5 for b in q] for a in q])
            out[x, z] = out.get((x, z), False) | m | (v >= FULL)
    return out


def dress(w, pts, width, kind, ground, cells, taken, roads=(), seed=0):
    """园路的面子：照中线铺细件，路边才是弯的，不是锯齿。底下的方块仍是平的，人踩的是方块。

    flag  石板路：横排的长方石板，错缝，两边各一道青石立砖，只露个头；moss  亂石路：大小石块夹苔，边上半埋小石，路心干净；earth  荒径：踩实的土，边缘让草吃进来
    cells 是这条路的格子，roads 是别的路和桥面，路边对着它们的那几段敞着；taken 记下已经铺过的地方，两条路相交时先铺的在上，后铺的钻到它底下。返回铺了几件
    """
    from core.world import BUILD, GROUND
    T, r, hw = Trace(pts), rand("路面", seed), half(width)
    tone, base, memo, n0 = noise.point(("路料", seed), 3.4), BASE[kind], {}, len(w.displays)
    laid = cover(T, hw, cells)
    for (x, z), v in laid.items():                                              # 底料只铺在路面占满的格子里；占一大半的垫苔，其余还给草
        g = ground(x, z)
        if g is not None and w.name(x, g, z) not in ("dirt", "barrier") and (x, z) not in taken:
            if w.soil(x, g, z, base if v >= FULL or kind == "earth" and v >= .5 else "moss_block" if v >= .5 else "grass_block") and v >= .5:
                weed(w, x, g + 1, z)
    hang = {c for c in cells if ground(*c) is not None and w.name(c[0], ground(*c), c[1]) == "barrier"}      # 临坡的路沿，底下是空的（waterside.build）
    own, bare = {c for c, v in laid.items() if v >= .5}, {c for c, v in laid.items() if v >= FULL} - hang

    def top(x, z):
        """这一处的地面有多高；路边的水面算低一格（石板可以探出去一点）；屋里、别人砌的地方是 None"""
        c = (math.floor(x), math.floor(z))
        if c not in memo:
            memo[c], g = None, ground(*c)
            if g is None:
                near = [ground(c[0] + a, c[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1) if (c[0] + a, c[1] + b) in cells]
                if near and None not in near and all(w.is_air(c[0], y, c[1]) for y in (max(near), max(near) + 1)):
                    memo[c] = max(near) + 0.
            else:
                i, up = w.at_idx(c[0], g, c[1]), w.at_idx(c[0], g + 1, c[1])
                if w.kind[w.own[i]] == GROUND and (w.g[up] == 0 or w.kind[w.own[up]] != BUILD):
                    s = w.pal[w.g[i]]
                    memo[c] = g + 1. if S.is_full(s) or S.name_of(s) == "barrier" else g + .5 if "type=bottom" in s else None
        return memo[c]

    def piece(a, b, tall, deep, up, m, roll=0., on=None, over=False):
        """从 a 到 b 的一块料，顶面高出路面 up。压着别人的地面就不铺；临水的外边可以探出坎外一点，料子加厚，看得见侧面。

        on：路面的高度（不给就看料子当中）；over：路边的立砖，碰到先铺的路就不铺，整块悬在坎外也照铺
        """
        a, b = np.array(a, float), np.array(b, float)
        d = b - a
        ln = float(np.linalg.norm(d))
        if ln < .05:
            return False
        n = np.array((-d[1], d[0])) / ln * deep / 2 * .92
        c = (a + b) / 2
        at = [p + s * n for p in (a + d * .04, b - d * .04) for s in (1, -1)] + [c]
        h, hid = [top(*p) for p in at], [(math.floor(p[0] * 8), math.floor(p[1] * 8), 0) in taken for p in at]
        g = h[-1] if on is None else on
        if None in h or g is None or max(h) > g or max(h) < g and not over or g - min(h) > 1.1 or all(hid) or over and any(hid):
            return False
        if any(hid):
            up = min(up, .022 + up * .1)
        if min(h) < g or any((math.floor(p[0]), math.floor(p[1])) in hang for p in at):
            if kind == "earth":                                                    # 土边探不出坎去：到坎沿为止，往下是坡
                return False
            tall = max(tall, .34)
        y = g + up - tall / 2
        F.bar(w, (a[0], y, a[1]), (b[0], y, b[1]), tall, deep, m, up=(roll * n[0] / deep, 1, roll * n[1] / deep), anchor=(c[0], g + .4, c[1]))
        return True

    def near(mix, x, z):
        """料照深浅的底图挑，相邻几块差不多，再各自偏一点"""
        return share(min(max((tone(x, z) - .5) * 1.5 + .5 + r.normal(0, .10), 0), .999), mix)

    def fork(s, side):
        """路边这一处对着别的路口、桥头：敞着，不镶边、不长苔"""
        p, _, n = T.at(s)
        return tuple(np.floor(p + n * side * (hw + .42)).astype(int)) in roads

    def verge(s, side, ln):
        """路边一条苔：盖住伸出边石外面的底料，再往草里长一点。石板路底下已经垫了苔的地方不必再盖"""
        if fork(s, side):
            return
        p, t, n = T.at(s)
        k = next((d for d in (.10, .22, .34, .46, .58) if tuple(np.floor(p + n * side * (hw + .08 + d)).astype(int)) not in bare), .66)
        if k <= .10 and (kind == "flag" or r.random() < .55):
            return
        wd = k + r.uniform(.05, .16)
        c = p + n * side * (hw + .05 + wd / 2) + t * r.normal(0, .05)
        a = r.normal(0, .10)
        u = t * math.cos(a) + n * math.sin(a)
        piece(c - u * ln / 2, c + u * ln / 2, .06, wd, r.uniform(.010, .026), "moss_block")

    if kind == "flag":
        s, shift, full, rows = -.47, 0, set(), {1: [], -1: []}                    # full：石板盖住的八分之一格；rows：两边各有哪几段铺上了石板
        while s < T.n + .37:
            ln = min(r.uniform(.50, .74), T.n + .47 - s)
            on = top(*T.at(s + ln / 2)[0])
            (p, _, n), (p2, _, n2) = T.at(s + .017), T.at(s + ln - .017)
            k = 3 if hw > 1 else 2
            cut = np.r_[0, np.cumsum(r.uniform(.75, 1.25, k) + (.28 if shift % 2 else -.2) * (np.arange(k) == 0))]
            u = (cut / cut[-1] * 2 - 1) * hw
            for i in range(k):
                m = (u[i] + u[i + 1]) / 2
                c, wd = (p + p2) / 2 + n * m, u[i + 1] - u[i]
                if piece(p + n * m, p2 + n2 * m, .05, wd - .034, .034 + r.uniform(0, .010), near(FLAG, *c), on=on):
                    full |= {tuple(np.floor(8 * (p + (p2 - p) * a + n * (m + wd * b))).astype(int).tolist()) for a in np.linspace(0, 1, 9) for b in np.linspace(-.5, .5, 9)}
                    for side in {(i == k - 1) - (i == 0)} - {0}:
                        rows[side].append((s, s + ln))
            s, shift = s + ln, shift + 1
        for x, z in sorted(bare):                                                 # 路斜着接上桥头、门口，头一排石板前头空出一个三角：底下垫一块，不露黑底
            if sum((8 * x + a, 8 * z + b) not in full and (8 * x + a, 8 * z + b, 0) not in taken for a in range(8) for b in range(8)) > 7:
                piece((x + .02, z + .5), (x + .98, z + .5), .05, .96, .016, near(FLAG, x, z))
        for side in (1, -1):
            s = -.48
            while s < T.n + .40:
                ln = min(r.uniform(.56, .84), T.n + .48 - s)
                e, on, up = side * (hw + .036), top(*T.at(s + ln / 2)[0]), .056 + r.uniform(0, .008)
                for u, v in ((0, 1), (0, .5), (.5, 1)):                            # 岔口上放不下整块的，放半块；旁边没有石板的不放
                    (p, _, n), (p2, _, n2) = T.at(s + ln * u + .006), T.at(s + ln * v - .006)
                    beside = all(any(a <= s + ln * q <= b for a, b in rows[side]) and not fork(s + ln * q, side) for q in (u + .1, (u + v) / 2, v - .1))
                    if beside and piece(p + n * e, p2 + n2 * e, .14, .062, up, KERB, on=on, over=True) and v - u == 1:
                        break
                s += ln
    elif kind == "moss":
        s = -.44
        while s < T.n + .30:
            ln = r.uniform(.46, .66)
            p, t, n = T.at(s + ln / 2)
            wide = hw * (.90 + .16 * tone(s * 1.7, 9.5))
            u = -wide + r.uniform(0, .10)
            while u < wide - .16:
                wd = min(r.uniform(.30, .72), wide - u)
                if wd < .14:
                    break
                m = u + wd / 2
                c, a = p + n * m + t * (r.normal(0, .06) + .10 * math.sin(m * 5 + s * 2.3)), r.normal(0, .20)      # 横缝不对齐，看不出一排一排
                v, k, skip = t * math.cos(a) + n * math.sin(a), (ln - .045) * r.uniform(.78, 1.0), abs(m) > hw * .55 and r.random() < .16
                if skip or wd > .56 and r.random() < .35:                              # 缺一块大的，拿两三块小的垫上
                    for e in (-.27, .25):
                        q = c + v * k * e + n * r.normal(0, .04)
                        g_ = v * math.cos(e * 2) + n * math.sin(e * 2)
                        piece(q - g_ * k * .22, q + g_ * k * .22, .07, (wd - .05) * r.uniform(.6, .95), r.uniform(.016, .040), near(RUBBLE, *q), roll=r.normal(0, .06))
                else:
                    piece(c - v * k / 2, c + v * k / 2, .07, wd - .05, r.uniform(.018, .046), near(RUBBLE, *c), roll=r.normal(0, .05))
                if abs(m) > hw * .4 and r.random() < .34:                              # 石缝里的苔，越靠边越多
                    q = c + n * wd / 2
                    if top(*q) is not None and top(*q) == top(*c) and (math.floor(q[0] * 8), math.floor(q[1] * 8), 0) not in taken:
                        a, y = q - v * k * .4, top(*q) + r.uniform(.036, .048)
                        creep(w, (a[0], y, a[1]), (v[0], 0, v[1]), (0, 1, 0), k * .8, r.uniform(.07, .16), r)
                u += wd
            s += ln
    else:
        s, i = -.3, 0
        while s < T.n + .3:
            p, t, n = T.at(s)
            for side in (1, -1):                                                   # 土边：薄薄的土片斜搭在草上，挨着的几片各高一线，叠着才不闪
                i += 1
                c = p + n * side * (hw - r.uniform(.02, .30))
                a = r.normal(0, .35)
                v, k = t * math.cos(a) + n * math.sin(a), r.uniform(.55, .95)
                piece(c - v * k / 2, c + v * k / 2, .05, r.uniform(.40, .66), .006 + .002 * (i % 8), "coarse_dirt" if r.random() < .8 else "rooted_dirt")
            if r.random() < .30:                                                   # 半埋的石头：两片错着角度叠起来才是石头，单一片是一块方砖
                c, k, up, m = p + n * r.uniform(-hw, hw), r.uniform(.20, .42), r.uniform(.010, .034), near(BURIED, *c)
                for a, e in ((s, 1.), (s + r.uniform(.6, .95), r.uniform(.80, .94))):
                    v = (t * math.cos(a) + n * math.sin(a)) * k * e / 2
                    piece(c - v, c + v, .10, k * e * .74, up - .004 * (e < 1), m, roll=r.normal(0, .05))
            s += r.uniform(.42, .62)
    if kind != "earth":
        for side in (1, -1):
            s = r.uniform(.2, .5)
            while s < T.n - .2:
                ln = r.uniform(.56, .94)
                verge(s, side, ln)
                if kind == "moss" and r.random() < .54:                            # 边石：半埋的小石，一块挨一块又时断时续
                    p, t, n = T.at(s + r.uniform(-.1, .1))
                    c, a, k = p + n * side * (hw + r.uniform(-.02, .10)), r.normal(0, .30), r.uniform(.16, .34)
                    v = t * math.cos(a) + n * math.sin(a)
                    piece(c - v * k / 2, c + v * k / 2, .20, k * r.uniform(.42, .72), r.uniform(.05, .11), near(RUBBLE, *c), roll=r.normal(0, .16), over=True)
                s += ln * .92
    taken |= own                                                                   # 占地：后来的路到这里收住（整格一记，八分之一格再细记一遍）
    for s in np.arange(-.45, T.n + .46, .1):
        p, _, n = T.at(s)
        for u in np.arange(-hw - .06, hw + .07, .1):
            taken.add((math.floor((p[0] + n[0] * u) * 8), math.floor((p[1] + n[1] * u) * 8), 0))
    return len(w.displays) - n0


def creep(w, p, u, n, ln, wide, r):
    """苔顺着一道缝爬：从 p 起沿 u 长 ln，是一串薄薄的小片，长短宽窄都不一样，各歪各的，挤着搭着，断断续续；n 是贴着的那一面朝哪。

    一条缝只摆一根长条，看着是一根绿木棍
    """
    u, n = F.unit(u), F.unit(n)
    v, s = F.cross(n, u), 0.
    while s < ln:
        L = float(r.uniform(.05, .17))
        a = math.radians(float(r.uniform(4, 22))) * (1 if r.random() < .5 else -1)
        d = u * math.cos(a) + v * math.sin(a)
        c = np.array(p, float) + u * (s + L / 2) + v * float(r.normal(0, .22 * wide)) + n * (.002 + float(r.uniform(0, .004)))
        F.blade(w, c - d * L / 2, d, n, L, wide * float(r.uniform(.55, 1.5)), pick(r, bloom.MOSS), t=.004, anchor=c + n * .3)
        s += L * float(r.uniform(.45, .95))


def flight(w, x, y, z):
    """这一块踏步归哪一排：(朝哪边高, 这一级的 y, 从低往高数是第几行)、在排里的第几格"""
    d = S.props_of(w.get(x, y, z))["facing"]
    dx, dz = S.DIRS[d]
    return (d, y, (x if dx else z) * (dx + dz)), z if dx else x


def on(d, k, y):
    """一排踏步的局部坐标：f(t, h, u, o) → 世界里的一点。t 横着走，h 从这一级的脚下往上，u 从外沿往高处走"""
    dx, dz = S.DIRS[d]
    go = dx + dz
    e = k * go + (go < 0)
    return (lambda t, h, u: (e + go * u, y + h, t)) if dx else (lambda t, h, u: (t, y + h, e + go * u))


TREAD, RISER = (("andesite", .58), ("stone", .42)), (("tuff", .78), ("andesite", .22))      # 石阶的踏面石；踢面的料深一档


def treads(w, steps, neat, seed=0):
    """踏步外面压上真的石阶：方块的楼梯只管踩。楼梯一格是两个半米的坎，石阶做成二十五公分一级、二十五公分深，多出来的两级叠在坎跟前，鼻线还是原来那一条。

    steps 是楼梯方块的格子 [(x, y, z)]。neat：石板路、房基上的，两头压着垂带石。一级三样：踏面石七公分厚，挑出踢面三公分半；踢面深一档；踏面石底下压一道暗线。
    方块世界里没有细影子，隔着湖看，一级一级全靠这三样分开，不然十几级糊成一面墙。山径上的是毛石，一级一块，长短厚薄都不齐。阴角里长苔。返回铺了几件
    """
    r, rows, n0, W_ = rand("踏步", seed), {}, len(w.displays), F._World(w)
    for q in sorted(steps):
        key, t = flight(w, *q)
        rows.setdefault(key, []).append(t)
    held = strings(w, rows, r) if neat else {}
    for (d, y, k), run in sorted(rows.items()):
        P, dx = on(d, k, y), S.DIRS[d][0]
        side = np.subtract(P(1, 0, 0), P(0, 0, 0))
        size = lambda ln, tall, deep, dx=dx: (deep, tall, ln) if dx else (ln, tall, deep)
        for a, b in spans(run):
            lo, hi = (t - e * (held.get((d, y, k, t), 0) if neat else -.05) for t, e in ((a, -1), (b + 1, 1)))
            for j in range(4):
                h, u = .25 * j, .25 * (j - 1)                                     # 这一级的下口、外沿
                if neat:
                    for p, q in cuts(lo, hi, .75, 1.2, r):                        # 半砖按两倍高摆，露出来的是上半截（kit/wall.course）
                        F.box(W_, f"{pick(r, RISER)}_slab[type=top]", P((p + q) / 2, h, u + .018), size(q - p - .006, .39, .06), anchor=P((p + q) / 2, h + .7, u + .1))
                    F.box(W_, "deepslate", P((lo + hi) / 2, h + .186, u + .002), size(hi - lo, .018, .04), anchor=P((lo + hi) / 2, h + .7, u + .1))
                for t0, t1 in cuts(lo, hi, *((.9, 1.7) if neat else (.40, .92)), r):
                    c, ln, m = (t0 + t1) / 2, t1 - t0 - (.010 if neat else .022), max(1, round((t1 - t0) / .56))
                    if neat:
                        st, lift, out, tall, tilt = pick(r, TREAD), .015 + float(r.uniform(-.002, .003)), .047 + float(r.uniform(-.004, .004)), .07, [0.] * 3
                    else:
                        st, lift, out, tilt = pick(r, RUBBLE), r.uniform(.006, .042), r.uniform(0, .07), [float(v) for v in r.normal(0, 1, 3) * (2.6, .8, .8)]
                        tall = .28 + lift
                    deep = (.55 if j == 3 else .30) + out
                    for i in range(m):
                        at = P(c + ln * ((i + .5) / m - .5), h + .25 + lift - tall, u - out + deep / 2)
                        F.box(W_, f"{st}_slab[type=top]", at, size(ln / m, 2 * tall, deep), *tilt, anchor=P(c, h + .7, u + .1))
                    if j < 3 and r.random() < (.22 if neat else .5):              # 阴角里的苔
                        s = float(r.uniform(.25, .7)) * ln
                        creep(w, P(t0 + float(r.uniform(.02, ln - s)), h + .253 + lift, u + .235), side, (0, 1, 0), s, float(r.uniform(.03, .07)), r)
    if neat:
        F.whole(w.displays[n0:], 45)                                              # 隔着湖望牡丹亭，三十五格
    return len(w.displays) - n0


def strings(w, rows, r):
    """垂带踏跺：石阶两头各压一条斜着的垂带石，从台口一路斜到地；底下三角形的象眼用条石一皮一皮砌满。两头都埋在墙里、土里的不做。

    垂带的面与石阶的鼻线齐平，侧面一直盖到楼梯方块的缺口底下，看不见锯齿。旁边挨着花台的，垂带整条往里让，让开台口挑出来的压面石：上下一条到底，不给花台咬断；
    象眼的上口由底下垫的那条伸出去盖住。返回做了的边 {(朝哪边高, y, 第几行, 哪条线): 石阶从这条线往里缩多少}
    """
    edge, held = {}, {}
    for (d, y, k), run in rows.items():
        for a, b in spans(run):
            for way, t in ((-1, a), (1, b + 1)):
                edge.setdefault((d, way, t), set()).add((k, y))
    for (d, way, t), at in sorted(edge.items()):
        for k, y in sorted(q for q in at if (q[0] - 1, q[1] - 1) not in at):
            n, P = next(n for n in range(1, 99) if (k + n, y + n) not in at), on(d, k, y)
            Q = lambda u, h, o, P=P, t=t, way=way: P(t + way * o, h, u)            # u、h 从这一溜最低一级的外沿、脚下量起，o 往外
            bare = lambda i, v, Q=Q: not S.is_full(w.get(*(math.floor(q) for q in Q(i + .5, v + .5, .5))))
            free = [bare(i, i) for i in range(n)]
            if not any(free):
                continue
            c, pad, o = (.02, .27, .02) if all(free) else (-.228, .42, -.155)      # 垂带石的中线；底下垫的那条多宽、中线在哪里
            held |= {(d, y + i, k + i, t): .06 if all(free) else .30 for i in range(n)}
            up = np.subtract(Q(-1, 1, 0), Q(0, 0, 0))
            for thick, wide, top, end, mix, half, mid in ((.16, .30, .535, n - .5, COPE, 0, c), (.27, pad, .335, n - .355, ASHLAR[1], 1, o)):
                off = .3536 * thick * (1 + half)                                   # 中线在面底下多少；半砖的那条按两倍厚摆，中线就是它的底
                for u, v in cuts(.02 - top, end, .9, 1.4, r):
                    st, m = pick(r, mix) + "_slab[type=top]" * half, max(1, round((v - u) / .42))
                    for i in range(m):
                        p, q = (u + .003 + (v - u - .006) * f / m + off for f in (i, i + 1))
                        F.bar(w, Q(p, p + top - 2 * off, mid), Q(q, q + top - 2 * off, mid), thick * (1 + half), wide, st, up=up, anchor=Q((p + q) / 2 - .3, (p + q) / 2 + 1.1, .1))
            size = (.52, .16, .296)
            F.slab(w, Q(n - .24, n - .045, c), size if S.DIRS[d][0] else size[::-1], COPE[0][0], anchor=Q(n - .3, n + .5, .1))      # 到了台口，平着收一块
            m = max(1, round(n / .30))
            for j in range(m):                                                    # 象眼
                h = n * j / m
                for a, b in spans(i for i in range(n) if i + 1 > h + .2 and bare(i, math.floor(h + .15))):
                    course(w, Q, max(a, h), b + 1, h, n / m, j, r)
    return held


def deck_cells(pts, r=1):
    """桥面踩得住的格子与中心线：只许横、竖、45 度。斜的一段两头落在格线上，走成楼梯样的一串，一格一格边挨着边：不卡、不踏空，伸到桥面外头的也只有两只角"""
    out, line = set(), {}
    for (a, b), (c, d) in zip(pts, pts[1:]):
        n = max(abs(c - a), abs(d - b))
        if abs(c - a) not in (0, n) or abs(d - b) not in (0, n):
            raise ValueError(f"桥只走横、竖、45 度：{(a, b)} → {(c, d)}")
        for t in (np.arange(4 * n) + .5) / (4 * n):
            x, z = math.floor(a + .5 + (c - a) * t), math.floor(b + .5 + (d - b) * t)
            line[x, z] = None
            out |= {(x + k * (d != b), z + k * (c != a)) for k in range(-r, r + 1)}
    return out, list(line)


def deck(w, pts, y, r, kind, *, bed):
    """平桥管踩的那一半，看得见的在 landscape/waterside.decks。返回 (桥面的格子, 中心线)

    wood：木折桥。桥面只有一层板那么薄，又斜着走，用半砖就露出一格一个直角的边，像一排木箱；所以底下全是看不见的屏障，和岸一平。
    stone：整块石板，不设栏，面和岸一平，板底离水还空着半格多，每四格一道桥墩落到水底 bed。plank：上船的跳板，也是屏障，两块长板在 sites/hua_chuan.py
    """
    cells, line = deck_cells(pts, r)
    under = lambda x, z: w.name(x, y - 1, z) == "water"
    for x, z in cells:
        if kind != "wood" or not S.is_full(w.get(x, y, z)):
            w.set(x, y, z, {"wood": "barrier", "plank": "barrier", "stone": "smooth_stone" + "_slab[type=top]" * under(x, z)}[kind])
        w.keep_clear(x, y + 1, z, x, y + 3, z)
    ends = {(x + i, z + k) for x, z in pts for i in (-r, r) for k in (-r, r)} & cells
    border = rim(cells)
    for x, z in ends | {(x + i, z + k) for x, z in line[2:-2:4] for i in (-r, r) for k in (-r, r) if (x + i, z + k) in border} if kind == "stone" else ():
        if under(x, z):
            w.box(x, bed, z, x, y, z, "stone_bricks")
    return cells, line
