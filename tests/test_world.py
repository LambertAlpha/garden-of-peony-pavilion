"""体素世界的权限：房子不能互相覆盖，花木不能长进房子和路"""
from core.world import SOFT, Frame, World


def small():
    return World(-8, -64, -8, 24, -30, 24)


def test_one_building_over_another_is_reported():
    w = small()
    with w.part("甲"):
        w.set(0, -60, 0, "stone")
    with w.part("乙"):
        w.set(0, -60, 0, "bricks")
    assert w.clashes


def test_polite_part_steps_aside_without_a_clash():
    w = small()
    with w.part("甲"):
        w.set(0, -60, 0, "stone")
    with w.part("路", polite=True):
        w.set(0, -60, 0, "bricks")
    assert w.name(0, -60, 0) == "stone" and not w.clashes


def test_plants_keep_out_of_doorways():
    w = small()
    with w.part("门"):
        w.keep_clear(0, -60, 0, 2, -58, 0)
    with w.part("花", SOFT):
        assert not w.set(1, -60, 0, "azalea_leaves[persistent=true]")
    assert w.is_air(1, -60, 0)


def test_plants_that_never_take_root_are_listed():
    """让开是静静的，所以整样都没种上的要列得出来；种上过一格的不算"""
    w = small()
    with w.part("地"):
        w.box(0, -61, 0, 3, -61, 0, "grass_block")
    with w.part("花", SOFT):
        w.set(0, -61, 0, "vine[east=true]")
        w.box(0, -61, 0, 3, -60, 0, "fern")
    assert w.barren() == [("花", "vine", 1)]


def test_frame_turns_positions_and_states_together():
    w = small()
    east = Frame(w, 4, -61, 4, "east")
    east.set(0, 1, 3, "dark_oak_stairs[facing=south]")               # 局部的「朝前」
    assert w.get(7, -60, 4).startswith("dark_oak_stairs[facing=east")


def test_finish_joins_fences_and_buries_grass():
    w = small()
    with w.part("地"):
        w.box(0, -61, 0, 3, -61, 0, "grass_block")
        w.set(1, -60, 0, "stone")
        w.box(2, -60, 0, 3, -60, 0, "dark_oak_fence")
    w.finish()
    assert w.name(1, -61, 0) == "dirt"
    assert "east=true" in w.get(2, -60, 0) and "west=true" in w.get(2, -60, 0)


def test_water_soaks_into_slabs_at_the_edge():
    """两侧临水的半砖会自己进水，再传给下一块；隔着楼梯高的那一面流不过来"""
    w = small()
    with w.part("塘"):
        w.box(0, -62, 0, 4, -62, 4, "stone")
        w.box(0, -61, 0, 4, -61, 4, "stone")
        w.box(1, -61, 1, 3, -61, 1, "water")
        w.set(1, -61, 2, "stone_slab")                      # 北、东两侧是水源
        w.set(2, -61, 2, "water")
        w.set(1, -61, 3, "stone_slab")                      # 只挨着上一块
        w.set(3, -61, 2, "stone_stairs[facing=west]")       # 西面整面挡住，只剩北边一处
    w.finish()
    wet = lambda x, z: "waterlogged=true" in w.get(x, -61, z)
    assert wet(1, 2) and not wet(1, 3) and not wet(3, 2)
