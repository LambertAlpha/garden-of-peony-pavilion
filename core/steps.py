"""数据包里造园的步骤：一个函数做一步，排着队一刻一刻往下走。

    build → h/*（载入地块）→ place（等地块齐了，看看地上有没有别的东西）→ p/*（一刻放一份）→ done（收拾、染水色草色）

为什么切成一份一份，两份之间还歇一歇：服务器有个看门狗，欠下的刻数攒到 60 秒就当它死机，把它停掉。它算的是总账，不是单单一刻：
每刻 6 秒，十刻就停（实测）。歇着的那些刻能把账追回来一些。从 rebuild.py 建的不用歇（state 里记着 fast），那头每隔几秒替服务器把账抹平一回。
有两处不能切开：清空与铺地（切开了，站在上面的人会掉下去），所有的水（切开了，先放的会流走）。

状态记在存档里 peony:state 这个仓库中，停电重开也还在：
    step 放到第几份了，0 是还在等地块　　done 建成了没有（有这一条，就说明这块地早已是园子的）
    yes 说过「地上的东西清掉也不要紧」　　keep 说过「别动这个世界的规矩」　　fast 一刻接一刻地放，不歇
    tint 水色草色染上了没有　　hush 说过不要声音
"""

import json
import math
from functools import lru_cache

from core import states as S

LIMIT = 32768                                                       # 一条 fill、fillbiome 或 if blocks 最多管这么多格，超了整条作废
ABOVE = 260                                                         # 拿地面以上的部分和这么高处的天空比，一样空才算空地
REST = 10                                                           # 两份之间歇几刻
MOVE = 25                                                           # 群系四格一染，边上还会往外取齐；一片这么宽，怎么取齐都不超过 LIMIT
WORDS = ("清場鋪地", "疊山起屋", "引水入園", "懸燈鋪氈", "栽花種竹", "雕窗畫棟")

# 人摆下的、人养着的：地上有这些，就不是空地。野地里自己生出来的牛羊史莱姆不算
KEPT = """armor_stand item_frame glow_item_frame painting leash_knot end_crystal villager iron_golem snow_golem allay
minecart chest_minecart furnace_minecart hopper_minecart tnt_minecart command_block_minecart spawner_minecart
item_display block_display text_display interaction marker bamboo_raft bamboo_chest_raft""".split() + [
    f"{t}_{b}" for t in "oak spruce birch jungle acacia dark_oak mangrove cherry pale_oak".split() for b in ("boat", "chest_boat")]
TIES = ("CustomName", "Owner", "leash", "SaddleItem", "body_armor_item", "{FromBucket:1b}")                          # 起过名、认了主、拴着、备了鞍的，桶里倒出来的鱼


def kind(c, ground):
    """这一条属于哪一步（WORDS 的下标）"""
    q = c.split(" ")
    if q[0] == "kill":
        return 0
    if q[0] not in ("fill", "setblock") or "{" in c:
        return 5
    s = q[7 if q[0] == "fill" else 4]
    if s == "air":
        return 0
    n = _stage(s)
    return (0 if int(q[2]) <= ground else 1) if n == 0 else {1: 1, 2: 2, 3: 2, 4: 3, 5: 4}[n]


@lru_cache(None)
def _stage(state):
    from core.export import stage
    return stage(S.canon(state))


def batches(cmds, ground, most=3000, long=3_000_000):
    """把一长串命令切成几份 [(哪一步, [命令])]，次序不变。most 条或 long 个字一份；清场铺地（0）和放水（2）再长也不切开"""
    out, size = [], 0
    for c in cmds:
        k = kind(c, ground)
        if not out or out[-1][0] != k or (k not in (0, 2) and (len(out[-1][1]) >= most or size + len(c) > long)):
            out.append((k, []))
            size = 0
        out[-1][1].append(c)
        size += len(c)
    return out


PARTS = "peony-parts"                                                # 往下放的那一大半单成一包。两百多兆，读进来要占一个 GB 内存：要造才取出来，造完就收起来
OUT, BACK = (f'datapack {k} "file/{PARTS}"' for k in ("enable", "disable"))


def functions(w, plan, cmds, rules):
    """{函数名: 命令}：造园这一路的，连同半路停下、重开以后补染水色的"""
    x0, y0, z0, x1, y1, z1 = *w.o, *w.end
    x, y, z, yaw = plan.SPAWN
    box = f"x={x0},y={y0},z={z0},dx={x1 - x0},dy={y1 - y0 + 40},dz={z1 - z0}"
    cells = [(cx * 16, cz * 16) for cx in range(x0 >> 4, (x1 >> 4) + 1) for cz in range(z0 >> 4, (z1 >> 4) + 1)]
    wait = lambda me: [f"execute unless loaded {a} 0 {b} run return run schedule function peony:{me} 5t" for a, b in cells]
    state = "storage peony:state"
    parts = batches(cmds, plan.GRASS)
    n = len(parts)
    holds = [f"h/{i:02d}" for i in range((len(cells) + 13) // 14)]
    out = {}
    for i, h in enumerate(holds):                                    # 记下哪几块是自己占住的，放的时候只放自己的
        out[h] = [f"execute unless data {state} hold{{c{j}:1b}} store success {state} hold.c{j} byte 1 run forceload add {a} {b}"
                  for j, (a, b) in enumerate(cells) if j // 14 == i]
    out["free"] = [f"execute if data {state} hold{{c{j}:1b}} run forceload remove {a} {b}" for j, (a, b) in enumerate(cells)] + [f"data remove {state} hold"]
    out["limits"] = ["$gamerule maxCommandChainLength $(chain)", "$gamerule commandModificationBlockLimit $(limit)", f"data remove {state} chain", f"data remove {state} limit"]
    out["halt"] = [*[f"schedule clear peony:{f}" for f in (*holds, "place", *(f"p/{i:02d}" for i in range(n)), "done", "stain")],
                   f"function peony:limits with {state}", "function peony:free", f"data remove {state} step", "tag @a remove peony_host"]
    said = [f"data remove {state} {k}" for k in ("yes", "keep", "fast")]                                              # 只管一回的话
    out["stop"] = ["function peony:halt", *said, _tell("@s", "停下來了。造了一半的還在原地，再執行一次 /function peony:build 就接著從頭造"), BACK]

    again, go = "園子已經在這裏了。重造會把後來添的東西一併清掉", "peony:build_anyway"
    out["build"] = [
        "execute unless dimension minecraft:overworld run return run execute in minecraft:overworld run function peony:build",
        f"execute if data {state} {{done:1b}} unless data {state} yes unless entity @s run return run say {again}，要重造就執行 function {go}",
        f"execute if data {state} {{done:1b}} unless data {state} yes run return run " + _tell("@s", again + "　", ("［重造］", f"/function {go}")),
        "function peony:halt",
        "tag @s[type=player] add peony_host",
        OUT,                                                         # 这一句要等它读完才往下走。本来就开着的（头一回），这句不成，不碍事
        "function peony:start"]
    out["start"] = [
        f"data remove {state} whole", "function peony:whole",
        f"execute unless data {state} {{whole:1b}} run return run function peony:lame",
        f"data modify {state} step set value 0",
        f"execute unless data {state} chain store result {state} chain int 1 run gamerule maxCommandChainLength",
        f"execute unless data {state} limit store result {state} limit int 1 run gamerule commandModificationBlockLimit",
        "gamerule maxCommandChainLength 1000000", "gamerule commandModificationBlockLimit 2000000",                          # 要在「上一个」函数里放宽，才管得到下一个
        *[f"schedule function peony:{h} {i + 1}t" for i, h in enumerate(holds)], f"schedule function peony:place {len(holds) + 1}t",
        _bar("正在載入地塊……")]
    out["lame"] = [_tell("@a[tag=peony_host]", t, color="red") for t in (
        f"數據包沒有裝全，什麼也沒有動。peony-garden 和 {PARTS} 兩個文件夾要一齊放進這個世界的數據包，遊戲要正好是 1.21.4",
        "都對的話，多半是內存不夠：在啓動器裏把遊戲的內存加到 4 GB，再來一遍")] + [*said, "tag @a remove peony_host", BACK]
    # 造园少不了的函数是不是个个都在：排上再撤掉，排不上的就是缺了。不能合成一张表来问：表里缺了函数，1.21.4 照样说排上了。
    # limits 不问：它带参数，本来就排不上
    need = *holds, "place", *(f"p/{i:02d}" for i in range(n)), "done", "stain", "halt", "free", "empty", "refuse", "rules"
    out["whole"] = [f"data modify {state} whole set value 1b", *[q for f in need for q in (
        f"execute store success {state} here byte 1 run schedule function peony:{f} 999999s", f"schedule clear peony:{f}",
        f"execute if data {state} {{here:0b}} run data modify {state} whole set value 0b")], f"data remove {state} here"]
    out["build_anyway"] = [f"data modify {state} yes set value 1b", "function peony:build"]
    out["place"] = [
        *wait("place"),
        f"execute unless data {state} done unless data {state} yes unless function peony:empty run return run function peony:refuse",
        f"execute unless data {state} keep run function peony:rules",
        f"data modify {state} done set value 0b", f"data modify {state} tint set value 0b",
        f"execute as @a[predicate=peony:here] run tp @s {x + .5} {y} {z + .5} {yaw} 0",                                     # 站在工地上的先请到大门口，免得砌进墙里
        "function peony:p/00"]
    out["empty"] = _empty(x0, y0, z0, x1, y1, z1, plan.GRASS, box)
    no = "這塊地上已經有別的東西。造園會把它們全部清掉"
    out["refuse"] = [_tell("@a[tag=peony_host]", f"{no}（x {x0} 到 {x1}，z {z0} 到 {z1}）。最好另開一個空的超平坦世界；一定要造在這裏，就點　", ("［清掉，照樣造］", f"/function {go}")),
                     f"execute unless entity @a[tag=peony_host] run say {no}。真的不要了，就執行 function {go}", "function peony:halt", BACK]
    out["rules"] = rules
    for i, (k, lines) in enumerate(parts):
        then = f"schedule function peony:p/{i + 1:02d} " if i + 1 < n else "schedule function peony:done "
        out[f"p/{i:02d}"] = [*lines, f"data modify {state} step set value {i + 1}", _bar(f"{WORDS[k]}　{(i + 1) * 100 // n}%"),
                             *([f"execute if data {state} fast run return run {then}1t"] if i + 1 < n else []), f"{then}{REST}t"]
    out["done"] = [
        f"kill @e[type=item,{box}]", f"function peony:limits with {state}",
        f"execute unless data {state} keep run setworldspawn {x} {y} {z} {yaw}",
        "function peony:stain", f"data modify {state} done set value 1b",
        f"data remove {state} step", *said,
        "advancement revoke @a[predicate=peony:here] only peony:hello", "advancement grant @a[predicate=peony:here] only peony:hello",
        _tell("@a[tag=peony_host]", "園子造好了"),
        f"execute if data {state} {{tint:0b}} run " + _tell("@a[tag=peony_host]", "水色草色要把這個世界退出去重進一次（服務器要重啓）纔會染上，到時候它自己會染"),
        "tag @a remove peony_host", "function peony:wake", BACK]
    # 水色草色：群系只在开档时登记，中途装进来的要等下次开档才认得。函数里直接写它的名字，认不得的时候日志里会冒一长串报错，所以名字当参数传：
    # 认不得就叫不动，叫得动才算染上了
    spring = 'function peony:{} {{b:"garden:spring"}}'.format
    out["tint"] = [*[f"$fillbiome {a} {y0} {c} {b} {y1} {d} $(b)" for a, b in cuts(x0, x1, MOVE) for c, d in cuts(z0, z1, MOVE)], "return 1"]          # 不 return，成没成就无从记起
    out["knows"] = ['$execute if predicate {condition:"minecraft:location_check",predicate:{biomes:"$(b)"}}', "return 1"]       # 只问认不认得这个名字：开档时地块还没有载入
    out["stain"] = [*wait("stain"), f"execute store success {state} tint byte 1 run {spring('tint')}", "function peony:free"]
    out["biome"] = ["execute unless dimension minecraft:overworld run return run execute in minecraft:overworld run function peony:biome",
                    *[f"schedule function peony:{h} {i + 1}t" for i, h in enumerate(holds)], f"schedule function peony:stain {len(holds) + 1}t"]
    out["wake"] = [                                                 # 每次开档都走一遍：上回没染上的，这回认得群系了就补上
        f"execute if data {state} {{done:1b,tint:0b}} store success {state} known byte 1 run {spring('knows')}",
        f"execute if data {state} {{done:1b,tint:0b,known:1b}} run schedule function peony:biome 60t", f"data remove {state} known",
        "schedule function peony:sound 40t"]
    return out


def here(w):
    """「在园子里」：连园外那圈青山也算。导览、声音、问候都只管在这个范围里的人"""
    (a, b, c), (d, _, f) = w.o, w.end
    return {"condition": "minecraft:location_check", "predicate": {"dimension": "minecraft:overworld", "position": {
        "x": {"min": a, "max": d + 1}, "y": {"min": b - 16, "max": 120}, "z": {"min": c, "max": f + 1}}}}


def _empty(x0, y0, z0, x1, y1, z1, ground, box):
    """看这块地空不空：没有人摆下的、养着的，地面以上和高处的天空一般无二，地面处处一样。空就返回 1。

    比方块的那些串成一句，全都比过、全都一样才走得到 return 1：有哪一段比不成，也算不空
    """
    up, down = (math.isqrt(LIMIT // n) for n in (y1 - ground, ground - y0 + 1))                                        # 一段多宽，照高低现算
    same = [f"{a} {ground + 1} {c} {b} {y1} {d} {a} {ground + 1 + ABOVE} {c}" for a, b in cuts(x0, x1, up) for c, d in cuts(z0, z1, up)]
    same += [f"{a} {y0} {c} {b} {ground} {d} {a + 1} {y0} {c}" for a, b in cuts(x0, x1 - 1, down) for c, d in cuts(z0, z1, down)]            # 每一列都和东边那一列比
    same += [f"{x0} {y0} {c} {x0} {ground} {d} {x0} {y0} {c + 1}" for c, d in cuts(z0, z1 - 1, down)]                                         # 最西一列再从北往南比
    return [f"execute if entity @e[type=#peony:kept,tag=!peony,{box}] run return 0",
            *[f"execute as @e[type=!player,tag=!peony,{box}] if data entity @s {t} run return 0" for t in TIES],
            f"execute {' '.join(f'if blocks {q} all' for q in same)} run return 1", "return 0"]


def cuts(a, b, n):
    return [(i, min(i + n - 1, b)) for i in range(a, b + 1, n)]


def _tell(who, text, click=None, color="gray"):
    extra = [{"text": click[0], "color": "gold", "clickEvent": {"action": "run_command", "value": click[1]}}] if click else []
    return f"tellraw {who} " + json.dumps({"text": "", "extra": [{"text": text, "color": color}, *extra]}, ensure_ascii=False)


def _bar(text):
    return "title @a[tag=peony_host] actionbar " + json.dumps({"text": text}, ensure_ascii=False)
