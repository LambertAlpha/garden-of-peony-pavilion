"""细件的几条通则：木纹顺着长边走，断墙上没有悬空的砖"""
import math
from itertools import product

import numpy as np
import pytest

from core.turn import affine, corners
from core.world import SOFT, World
from kit import afar, bloom, stone, wall
from kit import fine as F


@pytest.mark.parametrize("state, size, want", [
    ("dark_oak_planks", (.2, 2.4, .2), "stripped_dark_oak_wood[axis=y]"),           # 边梃、门框：竖着
    ("spruce_planks", (.1, .1, 1.8), "stripped_spruce_wood[axis=z]"),               # 顺着自身 z 伸的
    ("dark_oak_planks", (1.8, .1, .1), "dark_oak_planks"),                          # 横着的，板缝本来就顺着
    ("dark_oak_planks", (1.0, 1.2, .1), "dark_oak_planks"),                         # 门板、匾：不是一根料
    ("dark_oak_planks", (.05, .4, .05), "dark_oak_planks"),                         # 短得看不出缝
    ("crimson_planks", (.2, 2.4, .2), "crimson_planks"),                            # 绯红木去皮后颜色不同
    ("stone", (.2, 2.4, .2), "stone"),
])
def test_the_grain_runs_along_the_timber(state, size, want):
    """板材的贴图只有横缝，立起来就一节深一节浅"""
    assert F.grain(state, size) == want


@pytest.mark.parametrize("state", ["dark_oak_planks[axis=y]", "dark_oak_plank", "oak_leaves"])
def test_a_wrong_material_is_refused_at_once(state):
    """写错的料名、会吃群系色的叶子，登记细件时就报错，不等到整园建完、出图、导出"""
    with pytest.raises(ValueError):
        F.box(F._World(World(0, -64, 0, 4, -56, 4)), state, (1, -60, 1), (.2, 2.4, .2))


def ruined():
    """一段塌了当中三格的墙：两面都做断口、贴旧迹"""
    w = World(-3, -64, -3, 13, -48, 4)
    with w.part("地"):
        w.box(-3, -61, -3, 13, -61, 4, "stone")
    with w.part("墙"):
        cells = wall.run(w, 0, 0, 10, 0, -60, top=7, wear=.6, seed=3, coping=False, broken={4: 1, 5: 2, 6: 1})
        wall.crumble(w, cells)
        wall.age(w, cells, ("north", "south"))
    return w


def test_no_brick_hangs_in_the_air():
    """断口的砖一块压一块：底下是墙、是地，或者搭着下一皮的砖"""
    w = ruined()
    c = corners([d for d in w.displays if d["state"].endswith("brick_slab[type=top]")])
    lo, hi = c.min(1), c.max(1)
    lo[:, 1] = (lo[:, 1] + hi[:, 1]) / 2                                             # 上半砖的贴图：看得见的只有上半截
    cells = lambda a, b: product(*(range(math.floor(p), math.floor(q) + 1) for p, q in zip(a, b)))
    solid = lambda a, b: any(not w.is_air(*q) for q in cells(a, b))
    assert len(c) > 20
    for a, b in zip(lo, hi):
        on = (abs(hi[:, 1] - a[1]) < .06) & (np.minimum(hi, b) - np.maximum(lo, a) > .05)[:, [0, 2]].all(1)
        assert on.any() or solid(a - (0, .06, 0), b - (0, .06, 0)), (a, b)


def test_a_far_clump_is_no_bigger_than_what_it_stands_for():
    """梅叶平铺，一厘米厚：拿厚度去算它遮住多少，几片叶子的替身会放成八米见方的一块板"""
    w, r = World(0, 0, 0, 20, 20, 20), np.random.default_rng(4)
    with w.part("梅叶", SOFT):
        for c in r.uniform(8, 11, (160, 3)):
            F.affine(w, c, *(np.linalg.qr(r.normal(size=(3, 3)))[0] * (r.uniform(.1, .5), .01, r.uniform(.1, .5))).T, "azalea_leaves", anchor=c)
    afar.build(w)
    edge = np.linalg.norm(affine(w.afar)[0], axis=1).max(1)
    assert len(edge) > 10 and edge.max() < 2.2


def test_a_stone_changes_its_coat():
    """大石头三张皮：十二格以内一张，再远换一张，垫底的一直在；一片都不许漏记份量，不然位子一紧就减出窟窿"""
    w = World(0, 0, 0, 20, 20, 20)
    with w.part("石"):
        stone.lay(w, "矶", 10, 6, 10)
    near, under, far = [d for d in w.displays if "swap" in d], [d for d in w.displays if "swap" not in d], w.afar
    assert len(near) > len(far) > len(under) > 50 and all(d["dear"] == stone.DEAR for d in (*near, *under, *far))
    assert {d["swap"][3] for d in near} == {stone.NEAR} and {(d["swap"][3], d["upto"]) for d in far} == {(-stone.NEAR, stone.MID)}
    assert {d["swap"][:3] for d in far} <= {d["swap"][:3] for d in near}                                    # 换上来的一片，底下总有一片换下去


def test_bare_patches_do_not_overlap():
    """几片露砖挨在一起：不叠着贴（叠着在游戏里会闪），当中也不夹一小块白皮"""
    w = World(-3, -64, -3, 43, -48, 4)
    with w.part("墙"):
        cells = wall.run(w, 0, 0, 40, 0, -60, top=7, wear=.9, seed=5)
        wall.age(w, cells, "south")
    c = corners([d for d in w.displays if d["state"].endswith("_bricks") and d["scale"][2] == .012])
    lo, hi = c.min(1)[:, :2], c.max(1)[:, :2]
    got = [(round(4 * x), round(4 * y)) for a, b in zip(lo, hi) for x in np.arange(a[0], b[0] - .01, .25) for y in np.arange(a[1], b[1] - .01, .25)]
    assert len(got) > 60 and len(got) == len(set(got))
    assert not [(x, y) for x, y in got if (x + 1, y) not in got and (x + 2, y) in got]


def test_ivy_clings_to_its_wall():
    """薜荔一片一片贴着墙，不飘出来，也不长到地里去"""
    w = ruined()
    with w.part("藤"):
        bloom.ivy(w, [(x, y, -1, ["south"]) for x in (1, 2) for y in range(-60, -57)])
    c = corners([d for d in w.displays if d["part"] == "藤"])
    assert len(c) > 60 and c[..., 1].min() > -60.1 and c[..., 2].min() > -.3 and c[..., 2].max() < .1
