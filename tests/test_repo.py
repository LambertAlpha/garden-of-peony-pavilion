"""仓库是给别人看的：里头没有密码、个人目录、邮箱；读写文本都写明 UTF-8；文档里的链接都通，没有忘了填的空，说的件数没有过时"""
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".git", ".venv", "__pycache__", "output", ".ruff_cache", ".pytest_cache", "logs", ".DS_Store"}
TEXT = {".py", ".md", ".toml", ".json", ".txt", ".yml", ".yaml", ".svg", ".js", ".sh", ".html", ".css", ".properties", ".mcfunction", ""}
FILES = [p for p in ROOT.rglob("*") if p.is_file() and p.suffix in TEXT and p.name != "uv.lock" and not SKIP & set(p.relative_to(ROOT).parts)]
PRIVATE = {
    "密码": re.compile(r"""(?i)(?:pass(?:word|wd)?|密码|密碼|secret|token)["']?\s*[=:：]\s*["']([!-~]{4,})["']|rcon[._]pass\w*\s*=\s*(?!os\.environ)([!-~]{4,})"""),
    "个人目录": re.compile(r"/Users/(?!<)[^/\s\"'<]+|/home/[a-z]\w+|[A-Z]:\\\\?Users\\"),
    "邮箱": re.compile(r"[\w.+-]+@[\w-]+\.\w[\w.]*"),
    "买东西的店和价钱": re.compile(r"[¥￥]\s*\d|激活码"),
}
DOCS = [ROOT / "README.md", ROOT / "AGENTS.md", *(ROOT / "docs").glob("*.md")]
LATER = set()                                                          # 实拍照片，园子建好以后才拍


def text(p):
    return p.read_text(encoding="utf-8")


def test_nothing_private():
    bad = []
    for p in FILES:
        for n, line in enumerate(text(p).split("\n") if p != Path(__file__).resolve() else (), 1):
            bad += [f"{p.relative_to(ROOT)}:{n} {what}" for what, r in PRIVATE.items() if r.search(line)]
    assert not bad, "\n".join(bad)                                                    # 只说在哪一行，不把内容再印一遍


def test_the_scan_sees_what_it_should():
    for what, line in {"密码": 'RCON_PASSWORD = "abcd1234"', "个人目录": 'open("/Users/somebody/a.txt")', "邮箱": "写信到 a.b@example.com", "买东西的店和价钱": "￥88 一个"}.items():
        assert PRIVATE[what].search(line)
    assert PRIVATE["密码"].search("rcon.password=abcd1234") and not PRIVATE["密码"].search("rcon.password=自己起的密码")


def test_text_files_are_read_as_utf8():
    """中文 Windows 默认按 GBK 读。rebuild.py 会自己换成 UTF-8，直接调用这些模块、跑这些测试的时候也要对"""
    call = re.compile(r"\.(?:read_text|write_text)\((?:[^()]|\([^()]*\))*\)")
    bad = [f"{p.relative_to(ROOT)}: {m[0][:60]}" for p in FILES if p.suffix == ".py" and "旧稿" not in p.parts for m in call.finditer(text(p)) if "encoding" not in m[0]]
    assert not bad, "\n".join(bad)


def test_no_blank_is_left_in_the_documents():
    """等量出数来再填的空写作 @@什么@@"""
    bad = [f"{p.relative_to(ROOT)}:{n}" for p in DOCS for n, line in enumerate(text(p).split("\n"), 1) if "@@" in line]
    assert not bad, "、".join(bad)


def pieces(t):
    """文字里说有多少件细件的话：[(原话, 从几件, 不到几件)]。「五十多万件」是五十万到六十万；「五十四万件」写得准，就只认那一万"""
    n = "零一二三四五六七八九"
    for word, ten, one in re.findall(rf"(([{n}]?)十([{n}多来几]?)万件)", t):
        low, more = 10 * n.index(ten or "一"), max(n.find(one or "多"), 0)
        yield word, (low + more) * 10_000, (low + (more + 1 if more else 10)) * 10_000


def test_the_scan_understands_how_many():
    got = list(pieces("五十多万件，早先三十一万件；十来万件，两万件，三万二千件"))
    assert got == [("五十多万件", 500_000, 600_000), ("三十一万件", 310_000, 320_000), ("十来万件", 100_000, 200_000)]


def test_the_number_of_pieces_in_the_documents_is_about_right(garden):
    """全园多少件只说个大概（六十多万件），不抄准数。园子做细了，说法过了时，要报出在哪里"""
    n, said = len(garden.w.displays), [(p.name, *q) for p in [*DOCS, ROOT / "core/mount.py"] for q in pieces(text(p))]
    assert {"README.md", "mount.py"} <= {p for p, *_ in said}
    assert not [f"{p} 说{word}，现在 {n} 件" for p, word, low, high in said if not low <= n < high]


def test_the_table_in_the_plan_is_current():
    """各处坐标的表是算出来的，手改了、忘了重算，都不作数"""
    from render import plan
    assert plan.table() in text(ROOT / "docs/总平面.md"), "uv run rebuild.py map"


def test_links_in_the_documents_work():
    bad = []
    for p in [*DOCS, *(ROOT / "docs/旧稿").glob("*.md")]:
        for link in re.findall(r"\]\(([^)\s]+)\)", text(p)):
            if not re.match(r"[a-z]+:|#", link):
                to = (p.parent / unquote(link.split("#")[0])).resolve()
                if not to.exists() and (not to.is_relative_to(ROOT) or to.relative_to(ROOT).as_posix() not in LATER):
                    bad.append(f"{p.relative_to(ROOT)} → {link}")
    assert not bad, "\n".join(bad)
