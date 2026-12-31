"""核网站：引文抄错、字形写错、次序来历不同、园图过时，都要报得出来"""
import re
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import rebuild
from checks import site
from config import site_plan as P
from render import plan

GOOD = '''
export const BUILDINGS = [
%s
];
''' % "\n".join(f'  {{ stop: "{k}", evidence: "{(P.BY_KEY[k].source if k in P.BY_KEY else "原文").replace("补", "補")}", '
                f'quotes: [{f'{{ text: "{line}", source: "《{scene}》" }}' if scene else ""}] }},' for k, _, line, scene in P.TOUR)
PAGE = '''
const CHECKS = [["雲霞翠軒；雨絲風片，煙波畫船", "《驚夢》", "軒前就是船"]];
<div>第十齣　驚夢</div>
<div>〔旦〕不到園林．怎知春色如許</div>
<div>朝飛暮捲．雲霞翠軒</div>
<div>第二十齣　鬧殤</div>
<div>割取後園．起座梅花菴觀</div>
<p>戲裡說「是花都放了，那牡丹還早」。</p>
<p>原來姹紫嫣紅開遍，似這般都付與斷井頹垣。</p>
'''


@pytest.mark.parametrize("a, b, says", [
    ("雲霞翠軒；", "雲霞翠幕；", "《驚夢》没有「雲霞翠幕"),
    ("不到園林．", "不入園林．", "《驚夢》没有「不入園林"),
    ("朝飛暮捲", "朝飛暮卷", "「卷」，《驚夢》作「捲」"),
    ("梅花菴觀", "梅花庵觀", "「庵」，《鬧殤》作「菴」"),
    ("那牡丹還早", "這牡丹還早", "差几个字"),
    ("原來姹紫嫣紅開遍", "原來奼紫嫣紅開遍", "差几个字"),
    ('《驚夢》", "軒前', '《尋夢》", "軒前', "《尋夢》没有「雲霞翠軒"),
])
def test_slips_are_caught(a, b, says):
    n, bad, glyph = site.wrong(PAGE)
    assert n == 4 and not bad and not glyph
    assert a in PAGE
    _, bad, glyph = site.wrong(PAGE.replace(a, b))
    assert len(bad + glyph) == 1 and says in (bad + glyph)[0][1]


def test_same_scene_same_length():
    """逐字比字形，靠的是两份文本一个字对一个字"""
    assert all(len(site.play()[k]) == len(v) for k, v in site.quotes.scenes().items())


@pytest.fixture(scope="module")
def now(garden):
    """园图的各层线条，量一遍够几条测试用"""
    return plan.survey(garden)


def test_the_map_in_the_documents_is_current(now, tmp_path):
    """字要一样；数字差一两个末位算同：换一台机器，sin、cos 的末位不一定一样"""
    plan.svg(now, tmp_path / "a.svg")
    new, old = (f.read_text(encoding="utf-8") for f in (tmp_path / "a.svg", Path(__file__).parent.parent / "docs/site-plan.svg"))
    num = re.compile(r"-?\d+(?:\.\d+)?")
    assert num.sub("#", new) == num.sub("#", old), "uv run rebuild.py map"
    assert max((abs(float(a) - float(b)) for a, b in zip(num.findall(new), num.findall(old), strict=True)), default=0) < .021, "uv run rebuild.py map"


@pytest.mark.parametrize("out, web", [(None, None), ("a.svg", "网站")])
def test_a_map_of_a_few_places_never_replaces_the_real_one(out, web):
    """只建几处画出来的图缺着别处：不写 --out 就会盖掉文档里的那张，带着 --site 就会盖掉网站上的"""
    with pytest.raises(SystemExit, match="--out"):
        rebuild.draw(SimpleNamespace(only="mu_dan", out=out, site=web))


def test_roofs_on_the_map_have_no_patches(garden):
    """认漏了一种瓦，屋面上就空出一个个小洞"""
    s = plan.Survey(garden)
    for name in [q.name for q in P.SITES + P.EXTRAS] + list(garden.walks):
        h = s.roof(name)
        if h is not None:
            out = np.pad(h < 0, 1, constant_values=True)
            n, edge = int(out.sum()), {(0, 0)}
            while edge:
                for c in edge:
                    out[c] = False
                edge = {(x + a, z + b) for x, z in edge for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)) if 0 <= x + a < out.shape[0] and 0 <= z + b < out.shape[1] and out[x + a, z + b]}
            assert n > 1000 and out.sum() <= 3, name


def test_the_whole_check(garden, now, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(plan, "survey", lambda _: now)                                # 园子没有变，量一遍就够
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "src/app").mkdir()
    (tmp_path / "src/app/page.tsx").write_text(PAGE, encoding="utf-8")
    data = tmp_path / "src/data/buildings.ts"
    data.write_text(GOOD, encoding="utf-8")
    plan.site(now, tmp_path)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert site.run(garden, tmp_path) == 0 and "✗" not in capsys.readouterr().out
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before          # 只读

    svg = tmp_path / "public/plan.svg"
    svg.write_text(svg.read_text(encoding="utf-8").replace("Q", "L", 1), encoding="utf-8")
    where = tmp_path / "src/data/plan.json"
    where.write_text(where.read_text(encoding="utf-8").replace("mu_dan", "mu_dan_old", 1), encoding="utf-8")
    data.write_text(GOOD.replace('stop: "xiao_ting", evidence: "原文"', 'stop: "xiao_ting", evidence: "借名"'), encoding="utf-8")
    assert site.run(garden, tmp_path) == 1
    out = capsys.readouterr().out
    assert "plan.svg 有 1 条线" in out and "挪了位置的：mu_dan" in out and "小庭深院：网站写借名，总平面是原文" in out
    shutil.rmtree(tmp_path / "public")
    assert site.run(garden, tmp_path, partial=True) == 1 and "园图没有比" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="不像网站"):
        site.run(garden, tmp_path / "public")
