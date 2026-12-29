"""总装：在内存里把整座园子建出来。

    from garden import make
    g = make()                      # 全园
    g = make(only=["mu_dan"])       # 山水、墙、路，加上指定的几处（调一处时用，快）

进场次序：地形与水 → 墙 → 各处房屋山石 → 廊、桥 → 园路 → 驳岸 → 花木 → 水边与土山的坡皮 → 收尾（修枝、换洋花、让开叠面、屏障、楼梯转角）。
"""

import importlib
import math
import time
from contextlib import contextmanager

import numpy as np

from config import named
from config import site_plan as P
from core import apart
from core import states as S
from core.turn import affine
from core.world import BUILD, SOFT, Frame, World
from kit import path as K
from landscape import bank, ground, knolls, planting, rocks, terrain, walls, waterside, ways
from sites import ORDER


class Garden:
    def __init__(self):
        self.routes = {k: K.trodden(*P.PATHS[k][:2], c) for k, c in ways.trails().items()}
        self.land = ground.land(self.routes.values())
        x0, z0, x1, z1 = P.EXTENT
        self.w = World(x0, P.YMIN, z0, x1, P.YMAX, z1)
        self.site = None
        self.near = None                               # 贴水第一圈
        self.walks = {}                                # 廊
        self.perch = []                                # 花坡上要横卧几块石头的地方，坡铺好了再放（landscape/knolls.py）
        self.unsown = []                               # 总平面点了名、却没有地方种或放的，验收报出来（checks/life.py）
        self.made = []                                 # 戏里点了名的陈设，ledger 记的账 [(做法, 部件, 刻的字, 摆了哪几件细件)]，验收照它点（checks/named.py）

    def ground(self, x, z):
        return self.land.ground(x, z)

    def frame(self, key=None, dx=0, dz=0, facing=None):
        """某一处的局部坐标系：原点在平面中心，正面朝 +z，y=0 是地面那层方块"""
        s = P.BY_KEY[key] if key else self.site
        return Frame(self.w, s.c[0] + dx, s.floor, s.c[1] + dz, facing or s.face)

    def hard(self, roads=True):
        """不许降成水滩的格子：台基、路、桥头、廊。roads=False 不算园路"""
        out = set().union(*self.routes.values()) if roads else set()
        for s in P.SITES + P.EXTRAS:
            x0, z0, x1, z1 = s.rect
            out |= set(P.rect(x0 - 1, z0 - 1, x1 + 1, z1 + 1))
        from kit.corridor import Corridor
        from kit.path import deck_cells
        for pts, r, *_ in P.BRIDGES.values():
            out |= deck_cells(pts, r)[0]                     # 只认桥面：桥头两侧仍是土坡
        out |= bank.rooted()
        for pts, half in P.WALKS.values():
            out |= {(x + a, z + b) for x, z in Corridor(pts, half).floor for a in (-1, 0, 1) for b in (-1, 0, 1)}
        return out | set(P.WEST_GALLERY)


@contextmanager
def ledger(g):
    """建园的时候替戏里点了名的陈设（config/named.py）记账：那几个做法每用一回，记下在哪个部件里、摆了哪几件细件；匾联题字一律记下刻的什么。
    从外面记，三十来个做法不必各添一行，也就不会有哪个忘了记"""
    w, kept = g.w, []

    def noted(make, f):
        def run(*a, **k):
            n = len(w.displays)
            out = f(*a, **k)
            g.made.append((make, w.parts[w.cur], "".join(v for v in (*a, *k.values()) if isinstance(v, str)), w.displays[n:]))
            return out
        return run
    for make in sorted({t.make for t in named.NAMED} | named.LETTERS):
        m, _, f = make.partition(":")
        m = importlib.import_module(m)
        kept.append((m, f, getattr(m, f)))
        setattr(m, f, noted(make, getattr(m, f)))
    try:
        yield
    finally:
        for m, f, was in kept:
            setattr(m, f, was)


def make(only=None, plants=True, quiet=False):
    """only: 只建这几处（键名列表）；plants=False 不种花木"""
    g = Garden()
    with ledger(g):
        return _make(g, only, plants, quiet)


def _make(g, only, plants, quiet):
    t0 = time.time()
    marks = []

    def mark(name):
        marks.append((name, time.time() - t0))
    assert set(ORDER) == set(P.BY_KEY), f"sites/__init__.py 的 ORDER 与总平面对不上：{sorted(set(ORDER) ^ set(P.BY_KEY))}"
    firm = g.hard(roads=False)
    g.near = g.land.banks(g.hard(), {c: m for c, m in K.laid(P.PATHS, g.routes).items() if c not in firm})
    g.land.build(g.w)
    mark("地形")
    walls.build(g.w, g.land)
    mark("墙")
    mods = [(k, importlib.import_module(f"sites.{k}")) for k in ORDER if only is None or k in only]
    for k, m in mods:
        g.site = P.BY_KEY[k]
        with g.w.part(g.site.name):
            m.build(g)
    mark("房屋山石")
    g.walks = ways.corridors(g.w)
    ways.bridges(g.w)
    ways.paths(g.w, g.land, g.routes)
    rocks.build(g)
    mark("廊桥路")
    with g.w.part("驳岸", SOFT):
        terrain.shore(g.land, g.w, g.near, seed=2)
    g.w.later.append(lambda: (waterside.build(g), knolls.build(g)))        # 坡皮、零石、曲水、水草，再是土山：要照着建完的样子铺
    if plants:
        for k, m in mods:
            if hasattr(m, "plant"):
                g.site = P.BY_KEY[k]
                with g.w.part(g.site.name + "·花木", SOFT):
                    m.plant(g)
        planting.build(g)
    mark("花木")
    g.site = None
    for part, job in g.w.later:
        g.w.cur = part
        job()
    g.w.cur = 0
    g.w.later.clear()
    sweep(g.w)
    from kit import afar
    from kit.fine import unbury  # 只在这里用一次
    unbury(g.w)
    apart.build(g.w)
    if only is None:
        guard(g)
        afar.build(g.w)
    g.w.finish()
    mark("收尾")
    if not quiet:
        print(" ".join(f"{n} {t:.1f}s" for n, t in marks), f"| 展示实体 {len(g.w.displays)}",
              f"| 冲突 {({k: len(v) for k, v in g.w.clashes.items()})} 挡路 {({k: len(v) for k, v in g.w.blocked.items()})}")
    return g


def guard(g):
    """站得上去、眼睛却埋在硬细件里的格子（石头的皮鼓出来半格，门洞的砖框收进来一掌），填一块看不见的屏障，免得把头伸进去；
    几竿竹子围出来的井，落进去出不来，也垫起来；石头占了小半格、齐了膝盖的，也填上，免得人从石头当中走过去。留空的格子也照填：人本来就不该站在那里。填完又能站到屏障顶上，所以再查，查到没有为止"""
    from checks import sight, walk
    from checks.report import afoot, route
    w = g.w
    with w.part("屏障", SOFT):
        for _ in range(4):
            W = walk.Walk(w)
            todo = {(x, y if w.is_air(x, y, z) else y - 1, z) for (x, z, h), *_ in sight.bumps(w, afoot(g, W)) for y in [math.floor(h / 16 + sight.EYE)]}
            todo |= {(x, math.ceil(h / 16), z) for x, z, h in walk.stuck(W, route(g, W=W)[1], ())[0]}
            todo |= {(x, math.ceil(h / 16), z) for (x, z, h), _ in sight.rocks(w, afoot(g, W))}
            for c in sorted(todo):
                if w.is_air(*c):
                    w.g[w.at_idx(*c)], w.own[w.at_idx(*c)] = w.pid("barrier"), w.cur
            if not todo:
                break


def sweep(w):
    """收拾：剪掉与枝干断开的零星碎叶（三格以内）；露着褐泥侧面的土块（水边、路边、土坡的陡坎）换成苔"""
    from checks.support import floating
    from kit import bloom
    bloom.humus(w)
    bloom.natives(w)
    prune(w)
    for n, part, *_, cells in floating(w, cells=True):                          # 修完枝再查：剪断的枝上会剩下一两片叶
        if n <= 3 and w.kind[w._part_idx[part]] == SOFT:
            for i, j, k in cells:
                w.g[i, j, k] = w.own[i, j, k] = 0
    x0, z0, x1, z1 = P.GARDEN
    mud = np.array([S.name_of(p) in ("grass_block", "dirt", "coarse_dirt", "podzol", "rooted_dirt") for p in w.pal])[w.g]
    hidden = np.array([S.is_full(p) for p in w.pal])[w.g]
    bare = mud & ~np.logical_and.reduce([np.roll(hidden, d, axis=a) for a in (0, 2) for d in (1, -1)])
    for i, j, k in np.argwhere(bare):
        x, y, z = (int(v) + o for v, o in zip((i, j, k), w.o))
        if x0 < x < x1 and z0 < z < z1:
            w.soil(x, y, z, "moss_block")
    bloom.mince(w)


def prune(w):
    """修枝：树冠伸进了屋里（头上有瓦、脚下有砖，都是同一处的），剪掉。那一处自己种的不动，荒亭里就该长草"""
    site = [p.split("·")[0] for p in w.parts]
    home = np.array([site.index(s) for s in site])
    built = np.array([k == BUILD for k in w.kind])
    mine = np.where(built[w.own] & (w.g != 0), home[w.own], 0)
    leaf = np.array([S.has_tag(S.name_of(p), "leaves") for p in w.pal])[w.g] & ~built[w.own]
    over, under = np.zeros_like(mine), np.zeros_like(mine)
    for d in range(1, 9):
        over[:, :-d] = np.where(over[:, :-d] == 0, mine[:, d:], over[:, :-d])
        under[:, d:] = np.where(under[:, d:] == 0, mine[:, :-d], under[:, d:])
    cut = leaf & (over != 0) & (over == under) & (home[w.own] != over)
    w.g[cut] = 0
    w.own[cut] = 0
    full = np.array([S.is_full(p) for p in w.pal])[w.g]
    shut = (over != 0) & (over == under) | (mine != 0) & full
    for c in w.lop:
        shut[tuple(int(v) - o for v, o in zip(c, w.o))] = True
    return int(cut.sum()) + clip(w, shut)


def clip(w, shut):
    """树的细件也照此修：伸进屋里、插进墙里的去掉；剪秃了的细枝（枝头 1.6 格内再没有叶）跟着去掉，免得光杆子戳在檐角前"""
    trees = list(getattr(w, "trees", ()))
    if not trees:
        return 0
    M, o = affine(trees)
    a, c, b = (o + M @ (t, .5, .5) for t in (0, .5, 1))
    cell = lambda p: tuple(np.clip(np.floor(p).astype(int) - w.o, 1, np.array(shut.shape) - 2).T)
    wood = np.array(["_wood[" in d["state"] for d in trees])
    lost, thick = shut[cell(c)], np.array([d["scale"][1:] for d in trees]).max(1)
    leafy = np.array([S.has_tag(S.name_of(p), "leaves") for p in w.pal])[w.g]
    bare = lambda p, leaf: np.linalg.norm(leaf - p, axis=1).min() > 1.6 and not leafy[tuple(slice(v - 1, v + 2) for v in cell(p))].any()

    def bears(n):
        """这一节上还长着别的枝，或者还接着下一节：那就不能剪，剪了外头的要悬空"""
        v, on = b[n] - a[n], wood & ~lost
        k = (a - a[n]) @ v / (v @ v)
        return (on & (k > .1) & (k < 1.4) & (np.linalg.norm(a - a[n] - np.clip(k, 0, 1)[:, None] * v, axis=1) < thick[n] / 2 + .12)).any()
    for n in np.argwhere(wood & ~lost & (thick < .27)).ravel()[::-1] if lost.any() else ():      # 从梢头往里认
        if np.abs(c[lost] - c[n]).max(1).min() < 4 and not bare(b[n], c[~wood]) and bare(b[n], c[~wood & ~lost]) and not bears(n):
            lost[n] = True
    vine = np.array(["cave_vines" in d["state"] for d in trees])
    for n in np.argwhere(lost & vine).ravel():             # 柳丝断了上一截，下一截跟着去掉
        lost |= vine & (np.abs((c - c[n])[:, (0, 2)]).max(1) < .2) & (c[:, 1] < c[n, 1])
    gone = {id(d) for d, k in zip(trees, lost) if k}
    w.displays[:] = [d for d in w.displays if id(d) not in gone]
    return len(gone)
