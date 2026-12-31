"""把内存里的园子变成 Minecraft 命令，写成数据包，或直接建进一台服务器。

同一种方块先沿 x 连成条，再沿 z 拼成片，再沿 y 摞成块，一条 /fill 顶几十条 /setblock。
顺序有讲究：先清空 → 实心块 → 会掉落的 → 水 → 依附在别人身上的 → 花木 → 细件。
建进服务器也走数据包：切成几十份，一刻放一份（core/steps.py）；水都在同一刻里放完，不会边放边流。放完再把存档读回来逐格对照（core/server.py）。
"""

import json
import os
import shutil
from collections import defaultdict
from contextlib import suppress
from pathlib import Path

import numpy as np

from core import mount, sound, steps
from core import states as S
from core.steps import LIMIT
from core.world import spot

PACK_FORMAT = 61          # 1.21.4
TAG = "peony"

FALLING = ("gravel", "sand", "red_sand", "anvil", "chipped_anvil", "damaged_anvil", "suspicious_sand", "suspicious_gravel")
NEEDS_HOST = ("lantern", "soul_lantern", "chain", "torch", "wall_torch", "ladder", "vine", "glow_lichen", "hanging_roots", "spore_blossom",
              "flower_pot", "lily_pad", "snow", "lever", "lightning_rod", "decorated_pot", "bell", "cobweb", "string", "tripwire")


def stage(state):
    """这种方块该在第几批放"""
    n, p = S.parse(state)
    if n in FALLING or n.endswith("_concrete_powder"):
        return 1
    if n in ("water", "bubble_column") or p.get("waterlogged") == "true" or n in ("seagrass", "tall_seagrass", "kelp", "kelp_plant"):
        return 2 if n == "water" else 3
    if n in NEEDS_HOST or n.startswith("potted_") or n.endswith(
            ("_carpet", "_button", "_sign", "_banner", "_torch", "_candle", "_pressure_plate", "candle", "_bed", "_door", "_amethyst_bud")):
        return 4
    if not S.REGISTRY[n].get("f") and any(S.has_tag(n, t) for t in ("flowers", "small_flowers", "saplings", "crops", "replaceable")):
        return 5
    if n in PLANTS:
        return 5
    return 0


PLANTS = {"bamboo", "sugar_cane", "big_dripleaf", "big_dripleaf_stem", "small_dripleaf", "pink_petals", "azalea", "flowering_azalea", "fern",
          "large_fern", "short_grass", "tall_grass", "dead_bush", "sweet_berry_bush", "peony", "lilac", "rose_bush", "sunflower",
          "brown_mushroom", "red_mushroom", "crimson_roots", "warped_roots", "pointed_dripstone", "cave_vines", "cave_vines_plant",
          "wildflowers", "leaf_litter", "closed_eyeblossom", "open_eyeblossom", "pale_hanging_moss", "torchflower", "pitcher_plant"}


def boxes(g, ids, flat=()):
    """把 g 中属于 ids 的格子合并成同状态的长方体，产出 (状态号, x1,y1,z1,x2,y2,z2)（数组下标）。

    flat 里的状态不沿 y 合并：藤蔓要一层一层自上而下地放，否则放到下半截时上面还没有依附，会掉
    """
    want = np.isin(g, list(ids))
    runs = defaultdict(list)                       # (y, x1, x2, 状态) -> [z...]
    X, Y, Z = g.shape
    for j in range(Y):
        m = want[:, j]
        if not m.any():
            continue
        layer = np.where(m, g[:, j], 0)
        edge = np.ones((X + 1, Z), bool)
        edge[1:X] = layer[1:] != layer[:-1]
        for k in np.nonzero(m.any(axis=0))[0]:
            cuts = np.nonzero(edge[:, k])[0]
            for a, b in zip(cuts, cuts[1:]):
                v = layer[a, k]
                if v and m[a, k]:
                    runs[(j, int(a), int(b) - 1, int(v))].append(int(k))
    plates = defaultdict(list)                     # (x1, x2, z1, z2, 状态) -> [y...]
    for (j, a, b, v), zs in runs.items():
        s = zs[0]
        for p, q in zip(zs, [*zs[1:], None]):
            if q != p + 1:
                plates[(a, b, s, p, v)].append(j)
                s = q
    for (a, b, c, d, v), ys in plates.items():
        s = ys[0]
        for p, q in zip(ys, [*ys[1:], None]):
            if q != p + 1 or v in flat:
                yield v, a, s, c, b, p, d
                s = q


def split(x1, y1, z1, x2, y2, z2):
    """超过 LIMIT 格的填充拆开"""
    n = [x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1]
    if n[0] * n[1] * n[2] <= LIMIT:
        yield x1, y1, z1, x2, y2, z2
        return
    i = max(range(3), key=lambda k: n[k])
    m = (x1, y1, z1)[i] + n[i] // 2 - 1
    hi, lo = [x2, y2, z2], [x1, y1, z1]
    hi[i], lo[i] = m, m + 1
    yield from split(x1, y1, z1, *hi)
    yield from split(*lo, x2, y2, z2)


def _cmd(state, b):
    x1, y1, z1, x2, y2, z2 = b
    if (x1, y1, z1) == (x2, y2, z2):
        return f"setblock {x1} {y1} {z1} {state}"
    return f"fill {x1} {y1} {z1} {x2} {y2} {z2} {state}"


def short(state):
    """省掉与默认值相同的属性，命令短一些"""
    n, p = S.parse(state)
    d = S.REGISTRY[n].get("d", {})
    keep = {k: v for k, v in p.items() if d.get(k) != v or S.connects(n)}
    return S.join(n, keep)


def commands(w, laid=None):
    """完整的命令序列：先清空整个世界盒，再一样一样放。laid 是细件的摆法（mount.lay），没给就全都常驻"""
    if not w.finished:
        w.finish()
    ox, oy, oz = w.o
    out = [_cmd("air", b) for b in split(*w.o, *w.end)]
    out.append(f"kill @e[tag={TAG}]")
    (a, b, c), (d, e, f) = w.o, w.end
    out.append(f"kill @e[type=!player,x={a},y={b},z={c},dx={d - a},dy={e - b + 40},dz={f - c}]")                    # 原先在这块地上的牛羊、画框、船也请走
    groups = defaultdict(list)
    flat = {i for i, s in enumerate(w.pal) if S.name_of(s) == "vine"}
    for i, s in enumerate(w.pal):
        if s != "air":
            groups[stage(s)].append(i)
    for st in sorted(groups):
        todo = []
        for v, a, b, c, d, e, f in boxes(w.g, groups[st], flat):
            todo.append(((b, a, c), v, (a + ox, b + oy, c + oz, d + ox, e + oy, f + oz)))
        # 藤蔓从上往下，其余从下往上
        todo.sort(key=lambda t: (S.name_of(w.pal[t[1]]) == "vine", -t[0][0] if S.name_of(w.pal[t[1]]) == "vine" else t[0][0], t[0]))
        for _, v, b in todo:
            s = short(w.pal[v])
            for part in split(*b):
                out.append(_cmd(s, part))
    laid = laid or mount.lay(w, TAG)
    out += laid.always + laid.marks
    out += [f'summon {k} {spot(p)} {{Tags:["{TAG}"],PersistenceRequired:1b,{nbt}}}' for k, p, nbt in w.beasts]
    return out


RULES = """randomTickSpeed 0
doVinesSpread false
doDaylightCycle false
doWeatherCycle false
doMobSpawning false
doTraderSpawning false
doPatrolSpawning false
doWardenSpawning false
doInsomnia false
doFireTick false
mobGriefing false
spawnRadius 0
spawnChunkRadius 0""".splitlines()

# 春日的水色、草色、天色：海棠红、柳丝绿都要衬在这上面。数据包要在开档之前放好，群系才认得。不写 mood_sound，暗处就没有山洞怪响
BIOME = {"has_precipitation": True, "temperature": .7, "downfall": .8,
         "effects": {"sky_color": 8037887, "fog_color": 13229286, "water_color": 2647110, "water_fog_color": 1716774, "grass_color": 8824920, "foliage_color": 7313989},
         "spawners": {}, "spawn_costs": {}, "carvers": [], "features": []}


# 窗格花叶放多少，各人自己挑：聊天栏里的字，挑了以后回的话。依次是 mount.LISTS 的头三张单子，后头的只给人多、机器慢的时候用
FINE = {"全放": "望得見的細件都放出來", "少放些": "遠處細小的先不放。要改回來：/trigger peony.fine set 1", "再少些": "只放近處的和大件的。要改回來：/trigger peony.fine set 1"}


def frozen(time_of_day=2000):
    """把园子停在三月的一个早晨：不下雨、不长草、藤不蔓延、没有野兽"""
    return [f"gamerule {r}" for r in RULES] + ["difficulty peaceful", f"time set {time_of_day}", "weather clear"]


def _json(**kw):
    return json.dumps(kw, ensure_ascii=False)


NOTE = {"借名": ("名字是借來的，句子出自戲裏", "借名，戲裏沒有這一處"), "补建": ("這一處是補建的，句子出自戲裏", "補建，戲裏沒有寫到")}      # (引了唱词的那几处怎么说, 没引的怎么说)
SIDES = "往前", "往右前方", "往右手邊", "往右後方", "掉過頭", "往左後方", "往左手邊", "往左前方"                               # 从脸朝的那边起，往右一转八分之一圈


def han(n):
    """九百九十九以内的数写成汉字"""
    d, h = "零一二三四五六七八九", n // 100
    a, b = divmod(n % 100, 10)
    ten = ("" if a == 1 and not h else d[a]) + "十" + d[b] * bool(b) if a else ("零" if h else "") + d[b]
    return (d[h] + "百" if h else "") + (ten if n % 100 or not h else "")


def tour(stops, gate, source=None):
    """游戏里的导览 {函数名: 命令}：/trigger peony.go 或点聊天栏里的字，依次走到各处的看点，打出题名和唱词，说下一处往哪边走、走几步；set 2 往回走一处。
    普通玩家也能用；人不在园子里就不送。source 是各处的来历（总平面里的 source）：不是原文里的，那一行末尾说明白"""
    out, n = {}, len(stops)
    said = lambda key, scene: "".join(f"（{NOTE[k][not scene]}）" for k in [(source or {}).get(key)] if k in NOTE)
    link = lambda text, value: {"text": text, "color": "gold", "clickEvent": {"action": "run_command", "value": "/trigger peony.go" + value}}
    go = lambda text, *more: "tellraw @s " + _json(text="", extra=[{"text": text + "　", "color": "gray"}, *more, link("［往下一處］", "")])
    for i, (key, name, line, scene, (x, y, z, yaw, pitch), way) in enumerate(stops, 1):
        where = f"往下是{stops[i][1]}" + (f"，{SIDES[round(way[1] / 45) % 8]}走{han(way[0])}步" if way else "") if i < n else "遊線到此，再點就從頭走起"
        out[f"to/{key}"] = [f"scoreboard players set @s peony.stop {i}", f"execute in minecraft:overworld run tp @s {x:.2f} {y:.4f} {z:.2f} {yaw} {pitch}", "title @s times 10 70 20",
                            "title @s subtitle " + _json(text=line.replace("。", "　").strip()), "title @s title " + _json(text=name),
                            "tellraw @s " + _json(text=f"{han(i)}／{han(n)}　{name}　{line}".strip("　") + f"《{scene}》" * bool(scene) + said(key, scene), color="gray"),
                            go(where, link("［往上一處］", " set 2"))]
    out["next"] = ["execute unless predicate peony:here run return run tellraw @s " + _json(text=f"遊園要從園子裏起步：大門在 x {gate[0]}、z {gate[2]}", color="gray"),
                   "execute if score @s peony.go matches 2 run scoreboard players remove @s peony.stop 2",
                   f"execute if score @s peony.stop matches ..-1 run scoreboard players set @s peony.stop {n - 1}",                 # 从头一处往上，回到末一处
                   "scoreboard players add @s peony.stop 1", f"execute if score @s peony.stop matches {n + 1}.. run scoreboard players set @s peony.stop 1",
                   *[f"execute if score @s peony.stop matches {i} run return run function peony:to/{q[0]}" for i, q in enumerate(stops, 1)]]
    out["tick"] = ["execute as @a[scores={peony.go=1..}] at @s run function peony:next", "scoreboard players reset @a[scores={peony.go=1..}] peony.go",
                   "scoreboard players enable @a peony.go"]
    out["load"] = ["scoreboard objectives add peony.stop dummy", "scoreboard objectives add peony.go trigger"]
    out["welcome"] = [go("按 T 打開聊天，點右邊的字，或者輸入 /trigger peony.go，就從門廳遊起"),
                      "tellraw @s " + _json(text="", extra=[{"text": "畫面不順，窗格花葉可以少放些　", "color": "gray"}, *(
                          {"text": f"［{name}］", "color": "gold", "clickEvent": {"action": "run_command", "value": f"/trigger peony.fine set {k}"}} for k, name in enumerate(FINE, 1))])]
    return out


def to_datapack(w, plan, folder, stops=(), dist=None):
    """写成数据包，folder 就是数据包自己的目录（<存档>/datapacks/peony-garden），隔壁再添一个 peony-parts。返回 (几条命令, 建成后该有几个记号)"""
    rooms(folder)                                                                 # 不能写在那里的，先说，别叫人白等几分钟
    files, n, want = contents(w, plan, stops, dist)
    write(files, folder)
    return n, want


def contents(w, plan, stops=(), dist=None, title="牡丹亭", line="裊晴絲吹來閒庭院，搖漾春如線"):
    """数据包里的全部文件：({相对路径: 一行行命令，或 json 的内容}, 几条命令, 建成后该有几个记号)。只算，不写；怎么一步步放，见 core/steps.py"""
    if dist:
        print("正在算每一件细件从哪里望得见，要半小时上下，停着不动是在算……", flush=True)
    laid = mount.lay(w, TAG, dist)
    cmds = commands(w, laid=laid)
    runs = mount.scans(TAG, "peony")
    runs["near/ask"] += [f"execute if score @s peony.pick matches {k} run tellraw @s " + _json(text=t, color="gray") for k, t in enumerate(FINE.values(), 1)]
    hooks = {"tick": ["peony:near/tick"], "load": ["peony:near/load"]}
    runs["near/load"] = [f"scoreboard objectives add peony.{k} dummy" for k in ("near", "was", "list", "pick")]
    runs["near/load"] += ["scoreboard objectives add peony.fine trigger", "function peony:near/still"]
    built, op = "data storage peony:state {done:1b}", "/function peony:build"
    hello = [f"execute unless {built} unless data storage peony:state step unless entity @s[tag=peony_told] run tellraw @s " + _json(text="", extra=[
        {"text": "這塊地上要造一座牡丹亭的園子，眼下還沒有動工。有管理權限的人輸入　", "color": "gray"},
        {"text": op, "color": "gold", "clickEvent": {"action": "suggest_command", "value": op}}]),
        f"execute unless {built} run tag @s add peony_told", f"execute unless {built} run return run advancement revoke @s only peony:hello", "tag @s remove peony_told",
        "title @s times 20 80 30", "title @s subtitle " + _json(text=line), "title @s title " + _json(text=title)]
    if stops:
        runs |= tour(stops, plan.SPAWN, {k: s.source for k, s in plan.BY_KEY.items()})
        hooks = {k: [f"peony:{k}", *v] for k, v in hooks.items()}
        hello += ["scoreboard players set @s peony.stop 0", "function peony:welcome"]
    hooks["load"].append("peony:wake")
    runs |= steps.functions(w, plan, cmds, frozen()) | sound.functions(plan) | {
        "hello": hello, "morning": ["time set 2000", "weather clear"], "dusk": ["time set 11800", "weather clear"], "rain": ["time set 3000", "weather rain"]}
    here = steps.here(w)
    return {
        **{f"data/peony/function/{name}.mcfunction": lines for name, lines in runs.items()},
        **{f"data/minecraft/tags/function/{tag}.json": {"values": v} for tag, v in hooks.items()},
        "data/peony/tags/entity_type/kept.json": {"values": steps.KEPT},
        "data/peony/predicate/here.json": here,
        "data/peony/advancement/hello.json": {"criteria": {"in": {"trigger": "minecraft:location", "conditions": {"player": [here]}}}, "rewards": {"function": "peony:hello"}},
        "data/garden/worldgen/biome/spring.json": BIOME,
        "pack.mcmeta": {"pack": {"pack_format": PACK_FORMAT, "description": f"《{title}》园林　/function peony:build"}}}, len(cmds), {"marker": len(laid.marks)}


OURS = ("data/peony", "data/garden", "data/minecraft/tags/function/tick.json", "data/minecraft/tags/function/load.json", "pack.mcmeta")
BUSY = ".writing"                                                                  # 写的时候用的小间，写完就没有了；还在，就是上一回断在半路


def rooms(folder):
    """两个包各写在哪个目录：园子，和隔壁造园用的那一大半。里头是别人的东西就停下，什么都不动"""
    root = Path(os.path.abspath(Path(folder).expanduser()))
    root = root / "peony-garden" if root.name == "datapacks" else root                 # 指到了存档放数据包的那一层，就在里头给自己另开一个
    if root.name == steps.PARTS:
        raise SystemExit(f"{steps.PARTS} 这个名字要留给造园用的那一包，请换一个")
    for home in (root, root.with_name(steps.PARTS)):
        if home.is_file():
            raise SystemExit(f"{home} 是一个文件。请给一个目录，数据包写在里头")
        others = [p.name for p in home.iterdir() if not p.name.startswith(".")] if home.exists() else []
        if others and not any((home / p).is_dir() for p in ("data/peony", BUSY)):
            raise SystemExit(f"{home} 里已经有别的东西（{'、'.join(sorted(others)[:3])}……），没有动它。请给一个空目录，例如 {home / 'peony-garden'}")
    return root, root.with_name(steps.PARTS)


def write(files, folder):
    """把数据包写进 folder，一份一份往下放的那些写进隔壁的 peony-parts。先写在各自里头的一个小间里，全都写全了才把上一回的换下来，别的东西一概不碰：半路断了，上一回的那份一个文件也不少"""
    root, parts = rooms(folder)
    heavy = {p: data for p, data in files.items() if p.startswith("data/peony/function/p/")}
    homes, moved = {root: {p: data for p, data in files.items() if p not in heavy}}, []
    if heavy:
        homes[parts] = heavy | {"pack.mcmeta": {"pack": {"pack_format": PACK_FORMAT, "description": "造園時纔用，造好了自己會收起來"}}}
    try:
        for home, some in homes.items():
            shutil.rmtree(home / BUSY, ignore_errors=True)
            for path, data in some.items():
                f = home / BUSY / "new" / path
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(("\n".join(data) if isinstance(data, list) else json.dumps(data, ensure_ascii=False, indent=2)) + "\n", encoding="utf-8", newline="\n")
        for home in homes:
            for p in OURS:
                for a, b in ((home / p, home / BUSY / "old" / p), (home / BUSY / "new" / p, home / p)):
                    if a.exists():
                        b.parent.mkdir(parents=True, exist_ok=True)
                        moved.append((a, b))
                        a.rename(b)
    except BaseException as e:
        for a, b in reversed(moved):                                              # 换到一半断了：照原路搬回去
            if b.exists() and not a.exists():
                b.rename(a)
        for home in homes:
            for p in ("data/minecraft/tags/function", "data/minecraft/tags", "data/minecraft", "data"):               # 为搬东西新开的空目录也收掉
                with suppress(OSError):
                    (home / p).rmdir()
        if isinstance(e, OSError):
            raise SystemExit(f"数据包没有写成：{e}\n上一回写的还是原样") from None
        raise
    finally:
        for home in homes:
            shutil.rmtree(home / BUSY, ignore_errors=True)
        with suppress(OSError):                                                       # 没写成的，不留一个空的
            parts.rmdir()


def to_server(w, plan, server, backup=None, stops=(), dist=None, **how):
    """建进一台本机正在运行的服务器，返回 0 表示一格不差。先看地、备份，再造，造完对照，见 core/server.py"""
    from core.server import build
    return build(w, plan, server, backup, stops, dist, **how)


def verify(w, world, want):
    """把存档读回来，和内存里的园子逐格对照。want 是建成后该有几个记号。返回 0 表示一格不差"""
    from core import anvil
    total, bad, unseen = anvil.compare(w, world)
    got = anvil.entities(world, w.o[0], w.o[2], w.end[0], w.end[2], tag=TAG)
    print(f"逐格对照：{total} 格里不同 {len(bad)} 格，没读到 {unseen} 列；细件的记号与匾联 {got}，应有 {want}")
    for q in bad[:12]:
        print("  ", q)
    return int(bool(bad or unseen or got != want))
