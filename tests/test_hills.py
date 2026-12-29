"""园里的土山：土坎抹成连着的坡，踩得上去，看不见一截生方块；路从坡里过，边上不立土坎。桥头、踏步都压着真的石头"""

import numpy as np
import pytest

from config import site_plan as P
from core import states as S
from core.turn import corners
from core.world import BUILD
from kit.path import deck_cells
from landscape import bank as B
from landscape import ways

N = B.N


@pytest.fixture(scope="module")
def k(garden):
    return garden.knolls


@pytest.fixture(scope="module")
def span(garden):
    """每件细件的两角 (低, 高) 和它是哪一处的"""
    c = corners(garden.w.displays)
    return c.min(1), c.max(1), np.array([d["part"] for d in garden.w.displays])


def banks(k):
    """土坡上每一道坎：(低的一格, 高的一格, 低的那格贴着坎的一排小格)"""
    has = k.soil | ~np.isnan(np.where(np.isnan(k.foot), np.nan, k.top))
    for i, j in np.argwhere(k.soil):
        for a, b in S.DIRS.values():
            p, q = i + a, j + b
            if 0 <= p < k.n[0] and 0 <= q < k.n[1] and has[p, q] and k.top[p, q] > k.top[i, j] + .1:
                rows = {1: N - 1, -1: 0}
                s = (slice(i * N, i * N + N) if not a else i * N + rows[a], slice(j * N, j * N + N) if not b else j * N + rows[b])
                yield (int(i), int(j)), (int(p), int(q)), s


def test_the_turf_is_never_below_the_ground(k):
    soil = B.big(k.soil)
    assert (k.H[soil] >= B.big(k.top)[soil] - 1e-6).all()


def test_the_turf_climbs_to_the_edge_of_every_bank(k):
    """坡皮贴着坎沿起。土坎的沿上先平着盖过去再往下落，不然一条平直的棱露在外头；路沿上没有盖的，只许落三成"""
    x0, z0, *_ = k.box
    low = [((x0 + i, z0 + j), round(float(gap.max()), 2)) for (i, j), hi, s in banks(k)
           if (gap := np.minimum(k.top[hi], k.roof[s]) - k.H[s]).max() > (.12 if k.soil[hi] else .3)]
    assert not low, f"{len(low)} 处露着坎：{low[:8]}"


def test_where_the_turf_falls_short_moss_hangs_on_the_bank(garden, k):
    """坎角斜碰着路、台基的地方，坡皮叫路沿拦住，够不到坎沿：那一道坎面上另挂着苔片，不露一截直上直下的方块。贴着条石的坎面不用挂"""
    bare, kerb = [], garden.w.kerb
    for i, j in np.argwhere(~np.isnan(k.top)):
        for a, b in S.DIRS.values():
            p, q = int(i) + a, int(j) + b
            if 0 <= p < k.n[0] and 0 <= q < k.n[1] and k.soil[p, q] and k.top[p, q] > k.top[i, j] + .1:
                u, v = (c * N + (N - 1) * (d > 0) if d else np.arange(c * N, c * N + N) for c, d in ((i, a), (j, b)))
                gap = k.top[p, q] - np.where(k.stop[u, v], k.top[i, j], k.H[u, v])
                if gap.max() > .3 and ((int(i), int(j)), (p, q)) not in k.hung and (-a, -b) not in kerb.get((k.box[0] + p, k.box[1] + q), ()):
                    bare.append((k.box[0] + int(i), k.box[1] + int(j), round(float(gap.max()), 2)))
    assert k.hung and not bare, f"{len(bare)} 处坎面光着：{bare[:8]}"


def test_one_climbs_the_hill_without_jumping(garden, k):
    """一格高的坎，脚下都垫着半砖；只有挨着路和铺地、坡皮盖不住的，和长着树的不垫"""
    x0, z0, *_ = k.box
    w, bad = garden.w, []
    for (i, j), hi, _ in banks(k):
        x, z, y = x0 + i, z0 + j, int(k.foot[i, j])
        if k.soil[hi] and k.top[hi] - k.top[i, j] > .5 and k.room(i, j) >= y + .5 and w.is_air(x, y, z) and w.is_air(x, y + 1, z):
            bad.append((x, z))
    assert not bad, f"{len(bad)} 处要跳：{bad[:8]}"


def test_no_bank_stands_right_against_a_path(garden):
    """紧挨着路的土不比路高：坎退后一格，坡才有地方从路边起。平台、踏步边上的除外"""
    g, roads = garden.ground, set().union(*garden.routes.values())
    stairs = {q for q in roads if (y := g(*q)) is not None and "stairs" in garden.w.get(q[0], y + 1, q[1])}
    x0, z0, x1, z1 = P.GARDEN
    bad = []
    for x, z in sorted(roads - stairs):
        for a, b in S.DIRS.values():
            q = x + a, z + b
            if q in roads or not (x0 < q[0] < x1 and z0 < q[1] < z1) or g(*q) is None or g(x, z) is None:
                continue
            built = garden.w.kind[garden.w.own[garden.w.at_idx(q[0], g(*q), q[1])]] == BUILD
            if g(*q) > g(x, z) and not built:
                bad.append((q, (x, z)))
    assert not bad, f"{len(bad)} 处：{bad[:8]}"


def test_the_hills_have_no_cliffs(garden):
    """自然的坡一格最多升一格；高的一头是砌出来的（台基、挡土）不算，低的一头在水边、归水岸管的也不算"""
    w, g, land = garden.w, garden.ground, garden.land
    x0, z0, x1, z1 = P.GARDEN
    bad = []
    for x in range(x0 + 1, x1):
        for z in range(z0 + 1, z1):
            for a, b in ((1, 0), (0, 1)):
                p, q = (x, z), (x + a, z + b)
                if g(*p) is None or g(*q) is None or abs(g(*p) - g(*q)) < 2:
                    continue
                lo, hi = sorted((p, q), key=lambda c: g(*c))
                if not land.low[lo[0] - land.o[0], lo[1] - land.o[1]] and w.kind[w.own[w.at_idx(hi[0], g(*hi), hi[1])]] != BUILD:
                    bad.append((p, q, g(*p), g(*q)))
    assert not bad, f"{len(bad)} 处：{bad[:8]}"


def test_no_hill_stands_in_the_water(garden, k):
    """山脚离水留着平地。土坎紧贴着水，岸就立成一堵两米高的苔墙，顶上裁得笔直"""
    land, (x0, z0, *_) = garden.land, k.box
    wet = lambda x, z: any(land.water[x + a - land.o[0], z + b - land.o[1]] for a in (-1, 0, 1) for b in (-1, 0, 1))
    high = [(x0 + int(i), z0 + int(j)) for i, j in np.argwhere(k.soil & (k.foot > B.TOP))]
    assert high and not [c for c in high if wet(*c)]


def test_no_shrub_is_left_as_a_cube(garden):
    """杜鹃都画成了一丛丛的枝条，园里不剩一方一方的杜鹃块"""
    w = garden.w
    x0, z0, x1, z1 = P.GARDEN
    ids = [i for i, s in enumerate(w.pal) if S.name_of(s) in ("azalea", "flowering_azalea")]
    left = [c for c in (tuple(int(v) + o for v, o in zip(q, w.o)) for q in np.argwhere(np.isin(w.g, ids))) if x0 < c[0] < x1 and z0 < c[2] < z1]
    assert not left, f"{len(left)} 块：{left[:8]}"


def test_stones_on_the_slope_keep_off_the_path(garden, k, span):
    """卧石半埋在坡里，不压着路"""
    roads = set().union(*garden.routes.values())
    lo, hi, part = span
    mine = np.flatnonzero(np.char.startswith(part, "卧石"))
    assert len(mine) > 200
    c = (lo[mine] + hi[mine]) / 2
    assert not roads & {(int(a), int(b)) for a, b in np.floor(c[:, [0, 2]])}
    y = k.at(c[:, 0], c[:, 2])
    assert (lo[mine, 1] < y + .1).mean() > .5, "多半的石头该有一截埋在坡里"


def test_a_stone_bridge_lies_level_on_both_banks(garden, span):
    """石桥的石板搭上两头的岸，和岸上的路一样平，一脚就走过去：没有坎，也不悬空"""
    lo, hi, part = span
    path = np.isin(part, ("路面",))
    for name, (pts, half, kind) in P.BRIDGES.items():
        if kind != "stone":
            continue
        (x0, z), (x1, _) = pts
        slab = (part == name + "·石板") & (abs(hi[:, 1] - P.GRASS - 1.061) < .012)
        assert lo[slab, 0].min() < x0 - .3 and hi[slab, 0].max() > x1 + 1.3, f"{name} 没有搭上岸"
        assert lo[slab, 2].min() > z - half - .1 and hi[slab, 2].max() < z + half + 1.1, f"{name} 桥面宽出去了"
        for x in (x0 - 1, x1 + 1):
            assert all(garden.ground(x, z + i) == P.GRASS for i in range(-half, half + 1)), f"{name} 桥头 x={x} 不是平地"
            beside = path & (lo[:, 0] < x + 1) & (hi[:, 0] > x) & (lo[:, 2] < z + 1) & (hi[:, 2] > z)
            assert beside.any() and hi[beside, 1].max() < P.GRASS + 1.13, f"{name} 桥头 x={x} 有坎"


def test_nobody_falls_through_a_bridge(garden):
    """桥面一格也不许空着：斜着走的木桥擦过画船四周留空的一圈，让开一格就是个洞"""
    for name, (pts, half, _) in P.BRIDGES.items():
        assert not [c for c in deck_cells(pts, half)[0] if garden.w.is_air(c[0], P.GRASS, c[1])], name


def test_every_step_is_faced_with_stone(garden, span):
    """踏步不露原版楼梯的样子：园路上的、各座房基前的，每一块的上半级都盖着石头。毛石厚薄不齐，高出一两指的都算"""
    w, (lo, hi, part), bare = garden.w, span, []
    stone = np.isin(part, ("踏步",))
    steps = ways.stoops(w) | set().union(*(ways.climbs(garden, kind) for kind in ("flag", "moss", "earth")))
    assert len(steps) > 60
    for x, y, z in sorted(steps):
        dx, dz = S.DIRS[S.props_of(w.get(x, y, z))["facing"]]
        c = np.array((x + .5 + dx * .25, z + .5 + dz * .25))                  # 往高处偏一点：正落在上半级当中
        if not (stone & (abs(hi[:, 1] - y - 1.02) < .04) & (lo[:, [0, 2]] < c + .02).all(1) & (hi[:, [0, 2]] > c - .02).all(1)).any():      # 正落在石缝上的也算
            bare.append((x, y, z))
    assert not bare, f"{len(bare)} 级：{bare[:8]}"


def test_the_bank_above_a_flower_bed_is_held_by_stone(garden, span):
    """花圃靠山的一面不露土坎：每一面都贴着条石，坎沿上压着石头"""
    w, (lo, hi, part) = garden.w, span
    assert w.kerb, "芍药圃北面靠着山，该有"
    stone = np.isin(part, ("芍药阑", "牡丹亭"))
    for (x, z), sides in w.kerb.items():
        top = garden.ground(x, z) + 1.012
        for dx, dz in sides:
            c = np.array((x + .5 + dx * .3, z + .5 + dz * .3))
            over = stone & (abs(hi[:, 1] - top) < .03) & (lo[:, [0, 2]] < c).all(1) & (hi[:, [0, 2]] > c).all(1)
            assert over.any(), f"{(x, z)} 朝 {(dx, dz)} 的坎沿上没有压面石"
