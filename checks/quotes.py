"""引文对不对：文档和注释里引剧本的句子，都要在剧本里逐字找得到。

剧本全文在 docs/research/peony-pavilion.txt。标了齣名的——「牡丹亭畔，芍藥闌邊」（《驚夢》）、尋夢「轉過鞦韆」这两种写法都认——要在那一齣里找到；
没标齣名、却和剧本里某一句只差一两个字（写错、漏掉、多出）的，多半是记错了，也报出来。别的书（《長物志》《園冶》）不在这里核。省略号断开的句子逐段核。
真刻到匾、联、牌位、竹子上的字不在「」里，另由 engraved 核。
"""
import re
from collections import defaultdict
from functools import lru_cache
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAY = ROOT / "docs" / "research" / "peony-pavilion.txt"
SAME = str.maketrans("躱挂䕷着垜箇裏脚煖艸闌疎牀迴峯遶輭帯旛覩卷於沈菴綉", "躲掛蘼著垛個裡腳暖草欄疏床回峰繞軟帶幡睹捲于沉庵繡")
DROP = str.maketrans({"鞦": "秋", "韆": "千"})
QUOTE = re.compile(r"「((?:[^「」]|「[^「」]*」)+)」")


def plain(s):
    """只留汉字，异体归一"""
    s = s.translate(DROP).translate(SAME)
    return "".join(c for c in s if "㐀" <= c <= "鿿" or c > "\U00020000")


@lru_cache
def scenes():
    """{齣名: 去掉标点的全文}"""
    parts = re.split(r"^## 第[一二三四五六七八九十]+齣　(.+)$", PLAY.read_text(encoding="utf-8"), flags=re.M)[1:]
    return {name.strip(): plain(body) for name, body in zip(parts[::2], parts[1::2])}


def cited(text):
    """[(行号, 引文, 齣名)]：引文后面括号里的齣名优先，其次是紧挨在前面的；几句连着引的共用一个出处"""
    name = "|".join(scenes())
    after = re.compile(rf"^(?:[、，；\s]*「[^」]*」)*[，、\s]*[（(][^）)]*?({name})")
    before = re.compile(rf"({name})[》）)：:，\s]*(?:「[^」]*」[、；\s]*)*$")
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        for m in QUOTE.finditer(line):
            hit = after.search(line[m.end():]) or before.search(line[:m.start()])
            if hit:
                out.append((n, m.group(1), hit.group(1)))
    return out


def pieces(quote):
    """一句引文拆成几段：[(原样, 只留汉字)]"""
    return [(p, plain(re.sub(r"（[^）]*）", "", p))) for p in re.split(r"…+|⋯+|——|──", quote)]


@lru_cache
def whole():
    """(全剧连成一串, {相连的三个字: 在哪几处})"""
    s, at = "　".join(scenes().values()), defaultdict(list)
    for i in range(len(s) - 2):
        at[s[i:i + 3]].append(i)
    return s, at


def almost(k):
    """剧本里和它只差一两个字的那一句：先找相连三个字相同的地方，再和那一带对。一字不差、或者差得远的，都是 None"""
    every, at = whole()
    most = max(1, len(k) // 5)
    if len(k) < 5 or k in every:
        return None
    for i in range(len(k) - 2):
        for j in at.get(k[i:i + 3], ()):
            n, s = nearest(k, every[max(0, j - i - most):j - i + len(k) + most])
            if n <= most:
                return s
    return None


def nearest(k, s):
    """s 里和 k 最像的一截：(差几个字, 那一截)。写错、漏掉、多出一个字都算差一个"""
    row = [(0, j) for j in range(len(s) + 1)]                                    # (差几个字, 从哪儿起)
    for i, a in enumerate(k, 1):
        new = [(i, 0)]
        for j, b in enumerate(s, 1):
            new.append(min((row[j - 1][0] + (a != b), row[j - 1][1]), (row[j][0] + 1, row[j][1]), (new[-1][0] + 1, new[-1][1])))
        row = new
    j = min(range(len(row)), key=lambda j: row[j][0])
    return row[j][0], s[row[j][1]:j]


def wrong(text):
    """核不上的引文：[(行号, 一句话说明)]"""
    out, seen = [], set()
    for n, quote, name in cited(text):
        seen.add((n, quote))
        for part, k in pieces(quote):
            if len(k) >= 2 and k not in scenes()[name]:
                real = [s for s, t in scenes().items() if k in t]
                out.append((n, f"《{name}》没有「{part}」" + (f"，在《{'》《'.join(real)}》" if real else "")))
    for n, line in enumerate(text.split("\n"), 1):
        for m in QUOTE.finditer(line):
            if (n, m.group(1)) in seen:
                continue
            for part, k in pieces(m.group(1)):
                if like := almost(k):
                    out.append((n, f"「{part}」和剧本差几个字：{like}"))
    return out


# 刻上去的字里，剧本找不到的只有这几样
BORROWED = {
    "閨塾": "借齣名（第七齣）", "聽雨軒": "借拙政园的名字", "遠香堂": "借拙政园的名字", "濯纓水閣": "借网师园的名字", "不繫舟": "借石舫的通称",
    "某年春": "补的：竹上题名，原文没说刻的什么", "上巳同遊": "补的：竹上题名，原文没说刻的什么",
}


def engraved(words):
    """匾、联、牌位、竹子上刻的字（建园时记在 Garden.made 里）：要么在剧本里一字不差地找得到，要么在 BORROWED 那张短表里。返回两处都没有的。
    招幡一个字一个字地写，正反两面各写一遍，先连成一句再核"""
    known, said = {plain(k) for k in BORROWED}, []
    for one, run in groupby(map(plain, words), lambda k: len(k) == 1):
        said += ["".join(c for c, _ in groupby(run))] if one else run
    return sorted({k for k in said if k and k not in known and k not in whole()[0]})


def files():
    """要核的文件：在用的文档和代码（旧稿不算）"""
    docs = [*ROOT.glob("docs/*.md"), *ROOT.glob("README*.md")]
    code = [p for d in ("sites", "kit", "landscape", "config", "checks") for p in (ROOT / d).glob("*.py")]
    return [p for p in docs + code if p.exists()]


if __name__ == "__main__":
    import sys
    total = 0
    for p in [Path(a) for a in sys.argv[1:]] or files():
        text = p.read_text(encoding="utf-8")
        total += len(cited(text))
        for n, why in wrong(text):
            print(f"{p.name}:{n}  {why}")
    print(f"核了 {total} 句标了齣名的引文")
