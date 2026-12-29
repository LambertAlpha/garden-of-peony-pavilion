"""引剧本的句子逐字核对"""
import pytest

from checks import quotes, site
from config import site_plan as P


def test_play_is_whole():
    assert len(quotes.scenes()) == 55
    assert "牡丹亭畔芍藥欄邊" in quotes.scenes()["驚夢"]


def test_a_quotation_is_looked_up_in_its_own_scene():
    assert quotes.wrong("「牡丹亭畔，芍藥闌邊」（《尋夢》）")
    assert not quotes.wrong("「牡丹亭畔，芍藥闌邊」（《驚夢》）")


@pytest.mark.parametrize("slip, real", [
    ("那荼蘼外煙絲醉軟", "鵑荼蘼外煙絲醉軟"),                                        # 头上多一个字
    ("原來姹紫嫣紅開滿，似這般都付與斷井頹垣", "原來姹紫嫣紅開遍似這般都付與斷井頹垣"),      # 当中错一个字
    ("無人之處，忽見大梅樹一株", "無人之處忽然大梅樹一株"),
    ("似這般付與斷井頹垣", "似這般都付與斷井頹垣"),                                    # 当中漏一个字
    ("朝飛暮捲，雲霞的翠軒；雨絲風片，煙波畫船", "朝飛暮捲雲霞翠軒雨絲風片煙波畫船"),        # 当中多一个字
])
def test_slips_are_caught_without_a_scene_name(slip, real):
    assert [why for _, why in quotes.wrong(f"園中「{slip}」一處")] == [f"「{slip}」和剧本差几个字：{real}"]
    assert not quotes.wrong(f"園中「{real}」一處")


def test_two_ways_of_writing_one_word_are_the_same():
    """网站检查里按剧本原字比的那几对，先要归一以后对得上，才轮得到比字形"""
    assert not [g for g in site.GLYPHS if quotes.plain(g[0]) != quotes.plain(g[1])]


def test_every_quotation():
    bad = [f"{p.name}:{n} {why}" for p in quotes.files() for n, why in quotes.wrong(p.read_text(encoding="utf-8"))]
    assert not bad, "\n".join(bad)


def test_tour_lines_are_in_the_play():
    assert not [(name, line) for _, name, line, scene in P.TOUR if scene and any(k not in quotes.scenes()[scene] for _, k in quotes.pieces(line))]
