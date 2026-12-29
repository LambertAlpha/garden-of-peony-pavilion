"""戏里点了名的陈设：都在、够数、望得见；拿掉哪一样，就得报哪一样。匾联上刻的字也照剧本核"""
import copy
import math
from types import SimpleNamespace

import pytest

from checks import named, quotes
from config import site_plan as P
from config.named import LETTERS, NAMED
from core.world import Frame, World
from garden import ledger
from kit import letters
from kit import timber as T


def without(g, t, left):
    """这一样每件只留 left 件细件的园子。细件只抄名物表上的，数起来快"""
    mine = [ds for make, part, _, ds in g.made if (make, part) == (t.make, t.part)]
    gone = {id(d) for ds in mine for d in ds[left:]}
    return SimpleNamespace(made=g.made, w=SimpleNamespace(displays=[d for *_, ds in g.made for d in ds if id(d) not in gone]))


def test_everything_named_in_the_play_is_there_and_in_sight(garden, dist):
    assert not named.missing(garden)
    assert not named.hidden(garden, dist)


@pytest.mark.parametrize("some", [0, 1])
def test_each_thing_is_missed_once_it_is_gone(garden, some):
    """逐样拿掉：整样没了要报，剩个零头也要报，报的时候写明现有几件、要几件"""
    for t in NAMED:
        left = some * (t.m - 1)
        line = next((q for q in named.missing(without(garden, t, left)) if q.startswith(f"{t.part}的{t.name}")), "")
        assert (f"每样 {left} 件" if left else "不见了") in line and f"每样 {t.m} 件" in line, t


def test_the_least_count_keeps_up_with_the_garden(garden):
    """「至少几件」从前几乎都填 1，绣床剩一件也算在。不得低于现数的四成：东西做细了、忘了改这个数，也会红"""
    assert not [(t.part, t.name, t.m, len(got[-1])) for t, got in named.found(garden) if got and t.m < .4 * len(got[-1])]


def test_a_thing_shut_away_is_not_in_sight(garden, dist):
    """画匣从前嵌在实心的石头里，摆是摆了，哪里也望不见；进不了庵的人，也望不见东房墙上的春容"""
    g, w = copy.copy(garden), copy.copy(garden.w)
    g.w, w.g = w, w.g.copy()
    for d in next(ds for make, *_, ds in g.made if make == "sites.tai_hu:casket"):
        x, y, z = w.at_idx(*(math.floor(v) for v in d["pos"]))
        w.g[x - 1:x + 2, y - 1:y + 2, z - 1:z + 2] = w.pid("stone")
    assert [line for line in named.hidden(g, dist) if "画匣" in line]
    outside = {q: n for q, n in dist.items() if not (q[0] > P.HUA_QIANG[0] and q[1] < P.AN_QIANG[0])}          # 庵的两道院墙以外；东房在院子东南角，不在殿里
    assert [line for line in named.hidden(garden, outside) if "春容" in line]


def test_the_ledger_is_kept_from_outside():
    """记账的那一层只在建园时包着，做法自己不知道，出来原样还回去；字照真刻下去的记"""
    w, was = World(0, -64, 0, 15, -49, 15), (T.plaque, letters.write)
    g = SimpleNamespace(w=w, made=[])
    with pytest.raises(ZeroDivisionError), ledger(g):
        with w.part("牡丹亭"):
            T.plaque(Frame(w, 8, -60, 8, "south"), "牡丹亭", 0, 3, 1)
        raise ZeroDivisionError                                                  # 建到一半出了错，也要还回去
    assert (T.plaque, letters.write) == was
    assert {(make, part, quotes.plain(text)) for make, part, text, _ in g.made} >= {("kit.timber:plaque", "牡丹亭", "牡丹亭"), ("kit.letters:write", "牡丹亭", "牡丹亭")}
    assert all(any(d is q for q in w.displays) for *_, ds in g.made for d in ds)


def test_every_word_cut_on_a_board_is_in_the_play(garden):
    cut = [text for make, _, text, _ in garden.made if make in LETTERS]
    assert not quotes.engraved(cut)
    seen = {quotes.plain(text) for text in cut}
    assert {quotes.plain(k) for k in quotes.BORROWED} <= seen, "短表里有一样已经不刻了"


@pytest.mark.parametrize("slip", ["池館青苔一片青", "芍藥園邊", "壯丹亭", "某年秋"])
def test_a_wrong_character_on_a_board_is_caught(slip):
    assert quotes.engraved(["牡丹亭", slip]) == [quotes.plain(slip)]


def test_a_flag_written_one_character_at_a_time_is_read_as_a_line():
    assert not quotes.engraved(c for c in "東嶽夫人南斗真妃" for _ in range(2))
    assert quotes.engraved(c for c in "東嶽夫人北斗真妃" for _ in range(2)) == ["東嶽夫人北斗真妃"]


@pytest.mark.parametrize("ch", "梢幕主")
def test_a_character_without_strokes_stops_the_build(ch):
    with pytest.raises(KeyError, match=ch):
        letters.strokes(ch)
