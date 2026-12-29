"""廊：每一间左右对称，栏杆坐槛从柱到柱，过道口上什么也不横着"""

import pytest

from checks import roofs, sight
from checks.report import route
from core.world import GROUND, World
from kit import corridor as C

Y = -61


def lay(pts, **kw):
    """平地上只搭这一条廊"""
    w = World(-6, -64, -6, 26, -40, 26)
    with w.part("地", GROUND):
        w.box(-6, -64, -6, 26, Y, 26, "stone")
    with w.part("廊"):
        c = C.corridor(w, pts, Y, **kw)
    for part, job in w.later:
        w.cur = part
        job()
    return w, c


@pytest.mark.parametrize("half", (1, 2))
@pytest.mark.parametrize("pts", ([(8, 0), (8, 15)], [(8, 15), (8, 0)], [(0, 8), (15, 8)], [(15, 8), (0, 8)]))
def test_both_sides_of_every_bay_face_away_from_the_lane(pts, half):
    """两端的柱子让给过道口以后，头尾两间也还是朝外两侧，不朝过道口"""
    south = pts[0][0] == pts[1][0]
    ends = {(x + (i if south else 0), z + (0 if south else i)) for x, z in pts for i in (-half, half)}
    left, right = ({out for _, out in C.Corridor(pts, half, gaps=ends).spans(s)} for s in (0, 1))
    assert len(left) == len(right) == 1 and left != right
    assert left | right == ({"east", "west"} if south else {"north", "south"})


def walkers(c):
    """廊里走得到的格子，照脚底的高度"""
    return {(x, z, 16 * (Y + 1) + 8 * c.line[c.floor[x, z]][2]) for x, z in c.lane}


CLIMB = [(8, 0, 0), (8, 3, 0), (8, 15, 6), (8, 20, 6)]


@pytest.mark.parametrize("sides", (("seat", "rail"), ("rail", "seat")))
@pytest.mark.parametrize("gaps", ((), ((7, 2), (9, 18)), ((7, 1), (7, 2), (9, 9), (9, 10))))
def test_rails_run_from_post_to_post_and_stop_at_openings(sides, gaps):
    w, c = lay(CLIMB, sides=sides, gaps=gaps)
    assert not sight.glass(w, walkers(c), .2)                             # 有屏障的地方都看得见栏杆
    for side in c.sides:
        for x, z, i, _ in side:
            foot = Y + (c.line[i][2] + 1) // 2 + 1
            if (x, z) not in c.post:
                assert [w.name(x, foot + k, z) for k in (0, 1)] == ["air" if (x, z) in gaps else "barrier"] * 2
    p = sight.corners([d for d in w.displays if d["part"] == "廊"])
    for x, z in gaps:                                                      # 口子上从膝盖到头顶什么也没有
        foot = Y + (c.line[c.floor[x, z]][2] + 1) // 2 + 1
        lo, hi = p.min(1), p.max(1)
        inside = (lo < (x + .95, foot + 1.9, z + .95)).all(1) & (hi > (x + .05, foot + .3, z + .05)).all(1)
        assert not inside.any()


def test_openings_at_the_far_end_do_not_pull_the_beams_across():
    """头一间两侧都开着口：檐枋顺着廊走，不横在过道口上。椽子以下，走道当中什么也没有"""
    w, _ = lay([(8, 0), (8, 9)], sides=("rail", "rail"), gaps=((7, 0), (9, 0)))
    p = sight.corners([d for d in w.displays if d["part"] == "廊"])
    assert not ((p.min(1) < (8.9, Y + 3.35, 2.4)) & (p.max(1) > (8.1, Y + 1.3, .1))).all(1).any()


def test_a_step_right_after_a_corner_keeps_its_whole_eave():
    """第一级叠落紧挨着折角：凹角那一格上下两层瓦，高的一间檐口是齐的，从上面看没有露底的瓦块"""
    w, c = lay([(4, 11, 0), (7, 11, 0), (7, 0, 6)])
    assert set(c.over) == {(5, 9)}
    low, high = (w.get(5, y, 9) for y in (Y + 3, Y + 4))
    assert low.startswith("deepslate_tile_slab[type=top") and high.startswith("deepslate_tile_slab[type=top")
    assert not w.clashes and not roofs.bald(w)


def test_a_bare_barrier_is_reported():
    w = World(-4, -64, -4, 8, -40, 8)
    with w.part("地", GROUND):
        w.box(-4, -64, -4, 8, Y, 8, "stone")
    with w.part("墙"):
        w.box(3, Y + 1, 2, 3, Y + 2, 2, "barrier")
    here = {(2, 2, 16 * (Y + 1))}
    assert [q[:2] for q in sight.glass(w, here)] == [((3, Y + 1, 2), (2, 2))]
    w.set(3, Y + 2, 2, "air")                                              # 只剩脚下一格也一样
    assert sight.glass(w, here)
    w.set(3, Y + 1, 2, "stone")
    assert not sight.glass(w, here)


def test_every_barrier_has_something_to_show_for_it(garden):
    assert not sight.glass(garden.w, route(garden, jumps=False)[1])
