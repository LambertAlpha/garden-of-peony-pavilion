"""数据包：分成一份一份以后，次序、内容和原来一条不差；写到哪里都不碰别人的文件；哪台电脑上写出来都一样"""
import json
import os
import re
import subprocess
import sys
from itertools import count
from pathlib import Path

import numpy as np
import pytest

from checks import tour
from config import site_plan as P
from core import export, steps

HERE = Path(__file__).resolve().parent.parent
CALL = re.compile(r"function #?peony:([a-z0-9_/.-]+)")


@pytest.fixture(scope="module")
def pack(garden, dist, laid, tmp_path_factory):
    """整座园子的数据包：(目录, {函数名: 一行行命令})"""
    root = tmp_path_factory.mktemp("数据包") / "peony-garden"
    with pytest.MonkeyPatch.context() as m:
        m.setattr(export.mount, "lay", lambda *_: laid)
        export.to_datapack(garden.w, P, root, tour.stops(garden, dist), dist)
    fns = [p / "data/peony/function" for p in (root, root.with_name(steps.PARTS))]
    return root, {f.relative_to(fn).as_posix().removesuffix(".mcfunction"): f.read_text(encoding="utf-8").splitlines() for fn in fns for f in fn.rglob("*.mcfunction")}


def test_the_heavy_half_is_a_pack_of_its_own(pack):
    """一份一份往下放的那些，两百多兆，常驻内存要一个多 GB：默认只给 2 GB 的单人游戏进去半分钟就崩。所以单成一包，要造才取出来，造完、停下、不肯造，都收回去"""
    root, fn = pack
    size = lambda p: sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    heavy = root.with_name(steps.PARTS)
    assert not (root / "data/peony/function/p").exists() and size(root) < 8_000_000 < size(heavy) and (heavy / "pack.mcmeta").exists()
    out, back = (f'datapack {k} "file/{steps.PARTS}"' for k in ("enable", "disable"))
    assert fn["build"].index(out) < fn["build"].index("function peony:start") and all(fn[k][-1] == back for k in ("done", "stop", "refuse", "lame"))
    assert not [k for k in fn if k.startswith("p/") and any("datapack" in c for c in fn[k])]
    for k in ("stop", "lame", "done"):                                # 「照样造」只管一回：不收回，下一回就不问了
        assert "data remove storage peony:state yes" in fn[k], k


def test_every_function_that_is_called_exists(pack):
    root, fn = pack
    listed = lambda f: {v.removeprefix("peony:") for v in json.loads((root / f"data/{f}.json").read_text(encoding="utf-8"))["values"]}
    parts = set(re.findall(r"schedule function peony:(\S+) 999999s", "\n".join(fn["whole"])))
    calls = {k: set(CALL.findall("\n".join(v))) for k, v in fn.items()}
    called = set().union(*calls.values(), listed("minecraft/tags/function/tick"), listed("minecraft/tags/function/load"))
    assert called | parts <= set(fn) and {"near/tick", "near/load", "near/put8", "near/put1", "near/on", "near/off"} <= called
    # 动工前先问一句「这张表上的都在不在」，所以造园这一路叫到的都得在表上
    way, todo = set(), ["place"]
    while todo:
        if (k := todo.pop()) not in way | {"done"}:
            way.add(k)
            todo += calls[k] - {"build_anyway"}
    assert way | {k for k in fn if k.startswith("h/")} <= parts | {"limits"}
    assert not [k for k in parts if any(c.startswith("$") for c in fn[k])]                             # 带参数的函数排不上，问它等于说它缺了


def test_the_fine_pieces_all_hang_on_markers(laid, pack):
    """细件都收在记号身上，一条常驻的也没有；记号一个不少"""
    cmds = [c for k, v in pack[1].items() if k.startswith("p/") for c in v]
    assert sum(c.startswith("summon marker ") for c in cmds) == len(laid.marks) > 100 and not any("summon block_display" in c for c in cmds)


def test_the_parts_add_up_to_the_whole(garden, laid, pack):
    """一份一份连起来，就是那一长串命令，次序也不变；清空、铺地、放水都不拆开"""
    _, fn = pack
    parts = [fn[k] for k in sorted(k for k in fn if k.startswith("p/"))]
    body = [[c for c in lines if "peony:state" not in c and "actionbar" not in c and not c.startswith("schedule function")] for lines in parts]
    assert [c for b in body for c in b] == export.commands(garden.w, laid=laid)
    assert all(sum(any(re.search(word, c) for c in b) for b in body) == 1 for word in (r"^fill .* air$", r"^kill ", r"^(fill|setblock) .* water$"))
    assert all(len(b) <= 3000 for b in body if steps.kind(b[0], P.GRASS) not in (0, 2))
    for a, b in zip(parts, parts[1:]):                                              # 一份叫下一份，中间不断
        assert "schedule function peony:p/" in a[-1] and a[-1].endswith(f" {steps.REST}t") and "fast" in a[-2]
    assert "peony:done" in parts[-1][-1]


def test_colours_cover_every_cell_once(garden, pack):
    """染水色草色：一次不超过 32768 格（两头照游戏的办法取齐到四的倍数），整块地一格不漏"""
    tiles = [tuple(map(int, c.split()[1:7])) for c in pack[1]["tint"] if c.startswith("$fillbiome")]
    seen = set()
    for a, b, c, d, e, f in tiles:
        lo, hi = [v // 4 * 4 for v in (a, b, c)], [v // 4 * 4 for v in (d, e, f)]
        assert (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) * (hi[2] - lo[2] + 1) <= 32768
        cells = {(x, z) for x in range(a, d + 1) for z in range(c, f + 1)}
        assert not cells & seen
        seen |= cells
    (x0, _, z0), (x1, _, z1) = garden.w.o, garden.w.end
    assert seen == {(x, z) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)}


REGION = re.compile(r"(if|unless) blocks (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (\S+) all")


def answer(lines, g, o):
    """照游戏的规矩走一遍 empty 里比方块的那几句：g 是方块，o 是它的角。格数超了、比到世界外头去的，整句作废，接着走下一句"""
    def same(q):
        lo, hi, to = (np.array(q[i:i + 3]) - o for i in (0, 3, 6))
        n = hi - lo + 1
        if n.prod() > 32768 or min(lo.min(), to.min()) < 0 or (np.maximum(hi, to + n - 1) >= g.shape).any():
            return None
        a, b = (g[p[0]:p[0] + n[0], p[1]:p[1] + n[1], p[2]:p[2] + n[2]] for p in (lo, to))
        return bool((a == b).all())
    for c in lines:
        if "entity" not in c and all(same(list(map(int, q))) == (how == "if") for how, *q in REGION.findall(c)):
            return int(c.split()[-1])


@pytest.mark.parametrize("box", [None, (0, -64, 0, 230, 59, 40), (-7, -64, -90, 5, -58, 110)], ids=["园子", "高的", "窄长的"])
def test_a_bare_field_is_told_from_any_single_block(garden, pack, box):
    """在游戏里动工前先看地：空地说空，哪里多出一块、少了一块都看得见。地再大再高，也不会因为一次比得太多就当成空地"""
    (x0, y0, z0, x1, y1, z1), r = box or (*garden.w.o, *garden.w.end), np.random.default_rng(0)
    lines = steps._empty(x0, y0, z0, x1, y1, z1, P.GRASS, "") if box else pack[1]["empty"]
    g = np.zeros((x1 - x0 + 2, 320 + 64, z1 - z0 + 2), np.uint8)                      # 整个世界的高低
    g[:, :P.GRASS + 64 + 1] = np.arange(1, P.GRASS + 64 + 2)[None, :, None]           # 一层基岩，几层泥，一层草
    assert answer(lines, g, (x0, -64, z0)) == 1
    spots = [(x, y, z) for x in (x0, x1) for y in (y0, P.GRASS, P.GRASS + 1, y1) for z in (z0, z1)]
    for x, y, z in spots + r.integers((x0, y0, z0), (x1 + 1, y1 + 1, z1 + 1), (60, 3)).tolist():
        g[x - x0, y + 64, z - z0] += 100
        assert answer(lines, g, (x0, -64, z0)) == 0, (x, y, z)
        g[x - x0, y + 64, z - z0] -= 100


def test_places_are_written_with_a_point(pack):
    """游戏读到没有小数点的 x、z，会自己挪半格：记号、鱼、声音、传送，写的都带小数点"""
    found = {}
    for lines in pack[1].values():
        for what, x, _, z in re.findall(r"(summon \w+|tp @\w|positioned) (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)", "\n".join(lines)):
            found.setdefault(what, []).append("." in x and "." in z)
    assert set(found) == {"summon marker", "summon tropical_fish", "tp @s", "positioned"} and all(map(all, found.values()))


def test_only_people_in_the_garden_are_moved(pack):
    """传送只有两处：导览（人在园里才送）；动工时站在工地上的人请到门口"""
    root, fn = pack
    moves = {k: [c for c in v if re.search(r"\b(tp|teleport|spreadplayers)\b", c)] for k, v in fn.items()}
    assert {k for k, v in moves.items() if v} == {"place", *(f"to/{k}" for k, *_ in P.TOUR)}
    assert all("@a[predicate=peony:here]" in c for c in moves["place"]) and all("tp @s" in c and "in minecraft:overworld" in c for k in moves if k.startswith("to/") for c in moves[k])
    assert fn["next"][0].startswith("execute unless predicate peony:here run return")
    here = json.loads((root / "data/peony/predicate/here.json").read_text(encoding="utf-8"))
    assert here["predicate"]["dimension"] == "minecraft:overworld"
    hello = json.loads((root / "data/peony/advancement/hello.json").read_text(encoding="utf-8"))
    assert hello["criteria"]["in"]["conditions"]["player"] == [here]


def test_what_was_borrowed_is_given_back(garden, pack):
    """放宽的两个上限、占住的地块，正常造完、半路停下，都还回去"""
    _, fn = pack
    for end in ("done", "halt"):
        assert "function peony:limits with storage peony:state" in fn[end]
    assert "function peony:free" in fn["halt"] and "function peony:free" in fn["stain"] and "function peony:halt" in fn["stop"]
    held = [c.split("forceload add ")[1] for k, v in fn.items() if k.startswith("h/") for c in v]
    freed = [c.split("forceload remove ")[1] for c in fn["free"] if "forceload" in c]
    (x0, _, z0), (x1, _, z1) = garden.w.o, garden.w.end
    assert sorted(held) == sorted(freed) and len(held) == ((x1 >> 4) - (x0 >> 4) + 1) * ((z1 >> 4) - (z0 >> 4) + 1)


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.fixture
def light(garden, monkeypatch):
    """写数据包，细件先不算：只看写到哪里去"""
    monkeypatch.setattr(export.mount, "lay", lambda *_: export.mount.Laid([], []))
    return lambda folder: export.to_datapack(garden.w, P, folder)


def test_other_files_are_never_touched(light, tmp_path):
    mine = tmp_path / "peony-garden"
    light(mine)
    first = tree(tmp_path)
    (mine / "a.jpg").write_bytes(b"a")
    (mine / "data/minecraft/tags/block").mkdir(parents=True)
    (mine / "data/minecraft/tags/block/mine.json").write_text("{}", encoding="utf-8")
    (tmp_path / steps.PARTS / "data/peony/function/p/99.mcfunction").write_text("say 上一版多出来的", encoding="utf-8")
    light(mine)                                                                      # 再导出一回：自己的换新，别人的还在
    now = tree(tmp_path)
    assert now.pop("peony-garden/a.jpg") == b"a" and now.pop("peony-garden/data/minecraft/tags/block/mine.json") == b"{}" and now == first


def test_a_pack_that_was_not_finished_changes_nothing(garden, light, tmp_path, monkeypatch):
    """算细件的时候按 Ctrl+C，写到一半盘满了：上一回写的还是原样，一个文件也不少，也不留下半成品"""
    mine, real = tmp_path / "peony-garden", Path.write_text
    light(mine)
    (tmp_path / steps.PARTS / "data/peony/function/p/99.mcfunction").write_text("say 上一回的", encoding="utf-8")
    first = tree(tmp_path)

    def ctrl_c(*_):
        raise KeyboardInterrupt
    with monkeypatch.context() as m, pytest.raises(KeyboardInterrupt):
        m.setattr(export.mount, "lay", ctrl_c)
        export.to_datapack(garden.w, P, mine)
    assert tree(tmp_path) == first
    for n in (0, 9, 50):
        left = iter(range(n))

        def full(f, *a, **kw):
            if next(left, None) is None:
                raise OSError(28, "No space left on device")
            return real(f, *a, **kw)
        with monkeypatch.context() as m, pytest.raises(SystemExit, match="还是原样"):
            m.setattr(Path, "write_text", full)
            light(mine)
        assert tree(tmp_path) == first and not [*tmp_path.rglob(export.BUSY)]


@pytest.mark.parametrize("old", [True, False], ids=["换旧的", "头一回"])
def test_being_stopped_while_swapping_puts_the_old_one_back(tmp_path, monkeypatch, old):
    """新的换旧的，一样一样搬。在哪一步按 Ctrl+C，都照原路搬回去；停电断在半路，下一回也认得是自己的，重新写全"""
    mine, real = tmp_path / "peony-garden", Path.rename
    new = {"data/peony/function/build.mcfunction": ["say 新的"], "data/garden/b.json": {}, "data/minecraft/tags/function/tick.json": {"values": []},
           "data/minecraft/tags/function/load.json": {"values": []}, "pack.mcmeta": {"pack": 1}, "data/peony/function/p/00.mcfunction": ["say 造"]}
    if old:
        export.write({k: ["旧的"] for k in new} | {"data/peony/function/p/99.mcfunction": ["say 上一回的"]}, mine)
    first = tree(tmp_path)
    for k in count():
        n = count()

        def rename(a, b):
            i = next(n) * 2
            if i == k:                                                                # 正要搬
                raise KeyboardInterrupt
            real(a, b)
            if i + 1 == k:                                                            # 刚搬完
                raise KeyboardInterrupt
        try:
            with monkeypatch.context() as m:
                m.setattr(Path, "rename", rename)
                export.write(new, mine)
            break
        except KeyboardInterrupt:
            assert tree(tmp_path) == first and not [*tmp_path.rglob(export.BUSY)], k
    now, two = tree(tmp_path), [f"{steps.PARTS}/data/peony/function/p/00.mcfunction", f"{steps.PARTS}/pack.mcmeta"]
    assert k == (len(new) + 1) * (4 if old else 2) and now["peony-garden/data/peony/function/build.mcfunction"] == "say 新的\n".encode()          # 说明那一张两边都有
    assert now.keys() == {*(f"peony-garden/{p}" for p in new if "/p/" not in p), *two}
    (mine / export.BUSY / "old/data").mkdir(parents=True)
    (mine / "data/peony").rename(mine / export.BUSY / "old/data/peony")
    export.write(new, mine)
    assert tree(tmp_path) == now


def test_a_folder_with_other_things_is_refused(light, tmp_path):
    (tmp_path / "相册").mkdir()
    (tmp_path / "相册/a.jpg").write_bytes(b"a")
    with pytest.raises(SystemExit, match="已经有别的东西"):
        light(tmp_path / "相册")
    assert tree(tmp_path) == {"相册/a.jpg": b"a"}
    with pytest.raises(SystemExit, match="是一个文件"):
        light(tmp_path / "相册/a.jpg")
    other = tmp_path / "datapacks/别人的包"
    other.mkdir(parents=True)
    (other / "pack.mcmeta").write_text("{}", encoding="utf-8")
    light(tmp_path / "datapacks")                                                    # 指到了放数据包的那一层：在里头另开一个
    with pytest.raises(SystemExit, match="要留给"):
        light(tmp_path / steps.PARTS)
    assert (tmp_path / "datapacks/peony-garden/pack.mcmeta").exists() and tree(other) == {"pack.mcmeta": b"{}"}


def test_files_are_plain_utf8(pack):
    for name, raw in tree(pack[0]).items():
        assert raw.decode("utf-8").endswith("\n") and b"\r" not in raw, name


@pytest.mark.skipif(sys.platform == "win32", reason="Windows 上本来就是这样")
def test_it_starts_on_a_chinese_windows(tmp_path):
    """系统按 GBK 读写文件的时候，rebuild.py 自己换成 UTF-8 重来"""
    env = {**os.environ, "LC_ALL": "zh_CN.GBK", "PYTHONUTF8": "0"}
    code = "import locale; print(locale.getencoding())"
    if "gb" not in subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True).stdout.lower():
        pytest.skip("这台机器没有 GBK 的环境")
    out = subprocess.run([sys.executable, str(HERE / "rebuild.py"), "restore", "--server", str(tmp_path)], env=env, capture_output=True)
    assert "这里没有 server.properties" in out.stderr.decode("utf-8") and out.returncode == 1


def test_it_goes_on_when_it_may_not_step_aside(tmp_path, monkeypatch):
    """降低优先级只是让着别的活，系统不许也照样往下走"""
    import rebuild

    def no(_):
        raise PermissionError(1, "Operation not permitted")
    monkeypatch.setattr(os, "nice", no)
    monkeypatch.setattr(sys, "argv", ["rebuild.py", "restore", "--server", str(tmp_path)])
    with pytest.raises(SystemExit, match="这里没有 server.properties"):
        rebuild.main()
