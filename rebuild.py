"""造园总入口。

    uv run rebuild.py check                         在内存里把园子建出来，跑全部验收（--site 网站目录 连网站上的引文、字形、园图一起核）
    uv run rebuild.py render                        按各处的机位出一套图，放在 output/
    uv run rebuild.py render mu_dan tai_hu          只出这几处
    uv run rebuild.py map                           量出一张白描园图，写进 docs/site-plan.svg（--site 网站目录 顺带更新网站上的那张）
    uv run rebuild.py datapack <目录>/peony-garden   导出成数据包，目录名随意；建新世界时从「数据包」一栏放进去，再执行 /function peony:build
    uv run rebuild.py build --server <服务器目录>    建进本机正在运行的服务器：先看那块地、备份旧存档，建完读回来逐格对照
    uv run rebuild.py restore --server <服务器目录>  换回这台服务器最近一份备份，造了一半的跳过（服务器要先停；现在的存档改名留着）

调一处的时候（一两分钟一轮）：
    uv run rebuild.py render mu_dan --only mu_dan,shao_yao --out /tmp/a.jpg --view "x,y,z,yaw,pitch[,fov[,light]]" --view ...
        只建 --only 列的几处（山水墙路照常），不给 --view 就用该处自带的机位；多个机位拼成一张
    uv run rebuild.py check --only mu_dan,shao_yao

yaw 0 朝南、90 朝西、180 朝北、270 朝东；pitch 正数是低头。人眼在脚底以上 1.62。
"""

import argparse
import locale
import os
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

if __name__ == "__main__" and not sys.flags.utf8_mode and locale.getencoding().lower() not in ("utf-8", "utf8"):
    # 中文 Windows 默认按 GBK 读写文件，换成 UTF-8 重来。按 Ctrl+C 时外头这个只管等，让里头那个把动过的东西还回去
    signal.signal(signal.SIGINT, lambda *_: None)
    sys.exit(subprocess.run([sys.executable, "-X", "utf8", *sys.argv]).returncode)
os.environ.setdefault("NUMBA_NUM_THREADS", "4")          # 出图别把机器占满
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from config import site_plan as P  # noqa: E402
from garden import make  # noqa: E402


def _keys(text):
    if not text:
        return None
    keys = [] if text == "none" else text.split(",")
    for k in keys:
        if k not in P.BY_KEY:
            sys.exit(f"没有这一处：{k}\n可用：{' '.join(P.BY_KEY)}")
    return keys


def check(a):
    from checks import report
    g, part = make(only=_keys(a.only), quiet=True), a.only is not None
    bad = report.run(g, partial=part)
    if a.site:
        from checks import site
        bad |= site.run(g, a.site, partial=part)
    return bad


def render(a):
    import importlib

    from render.scene import Scene, sheet
    keys = a.keys or list(_keys(a.only) or [s.key for s in P.SITES + P.EXTRAS])
    g = make(only=_keys(a.only), quiet=True)
    s = Scene.of(g.w)
    out = Path(a.out) if a.out else HERE / "output"
    if a.view:
        views = [[v if i == 6 else float(v) for i, v in enumerate(t.split(","))] for t in a.view]
        sheet(s, views, out if out.suffix else out / "view.jpg", spp=a.spp, columns=a.columns)
        return 0
    if a.plan:
        x0, z0, x1, z1 = P.GARDEN
        s.plan(out if out.suffix else out / "plan.jpg", (x0 - 6, z0 - 6, x1 + 6, z1 + 6), scale=a.plan, spp=8)
        return 0
    for k in keys:
        m = importlib.import_module(f"sites.{k}")
        views = getattr(m, "VIEWS", [])
        if views:
            sheet(s, views, out if out.suffix else out / f"{k}.jpg", spp=a.spp, columns=a.columns)
            print(k, len(views))
    return 0


def draw(a):
    whole = a.only is None
    if not whole and (not a.out or a.site):
        sys.exit("只建几处画出来的图缺了别处，不能盖掉 docs/site-plan.svg 和网站上的那张：用 --out 写到别的地方，也不要加 --site")
    from render import plan
    out = a.out or HERE / "docs" / "site-plan.svg"
    m = plan.survey(make(only=_keys(a.only), quiet=True))
    plan.svg(m, out)
    if whole:
        plan.refresh(HERE / "docs" / "site-plan.md")
    if a.site:
        plan.site(m, a.site)
    print(out)
    return 0


def build(a):
    from checks import report
    from checks.tour import stops
    from core import export
    g = _whole(a)
    if not a.unchecked and report.run(g):
        print("验收没有全过，先不建。确实要照这个样子建，就加 --unchecked")
        return 1
    dist = report.afoot(g)
    return export.to_server(g.w, P, a.server, backup=None if a.no_backup else a.backup, stops=stops(g, dist), dist=dist, force=a.force, keep=a.keep_rules)


def datapack(a):
    from checks.report import afoot
    from checks.tour import stops
    from core import export
    g = _whole(a)
    dist = afoot(g)
    n, _ = export.to_datapack(g.w, P, Path(a.dir), stops(g, dist), dist)
    print(f"{n} 条命令，写在这两个文件夹里，要一齐放进数据包：", *export.rooms(a.dir), sep="\n  ")
    return 0


def _whole(a):
    """造园总是先把整块地清空再放，所以只能整园地建"""
    if a.only is not None:
        sys.exit("建进游戏只能整园地建：造园先把整块地清空，只建几处，其余的就全没了。只想看这几处，用 render --only 或 check --only")
    return make(quiet=True)


def restore(a):
    from core import server
    return server.restore(a.server, a.backup, a.pick)


def main():
    with suppress(AttributeError, OSError):           # Windows 没有这一句，别的系统偶尔也不许
        os.nice(5)                                    # 让着机器上别的活
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    backups = HERE.parent / f"{HERE.name}-backups"
    q = sub.add_parser("check")
    q.add_argument("--only")
    q.add_argument("--site", help="网站仓库的目录：连网站上的引文、字形、园图一起核（只读，不改）")
    q.set_defaults(run=check)
    q = sub.add_parser("render")
    q.add_argument("keys", nargs="*")
    q.add_argument("--only")
    q.add_argument("--out")
    q.add_argument("--view", action="append")
    q.add_argument("--plan", type=int, nargs="?", const=9, help="俯视图，每格多少像素")
    q.add_argument("--spp", type=int, default=12)
    q.add_argument("--columns", type=int, default=2)
    q.set_defaults(run=render)
    q = sub.add_parser("map")
    q.add_argument("--out", help="写在哪里，不写就是 docs/site-plan.svg；带 --only 的时候一定要写")
    q.add_argument("--site", help="网站仓库的目录：更新其中的 public/plan.svg 与 src/data/plan.json")
    q.add_argument("--only")
    q.set_defaults(run=draw)
    q = sub.add_parser("build")
    q.add_argument("--server", required=True, help="服务器目录（读其中的 server.properties 找存档和 RCON）")
    q.add_argument("--backup", default=str(backups), help="旧存档备份到哪里")
    q.add_argument("--no-backup", action="store_true", help="不备份：造完就回不去了")
    q.add_argument("--force", action="store_true", help="那块地上已经有别的东西，确定都不要了")
    q.add_argument("--keep-rules", action="store_true", help="不改这个世界的游戏规则、难度、时间天气和出生点")
    q.add_argument("--unchecked", action="store_true", help="验收没有全过也照样建")
    q.add_argument("--only", help=argparse.SUPPRESS)
    q.set_defaults(run=build)
    q = sub.add_parser("restore")
    q.add_argument("--server", required=True, help="服务器目录。服务器要先停")
    q.add_argument("--from", dest="pick", metavar="备份", help="换回哪一份，不写就是这台服务器最近的一份（造了一半的跳过）；别的服务器的，要在这里点名")
    q.add_argument("--backup", default=str(backups), help="备份都放在哪里：造园时加过 --backup 的，这里要写同一个")
    q.set_defaults(run=restore)
    q = sub.add_parser("datapack")
    q.add_argument("dir")
    q.add_argument("--only", help=argparse.SUPPRESS)
    q.set_defaults(run=datapack)
    a = p.parse_args()
    t = time.time()
    code = a.run(a)
    print(f"{time.time() - t:.1f}s")
    return code


if __name__ == "__main__":
    sys.exit(main())
