"""网站和园子对得上吗：rebuild.py check --site <网站目录>。只读，网站上一个字也不改。

引文：src 里的 .ts、.tsx，引剧本的句子要在那一齣里逐字找得到。{ text: "…", source: "《驚夢》" }、["…", "《驚夢》", …]、
      刊本那样用「．」断句的一行行（齣名在前头：第十齣　驚夢）、行文里的「……」都认；什么记号也没有的，和剧本只差一两个字也报。
字形：标了齣名的引文，GLYPHS 里这几对字照剧本的原字比。园子的文档核引文时把它们当一个字，网站是给人看的，要写对。
各处：次序和来历（原文、借名、補建）同总平面一致。
园图：重画一张，和网站上的比。不同，就在园子这边跑 rebuild.py map --site <网站目录>。
"""

import json
import re
import tempfile
from functools import lru_cache
from pathlib import Path

from checks import quotes
from config import site_plan as P

GLYPHS = ("捲卷", "鞦秋", "韆千", "菴庵", "綉繡", "挂掛", "闌欄", "沉沈", "䕷蘼")
SAY, FROM = r'["\'`]((?:[^"\'`\\]|\\.)*)["\'`]', r'["\'`]《([^》]+)》["\'`]'
MARKED = (re.compile(rf"text:\s*{SAY},\s*source:\s*{FROM}"), re.compile(rf"\[\s*{SAY},\s*{FROM}"))
SCENE = re.compile(r"第[一二三四五六七八九十]+齣　([㐀-鿿]+)")


def cited(text):
    """[(行号, 引文, 出处)]：标了出处的引文"""
    at = lambda i: text.count("\n", 0, i) + 1
    out = [(at(m.start(1)), m[1], m[2]) for r in MARKED for m in r.finditer(text)]
    for m in re.finditer(r"^.*．.*$", text, re.M):
        if name := [*SCENE.finditer(text, 0, m.start())][-1:]:
            out.append((at(m.start()), re.sub(r"〔.*?〕|<[^>]*>", "", m[0]).strip(), name[0][1]))
    return sorted(out)


def han(s):
    return "".join(c for c in s if quotes.plain(c))


def wrong(text):
    """(核了几句, [(行号, 哪里不对)], [(行号, 字形不对)])"""
    bad, glyph = [], []
    marked = [q for q in cited(text) if q[2] in play()]
    for n, quote, name in marked:
        for part, k in quotes.pieces(quote):
            i = quotes.scenes()[name].find(k)
            if i < 0:
                bad.append((n, f"《{name}》没有「{part}」"))
                continue
            glyph += [(n, f"「{part}」的「{a}」，《{name}》作「{b}」") for a, b in zip(han(part), play()[name][i:]) if a != b and any(a in g and b in g for g in GLYPHS)]
    bad += quotes.wrong(text)                                        # 行文里的「……」，注没注齣名都算
    known = {n for n, *_ in marked}
    for n, line in enumerate(text.split("\n"), 1):
        for part in re.findall(r"[㐀-鿿]{7,}", quotes.QUOTE.sub(" ", line)) if n not in known else ():
            if real := quotes.almost(quotes.plain(part)):
                bad.append((n, f"「{part}」和剧本差几个字：{real}"))
    return len(marked), sorted(set(bad)), glyph


@lru_cache
def play():
    """{齣名: 原文，只去掉标点}。和 quotes.scenes() 一个字对一个字，只是没有归并异体"""
    part = re.split(r"^## 第[一二三四五六七八九十]+齣　(.+)$", quotes.PLAY.read_text(encoding="utf-8"), flags=re.M)[1:]
    return {k.strip(): han(v) for k, v in zip(part[::2], part[1::2])}


def places(folder):
    """网站上各处的次序、来历，和总平面不同的"""
    f = folder / "src/data/buildings.ts"
    if not f.exists():
        return [f"没有 {f.relative_to(folder)}"]
    got = re.findall(rf"stop:\s*{SAY}.*?evidence:\s*{SAY}", f.read_text(encoding="utf-8"), re.S)
    want = [(k, P.BY_KEY[k].source if k in P.BY_KEY else "原文") for k, *_ in P.TOUR]
    got = [(k, v.replace("補", "补")) for k, v in got]
    if [k for k, _ in got] != [k for k, _ in want]:
        return [f"次序不同：网站是 {' '.join(k for k, _ in got)}"]
    return [f"{P.BY_KEY[k].name if k in P.BY_KEY else k}：网站写{a}，总平面是{b}" for (k, a), (_, b) in zip(got, want) if a != b]


def drawing(g, folder):
    """重画园图，说出和网站上那张哪里不同"""
    from render import plan
    with tempfile.TemporaryDirectory() as tmp:
        plan.site(plan.survey(g), tmp)
        new = {f: (Path(tmp) / f).read_text(encoding="utf-8") for f in ("public/plan.svg", "src/data/plan.json")}
    old = {f: (folder / f).read_text(encoding="utf-8") if (folder / f).exists() else "" for f in new}
    out = []
    a, b = (set(t["public/plan.svg"].split("\n")) for t in (old, new))
    if a != b:
        out.append(f"plan.svg 有 {len(b - a)} 条线和现在的园子不同" if a - {""} else "没有 public/plan.svg")
    if old["src/data/plan.json"] != new["src/data/plan.json"]:
        a, b = (json.loads(t["src/data/plan.json"] or "{}").get("stops", {}) for t in (old, new))
        out.append("plan.json 里挪了位置的：" + ("、".join(k for k in b if a.get(k) != b[k]) or "只有图幅"))
    return out


def run(g, folder, partial=False):
    """返回 1 表示有对不上的"""
    folder, fails = Path(folder).expanduser().resolve(), 0
    if not (folder / "src").is_dir():
        raise SystemExit(f"这里不像网站的目录（没有 src）：{folder}")

    def line(name, bad, text=""):
        nonlocal fails
        fails += bool(bad)
        print(("  ✗ " if bad else "  ✓ ") + name + ("　" + text if text else "") + "".join(f"\n      {b}" for b in bad))
    print(f"网站　{folder}")
    n, bad, glyph = 0, [], []
    for f in sorted(p for p in (folder / "src").rglob("*") if p.suffix in (".ts", ".tsx")):
        k, *two = wrong(f.read_text(encoding="utf-8"))
        n += k
        for to, some in zip((bad, glyph), two):
            to += [f"{f.relative_to(folder).as_posix()}:{i}　{why}" for i, why in some]
    line("引文在剧本里逐字找得到", bad, f"核了 {n} 句标了齣名的")
    line("字形照剧本", glyph)
    line("各处的次序与来历同总平面", places(folder))
    if partial:
        print("  · 园图没有比：只建了几处")
    else:
        line("园图是现在这座园子的", drawing(g, folder))
    return int(fails > 0)
