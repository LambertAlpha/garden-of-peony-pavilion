"""屋面：斜瓦片和瓦垄认的是同一张新旧表，苔只长在瓦沟里；八角顶里外两套脊对得上，抬头看不见瓦块"""
import math

import numpy as np
import pytest

from checks.sight import corners
from core import states as S
from core.world import Frame, World
from kit import roof as R

OLD = R.Tiles(wear=.40, moss=.30)


def lay(build):
    w = World(-12, -64, -12, 12, -30, 12)
    with w.part("亭"):
        sh = build(Frame(w, 0, -61, 0))
    for part, job in w.later:
        w.cur = part
        job()
    return w, sh


def home(sh, x, z):
    """屋面上的一点原是哪一格的：翼角把瓦往外撇出一截，先撇回去再取整"""
    sx, sz = (1 if 2 * v > a + b + 1 else -1 for v, a, b in ((x, sh.x0, sh.x1), (z, sh.z0, sh.z1)))
    X, Z = sh.x1 + 1 if sx > 0 else sh.x0, sh.z1 + 1 if sz > 0 else sh.z0
    u, v, o = (X - x) * sx, (Z - z) * sz, 0
    for _ in range(20 if (sx, sz) in sh.wings else 0):
        o = R.flare(max(u, v) + o, *sh.wings[sx, sz])[1]
    return math.floor(X - sx * (u + o)), math.floor(Z - sz * (v + o))


ROOFS = {
    "攒尖": lambda fr: R.pavilion(fr, 5, 6, tiles=OLD),
    "歇山": lambda fr: R.xieshan(fr, 7, 5, 6, tiles=OLD),
    "悬山": lambda fr: R.gable(fr, 5, 5, 6, tiles=OLD),
    "八角": lambda fr: R.octagon(fr, 5, 2, 6, tiles=OLD),
    "单坡": lambda fr: R.lean(fr, -3, 3, 0, 5, 6, tiles=OLD),
}


@pytest.mark.parametrize("name", ROOFS)
def test_moss_grows_in_the_channels_not_as_slabs(name):
    w, sh = lay(ROOFS[name])
    states = [S.name_of(d["state"]) for d in w.displays]
    assert OLD.mossy in sh.kinds.values()
    assert OLD.mossy not in states and "moss_block" in states
    assert not (w.g == w.pid(OLD.mossy)).any()


@pytest.mark.parametrize("name", ("攒尖", "歇山", "悬山", "八角"))
def test_slanted_tiles_match_the_record(name):
    """翼角、出际、八角的斜面用的是斜瓦片：原是哪一格的，就用那一格的瓦"""
    w, sh = lay(ROOFS[name])
    kinds = {OLD.whole(k) for k in (OLD.tile, OLD.old, OLD.faded)}
    ds = [d for d in w.displays if d["state"] in kinds]
    ds = [d for d, k in zip(ds, corners(ds)) if np.ptp(k, axis=0).min() > .02]       # 出际里侧立着的一条窄边贴在隔壁一格的侧面，不算瓦面
    mid = corners(ds).mean(1)
    want = [OLD.whole(sh.shown(*home(sh, x, z))) for x, _, z in mid]
    assert len(ds) > 20 and [d["state"] for d in ds] == want
    assert len(set(want)) == 3


def test_rows_break_where_the_tiles_are_gone():
    """瓦掉了的几格不铺瓦垄"""
    def build(fr):
        sh = R.xieshan(fr, 7, 5, 6, tiles=OLD)
        fr.box(-1, 5, 3, 1, 12, 5, "air")
        return sh
    w, sh = lay(build)
    p = corners([d for d in w.displays if d["state"] in (OLD.curve, OLD.pale)])
    lo, hi = p.min(1), p.max(1)
    assert not ((lo[:, 0] > -.9) & (hi[:, 0] < 1.9) & (lo[:, 2] > 3.2) & (hi[:, 2] < 5.8)).any()


def test_wear_gathers_round_the_sick_corner():
    _, sh = lay(lambda fr: R.xieshan(fr, 7, 5, 6, tiles=R.Tiles(wear=.24, moss=.08, sick=(7, 5))))
    far = {c: math.hypot(c[0] - 7, c[1] - 5) for c in sh.kinds}
    share = lambda cells: np.mean([sh.kinds[c] != OLD.tile for c in cells])
    assert share([c for c in far if far[c] < 4]) > .6 > .3 > share([c for c in far if far[c] > 8])


@pytest.mark.parametrize("n, s", ((5, 2), (4, 1)))
def test_octagon_hips_run_to_the_corners(n, s):
    """八个边长短不等，里头的由戗照样对着八个角"""
    w, sh = lay(lambda fr: R.octagon(fr, n, s, 6))
    k = len(w.displays)
    R.cage8(sh, 1.7)
    ap, half = sh.eight
    c = corners([d for d in w.displays[k:] if d["state"].startswith("stripped_dark_oak_wood[axis=x") and max(d["scale"]) > .5])
    long = c - (.5, 0, .5)
    a = np.degrees(np.arctan2(long[..., 2].mean(1), long[..., 0].mean(1))) % 90
    want = np.degrees([math.atan2(half, ap), math.atan2(ap, half)])
    assert len(a) >= 8 and (np.abs(a[:, None] - want).min(1) < .2).all()


def test_octagon_ceiling_hides_the_tile_blocks():
    """从亭里抬头只见望砖和椽子，瓦块的角不戳下来"""
    w, sh = lay(lambda fr: R.octagon(fr, 5, 2, 6))
    R.cage8(sh, 1.7)
    ap, half = sh.eight
    deep = lambda x, z: ap * (1 - max(abs(x) / ap, abs(z) / ap, (abs(x) + abs(z)) / (ap + half)))           # 离檐口多远
    for x, y, z in sh.B:
        state = w.get(*sh.fr.xyz(x, sh.y0 + y, z))
        if y >= 0 and S.name_of(state) != "air":
            top = max(sh.ceil(deep(x + i, z + k)) for i in (-.5, .5) for k in (-.5, .5))
            assert y + .5 * ("type=top" in state) >= top - .01, (x, y, z)
