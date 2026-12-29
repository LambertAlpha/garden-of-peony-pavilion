"""两座房子的屋面互不相碰：一件一件的距离量得准，碰上了要报，整座园子里没有一处；翼角全园一条走线，角上的椽子撒成扇面"""
import copy
import math

import numpy as np
import pytest

from checks import roofs
from core.turn import corners
from core.world import Frame, World
from kit import corridor as C
from kit import roof as R

PAIR = "曲廊亭", "濯缨水阁"                                                # 园里挨得最近的两座
CUBE = np.array(list(np.ndindex(2, 2, 2)), float) - .5                      # 一格见方，八个角的次序照 core.turn.corners


def turned(at, yaw=0, roll=0):
    """先绕南北轴转 roll 度，再绕竖轴转 yaw 度，挪到 at"""
    a, b = math.radians(yaw), math.radians(roll)
    A = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    B = np.array([[math.cos(b), -math.sin(b), 0], [math.sin(b), math.cos(b), 0], [0, 0, 1]])
    return CUBE @ (A @ B).T + at


def lay(**houses):
    """平地上搭几座房子 {名字: 造法}"""
    w = World(-12, -64, -12, 30, -30, 12)
    for name, build in houses.items():
        with w.part(name):
            build(w)
    for part, job in w.later:
        w.cur = part
        job()
    return w


@pytest.mark.parametrize("a, b, far", (
    (turned((0, 0, 0)), turned((1.3, .4, 0)), .3),                                              # 面对面
    (turned((0, 0, 0)), turned((.75, .4, 0)), -.25),                                            # 穿进去了
    (turned((0, 0, 0)), turned((1.1, 0, 1.1), 45), 1.1 * math.sqrt(2) - math.sqrt(.5) - .5),    # 外包盒叠着，其实隔着
    (turned((0, 0, 0), roll=45), turned((1.6, 0, 0), 45), 1.6 - math.sqrt(2)),                  # 棱对着棱，只有叉积那条轴分得开
))
def test_the_gap_between_two_pieces(a, b, far):
    assert roofs.gap(a, b[None])[0] == pytest.approx(far)
    assert roofs.gap(b, a[None])[0] == pytest.approx(far)


@pytest.mark.parametrize("apart, touch", ((1, True), (4, False)))
def test_wing_tips_that_cross_are_reported(apart, touch):
    """两座一样的攒尖亭并排，檐口隔着一格，翼角就叉在一起；隔四格就没事"""
    one = lambda x: lambda w: R.pavilion(Frame(w, x, -61, 0), 5, 6)
    got = roofs.near(lay(**dict(zip(PAIR, (one(0), one(11 + apart))))))
    assert [(g < 0, {a, b}) for g, a, b, _ in got] == [(True, set(PAIR))] * touch


def test_no_two_roofs_touch(garden):
    assert not roofs.near(garden.w)


def test_a_roof_pushed_one_cell_over_is_reported(garden):
    """水阁往东推一格，就碰上曲廊亭"""
    w = copy.copy(garden.w)
    w.displays = [{**d, "pos": [d["pos"][0] + 1, *d["pos"][1:]]} if d["part"] == PAIR[1] else d for d in w.displays]
    assert [{a, b} for _, a, b, _ in roofs.near(w)] == [set(PAIR)]


def test_no_tile_block_shows_from_above(garden):
    assert not roofs.bald(garden.w)


@pytest.mark.parametrize("size, bare", ((None, False), ((.32, .34), False)))
def test_rows_run_out_to_a_gable_without_a_ridge(size, bare):
    """硬山两头有垂脊，瓦垄让出它底下半格；没有垂脊就一直铺到山边。少了瓦垄要报"""
    def build(w):
        sh = R.gable(Frame(w, 0, -61, 0), 4, 4, 6, over=0, style="ying")
        if not size:
            w.displays.clear()
            sh.hem = {-1: 0, 1: 0}
    w = lay(厅=build)
    assert bool(roofs.bald(w)) is bare
    w.displays.clear()
    assert len(roofs.bald(w)) == 81


def test_the_tip_turns_up_without_a_kink():
    """戗脊的梢头一路往上，越走越陡，最后往回卷；哪一节都不硬折"""
    step = np.diff(R.spur((0, 0, 0), (1, 0), .85, .85), axis=0)
    slope = np.degrees(np.arctan2(step[:, 1], step[:, 0]))
    assert (step[:, 1] > 0).all() and slope[0] < 30 and slope[-1] > 90
    assert (np.diff(slope) > 0).all() and np.diff(slope).max() < 40


def bars(w, tall, deep):
    """截面是 tall × deep 的木条，每根两头的中心 (件, 2, 3)"""
    p = corners([d for d in w.displays if d["state"] == "dark_oak_planks"])
    e = p[:, [4, 2, 1]] - p[:, :1]                                         # 长、高、宽
    size = np.linalg.norm(e, axis=2)
    ok = np.isclose(size[:, 1], tall, atol=.002) & np.isclose(size[:, 2], deep, atol=.002)
    mid, half = p[ok].mean(1), e[ok, 0] / 2
    return np.stack([mid - half, mid + half], 1)


def test_all_eight_eaves_lift_towards_the_corners():
    """八角亭和四角亭是一家：每一面的檐口当中平，两头往角上扬"""
    w = lay(曲廊亭=lambda w: R.octagon(Frame(w, 0, -61, 0), 4, 2, 7))
    x, y, z = (bars(w, .33, .09).reshape(-1, 3) - (.5, 0, .5)).T           # 里口木的各个接头，从亭心量起
    way = np.degrees(np.arctan2(z, x))
    rise = lambda deg: (y[np.abs((way - deg + 180) % 360 - 180) < 3] - y.min()).max()
    tip = math.degrees(math.atan2(2.5, 4.5))
    assert max(rise(45 * k) for k in range(8)) < .03
    assert min(rise(90 * k + d) for k in range(4) for d in (tip, 90 - tip)) > .4


@pytest.mark.parametrize("corner", ("nen", "shui"))
def test_corner_rafters_fan_out_from_the_post(corner):
    """屋角的椽子，檐口扬不扬都从角柱头撒开：各在斜脊自己这一边，不和那一面的打叉"""
    w = lay(听雨轩=lambda w: R.xieshan(Frame(w, 0, -61, 0), 7, 5, 6, corner=corner))
    p = (7.5, 5.5) - np.abs(bars(w, .085, .085)[..., [0, 2]] - .5)         # 四个角叠成一个：离两面檐口各多远
    p = np.array([sorted(q, key=min) for q in p])                          # 外头先，里头后
    p = p[p[:, 0].max(1) < 2]
    side = np.sign(p[:, 0, 0] - p[:, 0, 1])
    assert len(p) >= 4 * 2 * 6
    assert (side * (p[:, 1, 0] - p[:, 1, 1]) > -.15).all()


@pytest.mark.parametrize("half", (1, 2))
def test_a_walk_that_ends_on_a_beam_is_boarded_up(half):
    """廊头顶在亭子的枋上（枋是细件，那几格里只有屏障），断面封一层竖板，从望砖到瓦面一处不漏"""
    y = -61 + (3 if half == 1 else 4)
    w = lay(枋=lambda w: w.box(8 - half, y, 9, 8 + half, y + 1, 9, "barrier"), 廊=lambda w: C.corridor(w, [(8, 0), (8, 8)], -61, half=half))
    p = corners([d for d in w.displays if d["state"] == "dark_oak_planks"])
    p = p[(np.abs(p[..., 2] - 9.03) < .04).all(1)]                         # 贴着断面的那几块
    lo, hi = p.min(1), p.max(1)
    for s in np.linspace(-half - 1.4, half + 1.4, 40):
        top = y + (half + 1.5) / 2 + 1 - abs(s) / 2
        for v in (top - .9, top - .5, top - .1):
            assert ((lo[:, 0] <= 8.5 + s) & (hi[:, 0] >= 8.5 + s) & (lo[:, 1] <= v) & (hi[:, 1] >= v)).any(), (s, v)


def test_a_wall_goes_up_to_the_tiles():
    """望砖从墙头上一格起的房子（水阁、池馆的后墙），粉墙接着砌到瓦底，抬头看不见瓦块的里侧"""
    def build(w):
        fr = Frame(w, 0, -61, 0)
        fr.box(-5, 1, -3, 5, 5, -3, "smooth_quartz")
        R.gable(fr, 6, 5, 6, roll=True, wall=3).frame((-4, 5, -2, 3.5))
    w = lay(池馆=build)
    assert all(w.name(x, -55, -3) == "smooth_quartz" for x in range(-4, 5))


def test_the_gable_comes_down_to_the_ceiling():
    """歇山收山的地方，山花脚比望砖高出一截，粉壁要往下接上"""
    got = []
    w = lay(翠轩=lambda w: got.append(R.xieshan(Frame(w, 0, -61, 0), 8, 6, 7, c=3)) or got[0].frame((-5.5, 6.5, -3.5, 4.5)))
    low, foot = got[0].ceil(3), got[0].rg[2][0]
    p = corners([d for d in w.displays if d["state"] == "smooth_quartz"])
    lo, hi = p.min(1), p.max(1)
    assert foot - low > .9
    for x in (-5, 6):                                                      # 两头收山的线，离檐口三格
        near = (np.abs(p[..., 0] - x) < .05).all(1)
        for y in np.linspace(low, foot, 6):
            for z in np.linspace(-2.9, 3.9, 9):
                assert (near & (lo[:, 1] <= y - 54 + 1e-6) & (hi[:, 1] >= y - 54 - 1e-6) & (lo[:, 2] <= z) & (hi[:, 2] >= z)).any(), (x, y, z)
