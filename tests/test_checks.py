"""验收自己也要验：把园子弄坏一处，看管这件事的那一条红不红。只在内存里另抄一份来弄坏，不动 sites/"""
import copy
import re

import numpy as np
import pytest

from checks import must, report, sight, support, walk
from config import site_plan as P
from core.world import BUILD, SOFT, World
from kit import fine as F
from render import plan

Y = P.BY_KEY


# ─────────────────────────── 整座园子，拆掉一样 ───────────────────────────
@pytest.fixture(scope="module")
def good(garden):
    """好园子和在它上头量过的东西"""
    return must.Case(garden)


def ask(g, *names, **known):
    """在这座园子里只问这几条，返回 [(成立?, 实测)]。known 是已经量过的：弄坏的地方不碍着走路，路就沿用好园子的，省几秒"""
    c = must.Case(g)
    vars(c).update(known)
    return [must.RULES[n](c) for n in names]


def spare(g):
    """照抄一座，随便弄坏"""
    g, w = copy.copy(g), copy.copy(g.w)
    g.w, w.g, w.own, w.pal, w._idx = w, w.g.copy(), w.own.copy(), [*w.pal], {**w._idx}
    return g, w


def drop(w, *parts):
    """拆掉这几样"""
    w.g[np.isin(w.own, [w._part_idx[n] for n in parts])] = 0
    w.displays = [d for d in w.displays if d["part"] not in parts]


def fill(w, x0, y0, z0, x1, y1, z1, state):
    """不管是谁的地方，直接填上"""
    (a, b, c), (i, j, k) = w.at_idx(x0, y0, z0), w.at_idx(x1, y1, z1)
    w.g[a:i + 1, b:j + 1, c:k + 1] = w.pid(state)


def fence_off(w, x0, z0, x1, z1):
    """四面砌一圈六格高的石墙"""
    for a in ((x0, z0, x1, z0), (x0, z1, x1, z1), (x0, z0, x0, z1), (x1, z0, x1, z1)):
        fill(w, a[0], P.GRASS + 1, a[1], a[2], P.GRASS + 6, a[3], "stone")


def test_an_empty_garden_fails_and_every_rule_still_speaks(garden, monkeypatch):
    """什么也没建、哪也走不到：每一条都要报，除了量水面和岸线的几条，一条也不许算过"""
    g, w = spare(garden)
    drop(w, *(n for n, k in zip(w.parts, w.kind) if k in (BUILD, SOFT)))
    w.beasts = []
    monkeypatch.setattr(must, "route", lambda g, jumps=True, W=None: (W or walk.Walk(g.w), {}, {}, {}))
    got = must.check(g)
    assert [n for _, n, _ in got] == list(must.RULES)
    assert {n for ok, n, _ in got if ok} <= {"水面大小", "水面有收有放", "岸线曲折", "岸不取直"}


def test_nobody_standing_there_is_not_a_pass(garden, good):
    """圈里一个站位也没有，是量错了地方，不是望不见"""
    names = "一处看全 转过石才见梅 一路不露梅 石前不露梅与坟 水阁东廊也不露梅 断烟中三样都在 先藏后见 处处有回路".split()
    got = ask(garden, *names, see=good.see, way=(good.way[0], {}, {}, {}), flat={})
    assert not [n for n, (ok, _) in zip(names, got) if ok]


def test_a_second_plum_tree_is_noticed(garden):
    """「忽然大梅樹一株」（尋夢）：离大梅树十格、十二格、十六格再种一株，都不是独梅"""
    for far in (10, 12, 16):
        g, w = spare(garden)
        w.displays = w.displays + [{**d, "pos": [d["pos"][0], d["pos"][1], d["pos"][2] + far]} for d in w.displays if d["part"] == "大梅树·花木"]
        assert not ask(g, "一树独梅")[0][0], far


def test_the_plum_shows_once_the_rocks_are_gone(garden, good):
    """湖石一拆，梅树在园门、亭、阑、水阁都望得见"""
    g, w = spare(garden)
    drop(w, "太湖石组")
    assert not any(ok for ok, _ in ask(g, "转过石才见梅", "一路不露梅", "石前不露梅与坟", "水阁东廊也不露梅", "坟前认得出石与梅", way=good.way))


def test_the_ruined_well_must_stand_by_the_trellis_in_plain_sight(garden, good):
    """拆了、搬远了、砌墙挡住了，都要红"""
    g, w = spare(garden)
    drop(w, "断井颓垣")
    assert not ask(g, "断井颓垣在路旁")[0][0]
    x0, z0, x1, z1 = Y["tu_mi"].rect
    g, w = spare(garden)
    fence_off(w, x0 - 1, z0 - 1, x1 + 1, z1 + 1)
    assert not ask(g, "断井颓垣在路旁")[0][0]
    g, w = spare(garden)
    own = w.own == w._part_idx["荼蘼花架"]                                                # 架子往东挪四格
    w.own[own] = 0
    w.own[4:][own[:-4]] = w._part_idx["荼蘼花架"]
    ok, text = ask(g, "断井颓垣在路旁")[0]
    assert not ok and int(re.search(r"离荼蘼架 (\d+) 格", text)[1]) > 2


def test_both_willows_must_hang_outside_the_trellis(garden):
    """「荼蘼外煙絲醉軟」（驚夢）：架口那两株少一株都不行，隔着湖的柳不顶数"""
    for ds in [ds for make, *_, ds in garden.made if make == "kit.plant:willow"][:2]:
        g, w = spare(garden)
        gone = {id(d) for d in ds}
        w.displays = [d for d in w.displays if id(d) not in gone]
        assert not ask(g, "架口有两株柳")[0][0]


def test_a_pit_beside_the_path_is_noticed(garden):
    """临坡的路沿，方块是看不见的：垫在底下的苔土一抽掉，就是一个个一米深的窟窿"""
    assert not sight.pits(garden)
    g, w = spare(garden)
    w.displays = [d for d in w.displays if not (d["part"] == "坡皮" and d["state"] == "moss_block" and abs(d["scale"][1] - .47) < 1e-6)]
    assert max(n for *_, n in sight.pits(g)) > .9


def test_a_missing_boat_is_reported(garden, good):
    g, w = spare(garden)
    drop(w, "画船")
    assert not any(ok for ok, _ in ask(g, "翠轩望画船", "断烟中三样都在", way=good.way, flat=good.flat))


def test_a_view_through_a_crack_is_not_a_view(garden, good):
    """「一处看全」：秋千四面砌墙，只剩墙头上露一点，不算看见"""
    g, w = spare(garden)
    x0, z0, x1, z1 = Y["qiu_qian"].rect
    fence_off(w, x0 - 1, z0 - 1, x1 + 1, z1 + 1)
    assert not ask(g, "一处看全", way=good.way, flat=good.flat)[0][0]


def test_the_wall_and_the_fence_on_the_way_must_be_built(garden, good):
    """《拾畫》一路要真经过篱和断垣，不是图纸上画着就算"""
    for part in ("篱", "断垣", "题名竹"):
        g, w = spare(garden)
        drop(w, part)
        assert not ask(g, "拾画的路", way=good.way)[0][0], part


def test_the_lawn_is_measured_between_the_railing_and_the_rocks(garden):
    """阑与石当中种满了，南边草地再大也不算"""
    g, w = spare(garden)
    a, b = Y["shao_yao"].rect, Y["tai_hu"].rect
    fill(w, a[2] + 1, P.GRASS + 1, a[1], b[0] - 1, P.GRASS + 1, a[3], "azalea")
    assert not ask(g, "石前有草")[0][0]


def test_a_path_is_not_a_lawn(garden, good):
    """阑与石当中踩成了路，路面底下的方块还是草，也不算草地"""
    a, b = (P.BY_KEY[k].rect for k in ("shao_yao", "tai_hu"))
    assert ask(garden, "石前有草")[0][0]
    g, _ = spare(garden)
    g.routes = {**g.routes, "踩出来的": set(P.rect(a[2] + 1, max(a[1], b[1]), b[0] - 1, min(a[3], b[3]) + 2))}
    assert not ask(g, "石前有草")[0][0]


def test_weeds_fish_and_lotus_must_be_there(garden):
    ask_ = lambda g: ask(g, "水里有草有鱼")[0]
    g, w = spare(garden)
    w.beasts = []
    assert not ask_(g)[0] and "没有鱼" in ask_(g)[1]
    g, w = spare(garden)
    w.displays = [d for d in w.displays if d["part"] != "浮叶"]
    assert not ask_(g)[0] and "浮叶 0 件" in ask_(g)[1]
    g, w = spare(garden)
    w.g[np.isin(w.g, [i for i, s in enumerate(w.pal) if "seagrass" in s])] = w.pid("water")
    assert not ask_(g)[0] and "水草 0 格" in ask_(g)[1]


def test_a_broken_tour_is_not_drawn_as_a_line(garden, monkeypatch):
    """画船四面砌上墙：游线报出断在哪两处，下一段仍从前一处接着走；园图不许照样连成一条线"""
    g, w = spare(garden)
    s = Y["hua_chuan"]
    fence_off(w, s.at[0] - 2, s.at[1] - 2, s.at[0] + 2, s.at[1] + 2)
    monkeypatch.setattr(P, "TOUR", [q for q in P.TOUR if q[0] in ("cui_xuan", "hua_chuan", "chi_guan")])
    assert [(a, b, bool(way)) for a, b, way in report.legs(g)] == [("翠轩", "画船", False), ("翠轩", "池馆", True)]
    with pytest.raises(SystemExit, match="翠轩.*画船"):
        plan.tour(g, True)


def test_the_plan_asks_for_parts_by_their_real_names(garden):
    s = plan.Survey(garden)
    assert s.whole and s.cols("太湖石组").any()
    with pytest.raises(KeyError, match="没有这个名字"):
        s.cols("没有这个名字")


# ─────────────────────────── 一小片平地，放一样东西 ───────────────────────────
def yard(n=21):
    """一片石板地，人站在 y=-60"""
    w = World(0, -62, 0, n - 1, -54, n - 1)
    with w.part("地"):
        w.box(0, -62, 0, n - 1, -61, n - 1, "stone")
    return w


def stand(w):
    return walk.Walk(w).explore((1, 1, -60), jumps=False)[0]


def piece(state, size, y, yaw=0, part="东西"):
    """平地当中 (5, 5) 那一格摆一件：size 长宽高 (x, y, z)，y 是它正中离地多高"""
    w = yard()
    with w.part(part):
        F.slab(w, (5.5, -60 + y, 5.5), size, state, yaw)
    return w


def test_nobody_climbs_onto_the_roof():
    """檐口三格高，平地上跳不上去；底下垫两块石头，一级一级就上去了，验收要说得出是哪一处。瓦上再压一格屏障，差出两格，又上不去了"""
    w = yard()
    with w.part("亭"):
        w.box(5, -58, 5, 9, -58, 9, "deepslate_tile_slab[type=bottom]")
    look = lambda: walk.roofs(w, walk.Walk(w).explore((1, 1, -60))[0])
    assert not look()
    with w.part("石"):
        w.set(4, -60, 6, "stone")
        w.box(4, -60, 5, 4, -59, 5, "stone")
    assert look()[0] == (5, 5, "亭")
    with w.part("屏障"):
        w.box(5, -57, 5, 9, -57, 9, "barrier")
    assert not look()


def test_a_well_you_cannot_climb_out_of_is_noticed():
    """四面两格高、当中空着的一口井：从旁边的台子上落得进去，跳不出来。少一面就不算；井底齐着水面，游得开，也不算"""
    def look(y=-60, wet=False):
        w = yard()
        with w.part("竹"):
            w.box(4, -60, 4, 6, -59, 6, "barrier")
            w.box(5, -60, 5, 5, -59, 5, "air")
            w.box(1, -60, 5, 3, -60, 5, "stone")
            w.box(3, -59, 5, 3, -59, 5, "stone_slab[type=bottom]")                 # 一级一级走上井沿
            w.set(5, y, 4, "water" if wet else "air" if y > -60 else "barrier")
        return walk.stuck(walk.Walk(w), walk.Walk(w).explore((1, 1, -60))[0], ())[0]
    assert look() == [(5, 5, -60 * 16)] and not look(y=-59) and not look(wet=True)


def test_a_pond_with_no_way_ashore_is_noticed():
    """水面齐着岸，上得来；低下去两格，四面是直壁，掉进去就只好在里头游。垫一块踏脚的又上得来了"""
    def look(low, step=False):
        w = yard()
        with w.part("池"):
            w.box(0, -60, 0, 20, -58, 20, "stone")
            w.box(8, -60, 8, 14, -58, 14, "air")
            w.box(8, -60, 8, 14, -58 - low, 14, "water")
            if step:
                w.set(8, -60, 11, "stone")
                w.box(8, -60, 10, 8, -59, 10, "stone")
        return walk.stuck(walk.Walk(w), walk.Walk(w).explore((1, 1, -57))[0], P.rect(8, 8, 14, 14))
    assert look(0) == ([], []) and len(look(2)[1]) == 49 and not look(2, step=True)[1]


def test_a_gap_three_wide_is_blocked_wherever_it_is():
    """一堵墙横贯，只留三格宽的口子：口子挪到哪一格都堵得死。口子就在那一处自己跟前，或者再开一个口，就不算"""
    def look(w, *own):
        W = walk.Walk(w)
        dist = W.explore((10, 3, -60), jumps=False)[0]
        here, there = (walk.near(dist, 10, -60, z, 0) for z in (3, 17))
        return must.cuts(W, dist, here, {"那头": (there, [(10, 17, 10, 17), *own])}, (0, 0, 20, 20))
    for x in (4, 5, 6, 7, 8):
        w = yard()
        with w.part("墙"):
            w.box(0, -60, 10, 20, -58, 10, "stone")
            w.box(x, -60, 10, x + 2, -58, 10, "air")
        assert sorted(look(w)["那头"]) == [(a, b) for a in (x - 2, x - 1, x) for b in range(5, 12)]                # 紧贴着墙的里外两边也算
    assert not look(w, (x, 9, x + 2, 11))
    with w.part("墙"):
        w.box(15, -60, 10, 17, -58, 10, "air")
    assert not look(w)


def test_shrubs_and_water_weeds_are_not_ground():
    """杜鹃丛开不开花都走不过去；长着水草的湖底不是干地"""
    for bush in ("azalea", "flowering_azalea"):
        w = yard(5)
        w.box(0, -60, 2, 4, -60, 2, bush)
        assert not [q for q in stand(w) if q[1] >= 2]
    w = yard(5)
    w.box(0, -61, 2, 4, -61, 4, "seagrass")
    assert not [q for q in stand(w) if q[1] >= 2]


def test_a_face_inside_a_mossy_stone_is_noticed():
    """长苔的石头、竹料一样挡脸；枝叶、布幔拨得开"""
    for state, hard in (("mossy_cobblestone", True), ("moss_block", True), ("bamboo_block[axis=x]", True), ("stone", True),
                        ("azalea_leaves[persistent=true]", False), ("white_wool", False), ("moss_carpet", False)):
        w = piece(state, (.5, .3, .5), sight.EYE)
        assert bool(sight.bumps(w, stand(w))) is hard, state


def test_a_stone_above_the_knee_is_noticed():
    """一步迈得上的石块不算，齐大腿的算，离了地横在当中的也算；头顶上的枋子不算"""
    for lo, hi, bad in ((0, .5, False), (0, .9, True), (.7, .9, True), (1.9, 2.2, False)):
        w = piece("andesite", (.7, hi - lo, .5), (lo + hi) / 2, yaw=30)
        assert bool(sight.snags(w, stand(w))) is bad, (lo, hi)


def test_a_table_you_can_walk_through_is_noticed():
    """案面底下没放屏障，人就从桌子当中穿过去；放了，人站不进来。凳子小、石头的皮薄，都不算"""
    w = piece("dark_oak_planks", (1.6, .08, .6), .8)
    assert [q[:2] for q, *_ in sight.ghosts(w, stand(w))] == [(5, 5)]
    w.set(5, -60, 5, "barrier")
    assert not sight.ghosts(w, stand(w))
    for state, size in (("dark_oak_planks", (.4, .08, .4)), ("andesite", (1.6, .08, .6))):
        w = piece(state, size, .8)
        assert not sight.ghosts(w, stand(w)), state


def test_a_stone_you_can_walk_through_is_noticed():
    """占了小半格、齐了膝盖的石头要挡人；一步迈得上的、只占一角的、坡上的苔皮，都不算"""
    for size, part, bad in (((.8, 1., .8), "石", True), ((.8, .5, .8), "石", False), ((.4, 1., .4), "石", False), ((.8, 1., .8), "坡皮", False)):
        w = piece("andesite", size, size[1] / 2, part=part)
        assert bool(sight.rocks(w, stand(w))) is bad, (size, part)


def test_the_bottom_of_the_water_is_mud_moss_or_stone():
    w = yard(9)
    w.box(1, -61, 1, 7, -61, 7, "water")
    w.box(2, -61, 2, 3, -61, 3, "seagrass")
    assert not support.check(w)
    for x, state in ((2, "dirt"), (6, "oak_planks")):
        w.set(x, -62, 2, state)
    assert {q[0] for q in support.check(w)["水底露着泥、苔、石以外的料"]} == {2, 6}


def test_a_hidden_light_must_not_take_the_place_of_a_brick():
    """灯放在屋里、贴着墙、嵌在墙角都行；放进墙身、地面，那一格就是个窟窿"""
    w = yard(9)
    w.box(4, -60, 0, 4, -57, 8, "stone")
    for q in ((2, -59, 4), (3, -60, 0)):
        w.set(*q, "light[level=9]")
    assert not support.check(w)
    for q in ((4, -59, 4), (2, -61, 4)):
        w.set(*q, "light[level=9]")
    assert {q[:3] for q in support.check(w)["看不见的灯占了实心的一格"]} == {(4, -59, 4), (2, -61, 4)}
