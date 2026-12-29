"""细件看得见才现身：摆的位置一丝不差，看得见的都在场，在场的不太多，亮度和游戏自己算的一样"""
import math
import re
from types import SimpleNamespace

import numpy as np
import pytest
from conftest import PART
from game import place

from config import site_plan as P
from core import light, mount, seen
from core.turn import corners
from core.world import World


def crowd(w, laid, eyes):
    """人站在 eyes 的每一处 (x, y, z, yaw)：[(在场几件, 眼前要画几件)]。1080p、七十度视角"""
    c, o = corners(mount.pieces(w)), np.array(w.o)
    lo, hi, mid, out, th = c.min(1), c.max(1), c.mean(1), [], math.tan(math.radians(35))
    for x, y, z, yaw in eyes:
        p = np.array([x, y, z])
        i = mount.here(laid, p - o)
        n, i = len(i), i[np.linalg.norm(mid[i] - p, axis=1) < laid.far[i]]
        f = np.array([-math.sin(math.radians(yaw)), 0, math.cos(math.radians(yaw))])
        a, u, ok = np.cross(f, (0, 1, 0)), np.array([0., 1, 0]), np.ones(len(i), bool)
        for v in (f, f * th * 16 / 9 + a, f * th * 16 / 9 - a, f * th + u, f * th - u):
            ok &= np.where(v > 0, hi[i] - p, lo[i] - p) @ v > 0
        out.append((n, int(ok.sum())))
    return np.array(out)


def room():
    """石屋一间，半砖封顶，南面开门；屋里一盏八级的灯"""
    w = World(0, 0, 0, 12, 9, 12)
    w.box(0, 0, 0, 12, 0, 12, "stone")
    w.box(2, 1, 2, 8, 4, 8, "stone")
    w.box(3, 1, 3, 7, 4, 7, "air")
    w.box(2, 5, 2, 8, 5, 8, "stone_brick_slab[type=bottom,waterlogged=false]")
    w.box(5, 1, 8, 5, 2, 8, "air")
    w.set(3, 1, 3, "light[level=8]")
    return w


def test_light_follows_the_game():
    w = room()
    glow, sky = light.levels(w)
    assert glow[3, 1, 3] == 8 and glow[5, 1, 3] == 6 and glow[4, 1, 4] == 6                # 每走一格减一级，斜着算两格
    assert sky[0, 1, 0] == 15 and sky[5, 1, 9] == 15                                        # 露天
    assert sky[5, 1, 8] == 14 and sky[5, 1, 6] == 12                                        # 从门口漫进来
    assert sky[5, 4, 5] < 12                                                                # 半砖顶挡得住直下的天光
    w.set(5, 5, 5, "air")
    assert light.levels(w)[1][5, 4, 5] == 15                                                # 揭开一块就照进来


def test_every_piece_comes_back_where_it_was(garden, laid):
    """记号里写的和做法里登记的一件对一件：照游戏读坐标的规矩，位置、大小不差，取景框罩得住，收的时候够得着"""
    ds, seen_ = mount.pieces(garden.w), set()
    c = corners(ds)
    marks = [m for m in laid.marks if '"peony_group"' in m]
    assert len(marks) == len(laid.team) > 100
    heart = [place(m.split()[2:5]) for m in laid.marks if re.search('"peony_(zone|pond|sky)"', m)]
    assert np.abs(heart - laid.zones.heart - garden.w.o).max() < 1e-3
    nums = lambda pat, t: np.array([float(v.rstrip("f")) for v in re.search(pat, t)[1].split(",")])
    for g, (ids, mark) in enumerate(zip(laid.team, marks)):
        at, bits = np.array(place(mark.split()[2:5])), re.findall(r"([a-h]):'([^']*)'", mark)
        assert f'g:"peony_g{g}"' in mark
        assert len(bits) == len(ids) and max(len(t) for _, t in bits) < 65535 and not seen_ & set(ids)            # 一件不多、一件不少、一件不重
        seen_ |= set(ids)
        for i, (_, t) in zip(ids, bits):
            p, d = np.array(place(t.split()[:3])), ds[i]
            assert np.abs(p + nums(r"translation:\[([^\]]+)\]", t) - np.add(d["pos"], d["trans"])).max() < 1e-3 and np.abs(nums(r"scale:\[([^\]]+)\]", t) - d["scale"]).max() < 1e-4
            half, high = float(re.search(r"width:([\d.]+)f", t)[1]) / 2 + .01, float(re.search(r"height:([\d.]+)f", t)[1]) + .01
            assert (np.abs(c[i] - p)[:, [0, 2]] <= half).all() and (c[i][:, 1] >= p[1] - .01).all() and (c[i][:, 1] <= p[1] + high).all()
            assert np.linalg.norm(p - at) < mount.FETCH and f'"peony_g{g}"' in t and (p[[0, 2]] // 16 == at[[0, 2]] // 16).all()       # 和记号在同一个区块里
    assert len(seen_) > .08 * len(ds)


def stand(dist, n, seed=1):
    """随处一站：[(x, 人眼的高, z, 朝哪边)]"""
    r, some = np.random.default_rng(seed), sorted(dist)
    return [(x + .5, h / 16 + 1.62, z + .5, r.uniform(-180, 180)) for x, z, h in (some[i] for i in r.choice(len(some), n, replace=False))]


def fits(h, heart):
    """站在 heart 这一片里，每一件是不是该用的那一档：分远近两档的，只算眼下该用的那一档"""
    r = h.swap[:, 3]
    return (r == 0) | ((np.linalg.norm(h.swap[:, :3] - heart, axis=1) <= np.abs(r)) == (r > 0))


def test_what_you_can_see_is_there(garden, laid, dist):
    """看得见才现身，反过来也要成立：随处一站，看得见的细件按面积算，不在场的平均不过百分之四，最多的地方不过百分之十五"""
    w, lost = garden.w, []
    h = seen.heap(w, mount.pieces(w))
    for *p, _ in stand(dist, 24):
        eye = np.array(p) - np.array(w.o)
        heart = laid.zones.heart[laid.zones.at(eye)] + (0, seen.TALL, 0)
        px = seen.shown(h, eye, at=heart) * laid.some * fits(h, heart)
        i = mount.here(laid, eye)
        i = i[np.linalg.norm(h.mid[i] - eye, axis=1) < laid.far[i]]
        lost.append(1 - px[i].sum() / max(px.sum(), 1))
    assert np.mean(lost) < .04 and max(lost) < .15, f"看得见的面积里平均少了 {np.mean(lost):.1%}，最多 {max(lost):.1%}"


def test_the_rough_sieve_changes_nothing(garden):
    """放线时先拿外接球粗筛，只图快：不筛，一件一件细验，望得见的还是那些、露出的还是那么多"""
    h = seen.heap(garden.w, mount.pieces(garden.w))
    for eye in ((59.5, -58.38, 28.5), (24.6, -58.38, 73.6), (84.5, -58.38, 21.5)):
        eye = np.array(eye) - garden.w.o
        assert np.array_equal(seen.shown(h, eye, 2), seen.shown(h._replace(ball=np.full_like(h.ball, np.inf)), eye, 2))


def test_the_gate_house_is_there_for_whoever_comes_up_the_road(garden, laid):
    """大门外那块空地从园里走不到，人却正是从那儿来的：站在门前，望得见的门厅细件都要在场"""
    ds, eye = mount.pieces(garden.w), np.array((58.5, -58.4, 108)) - garden.w.o
    px = seen.shown(seen.heap(garden.w, ds), eye) * laid.some * [d["part"] == P.BY_KEY["men_ting"].name for d in ds]
    assert (px > 9).sum() > 20 and px[mount.here(laid, eye)].sum() > .96 * px.sum()


def test_a_walk_stays_smooth(garden, laid, dist):
    """随处一站：真客户端开着光影，画一件约两万四千条指令，在场不画的一件约一千六百条；三十帧一帧能花两亿六千万条。

    件数不设上限，最挤的地方慢到十二帧也认；这条只防哪天失手，又翻上去一截
    """
    there, drawn = crowd(garden.w, laid, stand(dist, 200)).T / PART
    cost = 18 + there * .0016 + drawn * .024
    assert cost.mean() < 310, f"平均在场 {there.mean():.0f} 件、眼前 {drawn.mean():.0f} 件，一帧 {cost.mean():.0f} 百万条"
    assert np.percentile(cost, 95) < 650, f"最挤的地方一帧 {np.percentile(cost, 95):.0f} 百万条"


def piece(at, size=(.2, .2, .2), state="stone"):
    return {"pos": at, "trans": (0, 0, 0), "scale": size, "left": (0, 0, 0, 1), "state": state, "light": None}


def hall():
    """一间没有窗的石屋，南面开一扇门；门外一片平地，再远是一道高墙，墙后面走不到"""
    w = World(0, 0, 0, 40, 30, 40)
    w.box(0, 0, 0, 40, 0, 40, "stone")
    w.box(2, 1, 2, 12, 5, 12, "stone")
    w.box(3, 1, 3, 11, 4, 11, "air")
    w.box(7, 1, 12, 7, 2, 12, "air")
    w.box(0, 1, 30, 40, 9, 30, "stone")
    dist = {(x, z, 16): 0 for x in range(41) for z in range(13, 30)} | {(x, z, 16): 0 for x in range(3, 12) for z in range(3, 12)} | {(7, 12, 16): 0}
    return w, dist


def look(w, dist, ds):
    """各件从地上几成的片望得见、从天上几成的片望得见；和最远望得见它的距离；地上的表；地上各片的当中"""
    h = seen.heap(w, ds)
    z = seen.zones(w, h.m, dist)
    see, low = seen.worth(h, z, np.arange(len(ds))) >= 1, np.arange(len(z.heart)) < z.low
    far = [max(np.linalg.norm(z.heart[s & low] + (0, 1.62, 0) - m, axis=1), default=0) for s, m in zip(see, h.mid)]
    return see[:, low].mean(1), see[:, ~low].mean(1), np.array(far), see[:, low], z.heart[low]


def test_two_coats_on_one_face_do_not_hide_each_other():
    """石皮的两档贴着同一张面，远的一张还略高出一线：站在哪里都正好看得见该用的那一张，不能算成叫另一张挡住了"""
    w, dist = hall()
    near, far = (piece((x, 2, 20), size) | {"swap": (20.8, 1.6, 20.8, r)} for x, size, r in ((20.5, (.4, .4, .4), 9), (20.48, (.44, .44, .44), -9)))
    *_, see, heart = look(w, dist, [near, far])
    out = np.linalg.norm(heart[:, [0, 2]] - (20.7, 20.2), axis=1) < 16
    assert see[0].any() and see[1].any() and not (see[0] & see[1]).any()
    assert (see[0] | see[1])[out & (heart[:, 2] > 13)].all()


def test_when_room_runs_out_the_small_ones_go_first():
    """位子不够，照一件露出多大排：两组都过了封顶的门槛，留下露得大的那组，不看谁的编号在前；整行的字照旧排在最前头"""
    n, total = np.array([100, 100, 40]), np.array([[200.], [200.], [8.]])
    see = lambda *much, room=100: mount.choose(n, total, np.array([[4.], [4.], [.1]]), np.array([0, 1]), room, np.array([0, 0, np.inf]), much=np.array(much, float)[:, None])[:, 0].tolist()
    assert see(2.1, 9, .1, room=140) == [False, True, True] and see(9, 2.1, .1, room=140) == [True, False, True]
    assert see(2.1, 9, .1) == [False, False, True]


def test_only_what_sticks_out_counts():
    w, dist = hall()
    w.box(5, 0, 5, 5, 0, 5, "air")                                                          # 地面以下的空腔，顶上再盖住
    w.set(5, 1, 5, "stone")
    ds = [piece((5.4, .4, 5.4)), piece((3.4, 1.4, 11.4)), piece((20.4, 6.4, 34.4)), piece((20.4, 3, 20.4)), piece((20.4, 3, 24.4), (.008, .008, .008)),
          piece((30, 1, 20)), piece((29.98, .98, 19.98), (.24, .24, .24)), piece((20, 3, 28), (.05, .05, .05))]
    low, high, far, _, _ = look(w, dist, ds)
    sealed, corner, behind, open_, tiny, inside, shell, small = range(8)
    assert low[sealed] == high[sealed] == 0 and low[inside] == high[inside] == 0            # 封死的、整个包在别的细件里的，不摆
    assert low[open_] > .6 and low[shell] > .6                                              # 敞着的，四处都望得见
    assert 0 < low[corner] < .35                                                            # 屋角里的，只屋里望得见
    assert low[behind] == 0 and high[behind] > 0                                            # 高墙后头，只有飞起来才看得见
    assert far[tiny] < far[small] < 20 < far[open_]                                         # 越小的，越走近才算看得见


def test_whoever_flies_sees_the_roofs():
    """一起飞就望得见瓦面：从地上望不见的屋顶，离地四五格起就在单子上；落回地上、站在屋里，照旧用地上那片的"""
    w, dist = hall()
    w.displays += [piece((x + .1, 6.05, z + .1)) for x in range(3, 12) for z in range(3, 12)]
    laid = mount.lay(w, "peony", dist)
    on = lambda *eye: len(mount.here(laid, np.array(eye, float)))
    assert on(7.5, 1 + seen.TALL, 7.5) == on(7.5, 1 + seen.TALL, 14.5) == 0                         # 屋里、门前，站在地上
    for eye in ((7.5, 8, 16), (7.5, 9, 7.5), (20, 12, 20), (7.5, 40, 7.5)):                         # 门前五六格高、屋顶上、远处、出了世界顶
        assert on(*eye) == 81, eye


def test_leaves_and_panes_hide_nothing():
    w, dist = hall()
    a = look(w, dist, [piece((20, 1, 20))])[0][0]
    b = look(w, dist, [piece((20, 1, 20)), piece((19.5, .9, 19.5), (1.2, 1.2, 1.2), "cherry_leaves[distance=1,persistent=true,waterlogged=false]")])[0][0]
    assert a == pytest.approx(b, abs=.05)


def test_a_wall_keeps_the_two_sides_apart():
    """屋里的只在屋里（和正对着门的地方）放出来"""
    w, dist = hall()
    _, _, _, see, heart = look(w, dist, [piece((4.4, 2.4, 4.4)), piece((30.4, 2, 20.4))])
    inside = heart[:, 2] < 12
    assert see[0][inside].all() and see[0][~inside].mean() < .2
    assert see[1][~inside].mean() > .8 and see[1][inside].mean() < .5


def test_groups_keep_together_what_is_seen_together():
    """望得见的片一样的归一组，不一样的分开；太多的拆开；要的件数超过上限，先减露得最少的"""
    v = np.zeros((400, 300), np.float32)
    v[:200, :100], v[200:390, 150:] = 5, 2
    todo, team = [np.arange(390)], []
    while todo:
        two = mount._halve(v, k := todo.pop())
        todo, team = (todo + two, team) if two else (todo, team + mount._parts(k))
    assert sorted(i for q in team for i in q) == list(range(390)) and max(map(len, team)) <= mount.MOST and len(team) == 4
    assert all(len({i < 200 for i in q}) == 1 for q in team)
    n = np.array([9000, 9000, 9000, 20])
    see = mount.choose(n, n[:, None] * mount.FAIR * np.array([[5, 5], [2, .5], [3, 3], [.1, .1]]), np.array([[0, 0], [0, 0], [0, 0], [0, mount.MUST]]), np.array([0, 1, 2]), 22000)
    assert see.tolist() == [[True, True], [False, False], [True, True], [False, True]]


def test_words_come_first():
    """位子再紧，认得出的字、整朵的花先放，少一笔就成了错字；认不出的不占先。一定要在场的只是够格，位子不够照样和别的比大小"""
    n, worth, block = np.array([60, 60, 30, 30]), np.array([[9, 9], [4, 4], [.2, 0], [1.1, 1.1]]), np.array([0, 1, 2])
    see = lambda floor, room=100: mount.choose(n, worth * n[:, None] * mount.FAIR, worth / 9, block, room, np.array(floor)).tolist()
    assert see([0] * 4) == [[True, True], [False, False], [False, False], [False, False]]
    assert see([0, 0, np.inf, np.inf]) == [[False, True], [False, False], [True, False], [True, True]]          # 只望得见一笔的，整组也要
    assert see([0, 0, 1, 1]) == see([0] * 4) and see([0, 0, 1, 0], 200) == [[True, True], [True, True], [True, False], [True, True]]


def test_near_and_far_never_stand_together(garden, laid):
    """走近了换真件、走远了换替身的那些，不管哪一片、园里几个人，一小方里只见得到一档"""
    ds, near, far = mount.pieces(garden.w), {}, {}
    for g, ids in enumerate(laid.team):
        q = {ds[i].get("swap") for i in ids}
        assert q == {None} or None not in q and len({r for *_, r in q}) == 1                                    # 一组里不混着换法不同的
        for s in q - {None}:
            (near if s[3] > 0 else far).setdefault((*s[:3], abs(s[3])), []).append(g)
    both = near.keys() & far.keys()
    assert len(both) > 40
    for sees in laid.sees:
        for k in both:
            assert not (sees[near[k]].any(0) & sees[far[k]].any(0)).any(), k


def test_no_stroke_is_lost(garden, laid):
    """匾联只要望得见，一笔不少；园里来多少人都一样"""
    w, home = garden.w, np.full(len(garden.w.displays) + len(garden.w.afar), -1)
    ds = mount.pieces(w)
    for g, ids in enumerate(laid.team):
        home[ids] = g
    sure = np.array([d.get("least", 0) for d in ds], float)
    words = np.flatnonzero(np.array([d.get("one", 0) != 0 for d in ds]) & (home >= 0))
    assert len(words) > 200
    read = seen.worth(seen.heap(w, ds), laid.zones, words, sure) > 0
    full = np.array([np.bincount(home[words], minlength=len(laid.team))]) @ laid.sees[-1] > mount.ROOM[-1] * PART - mount.MOST      # 只抽了一部分来摆，几副联恰好都抽中的地方不算
    for sees in laid.sees:
        assert not (read & ~sees[home[words]] & ~full).any()


def test_a_block_that_mostly_agrees_shares_one_label():
    """一块里大半的片都要的，整块都要，只贴一个标签；差一片也得一片一片贴。照标签读回来，和表上一格不差"""
    worth, block = np.zeros((3, 10)), np.array([0, 10])
    worth[0, :8], worth[1, :7], worth[2, 8:] = 2, 1.5, 3
    see = lambda room: mount.choose(np.full(3, 100), worth * 100 * mount.FAIR, worth * 0, block, room).tolist()
    assert see(300) == [[True] * 10, [True] * 7 + [False] * 3, [False] * 8 + [True] * 2]                         # 八成的片要，整块都放；刚好七成的不算
    assert see(100) == [[True] * 10, [False] * 10, [False] * 10]                                                 # 位子不够，先留给整块都要的
    z, times = SimpleNamespace(block=np.array([0, 4, 7, 12])), np.random.default_rng(1).integers(0, 4, (60, 12))   # 在几张单子上
    times[0], times[1], times[2] = 3, np.where(np.arange(12) == 5, 0, 1), np.where(np.arange(12) == 5, 3, 2)
    got = mount.labels("p", z, [times > i for i in range(3)])
    assert got[0] == ["p_c0", "p_c1", "p_c2"] and got[1] == ["p_a0", "p_a2", "p_x4", "p_x6"] and got[2] == ["p_b0", "p_b1", "p_b2", "p_z5"]
    home = np.repeat(range(3), np.diff(z.block))
    for i in range(3):                                                                                           # 照函数里的读法：人越多，认的字母越少
        read = lambda q, k: any(f"p_{one}{k}" in q or f"p_{block}{home[k]}" in q for one, block in list(zip(*mount.SIGNS))[i:])
        assert [[read(q, k) for k in range(12)] for q in got] == (times > i).tolist()


def test_a_shorter_list_is_part_of_the_longer_one(laid):
    """人多时的单子只从人少时的里头挑：标签就是照这一条省下来的"""
    one, two, more = laid.sees
    assert not (two & ~one).any() and not (more & ~two).any() and more.any()
