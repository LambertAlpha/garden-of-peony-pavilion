"""总平面上把一处的中心挪一格，这一处自己的东西要整个跟着走，不许有一块留在原处。

写死的坐标平时看不出来：同一个部件盖自己不记冲突，总平面不动就永远是对的。所以真挪一回，在一块平地上单盖这一处来比。
"""

import ast
import importlib
import re
import sys
from contextlib import contextmanager
from itertools import cycle
from pathlib import Path
from types import ModuleType, SimpleNamespace

import numpy as np
import pytest

OURS = ("config", "core", "kit", "landscape", "sites", "garden", "checks")
PLAN = Path(__file__).parent.parent / "config" / "site_plan.py"
STEP = (1, 0, 1)                                                             # 往东南斜挪一格：东西、南北一次都试到
KEYS = re.findall(r'^    site\("(\w+)"', PLAN.read_text(encoding="utf-8"), re.M)
# 这一处靠着的墙、自己带着的小船也跟着挪。{键名: {总平面里的名字: 里头的数依次是 x、z，还是别的（y，不动）}}
AN = dict(GARDEN="xzxz", HUA_QIANG="xzz", AN_QIANG="zxx")
WITH = {
    "ting_yu": dict(GATE="xz"),
    "yuan_xiang": dict(GATE="xz"),
    "gui_shu": dict(GARDEN="xzxz", GATE="xz", INNER_WALLS="xz"),
    "hua_chuan": dict(SKIFF="xzyxz"),
    "da_mei": AN,
    "an_guan": AN,
}
PAIR = {"mu_dan": ("shao_yao", "qiu_qian")}                                  # 一道挪的邻居：亭子坡上的杜鹃绕着芍药阑长，花台的东南角挨着秋千草地


@contextmanager
def plan(key="", **more):
    """在内存里改总平面：key 这一处的中心，和 more 这几样，挪开一步。照总平面算坐标的模块全部重新载入，出来时原样放回"""
    def push(node, what="xz"):
        for c, k in zip([c for c in ast.walk(node) if isinstance(c, ast.Constant) and not isinstance(c.value, str)], cycle(what)):
            c.value += STEP["xyz".index(k)]

    tree = ast.parse(PLAN.read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "site" and n.args[0].value in (key, *PAIR.get(key, ())):
            push(n.args[2])
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in more:
            push(n.value, more[n.targets[0].id])
    mine = lambda: [k for k in sys.modules if k.split(".")[0] in OURS]
    kept = {k: sys.modules.pop(k) for k in mine()}
    try:
        P = sys.modules["config.site_plan"] = ModuleType("config.site_plan")
        exec(compile(tree, PLAN, "exec"), P.__dict__)
        importlib.import_module("config").site_plan = P
        importlib.import_module("core.rand").repr = lambda k: re.sub(r"\d", "", repr(k))      # 抽签的种子里有坐标，抹掉才好比
        if key:                                                              # 苔痕、料色照坐标成片，也跟着挪开一步
            noise = importlib.import_module("core.noise")
            noise.point = lambda *a, f=noise.point: lambda x, z, f=f(*a): f(x - STEP[0], z - STEP[2]) if abs(x) + abs(z) > 30 else f(x, z)
        yield P
    finally:
        for k in mine():
            del sys.modules[k]
        sys.modules.update(kept)


def alone(key, moved):
    """平地上只盖这一处，没有水，没有路，只有总平面里规定的台地。返回 (占的、留空的、换了土的格子, 细件各归哪个部件, 细件的锚点与平移)"""
    with plan(key, **WITH.get(key, {})) if moved else plan() as P:
        from core.world import SOFT, World
        from garden import Garden
        from landscape import walls
        w = World(P.EXTENT[0], P.YMIN, P.EXTENT[1], P.EXTENT[2], P.YMAX, P.EXTENT[3])
        w.box(P.EXTENT[0], P.YMIN, P.EXTENT[1], P.EXTENT[2], P.GRASS, P.EXTENT[3], "grass_block")
        up = {c: P.GRASS + h for cells, h in P.FLATS for c in cells}
        for (x, z), y in up.items():
            w.box(x, P.GRASS, z, x, y, z, "grass_block")
        g = Garden.__new__(Garden)
        g.w, g.site, g.routes, g.unsown, g.perch = w, P.BY_KEY[key], {}, [], []
        g.land = SimpleNamespace(ground=lambda x, z: up.get((x, z), P.GRASS), wet=lambda x, z: False)
        if WITH.get(key) is AN:                                              # 庵在砌好的院墙上接着做，梅树背后的薜荔挂在墙头；别处只是挨着墙，不砌，花木就不会碰着没挪的那几道
            walls.build(w, g.land)
        n, before = len(w.parts), w.g.copy()                                  # 从这里往后的部件才是这一处的
        site = importlib.import_module(f"sites.{key}")
        with w.part(g.site.name):
            site.build(g)
        if hasattr(site, "plant"):
            with w.part(g.site.name + "·花木", SOFT):
                site.plant(g)
        for part, job in w.later:
            w.cur = part
            job()
        cells = np.argwhere((w.own >= n) | (w.clear_by >= n) | (w.own == 0) & (w.g != before)) + w.o
        fine = [d for d in w.displays if d["part"] in w.parts[n:]]
        return {tuple(c) for c in cells.tolist()}, [d["part"] for d in fine], np.array([(*d["pos"], *d["trans"]) for d in fine])


@pytest.mark.parametrize("key", KEYS)
def test_a_place_moves_in_one_piece(key):
    (cells, parts, at), (new, _, there) = alone(key, False), alone(key, True)
    want = {tuple(np.add(c, STEP).tolist()) for c in cells}
    assert new == want, f"多出来 {sorted(new - want)[:4]}，少了 {sorted(want - new)[:4]}"
    # 石头上的苔跟着坐标变，细件不能一件件对；只问有没有哪件还在原处，该去的地方却没有
    rows = lambda v: list(map(tuple, np.round(v, 5).tolist()))
    there = set(rows(there))
    left = [(part, p[:3]) for part, p, q in zip(parts, rows(at), rows(at + (*STEP, 0, 0, 0))) if p in there and q not in there]
    assert not left, f"{len(left)} 件细件留在原处，如 {left[:4]}"
