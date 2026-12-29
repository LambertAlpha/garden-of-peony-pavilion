"""方块名、属性与原版的连接规则"""
import pytest

from core import states as S


def test_unknown_block_and_property_are_rejected():
    with pytest.raises(S.BadState):
        S.canon("polished_stone")
    with pytest.raises(S.BadState):
        S.canon("oak_stairs[facing=up]")


def test_canon_fills_defaults_and_sorts():
    assert S.canon("lantern") == S.canon("minecraft:lantern[waterlogged=false,hanging=false]")


@pytest.mark.parametrize("k", range(4))
def test_rotation_comes_back(k):
    s = S.canon("dark_oak_stairs[facing=east,half=top,shape=inner_left]")
    assert S.rotate(S.rotate(s, k), 4 - k) == s


def test_stair_corners_follow_vanilla():
    # 楼梯的 facing 是高的一侧；前方一格是转了向的同类楼梯时成内角或外角
    me = S.canon("oak_stairs[facing=north]")
    side = S.canon("oak_stairs[facing=west]")
    air = "air"
    assert S.props_of(S.joined(me, side, air, air, air, air))["shape"] == "outer_left"
    assert S.props_of(S.joined(me, air, air, side, air, air))["shape"] == "inner_left"
    assert S.props_of(S.joined(me, air, air, air, air, air))["shape"] == "straight"


def test_fences_do_not_join_across_wood_families():
    f = S.canon("dark_oak_fence")
    n = S.canon("nether_brick_fence")
    assert S.props_of(S.joined(f, n, air := "air", air, air, air))["north"] == "false"
    assert S.props_of(S.joined(f, S.canon("oak_fence"), air, air, air, air))["north"] == "true"
