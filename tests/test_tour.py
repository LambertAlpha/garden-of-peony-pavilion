"""导览的站位：二十二处各写各的，从那一处的中心量起；写错的、站不住的、离得远的、背着身的要报出来"""
import importlib
import math
from dataclasses import replace

import pytest

from checks import tour, walk
from checks.sight import EYE
from config import site_plan as P

KEYS = [k for k, *_ in P.TOUR if k != "yuan_men"]


@pytest.fixture(scope="module")
def rows(garden, dist):
    return tour.stops(garden, dist)


@pytest.fixture(scope="module")
def stops(rows):
    return {k: at for k, *_, at, _ in rows}


def test_every_place_says_where_to_stand(stops):
    """每一处都写着自己的 STOP，数据包里用的就是它：高低跟着脚下的地走，差不到两格"""
    assert not [k for k in KEYS if not hasattr(importlib.import_module(f"sites.{k}"), "STOP")]
    for key, (x, y, z, *look) in stops.items():
        a, b, c, *want = tour.where(key)
        assert (x, z, *look) == (a, c, *want) and abs(y - b) <= tour.SLACK / 16, key


def test_a_stop_is_measured_from_its_place(monkeypatch):
    """总平面上挪一处，它的站位跟着挪；站在别处看它的（翠轩要站在画船上看），跟着那一处挪"""
    moved = lambda key, by: monkeypatch.setitem(P.BY_KEY, key, replace(s := P.BY_KEY[key], c=(s.c[0] + by, s.c[1])))
    old = {k: tour.where(k) for k in ("mu_dan", "cui_xuan")}
    moved("mu_dan", 3), moved("hua_chuan", 5), moved("cui_xuan", 7)
    assert [tour.where(k)[0] - old[k][0] for k in old] == [3, 5]


def test_feet_are_on_the_ground(garden, stops):
    """站位的高度按脚底算：脚下有东西垫着，身子那两格是空的"""
    w = garden.w
    for key, (x, y, z, *_) in stops.items():
        i, k = int(x // 1), int(z // 1)
        assert w.is_air(i, int((y + EYE) // 1), k), f"{key} 眼睛埋在 {w.name(i, int((y + EYE) // 1), k)} 里"
        assert not w.is_air(i, int((y - .01) // 1), k), f"{key} 悬在半空"


def test_the_walk_goes_forward(stops):
    """荼蘼那一站在架下，不是园门外；牡丹亭那一站和前后两站同在北岸，不隔着湖来回送"""
    x0, z0, x1, z1 = P.BY_KEY["tu_mi"].rect
    x, _, z, *_ = stops["tu_mi"]
    assert x0 <= x <= x1 + 1 and z0 <= z <= z1 + 1
    assert all(stops[k][2] < 40 for k in ("chi_guan", "mu_dan", "shao_yao"))


def test_each_stop_knows_the_way_to_the_next(garden, rows):
    """聊天栏里说「往右手邊走三十五步」：步数不比直线短，也没有绕得离谱；照它说的那边迈出去，六步以内脚下都是地"""
    W = walk.Walk(garden.w)
    assert rows[-1][-1] is None and all(q[-1] for q in rows[:-1])
    for (_, name, *_, (x, y, z, yaw, _), (n, turn)), (*_, (a, _, b, *_), _) in zip(rows, rows[1:]):
        assert -180 <= turn < 180 and math.dist((x, z), (a, b)) - 2 <= n <= 160, name
        dist, *_ = W.explore((math.floor(x), math.floor(z), math.ceil(y)), jumps=False)
        go = math.radians(yaw + turn)
        ahead = [(x - math.sin(go) * r, z + math.cos(go) * r) for r in (1, 2)]
        assert all(any((math.floor(p) + i, math.floor(q) + j) in {k[:2] for k in dist} for i in (-1, 0, 1) for j in (-1, 0, 1)) for p, q in ahead), name


@pytest.mark.parametrize("stop", [(6, 17, 19, 162, -8), (6, -3, 24, 162, -8)])      # 悬在半空；站到湖里
def test_a_stop_nobody_can_stand_on_is_an_error(garden, dist, monkeypatch, stop):
    """站不住就停下来说是哪一处，不悄悄把人送到别的地方"""
    monkeypatch.setattr(importlib.import_module("sites.mu_dan"), "STOP", stop)
    with pytest.raises(ValueError, match="牡丹亭"):
        tour.stops(garden, dist)


@pytest.mark.parametrize("key, name, by, says", [("cui_xuan", "翠軒", (7, 0, 0, 0, 0), "站得太远"), ("mu_dan", "牡丹亭", (0, 0, 0, 180, 0), "没有朝着它看")])
def test_a_stop_far_off_or_facing_away_is_an_error(monkeypatch, key, name, by, says):
    """站得住还不够：挪开七格、转个背身，也要报出是哪一处，别处不跟着报"""
    m = importlib.import_module(f"sites.{key}")
    monkeypatch.setattr(m, "STOP", (*(a + b for a, b in zip(m.STOP, by)), *m.STOP[5:]))
    firm = {(math.floor(x), math.floor(z), math.floor(y * 16)): 0 for x, y, z, *_ in (tour.where(k) for k, *_ in P.TOUR)}                 # 脚下都当作站得住
    with pytest.raises(ValueError, match=f"：{name} {says}") as e:
        tour.stops(None, firm)
    assert str(e.value).count("；") == 0
