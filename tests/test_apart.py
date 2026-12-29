"""叠在一个平面上的面都错开了：大的不动，小的鼓出来一线，前后次序不变，看不见的不管"""
import numpy as np
import pytest

from core import apart, turn
from core.world import World
from kit import fine as F


@pytest.fixture
def w():
    w = World(-3, -64, -3, 13, -48, 4)
    with w.part("地"):
        w.box(-3, -61, -3, 13, -61, 4, "stone")
    w.cur = w._part_idx["地"]
    return w


def top(w):
    return turn.corners(w.displays)[:, :, 1].max(1)


def test_the_small_one_stands_out(w):
    """大小两块板，板面一样高"""
    F.slab(w, (2, -58.05, 0), (.4, .1, .2), "andesite")
    F.slab(w, (2, -58.10, 0), (2, .2, 1), "dark_oak_planks")
    was = turn.corners(w.displays)
    assert len(apart.clash(w)) == 1
    assert apart.build(w)[1:] == (1, pytest.approx(.0018), 0)
    now = turn.corners(w.displays)
    assert np.allclose(now[1], was[1]) and not apart.clash(w)
    assert top(w)[0] - top(w)[1] == pytest.approx(.0018, abs=2e-4)
    assert np.allclose(now[0, :, (0, 2)], was[0, :, (0, 2)], atol=2e-4) and now[0, :, 1].min() == pytest.approx(was[0, :, 1].min(), abs=2e-4)      # 只鼓那一面


@pytest.mark.parametrize("step", [0, .0007, -.0007])
def test_a_pile_keeps_its_order(w, step):
    """八角的柱础是几片方料错着角度叠的，一片比一片高出一线；高得不够的补足，次序不变"""
    for i, q, t in F.slices(.8):
        F.slab(w, (2, -57 + step * i, 0), (.8, .3, t), "smooth_stone", yaw=q)
    was = top(w)
    apart.build(w)
    now = np.sort(top(w))
    assert np.diff(now).min() > .0016 and now[-1] - was.max() < .006
    if step:
        assert (np.argsort(top(w)) == np.argsort(was)).all()


def test_what_nobody_sees_is_left_alone(w):
    """贴着地的那一面、夹在两块当中的那一面，叠在一起也不要紧"""
    F.slab(w, (2, -59.9, 0), (.4, .2, .2), "andesite")
    F.slab(w, (2, -59.8, .1), (1, .4, 1), "stone")
    F.slab(w, (2, -59.5, 0), (3, .2, 3), "dark_oak_planks")
    was = turn.corners(w.displays)
    assert apart.build(w)[1] == 0 and np.allclose(turn.corners(w.displays), was)


def test_a_board_flush_with_the_wall_comes_out(w):
    """贴在方块上的板，和方块的外皮在一个平面上：方块不会动，板鼓出来。背后靠着方块的那种本来就好好的"""
    F.slab(w, (.5, -60.45, .5), (.6, .9, .6), "andesite")                            # 埋在石头里，上皮在 -60.0，正好和石面平
    F.slab(w, (4.5, -59.99, .5), (.6, .02, .6), "andesite")                          # 搁在石面上
    was = top(w)
    assert len(apart.clash(w)) == 1
    apart.build(w)
    assert not apart.clash(w)
    assert top(w) - was == pytest.approx([.0018, 0], abs=1e-4)


def test_twins_and_far_versions(w):
    """一模一样摆在一处的只留一件：正方的料转九十度还是它。枝叶近看远看的两档不会一齐在场，叠着也不管"""
    for yaw in (0, 90, 90):
        F.slab(w, (2, -57, 0), (.3, 1, .3), "oak_wood[axis=y]", yaw=yaw)
    for r in (20, -20):
        F.slab(w, (6, -57, 0), (.3, 1, .3), "azalea_leaves")
        w.displays[-1]["swap"] = (6, -57, 0, r)
    assert apart.build(w)[:2] == (2, 0) and len(w.displays) == 3


def test_slanted_pieces(w):
    """斜切过的瓦也照鼓，鼓完还是原来的样子：四角最多动两三毫米"""
    for k in (0, .6):
        F.affine(w, (2 + .1 * k, -57, .5 * k), (1, .3, .2), (0, .05, 0), (.1, 0, .5), "deepslate_tiles")
    was = turn.corners(w.displays)
    assert apart.clash(w)
    apart.build(w)
    now = turn.corners(w.displays)
    assert not apart.clash(w) and np.abs(now - was).max(2).max() > .001
    assert all(np.linalg.norm(b - a, axis=1).min() < .004 for p, q in zip(now, was) for a in p for b in [q])


def test_taking_a_piece_apart_again(w):
    """换过矩阵再写回去，还是那个平行六面体"""
    F.affine(w, (2, -57, 0), (1, .3, .2), (0, .05, 0), (.1, 0, .5), "stone")
    F.slab(w, (2, -57, 0), (.4, .3, .2), "stone", yaw=30)
    for d in w.displays:
        (M,), (t,) = turn.affine([d])
        turn.again(d, M * 1.5, t - .25)
        (A,), (s,) = turn.affine([d])
        assert np.allclose(A, M * 1.5, atol=2e-4) and np.allclose(s, t - .25, atol=2e-4)
