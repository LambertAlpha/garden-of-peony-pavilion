"""方块状态：校验、补全、旋转，以及原版的「相邻自动连接」规则。

园子先在内存里建成，再送进 Minecraft。要让两边逐格一致，这里必须做到两件事：
  1. 写错的方块名或属性当场报错，而不是等服务器拒绝；
  2. 楼梯转角、栅栏、墙、铁栏杆这些会随邻居变形的方块，按原版规则算出最终形状。

数据来自官方数据生成器（server.jar --reports，1.21.4），只留属性、默认值、整方块标记与少量标签。
"""

import gzip
import json
from functools import lru_cache
from pathlib import Path

REGISTRY = json.loads(gzip.decompress((Path(__file__).parent / "data" / "blocks_1_21_4.json.gz").read_bytes()))

DIRS = {"north": (0, -1), "east": (1, 0), "south": (0, 1), "west": (-1, 0)}
RING = ["north", "east", "south", "west"]  # 顺时针
OPP = {"north": "south", "south": "north", "east": "west", "west": "east", "up": "down", "down": "up"}


class BadState(ValueError):
    """方块名或属性不存在"""


SIX = {"down": (0, -1, 0), "east": (1, 0, 0), "north": (0, 0, -1), "south": (0, 0, 1), "up": (0, 1, 0), "west": (-1, 0, 0)}


@lru_cache(None)
def parse(state: str) -> tuple[str, dict]:
    s = state.strip()
    if s.startswith("minecraft:"):
        s = s[10:]
    if "[" not in s:
        return s, {}
    name, rest = s.split("[", 1)
    props = dict(p.split("=") for p in rest.rstrip("]").split(",") if p)
    return name, props


@lru_cache(None)
def canon(state: str) -> str:
    """补全默认属性并排序；不合法就抛 BadState"""
    name, props = parse(state)
    reg = REGISTRY.get(name)
    if reg is None:
        raise BadState(f"1.21.4 没有这个方块：{name}")
    allowed, full = reg.get("p", {}), dict(reg.get("d", {}))
    for k, v in props.items():
        if k not in allowed:
            raise BadState(f"{name} 没有属性 {k}（可用：{', '.join(allowed) or '无'}）")
        if v not in allowed[k]:
            raise BadState(f"{name}[{k}={v}] 不合法（可用：{', '.join(allowed[k])}）")
        full[k] = v
    return join(name, full)


def join(name: str, props: dict) -> str:
    if not props:
        return name
    return name + "[" + ",".join(f"{k}={props[k]}" for k in sorted(props)) + "]"


@lru_cache(None)
def name_of(state: str) -> str:
    return parse(state)[0]


@lru_cache(None)
def props_of(state: str) -> dict:
    return parse(state)[1]


@lru_cache(None)
def has_tag(name: str, tag: str) -> bool:
    return tag in REGISTRY.get(name, {}).get("t", ())


def with_props(state: str, **kw) -> str:
    name, props = parse(state)
    return canon(join(name, {**props, **{k: str(v).lower() for k, v in kw.items()}}))


# ─────────────────────────── 旋转 ───────────────────────────

@lru_cache(None)
def rotate(state: str, turns: int) -> str:
    """绕竖轴顺时针转 turns×90°（从上往下看，北→东→南→西）"""
    turns %= 4
    if not turns:
        return state
    name, props = parse(state)
    out = dict(props)
    for key in ("facing",):
        if props.get(key) in RING:
            out[key] = RING[(RING.index(props[key]) + turns) % 4]
    if turns % 2 and props.get("axis") in ("x", "z"):
        out["axis"] = "z" if props["axis"] == "x" else "x"
    if "rotation" in props:
        out["rotation"] = str((int(props["rotation"]) + 4 * turns) % 16)
    side = {k: props[k] for k in RING if k in props}
    if side:
        for k in side:
            out[RING[(RING.index(k) + turns) % 4]] = side[k]
    return join(name, out)


# ─────────────────────────── 分类 ───────────────────────────

AIRS = {"air", "cave_air", "void_air"}


@lru_cache(None)
def is_full(state: str) -> bool:
    """六面都是完整方块（含树叶、玻璃）"""
    name, props = parse(state)
    if has_tag(name, "slabs"):
        return props.get("type") == "double"
    return bool(REGISTRY[name].get("f"))


@lru_cache(None)
def _no_connect(name: str) -> bool:
    return has_tag(name, "leaves") or has_tag(name, "shulker_boxes") or name in {
        "barrier", "carved_pumpkin", "jack_o_lantern", "melon", "pumpkin"}


@lru_cache(None)
def sturdy(state: str, face: str) -> bool:
    """原版 isFaceSturdy：这一面是否完整（栅栏、墙、火把等据此决定能不能连接或依附）"""
    name, props = parse(state)
    if has_tag(name, "leaves"):
        return False
    if has_tag(name, "slabs"):
        t = props["type"]
        return t == "double" or (t == "top" and face == "up") or (t == "bottom" and face == "down")
    if has_tag(name, "stairs"):
        if face == "up":
            return props["half"] == "top"
        if face == "down":
            return props["half"] == "bottom"
        f, shape = props["facing"], props["shape"]
        left = RING[(RING.index(f) - 1) % 4]
        right = RING[(RING.index(f) + 1) % 4]
        if shape == "straight":
            return face == f
        if shape == "inner_left":
            return face in (f, left)
        if shape == "inner_right":
            return face in (f, right)
        return False
    if has_tag(name, "trapdoors"):
        if props["open"] == "true":
            return face == OPP[props["facing"]]
        return (props["half"] == "top" and face == "up") or (props["half"] == "bottom" and face == "down")
    if name in ("dirt_path", "farmland"):
        return face == "down"
    if name in ("soul_sand", "mud"):
        return True
    return bool(REGISTRY[name].get("f"))


def is_source(state: str) -> bool:
    """水源：静水，或含着水的方块"""
    n, p = parse(state)
    return n in ("seagrass", "tall_seagrass", "kelp", "kelp_plant", "bubble_column") or p.get("waterlogged") == "true" or (n == "water" and p.get("level", "0") == "0")


@lru_cache(None)
def _shut(state: str, d: str) -> frozenset:
    """侧面 d 被挡住的几角 {(低 0 高 1, 偏哪边)}，四角都挡住水才过不去"""
    n, p = parse(state)
    sides = [e for e in RING if e not in (d, OPP[d])]
    if REGISTRY[n].get("f") or p.get("type") == "double" or n == "barrier" or (has_tag(n, "trapdoors") and sturdy(state, d)):
        return frozenset((h, e) for h in (0, 1) for e in sides)
    if has_tag(n, "slabs"):
        return frozenset((int(p["type"] == "top"), e) for e in sides)
    if not has_tag(n, "stairs"):
        return frozenset()
    f, (bend, _, hand) = p["facing"], p["shape"].partition("_")
    left, right = RING[(RING.index(f) - 1) % 4], RING[(RING.index(f) + 1) % 4]
    side = left if hand == "left" else right
    high = {frozenset((f, side))} if bend == "outer" else {frozenset((f, left)), frozenset((f, right))}
    if bend == "inner":
        high.add(frozenset((OPP[f], side)))
    low = int(p["half"] == "top")
    return frozenset({(low, e) for e in sides} | {(1 - low, e) for e in sides if frozenset((d, e)) in high})


def soaks(state: str, near: dict, below: str) -> bool:
    """原版规则：能含水的方块，四邻里有两处以上水源流得进来，底下又是实的，水就漫进去，变成水源"""
    p = parse(state)[1]
    if p.get("waterlogged") != "false" or p.get("type") == "double":
        return False
    n = sum(is_source(s) and len(_shut(state, d) | _shut(s, OPP[d])) < 4 for d, s in near.items())
    b = name_of(below)
    return n >= 2 and (is_source(below) or bool(REGISTRY[b].get("f")) or any(has_tag(b, t) for t in ("slabs", "stairs", "walls", "fences")))


@lru_cache(None)
def _is_pane(name: str) -> bool:
    return name == "iron_bars" or name == "glass_pane" or name.endswith("_stained_glass_pane")


@lru_cache(None)
def _gate_joins(state: str, direction: str) -> bool:
    name, props = parse(state)
    if not has_tag(name, "fence_gates"):
        return False
    gate_ns = props["facing"] in ("north", "south")
    return gate_ns == (direction in ("east", "west"))


def _fence_joins(me: str, other: str, direction: str) -> bool:
    n = name_of(other)
    if has_tag(n, "fences"):
        return has_tag(n, "wooden_fences") == has_tag(me, "wooden_fences")
    if _gate_joins(other, direction):
        return True
    return not _no_connect(n) and sturdy(other, OPP[direction])


def _pane_joins(other: str, direction: str) -> bool:
    n = name_of(other)
    return _is_pane(n) or has_tag(n, "walls") or (not _no_connect(n) and sturdy(other, OPP[direction]))


def _wall_joins(other: str, direction: str) -> bool:
    n = name_of(other)
    return (has_tag(n, "walls") or _is_pane(n) or _gate_joins(other, direction)
            or (not _no_connect(n) and sturdy(other, OPP[direction])))


def _covers(above: str, rect: tuple) -> bool:
    """上方方块的底面能否盖住 rect（x1,z1,x2,z2，1/16 格）。墙据此决定是高是低、要不要立柱"""
    n, p = parse(above)
    if n in AIRS:
        return False
    if sturdy(above, "down") or (has_tag(n, "stairs") and p["half"] == "bottom"):
        return True
    if has_tag(n, "leaves"):
        return True
    x1, z1, x2, z2 = rect
    boxes = []
    if has_tag(n, "fences") or has_tag(n, "walls"):
        w = 4 if has_tag(n, "walls") else 6
        a = 5 if has_tag(n, "walls") else 6
        if not has_tag(n, "walls") or p.get("up") == "true":
            boxes.append((w, w, 16 - w, 16 - w))
        on = lambda d: p.get(d) not in (None, "false", "none")
        if on("north"): boxes.append((a, 0, 16 - a, 8 if a == 6 else 11))
        if on("south"): boxes.append((a, 8 if a == 6 else 5, 16 - a, 16))
        if on("west"): boxes.append((0, a, 8 if a == 6 else 11, 16 - a))
        if on("east"): boxes.append((8 if a == 6 else 5, a, 16, 16 - a))
    elif _is_pane(n):
        boxes.append((7, 7, 9, 9))
        if p["north"] == "true": boxes.append((7, 0, 9, 9))
        if p["south"] == "true": boxes.append((7, 7, 9, 16))
        if p["west"] == "true": boxes.append((0, 7, 9, 9))
        if p["east"] == "true": boxes.append((7, 7, 16, 9))
    elif n in ("lantern", "soul_lantern") and p["hanging"] == "false":
        boxes.append((5, 5, 11, 11))
    elif has_tag(n, "stairs"):  # 倒楼梯：底面只剩后半
        f = p["facing"]
        boxes.append({"north": (0, 0, 16, 8), "south": (0, 8, 16, 16), "west": (0, 0, 8, 16), "east": (8, 0, 16, 16)}[f])
    elif n in ("dirt_path", "farmland"):
        return True
    cells = {(x, z) for x in range(x1, x2) for z in range(z1, z2)}
    for bx1, bz1, bx2, bz2 in boxes:
        cells -= {(x, z) for x in range(bx1, bx2) for z in range(bz1, bz2)}
    return not cells


POST = (7, 7, 9, 9)
ARM = {"north": (7, 0, 9, 9), "south": (7, 7, 9, 16), "west": (0, 7, 9, 9), "east": (7, 7, 16, 9)}


@lru_cache(None)
def connects(name: str) -> bool:
    """这种方块的最终形状是否取决于邻居"""
    return any(has_tag(name, t) for t in ("stairs", "fences", "walls", "fence_gates")) or _is_pane(name)


@lru_cache(None)
def joined(state: str, n: str, e: str, s: str, w: str, up: str) -> str:
    """给定四邻与上方，返回原版会得到的最终状态"""
    name, props = parse(state)
    nb = {"north": n, "east": e, "south": s, "west": w}
    if has_tag(name, "stairs"):
        return join(name, {**props, "shape": _stair_shape(props, nb)})
    if has_tag(name, "fences"):
        return join(name, {**props, **{d: str(_fence_joins(name, nb[d], d)).lower() for d in RING}})
    if _is_pane(name):
        return join(name, {**props, **{d: str(_pane_joins(nb[d], d)).lower() for d in RING}})
    if has_tag(name, "walls"):
        sides = {d: ("none" if not _wall_joins(nb[d], d) else "tall" if _covers(up, ARM[d]) else "low") for d in RING}
        return join(name, {**props, **sides, "up": str(_wall_post(sides, up)).lower()})
    if has_tag(name, "fence_gates"):
        side = ("west", "east") if props["facing"] in ("north", "south") else ("north", "south")
        return join(name, {**props, "in_wall": str(any(has_tag(name_of(nb[d]), "walls") for d in side)).lower()})
    return state


def _stair_shape(p: dict, nb: dict) -> str:
    f, half = p["facing"], p["half"]
    left = RING[(RING.index(f) - 1) % 4]

    def stair(st):
        n, q = parse(st)
        return q if has_tag(n, "stairs") else None

    def free(side):
        q = stair(nb[side])
        return q is None or q["facing"] != f or q["half"] != half

    front = stair(nb[f])
    if front and front["half"] == half and front["facing"] not in (f, OPP[f]) and free(OPP[front["facing"]]):
        return "outer_left" if front["facing"] == left else "outer_right"
    back = stair(nb[OPP[f]])
    if back and back["half"] == half and back["facing"] not in (f, OPP[f]) and free(back["facing"]):
        return "inner_left" if back["facing"] == left else "inner_right"
    return "straight"


def _wall_post(sides: dict, up: str) -> bool:
    un, up_props = parse(up)
    if has_tag(un, "walls") and up_props.get("up") == "true":
        return True
    n, e, s, w = (sides[d] for d in RING)
    none = [v == "none" for v in (n, s, w, e)]
    if all(none) or none[0] != none[1] or none[2] != none[3]:
        return True
    if (n == "tall" and s == "tall") or (e == "tall" and w == "tall"):
        return False
    return has_tag(un, "wall_post_override") or _covers(up, POST)
