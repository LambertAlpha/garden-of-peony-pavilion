"""把园子建进一台本机正在运行的服务器，以及从备份恢复。

次序：认门（版本对不对，RCON 连的是不是这个存档）→ 看地（有别人的东西就停）→ 说清楚要动什么 → 算细件（要几分钟，服务器还开着，
所以排在备份前头）→ 备份 → 再看一遍地（这几分钟里有没有人添了东西）→ 装数据包 → 一刻一份地造 → 把存档读回来对照。
备份以前什么都不改；哪一步出了岔子，关掉的自动保存、放宽的上限、占住的地块都还回去。要还的先记账，再动手（Care）：照办了、回话却丢了的，也还得回去。

两件服务器自己的脾气要顺着，都靠造的时候隔几秒发一句 tick sprint 1：
没人在线满一分钟，服务器就停钟，排着队的函数不走。有这一句，它以为还忙着，钟就接着走；
欠下的刻数攒到六十秒，看门狗就当它死机，把它停掉（每刻才六秒也会：攒的是总账）。冲刺的那一刻，账一笔勾销。
"""

import json
import re
import shutil
import signal
import sys
import threading
import time
import zipfile
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path

from core import anvil, land, steps
from core.rcon import NoAnswer, Rcon, properties

DATA = 4189                                                          # 1.21.4 的数据版本：方块名、命令写法都按它
LONG = 300                                                           # 存盘、重新载入数据包，大存档要等得久些
BUSY = 120                                                           # 造的时候一刻可能做很久，问一句最多等这么多秒
BEAT = 10                                                            # 隔这么多秒替服务器把钟拨一拨
STUCK = 300                                                          # 这么多秒没有进展，就当它停住了
STATE = "storage peony:state"
WHAT = {None: "造园以前的样子", 0: "造了一半的园子", 1: "造好的园子"}                         # 存档里记的 done（core/steps.py）
SLIP = "peony-backup.json"                                           # 每份备份里夹一张小条：哪台服务器的、什么时候备的、里头是什么。两台服务器的存档多半都叫 world，不夹这一张就分不出来。
                                                                     # 1.21.4 开档时只查有没有软链接，不认得的文件不理会；换回去的时候也不带上它
HALF = ".partial"                                                      # 抄到一半的叫这个名字
STOPS = [getattr(signal, k) for k in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, k)]            # Ctrl+C、kill、关掉终端窗口（Windows 没有这一种）

RESTART = """水色、草色这一回还变不了：这个存档头一次放进数据包，服务器要重启一次才认得新的群系。园子照样能建，建完以后——
    1. 在服务器的窗口里输入 stop，等它退出；
    2. 用平常的办法把它再开起来。
开起来几秒钟，水和草自己就变色了，不用再做别的。（想一次到位，也可以现在按 Ctrl+C，照上面两步重启，再跑一遍这条命令。）"""


def build(w, plan, server, backup=None, stops=(), dist=None, force=False, keep=False):
    """backup 是放备份的目录，不给就不备份；force 是「地上的东西清掉也不要紧」；keep 是「别动这个世界的规矩」。返回 0 表示一格不差"""
    from core import export
    home, world, props = find(server)
    backup = backup and shelf(world, backup)                         # 不能放的先说，别叫人白等几分钟
    with on_stop(signal.default_int_handler), Rcon.from_env(home) as rc, Care(rc) as care:
        door(rc, care, world)
        packs = ours(world)
        if not look(world, w, plan, packs, force):
            return 1
        x0, y0, z0, x1, y1, z1 = *w.o, *w.end
        print(f"要动的地方：主世界 x {x0}..{x1}、y {y0}..{y1}、z {z0}..{z1}，里头原有的全部清掉重放")
        print("这个世界的规矩不动（--keep-rules）：花木会疯长、夜里有怪，园子慢慢会走样" if keep else
              f"整个世界的规矩也会改：和平难度，时间停在三月早晨，不下雨、不刷怪、草木不长，出生点移到大门口 ({plan.SPAWN[0]}, {plan.SPAWN[1]}, {plan.SPAWN[2]})。不想改就加 --keep-rules")
        if not keep and props.get("difficulty") != "peaceful":
            print("要长久和平，请在 server.properties 写 difficulty=peaceful：服务器每次开起来，难度都照那里写的来")
        if (far := int(props.get("view-distance") or 10)) < 16:
            print(f"细件远到哪里还看得见，是按渲染距离 16 定的。server.properties 里 view-distance 是 {far}，远处的会早早不见：请写成 16（重启才算数），游戏里的渲染距离也调到 16")
        files, n, want = export.contents(w, plan, stops, dist)
        if backup:
            save(rc, care, home, world, backup)
        else:
            print("没有备份（--no-backup）：造完就回不去了")
        if not force:
            rc.must("save-all flush", "Saved the game", LONG)
            if not look(world, w, plan, packs, again=True):          # 要赶在写新数据包以前：地上的旧园子得拿旧的那份对
                return 1
        pack = packs[0] if packs else world / "datapacks" / "peony-garden"
        export.write(files, pack)
        soon = f"data remove {STATE} step"
        care.later(soon)
        rc.must(f"data modify {STATE} step set value 0", "Modified|already")                # 就要动工了，别再跟站在地上的人说「还没有动工」
        load(rc, pack)
        if "Can't find" in rc.ask("execute if biome 0 0 0 garden:spring"):
            print(RESTART)
        if "is frozen" in rc.ask("tick query"):                      # 有人把时间停住了：先解开，造完再停回去
            care.later("tick freeze")
            rc.cmd("tick unfreeze")
        was = re.search(r"\bdone: (\d)b", rc.ask(f"data get {STATE}"))
        undo = f"data modify {STATE} done set value {was[1]}b" if was else f"data remove {STATE} done"
        care.later(undo)
        rc.must(f"data modify {STATE} done set value 0b", "Modified|already")                # 先存一笔「造了一半」：万一半路断电，重开以后也认得出是自己的，不当成别人的东西
        rc.must("save-all flush", "Saved the game", LONG)
        t, care.left = time.time(), "园子造了一半，再跑一遍会从头造"
        care.later("function peony:stop")
        care.forget(soon)
        rc.must(f"data modify {STATE} yes set value 1b", "Modified|already")
        rc.must(f"data modify {STATE} fast set value 1b", "Modified|already")
        if keep:
            rc.must(f"data modify {STATE} keep set value 1b", "Modified|already")
        try:
            rc.must("function peony:build", "^(?!Unknown)", BUSY)
        except (NoAnswer, KeyboardInterrupt):                        # 没等到回话，多半已经造起来了：那一笔留着
            care.forget(undo)
            raise
        care.forget(undo)
        watch(rc, len(list((pack.with_name(steps.PARTS) / "data/peony/function/p").iterdir())), int(props.get("pause-when-empty-seconds") or 60))
        care.forget("function peony:stop")
        care.left = "园子已经造好，只是还没有对照完。想查一遍，再跑一回就是"
        print(f"{n} 条命令，{time.time() - t:.0f} 秒建完")
        time.sleep(2)
        rc.must("save-all flush", "Saved the game", LONG)
        wrong = export.verify(w, world, want)
        dyed = anvil.biomes(world, *w.o, *w.end)
        if set(dyed) == {"garden:spring"}:
            print("水色草色都染上了")
        elif "tint: 1b" in rc.ask(f"data get {STATE}"):
            print("水色草色没有染全：", dyed)
            wrong = 1
        else:
            print("还差最后一步，重启一次服务器，水色草色才变（步骤见上）")
    if wrong:
        print("有对不上的地方，见上。再跑一遍多半就好" + (
            f'；要退回去，先停服务器，再 rebuild.py restore --server "{home}" --backup "{backup}"（换回这台服务器最近一份备份，造了一半的跳过）' if backup else ""))
    return wrong


def place(server):
    """服务器目录 → (它的绝对路径, 存档目录, server.properties 里写的)。存档在不在、好不好，先不管"""
    home = Path(server).expanduser().resolve()
    f = home / "server.properties"
    if not f.exists():
        raise SystemExit(f"这里没有 server.properties：{home}\n--server 要指向服务器自己的目录，就是放 server.jar 的那一层")
    props = properties(f)
    return home, home / (props.get("level-name") or "world"), props


def find(server):
    """同上，存档要在，而且是好的"""
    home, world, props = place(server)
    if not (world / "level.dat").exists():
        raise SystemExit(f"还没有存档：{world}\n先把服务器开一次，让它生成世界，再来造园")
    return home, world, props


def door(rc, care, world):
    """版本对不对；RCON 连上的那台服务器，开着的是不是这个存档"""
    v = anvil.level(world)
    if v["DataVersion"] != DATA:
        raise SystemExit(f"这个存档是 {v.get('Version', {}).get('Name', '？')} 的，园子要 1.21.4：版本不同，方块和命令的写法对不上。什么都没有动")
    mark, wipe = f"{time.time_ns() % 10 ** 9}", f"data remove {STATE} probe"
    care.later(wipe)
    rc.must(f"data modify {STATE} probe set value {mark}", "Modified")
    rc.must("save-all flush", "Saved the game", LONG)
    got = anvil.storage(world).get("state", {}).get("probe")
    care.now(wipe)
    if str(got) != mark:
        raise SystemExit(f"RCON 连上的服务器，开着的不是这个存档：{world}\n是不是开了两台服务器？核对一下 --server 指的目录，"
                         "还有 PEONY_RCON_HOST、PEONY_RCON_PORT 这两个环境变量。什么都没有动")


def ours(world):
    """存档里已经装着的园子数据包，叫什么名字都认"""
    here = world / "datapacks"
    if not here.exists():
        return []
    for z in sorted(here.glob("*.zip")):
        if zipfile.is_zipfile(z) and "data/peony/function/build.mcfunction" in zipfile.ZipFile(z).namelist():
            raise SystemExit(f"存档里已经有一份压缩包样子的园子：{z}\n两份会打架。请先把它挪出 datapacks 目录，再来一遍。什么都没有动")
    got = sorted(p for p in here.iterdir() if (p / "data/peony/function/build.mcfunction").exists())
    if len(got) > 1:
        raise SystemExit("存档里有不止一份园子数据包，会打架：" + "、".join(p.name for p in got) + f"\n请在 {here} 里只留一份，再来一遍。什么都没有动")
    return got


def look(world, w, plan, packs, force=False, again=False):
    """看地。返回能不能动手。again 是临动工再看的那一遍，没有变就不出声"""
    q = land.look(world, w, plan.GRASS, packs)
    if q.ok:
        if not again:
            print("看过那块地：" + "；".join(q.lines))
        return True
    print("刚才这几分钟里，那块地上添了东西：" if again else "看过那块地：")
    for s in q.lines:
        print("  · " + s)
    if force:
        print("加了 --force，照样造：上面这些都会清掉")
        return True
    print("造园会把这些全部清掉，所以先停在这里，什么都没有动。\n" + ("要留的，请先搬到园子外头。" if q.what == "园子" else "最稳妥的是换一个空的超平坦世界。") +
          "确定都不要了，就在同一条命令后面加 --force（仍然会先备份）")
    return False


def within(p, folder):
    """p 就是 folder，或者在它里头。认的是不是同一个目录，不比名字：存档可能是个软链接"""
    return folder.exists() and any(q.exists() and q.samefile(folder) for q in (p, *p.parents))


def shelf(world, folder):
    """备份放在哪个目录。不能在存档自己里头，不然一层层抄进自己。相对路径、软链接都先化开"""
    folder = Path(folder).expanduser().resolve()
    if within(folder, world):
        raise SystemExit(f"备份不能放在存档自己里头：{folder}\n请用 --backup 换一个目录。什么都没有动")
    return folder


def save(rc, care, home, world, folder):
    """备份整个存档。没备成就停，园子一格不动"""
    to = folder / f"{world.name}-{time.strftime('%Y%m%d-%H%M%S')}"
    care.later("save-on")
    if "now disabled" not in rc.must("save-off", "disabled|already"):                    # 本来就关着的，说明有人在用，造完也不替他打开
        care.forget("save-on")
    rc.must("save-all flush", "Saved the game", LONG)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        need, free = sum(f.stat().st_size for f in world.rglob("*") if f.is_file()), shutil.disk_usage(folder).free
        if free < need * 1.1:
            raise OSError(f"存档有 {need / 1e6:.0f} MB，那个盘上只剩 {free / 1e6:.0f} MB")
        copy(world, to, {"server": str(home), "time": datetime.now(UTC).isoformat(timespec="seconds"), "what": holds(world)})
    except (OSError, shutil.Error) as e:
        raise SystemExit(f"备份没有成功：{e}\n园子一格没动。腾出地方，或用 --backup 换一个目录，再来一遍") from None
    care.now("save-on")
    print(f"旧存档已经备份到 {to}（{need / 1e6:.0f} MB）")


def copy(a, b, slip=None):
    """抄完了才叫这个名字：半路断了，留下的只是一个 .partial。slip 是要夹进去的小条；a 里头原来夹着的不带过去"""
    tmp = b.with_name(b.name + HALF)
    tmp.mkdir()                                                      # 已经有了，就是别人正往里抄：停在这里，不碰它
    try:
        shutil.copytree(a, tmp, ignore=shutil.ignore_patterns("session.lock", SLIP), dirs_exist_ok=True)
        if slip:
            (tmp / SLIP).write_text(json.dumps(slip, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.rename(b)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def load(rc, pack):
    """让服务器读进数据包，并看清楚每个函数都在"""
    on = lambda n: f"[file/{n} " in rc.ask("datapack list enabled")
    if on(steps.PARTS):                                              # 上回停在半路，那一大半还开着：先放掉。新旧两份一齐在内存里，2 GB 装不下
        rc.must(steps.BACK, "Disabling", LONG)
    r = rc.cmd("reload", LONG)
    if "Reloading" not in r:                                         # Paper 把 reload 占作别用
        r = rc.cmd("minecraft:reload", LONG)
    if "fail" in r:
        raise SystemExit(f"服务器重新载入数据包时出了错，还在用原来的那些：{r}\n多半是别的数据包写坏了，日志（logs/latest.log）里有。园子还没有动")
    for n in (pack.name, steps.PARTS):
        if not on(n):
            rc.must(f'datapack enable "file/{n}"', "Enabling", LONG)
    rc.ask(f"data remove {STATE} whole")
    rc.cmd("function peony:whole")
    if "whole: 1b" not in rc.ask(f"data get {STATE}"):
        raise SystemExit("数据包没有装全，园子还没有动。请看服务器日志（logs/latest.log）里 peony 开头的报错。常见的缘故有两样：\n"
                         "  · 版本不是 1.21.4\n  · 内存不够：日志里有 OutOfMemoryError。把 java -Xmx2G 改成 -Xmx3G，重启，再来一遍")


def watch(rc, parts, pause):
    """盯着它一份一份放完，隔几秒拨一回钟（pause 是没人在线几秒就停钟，0 是不停）"""
    beat = min(BEAT, pause / 3) if pause > 0 else BEAT
    kept, moved, last = 0, time.time(), None
    while (asked := time.time()) and ((step := re.search(r"\bstep: (\d+)", r := rc.ask(f"data get {STATE}", BUSY))) or not r.strip()):
        now = time.time()                                            # 造完收包的那一两秒，问什么都回空话：接着问
        if step and step[1] != last:
            last, moved = step[1], now
            _show("正在载入地块……" if last == "0" else f"{parts} 份里放好了 {last} 份")
        if now - moved > STUCK:
            raise SystemExit(f"{STUCK // 60} 分钟没有动静了，停在第 {last} 份。请看服务器日志（logs/latest.log）")
        if now - kept > beat or now - asked > 2:                     # 问一句要等两秒多，就是它忙不过来了，账正攒着
            kept = now
            rc.ask("tick sprint 1", BUSY)
        time.sleep(.25)
    _show("")
    if "done: 1b" not in r:
        raise SystemExit("造了一半被叫停了。再跑一遍会从头造")


def _show(text):
    if sys.stdout.isatty():
        print("\r\033[K" + text, end="", flush=True)
    elif text:
        print("  " + text)


@contextmanager
def on_stop(do):
    """这一段里有人叫停（STOPS 里的几种），就照 do 办；出来恢复原样。本来就不理的（nohup 跑的，关掉窗口也不停）还是不理。只有主线程设得了"""
    main = threading.current_thread() is threading.main_thread()
    old = {s: signal.signal(s, do) for s in STOPS if main and signal.getsignal(s) != signal.SIG_IGN}
    try:
        yield
    finally:
        for s, was in old.items():
            signal.signal(s, was)


def _say(text):
    """收尾时说的话：终端窗口已经关掉，话说不出去，也照样往下还"""
    with suppress(OSError):
        print(text, flush=True)


class Care:
    """动过服务器的哪几样东西，记在这里；出来时一样一样还回去，出了岔子也还。先记账（later），再动手；没有动成的划掉（forget）"""

    def __init__(self, rc):
        self.rc, self.owed, self.left = rc, [], "园子还没有动"                                  # left：半路停下来，园子是什么样

    def __enter__(self):
        return self

    def later(self, cmd):
        self.owed.append(cmd)

    def forget(self, cmd):
        self.owed.remove(cmd)

    def now(self, cmd):
        if cmd in self.owed:
            self.rc.ask(cmd)
            self.owed.remove(cmd)

    @on_stop(signal.SIG_IGN)                                         # 还到一半再按 Ctrl+C，不理它：剩下的要是不还，就没有人还了
    def __exit__(self, kind, err, _):
        if kind is NoAnswer:
            _say(f"\n{err}")
        if kind is KeyboardInterrupt:
            _say("\n停下来了，正在把动过的东西还回去，服务器忙的话要等一两分钟……")
        while self.owed:
            try:
                self.rc.ask(self.owed[-1], tries=3)
                self.owed.pop()
            except (NoAnswer, SystemExit):
                _say("连不上服务器了，日志在 logs/latest.log。等它回来，请在它的窗口里把这几句补上：\n    " + "\n    ".join(reversed(self.owed)))
                break
        if kind in (NoAnswer, KeyboardInterrupt):
            raise SystemExit(self.left) from None


def holds(world):
    """这个存档里是什么（WHAT 里的一句）"""
    return WHAT[anvil.storage(world).get("state", {}).get("done")]


def about(p, home):
    """一份备份是谁的、里头是什么：(该不该替人挑, 先后, 说给人听的一句)。该不该：2 是 home 这台服务器的；1 是早先备的，没有夹小条，不知道是哪台的；
    0 是不能替人挑的：造了一半的、别的服务器的、读不出的。先后照小条上的格林尼治时间排：名字里写的是当地时间，带着电脑换了时区就不准"""
    try:
        anvil.level(p)
        what, f = holds(p), p / SLIP
        whole = what != WHAT[0]
        if not f.exists():
            return int(whole), p.name, what + "　不知道是哪台服务器的"
        slip = json.loads(f.read_text(encoding="utf-8"))
        his = Path(slip["server"])
        mine = his == home or his.exists() and his.samefile(home)
        return 2 * (mine and whole), str(slip["time"]), what + ("" if mine else f"　别的服务器的：{his}")
    except Exception:                                                # 文件截断了、改坏了，抛什么错的都有：这一份不算，接着看下一份
        return 0, "", "读不出"


def newest(world, home, folder):
    """替人挑一份备份：这台服务器最近的。手上有哪些，都列出来"""
    have = sorted(p for p in (folder.iterdir() if folder.exists() else ()) if re.fullmatch(re.escape(world.name) + r"-\d{8}-\d{6}", p.name))
    if not have:
        raise SystemExit(f"{folder} 里没有「{world.name}-日期-时间」这样的备份。造园时加过 --backup 的，这里也要加上同一句；备份在别处，就用 --from 指明是哪一个")
    rows = {p: about(p, home) for p in have}
    best = max(reversed(have), key=lambda p: rows[p][:2])
    sure = rows[best][0]
    print("手上的备份：")
    for p in have:
        print(f"  {'→' if sure and p == best else '·'} {p.name}　{rows[p][2]}")
    print("要换别的一份，就在同一条命令后面加 --from 和它的名字")
    if not sure:
        raise SystemExit("没有一份能替你挑：造了一半的、别的服务器的、读不出的都不算。什么都没有动")
    if sure == 1:
        print("挑中的这一份是早先备的，没有记下是哪台服务器的。换好以后开起来看看，不对就再停下来，用 --from 换别的一份")
    return best


def restore(server, backups, pick=None):
    """从备份恢复：服务器要先停。现在的存档改个名字留着，不删；存档没了、坏了，照样换得回来。没指明哪一份（pick），就替人挑（newest）。

    断在哪一步都不丢东西：抄的时候两头都没有动；改名的那一下断了，旧的叫 replaced，新的叫 restoring，再来一遍就换好
    """
    home, world, _ = place(server)
    if held(world):
        raise SystemExit("服务器还开着，存档正占着。先在它的窗口里输入 stop，等它退出，再来恢复")
    folder = Path(backups).expanduser()
    src = Path(pick).expanduser() if pick else newest(world, home, folder)
    src = (src if src.is_dir() or not (folder / src.name).is_dir() else folder / src.name).resolve()
    new = world.with_name(world.name + "-restoring")
    if not (src / "level.dat").exists():
        raise SystemExit(f"这不是一份存档（里头没有 level.dat）：{src}")
    if within(world, src):
        raise SystemExit(f"--from 指的就是现在的存档，没有什么可换的：{src}\n什么都没有动")
    if any(k.endswith(HALF) for k in src.parts):
        raise SystemExit(f"这一份当时没有抄完，里头缺东西：{src}\n什么都没有动")
    if within(src, new):
        raise SystemExit(f"这是上回恢复到一半留下的，再恢复一回会先把它清掉：{src}\n不是非它不可，就去掉 --from 再来一遍；真要用它，先给它改个名字，再用 --from 指明。什么都没有动")
    if pick:
        print(f"要换回去的：{src.name}　{about(src, home)[2]}")
    aside = world.with_name(f"{world.name}-replaced-{time.strftime('%Y%m%d-%H%M%S')}")
    while aside.exists():
        aside = aside.with_name(aside.name + "-again")
    try:
        for p in (new, new.with_name(new.name + HALF)):              # 上回断在半路留下的
            shutil.rmtree(p, ignore_errors=True)
        copy(src, new)
        if held(world):                                              # 大的存档要抄几分钟，这当口有人把服务器开起来了
            raise OSError("正抄着，服务器又开起来了。先在它的窗口里输入 stop，等它退出，再来恢复")
        with on_stop(signal.SIG_IGN):                                # 两次改名当中不许叫停
            if had := world.exists(follow_symlinks=False):           # 软链接断了也占着这个名字，一样要挪开
                world.rename(aside)
            try:
                new.rename(world)
            except OSError:
                if had:
                    aside.rename(world)
                raise
    except (OSError, shutil.Error, KeyboardInterrupt) as e:
        shutil.rmtree(new, ignore_errors=True)
        there = f"改了名，在 {aside}" if aside.exists(follow_symlinks=False) else "还在原处，没有动"
        raise SystemExit(f"没有恢复成：{e or '半路叫停了'}\n现在的存档{there}；备份也没有动") from None
    print(f"已经换回 {src.name}\n" + (f"刚才的存档没有删，改名放在 {aside}\n把服务器开起来看看；没有问题，再自己删掉它" if had else "原来的存档已经不在了，直接放了回去。把服务器开起来看看"))
    return 0


def held(world):
    """存档是不是正被一个开着的游戏占着：游戏开着的时候锁住 session.lock"""
    f = world / "session.lock"
    if not f.exists():
        return False
    try:
        with open(f, "r+b") as h:
            try:
                import fcntl
                fcntl.lockf(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.lockf(h, fcntl.LOCK_UN)
            except ImportError:                                      # Windows
                import msvcrt
                msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)
                h.seek(0)
                msvcrt.locking(h.fileno(), msvcrt.LK_UNLCK, 1)
    except OSError:
        return True
    return False
