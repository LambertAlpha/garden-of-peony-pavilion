"""建进别人的服务器：看地、备份、出岔子时把动过的还回去。对面是 tests/fake.py 里的假服务器"""
import hashlib
import json
import re
import shutil
import signal
from pathlib import Path

import pytest

from config import site_plan as P
from core import anvil, export, mount, rcon, server, steps
from core.export import to_server, verify
from core.world import WATER, World
from tests.fake import Save, Server


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    for k in ("HOST", "PORT", "PASSWORD"):
        monkeypatch.delenv(f"PEONY_RCON_{k}", raising=False)
    monkeypatch.setattr(server.time, "sleep", lambda _: None)


@pytest.fixture(scope="module")
def w():
    """一座小园子：一方地、一池水、一间小屋、一块匾"""
    w = World(-8, -64, -8, 23, -40, 23)
    with w.part("地"):
        w.box(-8, -64, -8, 23, -64, 23, "bedrock")
        w.box(-8, -63, -8, 23, -62, 23, "dirt")
        w.box(-8, -61, -8, 23, -61, 23, "grass_block")
    with w.part("水", WATER):
        w.box(2, -61, 2, 5, -61, 5, "water")
    with w.part("屋"):
        w.box(10, -60, 10, 14, -57, 14, "stone_bricks")
        w.set(12, -56, 12, "lantern")
        w.box(10, -56, 10, 10, -56, 14, "dark_oak_fence")
    return w.finish() or w


def files(folder, but="command_storage_peony.dat"):
    """整个存档的指纹：{相对路径: 内容}。园子自己记事的那一份不算；but 写空，就连它也算"""
    return {str(p.relative_to(folder)): hashlib.md5(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*")) if p.is_file() and p.name != but}


def restored(s):
    """自动保存开着，没有留下排着队的函数，peony:state 里没有留下半截的东西"""
    return s.autosave and not {"step", "yes", "keep", "fast", "probe"} & set(s.save.state)


def ctrl_c(*_):
    raise KeyboardInterrupt


def link(a, b):
    try:
        a.symlink_to(b, target_is_directory=True)
    except OSError:
        pytest.skip("这台机器不许建软链接")


CHEST = {"id": "minecraft:chest", "x": 3, "y": -60, "z": 7, "Items": [{"id": "minecraft:diamond", "count": 5}]}


def test_empty_land_is_built_and_backed_up(w, tmp_path, capsys):
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", players=2) as s:
        before = files(s.save.dir)
        assert to_server(w, P, s.home, tmp_path / "备份") == 0
    out = capsys.readouterr().out
    assert "不同 0 格" in out and "重启一次服务器" in out                          # 头一回放数据包，水色草色要等重启
    assert restored(s) and s.said("tick sprint 1")                                 # 有人在线也要替它拨钟
    one, = (tmp_path / "备份").iterdir()
    assert one.name.startswith("world-") and files(one).keys() == before.keys() | {server.SLIP}
    assert anvil.level(one)["DataVersion"] == server.DATA
    slip = json.loads((one / server.SLIP).read_text(encoding="utf-8"))               # 夹着一张小条，说明白是哪台服务器的、造园以前还是以后；只夹在备份里
    assert slip["server"] == str(s.home.resolve()) and slip["what"] == "造园以前的样子" and not (s.save.dir / server.SLIP).exists()


def test_a_second_build_needs_no_force(w, tmp_path, capsys):
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", registered=True) as s:
        assert to_server(w, P, s.home) == 0
        assert "水色草色都染上了" in capsys.readouterr().out
        assert to_server(w, P, s.home) == 0
        assert "没有人添改过" in capsys.readouterr().out
        s.save.set(0, -60, 0, "cobblestone")                                       # 后来有人在园里垒了一块石头
        assert to_server(w, P, s.home) == 1 and "添改过 1 格" in capsys.readouterr().out


@pytest.mark.parametrize("put, says", [
    (lambda s: s.set(1, -60, 1, "oak_planks", 4, -57, 4), "64 格别的方块"),
    (lambda s: s.boxes.append(CHEST), "箱子 (3, -60, 7)"),
    (lambda s: s.being("villager", 5, -60, 5), "村民 1"),
    (lambda s: s.being("cow", 5, -60, 5, CustomName='"阿花"'), "cow 1"),
    (lambda s: s.being("item_frame", 5, -59, 5), "物品展示框 1"),
], ids=["房子", "箱子", "村民", "起过名的牛", "画框"])
def test_other_peoples_things_stop_it(w, tmp_path, capsys, put, says):
    (tmp_path / "s").mkdir()
    save = Save(tmp_path / "s" / "world")
    put(save)
    save.save()
    with Server(tmp_path / "s", save) as s:
        before = files(save.dir)
        assert to_server(w, P, s.home, tmp_path / "备份") == 1
        out = capsys.readouterr().out
        assert says in out and "--force" in out and files(save.dir) == before and not (tmp_path / "备份").exists()
        assert to_server(w, P, s.home, tmp_path / "备份", force=True) == 0           # 说明白了不要，才清掉，仍然先备份
        assert len(list((tmp_path / "备份").iterdir())) == 1


def test_wild_animals_do_not_stop_it(w, tmp_path):
    (tmp_path / "s").mkdir()
    save = Save(tmp_path / "s" / "world")
    save.being("cow", 5, -60, 5)
    save.set(6, -60, 6, "short_grass")
    with Server(tmp_path / "s", save) as s:
        assert to_server(w, P, s.home) == 0


@pytest.mark.parametrize("again", [False, True], ids=["头一回", "重造"])
def test_what_is_put_there_while_it_computes_is_noticed(w, tmp_path, monkeypatch, capsys, again):
    """算细件要几分钟，服务器一直开着。这当口有人往那块地上放了一箱钻石：看过一遍的不作数，动工前要再看一遍"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", registered=True) as s:
        assert not again or to_server(w, P, s.home) == 0
        lay, before = mount.lay, files(s.save.dir / "datapacks")
        monkeypatch.setattr(mount, "lay", lambda *a: s.save.boxes.append(CHEST) or lay(*a))
        s.heard.clear()
        assert to_server(w, P, s.home, tmp_path / "备份") == 1
        assert "添了东西" in (out := capsys.readouterr().out) and "箱子 (3, -60, 7)" in out and "--force" in out
        assert s.save.boxes and restored(s) and not s.said("function peony:build") and files(s.save.dir / "datapacks") == before
        one, = (tmp_path / "备份").iterdir()
        assert to_server(w, P, s.home, tmp_path / "备份2", force=True) == 0 and not s.save.boxes                          # 说明白了不要，才清掉


def test_the_backup_is_taken_right_before_the_work(w, tmp_path, monkeypatch):
    """备份里是动工那一刻的样子，不是算细件以前的"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s") as s:
        lay = mount.lay
        monkeypatch.setattr(mount, "lay", lambda *a: s.save.boxes.append(CHEST) or lay(*a))
        assert to_server(w, P, s.home, tmp_path / "备份", force=True) == 0
    one, = (tmp_path / "备份").iterdir()
    boxes = []
    anvil.read(one, *w.o, *w.end, boxes)
    assert [b["id"] for b in boxes] == ["minecraft:chest"]


def test_stopping_while_it_computes_leaves_the_old_garden_whole(w, tmp_path, monkeypatch):
    """重造时算到一半按 Ctrl+C：说的是「还没有动」，旧园子的数据包就得一个文件不少，下一回也还认得它是自己的"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", registered=True) as s:
        assert to_server(w, P, s.home) == 0
        before = files(s.save.dir)
        with monkeypatch.context() as m:
            m.setattr(mount, "lay", ctrl_c)
            with pytest.raises(SystemExit, match="还没有动"):
                to_server(w, P, s.home)
        assert files(s.save.dir) == before and restored(s)
        assert to_server(w, P, s.home) == 0


@pytest.mark.parametrize("difficulty, keep, says", [("easy", False, True), ("peaceful", False, False), ("easy", True, False)])
def test_it_says_how_to_stay_peaceful(w, tmp_path, capsys, difficulty, keep, says):
    """难度每次开服都照 server.properties 重设，光在游戏里改管不到下一次"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s") as s:
        s.write(difficulty=difficulty)
        assert to_server(w, P, s.home, keep=keep) == 0 and ("difficulty=peaceful" in capsys.readouterr().out) == says


@pytest.mark.parametrize("line, says", [({}, True), ({"view-distance": 12}, True), ({"view-distance": 16}, False)])
def test_it_asks_for_a_long_view(w, tmp_path, capsys, line, says):
    """细件多远看得见照渲染距离 16 定；服务器看得近，远处的会早早不见"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s") as s:
        s.write(**line)
        assert to_server(w, P, s.home) == 0 and ("view-distance" in capsys.readouterr().out) == says


def test_chunks_too_big_for_the_region_file_are_read(w, tmp_path):
    """压缩以后还超过一兆的区块，游戏另存成 c.x.z.mcc：看地、对照都要读得到。真缺了、压缩的办法不认得，就说清楚是哪一块"""
    (tmp_path / "s").mkdir()
    save = Save(tmp_path / "s" / "world")
    save.being("villager", 5, -60, 5)
    box = (w.o[0], w.o[2], w.end[0], w.end[2])
    seen = lambda: ([e["id"] for e in anvil.beings(save.dir, *box)], anvil.entities(save.dir, *box, kinds=("villager",)), anvil.read(save.dir, *w.o, *w.end)[0].tolist())
    save.save()
    small = seen()
    save.big = {(0, 0), (1, 0)}
    save.save()
    assert seen() == small and small[1] == {"villager": 1} and (save.dir / "entities/c.0.0.mcc").exists()
    with Server(tmp_path / "s", save) as s:
        assert to_server(w, P, s.home, force=True) == 0
    (save.dir / "entities/c.0.0.mcc").unlink()
    with pytest.raises(SystemExit, match=r"缺了一个文件[^$]*x 0\.\.15、z 0\.\.15"):
        anvil.entities(save.dir, *box)
    f = save.dir / "region/r.0.0.mca"
    raw = bytearray(f.read_bytes())
    raw[int.from_bytes(raw[:3], "big") * 4096 + 4] = 4                                                                 # lz4
    f.write_bytes(raw)
    with pytest.raises(SystemExit, match=r"x 0\.\.15、z 0\.\.15 读不出来[^$]*region-file-compression=deflate"):
        anvil.read(save.dir, *w.o, *w.end)


@pytest.mark.parametrize("kind, top, says", [("flat", -58, "地面在 y=-58"), ("noise", 63, "不是超平坦世界")])
def test_land_at_another_height_stops_it(w, tmp_path, capsys, kind, top, says):
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", Save(tmp_path / "s" / "world", kind, top)) as s:
        assert to_server(w, P, s.home) == 1 and says in capsys.readouterr().out


@pytest.mark.parametrize("break_it", ["没地方了", "抄到一半"])
def test_no_backup_no_garden(w, tmp_path, monkeypatch, break_it):
    (tmp_path / "s").mkdir()
    if break_it == "没地方了":
        monkeypatch.setattr(server.shutil, "disk_usage", lambda _: shutil._ntuple_diskusage(10, 10, 0))
    else:
        real = shutil.copytree

        def half(*a, **kw):
            real(*a, **kw)
            raise OSError("No space left on device")
        monkeypatch.setattr(server.shutil, "copytree", half)
    with Server(tmp_path / "s") as s:
        with pytest.raises(SystemExit, match="备份没有成功"):
            to_server(w, P, s.home, tmp_path / "备份")
    assert restored(s) and s.pack is None and not s.said("function peony:build")
    assert not list((tmp_path / "备份").iterdir())                                  # 抄了一半的不留下来冒充备份


@pytest.mark.parametrize("how", ["直接写", "站在存档里写相对路径", "绕过软链接", "存档自己是软链接"])
def test_a_backup_never_goes_inside_the_save(w, tmp_path, monkeypatch, how):
    """备份放进存档自己里头，会一层层抄进自己。换个写法绕进来的也拦得住，而且在动手以前就拦"""
    (tmp_path / "s").mkdir()
    save = Save(tmp_path / "s" / "world")
    to = save.dir / "bk"
    if how == "站在存档里写相对路径":
        monkeypatch.chdir(save.dir)
        to = "bk"
    if how == "绕过软链接":
        link(tmp_path / "近路", save.dir)
        to = tmp_path / "近路" / "bk"
    if how == "存档自己是软链接":
        save.dir.rename(tmp_path / "别的盘")
        link(save.dir, tmp_path / "别的盘")
        to = tmp_path / "别的盘" / "bk"
    with Server(tmp_path / "s", save) as s:
        before = files(save.dir)
        with pytest.raises(SystemExit, match="存档自己里头"):
            to_server(w, P, s.home, to)
        assert not s.heard and files(save.dir) == before and not (save.dir / "bk").exists()


def test_autosave_that_was_off_stays_off(w, tmp_path):
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s") as s:
        s.autosave = False
        assert to_server(w, P, s.home, tmp_path / "备份") == 0 and not s.autosave


@pytest.mark.parametrize("trouble, says", [
    ({"save-all flush": [None, "Unknown or incomplete command"]}, "服务器没有照办"),                                          # 认门那回好好的，备份那回坏了
    ({"reload": "Reloading!Reload failed; keeping old data"}, "还没有动"),
    ({"function peony:whole": "Unknown function peony:whole"}, "没有装全"),
    ({"function peony:build": "Unknown function peony:build"}, "服务器没有照办"),
    ({"function peony:build": "drop"}, "造了一半"),
    ({"function peony:build": "hang"}, "造了一半"),
    ({"data modify storage peony:state probe": "lost"}, "还没有动"),                                                         # 照办了、回话却丢了的，也要还
    ({"save-off": "lost"}, "还没有动"),
    ({"data modify storage peony:state step": "lost"}, "还没有动"),
    ({"function peony:whole": "lost"}, "还没有动"),
    ({"data modify storage peony:state done": "lost"}, "还没有动"),
    ({"tick unfreeze": "lost"}, "还没有动"),
])
def test_whatever_goes_wrong_is_put_back(w, tmp_path, monkeypatch, trouble, says):
    monkeypatch.setattr(server, "BUSY", .3)
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", trouble=trouble, frozen=True) as s:
        with pytest.raises(SystemExit, match=says):
            to_server(w, P, s.home, tmp_path / "备份")
        assert restored(s) and s.frozen and ("done" in s.save.state) == (says == "造了一半")         # 没有动成的，不留下「造了一半」的话


def test_a_blackout_half_way_is_still_ours(w, tmp_path, monkeypatch, capsys):
    """造到一半断电：地块随造随存了盘，仓库里记的事没有来得及存。重开以后认得出那是自己造了一半的，不用 --force；备下的也不当成造园以前的样子"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", registered=True) as s:
        note = s.save.dir / "data/command_storage_peony.dat"

        def dark(*_):
            kept = note.read_bytes()
            s.step(), s.step()
            s.save.save()
            note.write_bytes(kept)
            s.trouble[""] = "drop"
            raise rcon.NoAnswer("服务器没有回话")
        with monkeypatch.context() as m:
            m.setattr(server, "watch", dark)
            with pytest.raises(SystemExit, match="造了一半"):
                to_server(w, P, s.home, tmp_path / "备份")
    s.save.state = anvil.storage(s.save.dir)["state"]
    assert s.save.state["done"] == 0 and s.save.g[30, 7, 30]                         # 屋子起了一半
    s.save.state["done"] = False
    capsys.readouterr()
    monkeypatch.setattr(server.time, "strftime", lambda _: "20991231-235959")        # 晚一点备的
    with Server(tmp_path / "s", s.save, registered=True) as s:
        assert to_server(w, P, s.home, tmp_path / "备份") == 0 and "造了一半的园子" in capsys.readouterr().out
    (s.save.dir / "session.lock").unlink(missing_ok=True)
    assert server.restore(s.home, tmp_path / "备份") == 0
    assert "done" not in anvil.storage(s.save.dir).get("state", {})


def test_a_dropped_line_in_the_middle_is_picked_up(w, tmp_path):
    """造到一半连接断了一回：再连上接着看，不重来"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", frozen=True) as s:
        s.trouble["data get storage peony:state"] = ["drop", "drop"]
        assert to_server(w, P, s.home) == 0
        assert len(s.said("function peony:build")) == 1 and s.frozen


def test_ctrl_c_puts_everything_back(w, tmp_path, monkeypatch, capsys):
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", frozen=True) as s:
        monkeypatch.setattr(server, "watch", ctrl_c)
        with pytest.raises(SystemExit, match="造了一半"):
            to_server(w, P, s.home, tmp_path / "备份")
        assert restored(s) and s.frozen and s.said("function peony:stop")


def test_stopped_while_comparing_it_does_not_say_half_built(w, tmp_path, monkeypatch):
    """园子造完了，读回来对照的时候按了 Ctrl+C：不能说造了一半"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", frozen=True) as s:
        monkeypatch.setattr(export, "verify", ctrl_c)
        with pytest.raises(SystemExit, match="已经造好"):
            to_server(w, P, s.home)
        assert restored(s) and s.frozen and s.save.state["done"] == 1


class Gone:
    """终端窗口关掉以后的 stdout：一写就出错"""
    def write(self, _):
        raise OSError(5, "Input/output error")


@pytest.mark.parametrize("how", ["SIGINT", "SIGTERM", "SIGHUP"])
def test_being_stopped_again_does_not_stop_the_giving_back(w, tmp_path, monkeypatch, how):
    """Ctrl+C、kill、关掉终端窗口都一样还；还到一半又来一下，接着还。终端没了，话说不出去，也接着还"""
    if not hasattr(signal, how):
        pytest.skip("Windows 没有")
    how = getattr(signal, how)
    was = signal.signal(how, signal.default_int_handler if how == signal.SIGINT else signal.SIG_DFL)                                 # 测试在后台跑的时候，这几种本来是不理的
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", frozen=True) as s:
        def stop(*_):
            do = s.do
            s.do = lambda c: signal.raise_signal(how) or do(c)                       # 往后每说一句，都又来一下
            monkeypatch.setattr(server.sys, "stdout", Gone())
            signal.raise_signal(how)
        monkeypatch.setattr(server, "watch", stop)
        with pytest.raises(SystemExit, match="造了一半"):
            to_server(w, P, s.home, tmp_path / "备份")
        monkeypatch.undo()
        assert restored(s) and s.frozen and s.said("function peony:stop") and signal.signal(how, was) != signal.SIG_IGN


def test_when_the_server_dies_it_says_what_is_left_to_do(w, tmp_path, monkeypatch, capsys):
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", frozen=True) as s:
        def die(*_):
            s.trouble[""] = "drop"
            raise rcon.NoAnswer("服务器没有回话")
        monkeypatch.setattr(server, "watch", die)
        with pytest.raises(SystemExit, match="造了一半"):
            to_server(w, P, s.home)
    out = capsys.readouterr().out
    assert "latest.log" in out and "tick freeze" in out and "function peony:stop" in out


def test_no_progress_is_noticed(w, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "STUCK", .2)
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s") as s:
        s.trouble["function peony:build"] = "Running function peony:build"         # 嘴上答应，一份也不放
        with pytest.raises(SystemExit, match="没有动静"):
            to_server(w, P, s.home)
        assert restored(s)


def test_another_world_or_version_is_refused(w, tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    with Server(tmp_path / "a") as s, Server(tmp_path / "b") as other:
        s.write(**{"rcon.port": other.lines["rcon.port"]})                         # 端口写成了另一台服务器的
        with pytest.raises(SystemExit, match="不是这个存档"):
            to_server(w, P, s.home)
        assert not other.said("function") and "probe" not in other.save.state
    (tmp_path / "c").mkdir()
    with Server(tmp_path / "c", Save(tmp_path / "c" / "world", version=3465)) as s:
        with pytest.raises(SystemExit, match="园子要 1.21.4"):
            to_server(w, P, s.home)


def test_other_peoples_marks_are_not_counted(w, tmp_path):
    """造完对照，数的是园子范围里、贴着自己标签的记号。园外同一个区块里的、园里别人后来放的都不算，不然一格不差的园子也报对不上"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s") as s:
        assert to_server(w, P, s.home) == 0
        s.save.being("marker", -15.5, -60, -15.5, Tags=["peony"])
        s.save.being("marker", 5.5, -60, 5.5, Tags=["npc"])
        s.save.being("marker", 6.5, -60, 6.5)
        s.save.save()
        assert verify(w, s.save.dir, {"marker": 0}) == 0
        s.save.being("marker", 7.5, -60, 7.5, Tags=["npc", "peony"])
        s.save.save()
        assert verify(w, s.save.dir, {"marker": 0}) == 1 and verify(w, s.save.dir, {"marker": 1}) == 0


def test_two_copies_of_the_pack_are_refused(w, tmp_path):
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s", registered=True) as s:
        assert to_server(w, P, s.home) == 0
        here = s.save.dir / "datapacks"
        assert sorted(p.name for p in here.iterdir()) == ["peony-garden", steps.PARTS]
        shutil.copytree(here / "peony-garden", here / "牡丹亭")
        with pytest.raises(SystemExit, match="不止一份"):
            to_server(w, P, s.home)


# ───────── 退回存档。服务器停着，存档里记一个日子，好认出换回来的是哪一份 ─────────
def off(home):
    """一台停着的服务器：只有设置和一个存档"""
    save = Save(home / "world")
    (home / "server.properties").write_text("level-name=world\n", encoding="utf-8")
    return save


def dated(save, day, **more):
    save.state = {"day": day} | more
    save.save()
    return save.dir


def day(folder):
    return anvil.storage(folder)["state"]["day"]


def listed(out):
    """屏幕上列出来的备份：{名字: 后头说的几句}，挑中的那份名字前头带箭头"""
    return {t.split("　")[0].strip().removeprefix("· "): t.split("　")[1:] for t in out.splitlines() if re.match("  [→·] ", t)}


def test_restore_swaps_the_newest_backup_in(tmp_path, capsys):
    """默认换回最近一份；造到一半断了又重来时备下的，里头是半座园子，跳过。早先备的没有夹小条，照旧认得，只是说明白不知道是哪台的"""
    save, shelf = off(tmp_path / "s"), tmp_path / "备份"
    for d, done in (("20260101-000000", None), ("20260301-000000", 1), ("20260315-000000", 0)):
        shutil.copytree(dated(save, int(d[4:8]), **({} if done is None else {"done": bool(done)})), shelf / f"world-{d}")
    (shelf / "world-20260401-000000.partial").mkdir()                                 # 半份的不算
    (shelf / "别的世界-20260501-000000").mkdir()
    dated(save, 9)
    assert server.restore(tmp_path / "s", shelf) == 0 and day(save.dir) == 301
    out, who = capsys.readouterr().out, "不知道是哪台服务器的"
    assert listed(out) == {"world-20260101-000000": ["造园以前的样子", who], "→ world-20260301-000000": ["造好的园子", who], "world-20260315-000000": ["造了一半的园子", who]}
    assert "没有记下是哪台服务器的" in out
    old, = (p for p in (tmp_path / "s").iterdir() if "replaced" in p.name)
    assert day(old) == 9 and day(shelf / "world-20260301-000000") == 301                                                       # 现在的留着，备份也还在
    for pick in ("20260101-000000", "20260315-000000"):                              # 指明了哪一份，就是哪一份
        assert server.restore(tmp_path / "s", shelf, f"world-{pick}") == 0 and day(save.dir) == int(pick[4:8])
    with pytest.raises(SystemExit, match="没有 level.dat"):
        server.restore(tmp_path / "s", shelf, tmp_path / "s")
    for d in ("20260101-000000", "20260301-000000"):
        shutil.rmtree(shelf / f"world-{d}")
    with pytest.raises(SystemExit, match="没有一份能替你挑"):
        server.restore(tmp_path / "s", shelf)
    assert day(save.dir) == 315


def test_restore_never_takes_another_servers_world(w, tmp_path, monkeypatch, capsys):
    """两台服务器的存档都叫 world，备份放在同一个目录：试建的那台备得晚，真的那台退回时也不能换成它。要它的，得点名"""
    shelf, now = tmp_path / "备份", iter(("20260101-000000", "20260102-000000"))
    for name in ("真", "试"):
        (tmp_path / name).mkdir()
        with Server(tmp_path / name) as s, monkeypatch.context() as m:
            s.save.state = {"day": 1 if name == "真" else 2}
            stamp = next(now)
            m.setattr(server.time, "strftime", lambda _, stamp=stamp: stamp)
            assert to_server(w, P, s.home, shelf) == 0
        (s.save.dir / "session.lock").unlink(missing_ok=True)
    capsys.readouterr()
    assert server.restore(tmp_path / "真", shelf) == 0 and day(tmp_path / "真" / "world") == 1
    out, trial = capsys.readouterr().out, (tmp_path / "试").resolve()
    assert listed(out) == {"→ world-20260101-000000": ["造园以前的样子"], "world-20260102-000000": ["造园以前的样子", f"别的服务器的：{trial}"]} and "没有记下" not in out
    assert not (tmp_path / "真" / "world" / server.SLIP).exists()                     # 小条是备份的，不带进存档
    shutil.rmtree(shelf / "world-20260101-000000")
    with pytest.raises(SystemExit, match="没有一份能替你挑"):                           # 只剩别人的，也不凑合
        server.restore(tmp_path / "真", shelf)
    assert day(tmp_path / "真" / "world") == 1
    assert server.restore(tmp_path / "真", shelf, "world-20260102-000000") == 0 and day(tmp_path / "真" / "world") == 2
    assert f"别的服务器的：{trial}" in capsys.readouterr().out


def test_the_heavy_half_is_only_in_memory_while_it_builds(w, tmp_path):
    """造园那一大半读进来要占一个 GB。造完就收起来；重造时先放掉旧的再读新的：两份一齐在内存里，只给 2 GB 的服务器装不下，会少装几个函数（真服务器上碰到过）"""
    (tmp_path / "s").mkdir()
    with Server(tmp_path / "s") as s:
        for _ in range(2):
            assert to_server(w, P, s.home) == 0 and s.on == ["peony-garden"] and not s.short
        s.toggle(True, steps.PARTS)                                   # 上回停在半路，还开着
        assert to_server(w, P, s.home) == 0 and s.on == ["peony-garden"] and not s.short


def test_the_way_back_on_the_screen_leads_to_the_right_backup(w, tmp_path, monkeypatch, capsys):
    """造园时写了 --backup 外接盘：照屏幕上那句话退回，换回来的就是动工以前那份，不是默认目录里的旧账。没有备份的，不说退得回去"""
    save = off(tmp_path / "s")
    shutil.copytree(dated(save, 101), tmp_path / "默认" / "world-20260101-000000")
    dated(save, 601)
    monkeypatch.setattr(export, "verify", lambda *_: 1)                               # 对不上，才有那一句
    with Server(tmp_path / "s", save) as s:
        assert to_server(w, P, s.home, tmp_path / "外接 盘") == 1
        home, shelf = re.search(r'restore --server "(.+?)" --backup "(.+?)"', capsys.readouterr().out).groups()
        assert to_server(w, P, s.home, None, force=True) == 1 and "退回去" not in capsys.readouterr().out
    (save.dir / "session.lock").unlink(missing_ok=True)
    assert server.restore(home, shelf) == 0 and day(save.dir) == 601


def test_the_newest_is_told_by_the_clock_not_by_the_name(tmp_path):
    """名字里写的是当地时间。早上在深圳备一份，飞到加州当天早上又备一份，后一份的名字倒排在前头"""
    save, shelf = off(tmp_path / "s"), tmp_path / "备份"
    shelf.mkdir()
    for name, at in (("20260601-100000", "2026-06-01T02:00:00+00:00"), ("20260601-080000", "2026-06-01T15:00:00+00:00")):
        server.copy(dated(save, int(at[11:13])), shelf / f"world-{name}", {"server": str((tmp_path / "s").resolve()), "time": at, "what": ""})
    assert server.restore(tmp_path / "s", shelf) == 0 and day(save.dir) == 15


@pytest.mark.parametrize("broken", ["data/command_storage_peony.dat", "level.dat", server.SLIP])
def test_a_backup_that_cannot_be_read_is_passed_over(tmp_path, capsys, broken):
    """有一份截断了：说「读不出」，接着看下一份，好的那几份照样换得回来"""
    save, shelf = off(tmp_path / "s"), tmp_path / "备份"
    shelf.mkdir()
    for d in ("20260101-000000", "20260201-000000"):
        server.copy(dated(save, int(d[4:8])), shelf / f"world-{d}", {"server": str((tmp_path / "s").resolve()), "time": d, "what": ""})
    f = shelf / "world-20260201-000000" / broken
    f.write_bytes(f.read_bytes()[:-9])
    assert server.restore(tmp_path / "s", shelf) == 0 and day(save.dir) == 101
    assert listed(capsys.readouterr().out)["world-20260201-000000"] == ["读不出"]


@pytest.mark.parametrize("pick, says", [("world-restoring", "上回恢复到一半留下的"), ("world-restoring/里头", "上回恢复到一半留下的"), ("world-restoring.partial", "没有抄完"),
                                        ("world", "就是现在的存档"), ("近路", "就是现在的存档")])
def test_restore_never_eats_what_it_is_asked_to_bring_back(tmp_path, pick, says):
    """--from 指的是恢复时要先清掉的那一份，或者就是现在的存档：停下来说明白，一个文件也不动"""
    home = tmp_path / "s"
    save = off(home)
    for name in ("world-restoring", "world-restoring/里头", "world-restoring.partial"):
        shutil.copytree(save.dir, home / name)
    if pick == "近路":
        link(home / "近路", save.dir)
    before = files(home, "")
    with pytest.raises(SystemExit, match=says):
        server.restore(home, tmp_path / "备份", home / pick)
    assert files(home, "") == before


@pytest.mark.parametrize("how", ["整个没了", "只剩空壳", "软链接断了", "换到一半断电"])
def test_restore_works_when_the_save_is_gone(tmp_path, how):
    """最用得着备份的时候，存档往往已经不像样了：照样换得回来，不叫人先去生成一个空世界；还剩下的也不删"""
    save, home = off(tmp_path / "s"), tmp_path / "s"
    good = tmp_path / "备份" / "world-20260101-000000"
    shutil.copytree(save.dir, good)
    old = None
    if how == "只剩空壳":
        (save.dir / "level.dat").unlink()
        old = files(save.dir)
    elif how == "换到一半断电":                                                      # 旧的已经改名挪开，新的还叫 restoring，没有抄全
        save.dir.rename(home / "world-replaced-20260102-000000")
        old = files(home / "world-replaced-20260102-000000")
        (home / "world-restoring" / "region").mkdir(parents=True)
    else:
        shutil.rmtree(save.dir)
        if how == "软链接断了":
            link(save.dir, tmp_path / "拔掉的盘" / "world")
    assert server.restore(home, tmp_path / "备份") == 0 and files(save.dir) == files(good)
    aside = [p for p in home.iterdir() if p.name.startswith("world-")]
    assert [files(p) for p in aside if p.exists()] == ([old] if old else []) and not (home / "world-restoring").exists()


class Dark(BaseException):
    """断电：往后一个文件也动不了，收尾的也没有机会收"""


def test_a_power_cut_at_any_step_loses_nothing(tmp_path, monkeypatch):
    """恢复的时候随便断在哪一步：备份原样，现在的存档一个字节不少，不是还在原处，就是改了名放在旁边。再来一遍就换好了"""
    for last in range(20):
        home, shelf = tmp_path / str(last) / "s", tmp_path / str(last) / "备份"
        save = off(home)
        shutil.copytree(dated(save, 101), shelf / "world-20260101-000000")
        dated(save, 601)
        good, old, done = files(shelf, ""), files(save.dir, ""), []

        def cut(do, half=lambda *_, **__: None, last=last, done=done):
            """第 last 次动文件，做到一半（half）就断；往后的都不做"""
            def run(*a, **kw):
                done.append(do)
                if len(done) <= last:
                    return do(*a, **kw)
                if len(done) == last + 1:
                    half(*a, **kw)
                raise Dark
            return run
        with monkeypatch.context() as m:
            copytree = shutil.copytree
            m.setattr(server.shutil, "copytree", cut(copytree, lambda a, b, **kw: (copytree(a, b, **kw), (b / "level.dat").unlink())))
            m.setattr(server.shutil, "rmtree", cut(shutil.rmtree))
            for k in ("mkdir", "rename"):
                m.setattr(Path, k, cut(getattr(Path, k)))
            try:
                server.restore(home, shelf)
            except Dark:
                pass
            else:
                break                                                                # 一步也没断着：每一步都试过了
        assert files(shelf, "") == good and old in [files(p, "") for p in home.iterdir() if p.is_dir()], last
        assert server.restore(home, shelf) == 0 and day(save.dir) == 101 and files(shelf, "") == good, last
        assert old in [files(p, "") for p in home.iterdir() if "replaced" in p.name] and not list(home.glob("*restoring*")), last
    assert last >= 7 and day(save.dir) == 101                                         # 清两回、开目录、抄、改名三回


@pytest.mark.parametrize("answers", [[True], [False, True]], ids=["一直开着", "正抄着又开起来了"])
def test_restore_waits_until_the_server_is_off(tmp_path, monkeypatch, answers):
    save = off(tmp_path / "s")
    shutil.copytree(save.dir, tmp_path / "备份" / "world-20260101-000000")
    before, answers = files(tmp_path / "s", ""), iter(answers)
    monkeypatch.setattr(server, "held", lambda _: next(answers))
    with pytest.raises(SystemExit, match="服务器(还|又)开"):
        server.restore(tmp_path / "s", tmp_path / "备份")
    assert files(tmp_path / "s", "") == before and not list((tmp_path / "s").glob("world-*"))


def test_a_running_game_holds_its_world(tmp_path):
    """游戏锁住 session.lock；另一个进程占着的时候要认得出"""
    import subprocess
    import sys
    lock = tmp_path / "session.lock"
    assert not server.held(tmp_path)
    lock.write_bytes(b"\xe2\x98\x83")
    assert not server.held(tmp_path)
    if sys.platform == "win32":
        pytest.skip("占锁的写法不同")
    code = f"import fcntl; f = open({str(lock)!r}, 'r+b'); fcntl.lockf(f, fcntl.LOCK_EX); print('占住了', flush=True); input()"
    with subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        p.stdout.readline()
        assert server.held(tmp_path)
        p.communicate(b"\n")
    assert not server.held(tmp_path)
