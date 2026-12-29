"""造园以前先看看那块地：是空地，是上回造的园子，还是别人的东西。只读存档，什么都不改。

造园要把整块地清空重放，所以有一样别人的东西就不能动手：盖的房子、装着东西的箱子、起过名的牲口、墙上的画。
野地里自己跑来的牛羊史莱姆不算；自己园里门开着、烛亮着也不算。
"""

import re
from collections import Counter
from typing import NamedTuple

import numpy as np

from core import anvil
from core import states as S
from core.steps import KEPT, PARTS, TIES

LOW, HIGH = -64, 319                                                 # 主世界从底到顶都看，免得把园子造进山肚子里
GROWN = {"water", "snow", "vine", "grass_block", "dirt", "fire", "bamboo", "bamboo_sapling"}                 # 自己会长、会流、会落的，不算人添的
CMD = re.compile(r"(fill|setblock) (-?\d+) (-?\d+) (-?\d+)(?: (-?\d+) (-?\d+) (-?\d+))? ([^\s\[{]+)")
WORD = {"chest": "箱子", "trapped_chest": "陷阱箱", "barrel": "木桶", "shulker_box": "潜影盒", "hopper": "漏斗", "furnace": "熔炉", "blast_furnace": "高炉",
        "smoker": "烟熏炉", "dispenser": "发射器", "dropper": "投掷器", "brewing_stand": "酿造台", "chiseled_bookshelf": "雕纹书架", "lectern": "讲台",
        "jukebox": "唱片机", "decorated_pot": "饰纹陶罐", "crafter": "合成器", "villager": "村民", "item_frame": "物品展示框", "glow_item_frame": "荧光物品展示框",
        "painting": "画", "armor_stand": "盔甲架", "iron_golem": "铁傀儡", "minecart": "矿车", "chest_minecart": "运输矿车", "marker": "标记", "text_display": "文字展示实体",
        "block_display": "方块展示实体", "item_display": "物品展示实体"}


class Land(NamedTuple):
    what: str                                                        # 空地、园子、别的
    lines: list                                                      # 说给人听：有些什么，在哪里
    ok: bool                                                         # 可以直接动手，不会毁掉谁的东西


def look(world, w, ground, packs=()):
    """world 是存档目录，ground 是园里平地那一层的 y，packs 是里头已经装着的园子数据包"""
    (x0, _, z0), (x1, _, z1) = w.o, w.end
    boxes = []
    g, pal, seen = anvil.read(world, x0, LOW, z0, x1, HIGH, z1, boxes)
    name = np.array([S.name_of(p) for p in pal])
    names, at = np.unique(name, return_inverse=True)
    g = at.astype(np.uint16)[g]
    pick = lambda f: np.array([bool(f(n)) for n in names])
    air = pick(lambda n: n.endswith("air"))
    state = anvil.storage(world).get("state", {})
    mine = "done" in state and bool(packs)
    lines = []
    if mine:
        want = laid(packs[0], names, w.o, g.shape)
        odd = seen[:, None, :] & (g != want) & ~pick(lambda n: n.endswith("air") or n in GROWN or _soft(n))[g]
        say = "园子造好以后有人添改过 {} 格（换过数据包、还没有重造，也会这样）"
    else:
        flat = np.array([np.bincount(g[:, j][seen], minlength=len(names)).argmax() if seen.any() else 0 for j in range(g.shape[1])])
        solid = [j + LOW for j, v in enumerate(flat) if not air[v]] if seen.any() else []
        kind = anvil.level(world)["WorldGenSettings"]["dimensions"]["minecraft:overworld"]["generator"]["type"].removeprefix("minecraft:")
        if solid and solid[-1] != ground:
            lines.append(f"这里的地面在 y={solid[-1]}，园子的地面在 y={ground}" + ("" if kind == "flat" else "：这不是超平坦世界，造出来是埋在地底下的"))
        elif kind != "flat" and not seen.all():
            lines.append("这不是超平坦世界，那块地又还没有人到过，造出来多半是埋在地底下的")
        odd = seen[:, None, :] & (g != flat[None, :, None]) & ~pick(lambda n: n.endswith("air") or _soft(n))[g]
        odd[:, :ground - LOW + 1] &= ~pick(lambda n: n in ("dirt", "grass_block"))[g[:, :ground - LOW + 1]]                    # 草皮变成泥的，填回去就是
        say = "那块地上有 {} 格别的方块"
    if odd.any():
        cells = np.argwhere(odd)
        (a, b, c), (d, e, f) = cells.min(0) + (x0, LOW, z0), cells.max(0) + (x0, LOW, z0)
        lines.append(say.format(len(cells)) + "：" + _count(Counter(names[g[odd]].tolist())) + f"；在 x {a}..{d}、y {b}..{e}、z {c}..{f} 之间")
    full = [b for b in boxes if any(b.get(k) not in (None, []) for k in ("Items", "LootTable", "item", "RecordItem", "Book"))]
    if full:
        lines.append(f"{len(full)} 个里头有东西的箱柜：" + "，".join(f"{_word(b['id'])} ({b['x']}, {b['y']}, {b['z']})" for b in full[:6]) + ("……" if len(full) > 6 else ""))
    kept, wild = Counter(), 0
    for e in anvil.beings(world, x0, z0, x1, z1):
        if any(t.startswith("peony") for t in e.get("Tags", ())):
            continue
        k = e["id"].removeprefix("minecraft:")
        own = k in KEPT or e.get("FromBucket") or any(t in e for t in TIES)
        kept[k] += bool(own)
        wild += not own
    if kept := +kept:
        lines.append("人摆下的、养着的：" + _count(kept))
    ok = not lines
    if ok:
        lines = [("那里是上回造的园子，造好以后没有人添改过" if state["done"] else "那里是上回造了一半的园子") if mine else "那块地是空的" + ("（还没有人到过）" if not seen.any() else "")]
    return Land("园子" if mine else "空地" if ok else "别的", lines + ([f"另有 {wild} 只没主的走兽或掉在地上的东西，会一并清走"] if wild else []), ok)


def laid(pack, names, o, shape):
    """上回的数据包往地里放了什么：照它的命令重放一遍。返回和 names 对得上的编号，不认得的一律是 65535"""
    ids = {n: i for i, n in enumerate(names)}
    out, lo = np.full(shape, ids.get("air", 65535), np.uint16), (o[0], LOW, o[2])
    for f in sorted(f for p in (pack, pack.with_name(PARTS)) for f in (p / "data/peony/function/p").glob("*.mcfunction")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if m := CMD.match(line):
                q = m.groups()
                a = [int(v) - k for v, k in zip(q[1:4], lo)]
                b = [int(v) - k + 1 for v, k in zip(q[4:7] if q[4] else q[1:4], lo)]
                if min(b) > 0:
                    out[max(a[0], 0):b[0], max(a[1], 0):b[1], max(a[2], 0):b[2]] = ids.get(q[7], 65535)
    return out


def _soft(n):
    return n in S.REGISTRY and not S.REGISTRY[n].get("f") and any(S.has_tag(n, t) for t in ("flowers", "small_flowers", "saplings", "crops", "replaceable"))


def _word(k):
    k = k.removeprefix("minecraft:")
    return WORD.get(k, k)


def _count(c):
    return "、".join(f"{_word(k)} {n}" for k, n in c.most_common(6)) + ("……" if len(c) > 6 else "")
