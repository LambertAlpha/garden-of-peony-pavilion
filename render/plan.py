"""园图：把建好的园子画成一张白描平面。

线条全从体素世界里量出来——屋面的坡向、脊线、水岸、山形、墙、路、竹——所以园子改了，图跟着改，不会对不上。
"""

import json
import math
from pathlib import Path

import numpy as np

from checks.report import legs
from config import site_plan as P
from core import states as S
from core.rand import rng as rand
from kit.roof import GREY

X0, Z0, X1, Z1 = P.GARDEN
STOPS = [k for k, *_ in P.TOUR]


# ───────────────────────── 描边 ─────────────────────────
def loops(mask):
    """布尔图 → 边界折线（格角坐标，内部在左手边）"""
    m = np.pad(mask, 1)
    nxt = {}
    for i, j in np.argwhere(m):
        a, b = int(i) - 1, int(j) - 1
        if not m[i, j - 1]:
            nxt.setdefault((a + 1, b), []).append((a, b))
        if not m[i - 1, j]:
            nxt.setdefault((a, b), []).append((a, b + 1))
        if not m[i, j + 1]:
            nxt.setdefault((a, b + 1), []).append((a + 1, b + 1))
        if not m[i + 1, j]:
            nxt.setdefault((a + 1, b + 1), []).append((a + 1, b))
    out = []
    while nxt:
        s = next(iter(nxt))
        p, line = s, []
        while True:
            line.append(p)
            q = nxt[p].pop()
            if not nxt[p]:
                del nxt[p]
            p = q
            if p == s:
                break
        out.append(line)
    return out


def soft(line, k=5, tol=.1):
    """阶梯折线 → 圆顺的闭合曲线（取边中点再滑动平均）"""
    a = np.array(line, float)
    a = (a + np.roll(a, -1, axis=0)) / 2
    if len(a) >= 2 * k:
        a = sum(np.roll(a, i, axis=0) for i in range(-(k // 2), k // 2 + 1)) / k
    return thin(a, tol)


def thin(a, tol):
    """去掉多余的点"""
    keep, last = [0], a[0]
    for i in range(1, len(a) - 1):
        p, q = last, a[i + 1]
        d = q - p
        n = math.hypot(*d)
        if n > 3 or (n and abs(d[0] * (a[i][1] - p[1]) - d[1] * (a[i][0] - p[0])) / n > tol):
            keep.append(i)
            last = a[i]
    return a[[*keep, len(a) - 1]]


def _n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def curve(a, closed=True):
    """过各边中点的二次曲线"""
    if len(a) < 3:
        return poly(a, closed)
    m = (a + np.roll(a, -1, axis=0)) / 2
    if closed:
        return f"M{_n(m[-1][0])} {_n(m[-1][1])}" + "".join(f"Q{_n(p[0])} {_n(p[1])} {_n(q[0])} {_n(q[1])}" for p, q in zip(a, m)) + "Z"
    return f"M{_n(a[0][0])} {_n(a[0][1])}" + "".join(f"Q{_n(p[0])} {_n(p[1])} {_n(q[0])} {_n(q[1])}" for p, q in zip(a[1:-1], m[1:-1])) + f"L{_n(a[-1][0])} {_n(a[-1][1])}"


def poly(a, closed=True):
    return "M" + "L".join(f"{_n(x)} {_n(z)}" for x, z in a) + ("Z" if closed else "")


def square(line):
    """直角折线去掉共线的点"""
    out = []
    n = len(line)
    for i, p in enumerate(line):
        a, b = line[i - 1], line[(i + 1) % n]
        if (p[0] - a[0]) * (b[1] - p[1]) != (p[1] - a[1]) * (b[0] - p[0]):
            out.append(p)
    return out


# ───────────────────────── 量园子 ─────────────────────────
class Survey:
    def __init__(self, g):
        self.g, self.w = g, g.w
        w = self.w
        self.whole = all(q.name in w._part_idx for q in P.SITES + P.EXTRAS)                    # 只建了几处（--only）时，缺的不算错
        self.i0, self.k0 = X0 - w.o[0], Z0 - w.o[2]
        self.sl = (slice(self.i0, self.i0 + X1 - X0 + 1), slice(None), slice(self.k0, self.k0 + Z1 - Z0 + 1))
        names = [S.name_of(p) for p in w.pal]
        self.own, self.grid = w.own[self.sl], w.g[self.sl]
        self.full = ~np.array([n in ("air", "barrier", "light") for n in names])[self.grid]                        # 看不见的屏障和光不算
        self.tile = np.array([n.startswith((GREY.tile, GREY.ridge, GREY.old, GREY.faded, GREY.mossy)) for n in names])
        self.half = np.array([1 if S.has_tag(n, "slabs") and S.props_of(p).get("type") == "bottom" else 2 for n, p in zip(names, w.pal)])

    def cols(self, *parts, y0=None, y1=None, least=1):
        """这些部件占的平面格；y0、y1 限定高度，least 是一列里至少几格才算（墙身五六格，瓦檐只一两格）"""
        lost = [p for p in parts if p not in self.w._part_idx]
        if lost and self.whole:
            raise KeyError(f"园图要画{'、'.join(lost)}，园子里没有这个部件")
        ids = [self.w._part_idx[p] for p in parts if p not in lost]
        m = np.isin(self.own, ids) & self.full
        if y0 is not None:
            m[:, :y0 - self.w.o[1]] = False
        if y1 is not None:
            m[:, y1 - self.w.o[1] + 1:] = False
        return m.sum(axis=1) >= least

    def roof(self, part):
        """屋面高度图（半格为单位），没有屋面的地方是 -1"""
        if part not in self.w._part_idx:
            return None
        m = (self.own == self.w._part_idx[part]) & self.full
        X, Y, Z = m.shape
        top = np.where(m.any(axis=1), Y - 1 - np.argmax(m[:, ::-1], axis=1), -1)
        i, k = np.indices(top.shape)
        at = self.grid[i, top.clip(0), k]
        ok = (top >= P.GRASS + 4 - self.w.o[1]) & self.tile[at]
        return np.where(ok, top * 2 + self.half[at], -1) if ok.sum() >= 6 else None

    def mask(self, cells):
        m = np.zeros((X1 - X0 + 1, Z1 - Z0 + 1), bool)
        for x, z in cells:
            if X0 <= x <= X1 and Z0 <= z <= Z1:
                m[x - X0, z - Z0] = True
        return m


def tiles(h):
    """屋面高度图 → (瓦垄, 脊线)。瓦垄顺坡，脊在高处"""
    X, Z = h.shape
    on = h >= 0
    at = lambda i, k: h[i, k] if 0 <= i < X and 0 <= k < Z and h[i, k] >= 0 else None
    rows, ridge = {}, set()
    for i, k in np.argwhere(on):
        i, k = int(i), int(k)
        v = h[i, k]
        a, b, c, d = at(i - 1, k), at(i + 1, k), at(i, k - 1), at(i, k + 1)
        q = lambda s: v - 1 if s is None else s
        gx, gz = q(b) - q(a), q(d) - q(c)
        crest = lambda s, t: q(s) <= v and q(t) <= v and (q(s) < v or q(t) < v) and None not in (s, t)
        if crest(a, b) and crest(c, d) or (crest(a, b) and q(a) < v > q(b)) or (crest(c, d) and q(c) < v > q(d)):
            ridge.add((i, k))
        elif abs(gx) > abs(gz):
            rows.setdefault(("x", k), []).append(i)
        elif gx or gz:
            rows.setdefault(("z", i), []).append(k)
    out = []
    for (ax, c), v in rows.items():
        v = sorted(v)
        s = v[0]
        for p, q in zip(v, [*v[1:], None]):
            if q != p + 1:
                out.append(((s, c + .5), (p + 1, c + .5)) if ax == "x" else ((c + .5, s), (c + .5, p + 1)))
                s = q
    lines, seen = [], set()
    for i, k in sorted(ridge):                                   # 相邻的脊格连成线：先直后斜
        for a, b in ((1, 0), (0, 1), (1, 1), (1, -1)):
            j = (i + a, k + b)
            if j in ridge and not (a and b and ((i + a, k) in ridge or (i, k + b) in ridge)):
                seen |= {(i, k), j}
                lines.append(((i + .5, k + .5), (j[0] + .5, j[1] + .5)))
    return out, join(lines)


def join(lines):
    """把首尾相接、方向相同的短线并成长线"""
    pool = {}
    for a, b in lines:
        d = (b[0] - a[0], b[1] - a[1])
        pool.setdefault(d, {})[a] = b
    out = []
    for m in pool.values():
        heads = set(m) - set(m.values())
        for s in sorted(heads):
            e = m[s]
            while e in m:
                e = m[e]
            out.append((s, e))
    return out


def strokes(segs):
    return "".join(f"M{_n(a[0] + X0)} {_n(a[1] + Z0)}L{_n(b[0] + X0)} {_n(b[1] + Z0)}" for a, b in segs)


def crown(x, z, r, seed, lobes=9):
    """树冠：一圈花瓣形的边"""
    q = rand("树冠", seed)
    k = max(6, round(lobes * r / 3))
    a = np.linspace(0, 2 * math.pi, k, endpoint=False) + q.uniform(0, 6)
    rr = r * q.uniform(.88, 1.08, k)
    pts = [(x + s * math.cos(t), z + s * math.sin(t)) for s, t in zip(rr, a)]
    d = f"M{_n(pts[0][0])} {_n(pts[0][1])}"
    for i in range(k):
        (ax, az), (bx, bz) = pts[i], pts[(i + 1) % k]
        c = math.hypot(bx - ax, bz - az) * .56
        d += f"A{_n(c)} {_n(c)} 0 0 1 {_n(bx)} {_n(bz)}"
    return d + "Z"


def bamboo(mask, seed=0, gap=2.3):
    """竹：一丛丛「个」字"""
    q = rand("竹叶", seed)
    pts, out = [], ""
    cells = np.argwhere(mask)
    for i in q.permutation(len(cells)):
        x, z = cells[int(i)][0] + X0 + q.uniform(.2, .8), cells[int(i)][1] + Z0 + q.uniform(.2, .8)
        if any((x - a) ** 2 + (z - b) ** 2 < gap * gap for a, b in pts):
            continue
        pts.append((x, z))
        t, s = q.uniform(-.35, .35), q.uniform(.75, 1.05)
        for d in (-.62, 0, .62):
            u = math.pi / 2 + t + d
            out += f"M{_n(x)} {_n(z)}l{_n(s * math.cos(u))} {_n(s * math.sin(u))}"
    return out


# ───────────────────────── 总图 ─────────────────────────
def survey(g):
    """量出各层线条：{层名: 路径}，外加各处的编号与位置"""
    s, land = Survey(g), g.land
    w = g.w
    out = {}
    off = lambda line: [(a + X0, b + Z0) for a, b in line]
    big = lambda m, n=4: [q for q in loops(m) if len(q) >= n]
    natural = lambda m, k=5, n=10: "".join(curve(soft(off(q), k)) for q in big(m, n))
    built = lambda m: "".join(poly(square(off(q))) for q in big(m))
    i, k = X0 - land.o[0], Z0 - land.o[1]
    cut = lambda a: a[i:i + X1 - X0 + 1, k:k + Z1 - Z0 + 1]
    up = cut(np.where(land.water, 0, land.g - P.GRASS))
    out["hills"] = [natural(up >= n, 7, 14) for n in range(1, int(up.max()) + 1)]
    from landscape import waterside
    from landscape.terrain import _dist
    wet = cut(land.water)
    d = _dist(np.pad(wet, 1, mode="edge"))[1:-1, 1:-1]
    out["water"] = natural(wet)
    out["ripples"] = [natural(d > t, 7, 12) for t in (1.6, 3.4, 5.6)]
    out["brook"] = natural(s.mask(land.brook), 3, 6)
    out["paths"] = natural(s.mask(set().union(*g.routes.values())), 5)
    out["bamboo"] = bamboo(s.cols("竹", y0=P.GRASS + 2))
    stone = ("太湖石组", "石矶", "点石", "溪尾", "天井峰石")
    out["rocks"] = [natural(s.cols(*stone, y0=P.GRASS + n), 3, 6) for n in (0, 3, 5, 7)]
    decks = [n for n in w.parts if n in P.BRIDGES]
    roads = set().union(*g.routes.values())
    out["decks"] = built(s.cols(*decks)) + "".join(poly(waterside.outline(P.BRIDGES[n][0], roads)) for n in decks if P.BRIDGES[n][2] == "wood")      # 木桥底下全是屏障，照折线画
    out["walls"] = built(s.cols("外墙", "园墙", "宅院隔墙", "花墙", "庵院墙", least=4) | s.cols("断垣", least=2))
    base, rows, ridge, roofs = "", [], [], ""
    for name in [q.name for q in P.SITES + P.EXTRAS if q.key not in ("tai_hu", "da_mei")] + list(g.walks):
        h = s.roof(name)
        base += built(s.cols(name))
        if h is not None:
            roofs += built(h >= 0)
            a, b = tiles(h)
            rows += a
            ridge += b
    h = s.roof("园墙")                                            # 园门的小门头
    if h is not None:
        gate = np.zeros_like(h, bool)
        gate[P.GATE[0] - X0 - 4:P.GATE[0] - X0 + 5, P.GATE[1] - Z0 - 3:P.GATE[1] - Z0 + 4] = True
        near = np.where(gate & (h >= h.max() - 8), h, -1)
        roofs += built(near >= 0)
        a, b = tiles(near)
        rows, ridge = rows + a, ridge + b
    out.update(base=base, roofs=roofs, tiles=strokes(rows), ridges=strokes(ridge))
    trees, trunks = "", ""
    for n, (x, z, r) in enumerate([(x, z, h * .42) for x, z, h, _ in P.WILLOWS] + [(x, z, r) for x, z, _, r in P.ELMS] + [(x, z, 3.4) for x, z, *_ in P.BACK_TREES]):
        trees += crown(x + .5, z + .5, r, n)
        trunks += f"M{_n(x + .5)} {_n(z + .5)}h.01"
    blooms = "".join(crown(x + .5, z + .5, 2.1, 90 + n, 8) for n, (x, z, _) in enumerate(P.FLOWER_TREES))
    x, z = P.BY_KEY["da_mei"].c
    out.update(trees=trees, trunks=trunks, blooms=blooms, plum=crown(x + .5, z + .5, 4.6, 77, 10) + f"M{_n(x + .5)} {_n(z + .5)}h.01")
    out["route"] = tour(g, s.whole)
    out["stops"] = {k: (x + .5, z + .5) for k, (x, z) in {**{q.key: q.at for q in P.SITES + P.EXTRAS}, "yuan_men": P.GATE}.items()}
    return out


def tour(g, whole):
    """沿游线走一遍：真正走得通的路，画成一条朱线。断了就不画，免得图上连着、人却走不过去；whole 是整座园子都在，没全建的不计较"""
    line = []
    for a, b, way in legs(g):
        if whole and not way:
            raise SystemExit(f"游线断了：从{a}不跳走不到{b}")
        line += [(x + .5, z + .5) for x, z, _ in way]
    a = np.array(line)
    a = np.array([a[max(0, i - 3):i + 4].mean(axis=0) for i in range(len(a))])
    return curve(thin(a, .12), closed=False)


INK, PAPER, RED = "#2e2822", "#f6efdf", "#a62828"
STYLE = [                                            # (层, 样式)；次序就是上下叠压的次序
    ("hills", f'fill="#7d8a5e" fill-opacity=".10" stroke="{INK}" stroke-opacity=".28" stroke-width=".1"'),
    ("water", f'fill="#a9bcb8" fill-opacity=".45" stroke="{INK}" stroke-width=".26"'),
    ("ripples", 'fill="none" stroke="#4e6a6a" stroke-opacity=".38" stroke-width=".11"'),
    ("brook", f'fill="#a9bcb8" fill-opacity=".6" stroke="{INK}" stroke-opacity=".6" stroke-width=".12"'),
    ("paths", f'fill="#e9dcc0" stroke="{INK}" stroke-opacity=".3" stroke-width=".1"'),
    ("bamboo", 'fill="none" stroke="#4a5a3a" stroke-opacity=".75" stroke-width=".15" stroke-linecap="round"'),
    ("rocks", f'fill="#cfc8b8" stroke="{INK}" stroke-width=".2"'),
    ("decks", f'fill="#e3d2ae" stroke="{INK}" stroke-width=".16"'),
    ("base", f'fill="#efe6d1" stroke="{INK}" stroke-opacity=".55" stroke-width=".12"'),
    ("walls", f'fill="{INK}"'),
    ("roofs", f'fill="#c9c3b6" stroke="{INK}" stroke-width=".24"'),
    ("tiles", f'fill="none" stroke="{INK}" stroke-opacity=".42" stroke-width=".09"'),
    ("ridges", f'fill="none" stroke="{INK}" stroke-width=".34" stroke-linecap="round"'),
    ("trees", f'fill="#8d9a6a" fill-opacity=".34" stroke="{INK}" stroke-opacity=".7" stroke-width=".14"'),
    ("blooms", f'fill="#d88f94" fill-opacity=".45" stroke="{INK}" stroke-opacity=".6" stroke-width=".13"'),
    ("trunks", f'fill="none" stroke="{INK}" stroke-width=".5" stroke-linecap="round"'),
    ("plum", f'fill="#7f9a62" fill-opacity=".55" stroke="{RED}" stroke-width=".28" stroke-linecap="round"'),
]


def names():
    out = {q.key: q.name for q in P.SITES + P.EXTRAS}
    return {**out, "yuan_men": "园门", "men_ting": "门厅"}


def lines(m):
    """各层线条叠成 <path>，最上面是朱笔游线。圈里套圈的（水里的岛）当中要留空；树冠是一棵叠一棵，叠着的地方照样填色"""
    rule = lambda k: "nonzero" if k in ("trees", "blooms") else "evenodd"
    t = [f'<path {style} fill-rule="{rule(k)}" stroke-linejoin="round" d="{q}"/>' for k, style in STYLE for q in (m[k] if isinstance(m[k], list) else [m[k]]) if q]
    return [*t, f'<path fill="none" stroke="{RED}" stroke-opacity=".8" stroke-width=".32" stroke-dasharray="1.1 .8" stroke-linecap="round" d="{m["route"]}"/>']


def write(path, t):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(t) + "\n", encoding="utf-8")


def svg(m, path):
    """单张可看的图：线条、编号、名字、方向、比例。docs/site-plan.svg"""
    font = "'Noto Serif CJK SC','Songti SC','Source Han Serif SC',serif"
    t = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{X0 - 6} {Z0 - 6} {X1 - X0 + 13} {Z1 - Z0 + 17}" font-family="{font}">',
         f'<rect x="{X0 - 6}" y="{Z0 - 6}" width="{X1 - X0 + 13}" height="{Z1 - Z0 + 17}" fill="{PAPER}"/>', *lines(m)]
    label = names()
    for n, k in enumerate(STOPS, 1):
        x, z = m["stops"][k]
        t.append(f'<circle cx="{_n(x)}" cy="{_n(z)}" r="1.25" fill="{RED}"/>')
        t.append(f'<text x="{_n(x)}" y="{_n(z + .5)}" font-size="{1.45 if n < 10 else 1.3}" fill="{PAPER}" text-anchor="middle">{n}</text>')
        a, b, c = LABEL.get(k, (0, -2, "middle"))
        for paint in (f'fill="{PAPER}" stroke="{PAPER}" stroke-width=".55" stroke-linejoin="round"', f'fill="{INK}"'):        # 先描一圈纸色，再写字
            t.append(f'<text x="{_n(x + a)}" y="{_n(z + b)}" font-size="2.1" text-anchor="{c}" {paint}>{label[k]}</text>')
    t.append(f'<g transform="translate({X1 - 3} {Z1 + 5.6})" stroke="{INK}" fill="none" stroke-width=".18"><path d="M0 3V-1.2M-.8 0L0-1.6L.8 0"/>'
             f'<text x="0" y="-2" font-size="1.8" fill="{INK}" stroke="none" text-anchor="middle">北</text></g>')
    t.append(f'<g transform="translate({X0} {Z1 + 6.6})" stroke="{INK}" stroke-width=".2"><path d="M0 0h20M0-.5v1M10-.4v.8M20-.5v1"/>'
             f'<text x="21" y=".7" font-size="1.8" fill="{INK}" stroke="none">二十格</text></g>')
    write(path, [*t, "</svg>"])


def site(m, folder):
    """给网站的两样东西：只有线条的 public/plan.svg，和各处编号的位置 src/data/plan.json（网页自己写字、做链接）"""
    box = [X0 - 1, Z0 - 1, X1 - X0 + 3, Z1 - Z0 + 3]
    write(Path(folder) / "public" / "plan.svg", [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(map(str, box))}">', *lines(m), "</svg>"])
    at = {k: [round(100 * (m["stops"][k][0] - box[0]) / box[2], 2), round(100 * (m["stops"][k][1] - box[1]) / box[3], 2)] for k in STOPS}
    write(Path(folder) / "src" / "data" / "plan.json", [json.dumps({"width": box[2], "height": box[3], "stops": at}, indent=2)])


FACE = {"north": "北", "south": "南", "east": "东", "west": "西"}


def table():
    """各处坐标的 Markdown 表：docs/site-plan.md 里那一张"""
    spots = {q.key: q for q in P.SITES + P.EXTRAS}
    out = ["| 序 | 处 | 键名 | 中心 (x, z) | 朝向 | 站立处 y | 占地 | 来历 | 依据 |", "|---|---|---|---|---|---|---|---|---|"]
    for n, k in enumerate(STOPS, 1):
        if k == "yuan_men":
            x, z = P.GATE
            out.append(f"| {n} | 园门 | — | {x}, {z} | 北 | {P.GRASS + 1} | 三格宽 | 原文 | 園門洞開（尋夢） |")
            continue
        q = spots[k]
        x0, z0, x1, z1 = q.rect
        out.append(f"| {n} | {q.name} | `{k}` | {q.c[0]}, {q.c[1]} | {FACE[q.face]} | {q.stand} | {x1 - x0 + 1}×{z1 - z0 + 1} | {q.source} | {q.text} |")
    return "\n".join(out)


def refresh(doc):
    """把文档里两行标记之间的表换成现算的"""
    a, b = "<!-- 坐标表：由 rebuild.py map 写入 -->", "<!-- 坐标表完 -->"
    text = Path(doc).read_text(encoding="utf-8")
    if a in text and b in text:
        head, rest = text.split(a, 1)
        Path(doc).write_text(f"{head}{a}\n\n{table()}\n\n{b}{rest.split(b, 1)[1]}", encoding="utf-8")


# 名字写在圆点的哪一边 (dx, dz, 对齐)
LABEL = {"men_ting": (0, 3.4, "middle"), "duan_jing": (0, 3.1, "middle"), "tu_mi": (1.9, .7, "start"), "yuan_men": (2, .8, "start"), "hua_chuan": (2, .8, "start"),
         "qiu_qian": (0, 3.2, "middle"), "shao_yao": (0, -2, "middle"), "huang_fen": (2, 1.2, "start"), "da_mei": (0, -2, "middle"), "gui_shu": (0, -2.2, "middle")}

