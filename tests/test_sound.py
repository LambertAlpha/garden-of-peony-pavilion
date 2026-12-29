"""园子里的声音：响的地方真有来由，轻，只有走近的人听得见，关得掉"""
import re

import numpy as np
import pytest

from checks import tour
from checks.sight import EYE
from config import site_plan as P
from core import sound

# 1.21.4 的声音表（服务器 --reports 导出的 minecraft:sound_event）里查过，名字都在。后头的数是游戏自带的 sounds.json 里还要乘的一道
KNOWN = {"block.amethyst_block.chime": .2, "block.bell.use": 12, "block.water.ambient": 1, "entity.parrot.ambient": .7}
WATER = 2.578                                                                         # 游戏自带的那段水声，照原来的音高放几秒
PLAY = re.compile(r"positioned (\S+\.\S+) (\S+) (\S+\.\S+) run playsound minecraft:(\S+) ambient @a\[distance=\.\.(\d+)\] ~ ~ ~ (\S+) (\S+)$")      # x、z 没有小数点，游戏会挪半格


@pytest.fixture(scope="module")
def fn():
    return sound.functions(P)


def test_sounds_exist_and_are_soft(fn):
    lines = [c for c in fn["sound"] if "playsound" in c]
    got = [PLAY.search(c).groups() for c in lines]
    assert len(got) == len(lines) and {q[3] for q in got} <= KNOWN.keys()
    assert {k for k, *_ in P.sounds()} == set(sound.KINDS) == {"風鈴", "金鈴", "鐘", "水", "鶯"}
    for *_, name, r, loud, tone in got:
        assert .15 <= float(loud) * KNOWN[name] <= .5, name                          # 照乘过以后的算：响了吵人，太轻等于没有
        assert int(r) <= 16 and .5 <= float(tone) <= 2                               # 乘过以后不过一，传十六格；音高游戏只认半倍到两倍


def test_the_water_does_not_stop(fn):
    """每一轮都放，一轮又比那段录音短一点：前一段没完，后一段就接上，当中不哑，也不叠成几层"""
    lines = [c for c in fn["sound"] if "water.ambient" in c]
    assert lines and not any("random_chance" in c for c in lines) and f"schedule function peony:sound {sound.BEAT}t" in fn["sound"]
    assert all(.8 < sound.BEAT / 20 * float(PLAY.search(c)[7]) / WATER <= 1 for c in lines)


def test_sounds_come_from_something(garden):
    """水声在水边，鸟声在枝叶间或檐头，金铃、风铃在真挂着铃的地方，钟在庵里"""
    w = garden.w
    x0, z0, x1, z1 = P.BY_KEY["an_guan"].rect
    span = lambda v, r: range(int(v) - r, int(v) + r + 1)
    around = lambda x, y, z, r: {w.name(a, b, c) for a in span(x, r) for b in span(y, r) for c in span(z, r) if w.inside(a, b, c)}
    fine = lambda *names, of="": np.array([d["pos"] for d in w.displays if any(k in d["state"] for k in names) and d["part"].startswith(of)])
    twigs, bells = fine("leaves", "cherry", "azalea", "vines"), fine("raw_gold_block", of=("池馆", "荼蘼花架"))                    # 花枝柳丝多是细件；别处的金子是廊上的金粉
    chimes = np.array([d["pos"] for make, _, _, ds in garden.made if make == "sites.an_guan:bells" for d in ds])
    for kind, (x, y, z), _ in P.sounds():
        if kind == "水":
            assert "water" in around(x, y, z, 1), (x, z)
        elif kind == "鶯":
            assert np.abs(twigs - (x, y, z)).max(1).min() < 4 or any("leaves" in n or "tile" in n for n in around(x, y, z, 4)), (x, z)
        elif kind == "金鈴":
            assert np.linalg.norm(bells - (x, y, z), axis=1).min() < 1, (x, z)
        elif kind == "風鈴":
            assert np.linalg.norm(chimes - (x, y, z), axis=1).min() < 1, (x, z)
        elif kind == "鐘":
            assert x0 <= x <= x1 + 1 and z0 <= z <= z1 + 1
        else:
            raise AssertionError(f"{kind} 该在哪里响，没有核过")


def test_every_stop_hears_something():
    """导览的每一站都听得见点什么，没有一处是哑的。响度照游戏的算法：乘上自带的那一道，再随远近一路减下去，十六格减到零"""
    far = lambda at, ear: float(np.linalg.norm(np.subtract(at, ear)))
    loud = lambda ear: max((sound.KINDS[k][1] * KNOWN[sound.KINDS[k][0]] * (1 - far(at, ear) / 16) for k, at, r in P.sounds() if far(at, ear) < r), default=0)
    got = {name: loud(np.add(tour.where(key)[:3], (0, EYE, 0))) for key, name, *_ in P.TOUR}
    assert min(got.values()) > .035, {k: round(v, 3) for k, v in got.items() if v <= .035}


def test_it_can_be_switched_off(fn):
    go, off, on = (fn[k] for k in ("sound", "sound_off", "sound_on"))
    hush = next(i for i, c in enumerate(go) if "hush run return" in c)
    assert hush < min(i for i, c in enumerate(go) if "schedule" in c or "playsound" in c)
    assert any("hush set value 1b" in c for c in off) and "schedule clear peony:sound" in off
    assert any("remove" in c and "hush" in c for c in on) and "function peony:sound" in on


def test_nobody_there_nothing_plays(fn):
    """园里没有人的时候，后头那几十句都不走"""
    go = fn["sound"]
    stop = go.index("execute unless entity @a[predicate=peony:here] run return 0")
    assert not any("playsound" in c for c in go[:stop]) and all("playsound" in c for c in go[stop + 1:])
