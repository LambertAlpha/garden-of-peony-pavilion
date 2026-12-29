"""山水与花木：总平面点了名的都有着落，每株该停鸟的树都找得出枝，廊口写错了当场报错"""

import copy

import numpy as np
import pytest

from checks import life
from config import site_plan as P
from core import states as S
from kit.corridor import Corridor
from landscape import fauna


def test_everything_named_in_the_plan_has_a_place(garden):
    assert not life.check(garden)


def test_green_hills_without_azaleas_are_noticed(garden):
    """「遍青山啼紅了杜鵑」（驚夢）：从前把山上的杜鹃全拿掉，验收照样放行"""
    g, w = copy.copy(garden), copy.copy(garden.w)
    g.w, w.g = w, np.where(np.isin(w.g, [i for i, p in enumerate(w.pal) if S.name_of(p) in life.RED]), 0, w.g)
    assert [line for line in life.check(g) if line.startswith("山上的杜鹃只有 0")]


def test_every_bird_tree_can_be_searched(garden):
    """平时找到一株够好的就停，后面几株从来没有轮到过；树一挪就会轮到，那时才出错，整座园子都建不出来"""
    see = fauna.Look(garden)
    for x, z, *_ in P.WILLOWS + [t for t in P.FLOWER_TREES if t[2] == "crab"]:
        assert fauna.perches(see, x, z, garden.ground(int(x), int(z))), f"{x, z} 找不出一处停得下鸟的枝"


def test_a_doorway_beside_the_corridor_is_an_error():
    with pytest.raises(ValueError):
        Corridor([(0, 0), (0, 12)], gaps=[(2, 3)])
