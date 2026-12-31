"""整园验收：部件不打架，东西站得住，处处走得到，原文里的关系都成立"""

import hashlib
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import PART

from checks import must, report, sight, support
from core import export
from core import states as S
from kit import stone
from sites import tai_hu

ROOT = Path(__file__).parent.parent


def test_nothing_overwrites_anything(garden):
    assert not garden.w.clashes and not garden.w.blocked


def test_everything_is_supported(garden):
    assert not support.check(garden.w)


def test_vines_hang_on_the_painted_wall(garden):
    """画墙朝荒园的一面三年没人剪，该挂着薜荔。起挂的高度要从墙那一列量，量错了整丛都落进地里，一片也长不出来"""
    from config import site_plan as P
    from kit.bloom import IVY
    x, z0, z1 = P.HUA_QIANG
    near = lambda d: x - 1 < d["pos"][0] < x and P.GRASS + 1 < d["pos"][1] < P.GRASS + 9 and z0 <= d["pos"][2] <= z1
    assert sum(d["state"] in dict(IVY) and near(d) for d in garden.w.displays) > 100


def test_nothing_floats(garden):
    assert not support.floating(garden.w)


def test_every_place_is_reachable_without_jumping(garden):
    bad = {k: r for k, r in report.reach(garden).items() if any(n is None or h for _, n, h in r)}
    assert not bad


def test_the_tour_walks_from_one_place_to_the_next(garden):
    """README 说游线走得通、不用跳：从前一处接着走到后一处，不是每回都从门厅出发"""
    assert not [f"{a} → {b}" for a, b, way in report.legs(garden) if not way]


def test_relations_from_the_play_hold(garden):
    bad = [f"{n}：{t}" for ok, n, t in must.check(garden) if not ok]
    assert not bad, "\n".join(bad)


def test_every_relation_that_is_written_is_asked():
    """有一条曾经缩进写错，从来没有执行过，却没有人知道。写了的都要登记上，原文考证那张表里的每一行也都要有一条在查"""
    text = Path(must.__file__).read_text(encoding="utf-8")
    written = re.findall(r'@rule\("([^"]+)"\)', text) + [must.Y[k].name + "临水" for k in re.findall(r'^facing\("(\w+)"', text, re.M)]
    assert sorted(written) == sorted(must.RULES)
    table = (ROOT / "docs/textual-research.md").read_text(encoding="utf-8").split("## 必须成立的关系")[1].split("\n## ")[0]
    rows = re.findall(r"^\| ([^ |]+) \|", table, re.M)[1:]                                    # 头一行是表头
    assert len(rows) >= 16 and set(rows) <= set(must.RULES)


# ───────── 走着看：眼睛、小腿、桌案 ─────────
@pytest.fixture(scope="module")
def flat(garden):
    """不用跳就走得到的地方"""
    return report.route(garden, jumps=False)[1]


def test_eyes_never_end_up_inside_things(garden, dist):
    assert not sight.bumps(garden.w, dist)


def test_nothing_on_the_paths_trips_you(garden, flat):
    on = report.paths(garden)
    assert not sight.snags(garden.w, [q for q in flat if q[:2] in on])


def test_nobody_walks_through_the_furniture(garden, flat):
    assert not sight.ghosts(garden.w, flat)


# ───────── 建两遍，一格不差 ─────────
def test_rock_surface_matches_the_rock():
    """动了山体就得重算石面：uv run python -m sites.tai_hu"""
    assert json.loads(tai_hu.SKIN.read_text(encoding="utf-8"))["mark"] == tai_hu.mark(tai_hu.mass())


def test_no_piece_takes_its_light_from_inside_a_block(garden):
    """取光的那一点落在整块方块里，就只好当作在露天，屋里会凭空亮出一块"""
    w = garden.w
    shut = {p for p in w.pal if S.is_full(p) and not S.name_of(p).endswith(("leaves", "glass", "barrier"))}
    bad = [(d["part"], at) for d in w.displays if not d["light"] and w.inside(*(at := tuple(math.floor(v) for v in d["pos"]))) and w.get(*at) in shut]
    assert not bad, bad[:5]


def test_stone_library_matches_the_shapes():
    """动了石形、刀法就得重琢石头库（uv run python -m kit.stone），太湖石那座山也跟着重算：不然盖出来的还是旧石头，别处一声不响"""
    stock = json.loads(stone.DATA.read_text(encoding="utf-8"))
    assert not [k for k in stone.KINDS if stock.get(k, {}).get("mark") != stone.mark(*stone.shape(k))]


def prints(w, laid):
    """指纹三份：细件全部常驻的命令；照人站的地方分片、挑选出来的记号（只抽了一部分）；细件连同远看的替身，一件一件原样记着的数。
    导出的是第二份，鱼和匾的附加数据靠头一份兜着；命令里收过位数、没有替身，差在末几位的、差在替身上的靠第三份"""
    out = []
    for t in (export.commands(w), laid.marks, map(repr, (*w.displays, *w.afar))):
        h = hashlib.sha256()
        for q in t:
            h.update(q.encode() + b"\n")
        out.append(h.hexdigest())
    return out


def test_another_process_builds_the_same_garden(garden, laid):
    """同一份代码，换一个进程、换一个哈希种子再建，一格不差、一件不差：图可以重出，差异可以比"""
    out = subprocess.run([sys.executable, __file__], capture_output=True, text=True, check=True, cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": "7"})
    assert out.stdout.split()[-3:] == prints(garden.w, laid)


if __name__ == "__main__":                                                                    # 上一条测试另起的那个进程
    from core import mount
    from garden import make
    g = make(quiet=True)
    print(*prints(g.w, mount.lay(g.w, "peony", report.afoot(g), PART)))
