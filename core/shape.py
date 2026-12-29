"""一种方块占一格里的哪一段：找路要用（checks/walk.py），造园也要用——鸟落不落得稳、灯挂不挂得住。

高度单位是 1/16 格，照 1.21.4 的碰撞箱抄下来，只记竖向。
"""

from core import states as S

WATER = {"water", "seagrass", "tall_seagrass", "kelp", "kelp_plant"}               # 长着水草的那一格也是水，底下的泥踩不住人
PASS = {"air", "vine", "torch", "wall_torch", "light", "tripwire", "glow_lichen", "hanging_roots", "spore_blossom", "structure_void",
        "sugar_cane", "lever", "ladder", "pale_hanging_moss"}
FIXED = {"lily_pad": 1, "flower_pot": 6, "campfire": 7, "chest": 14, "lectern": 16, "enchanting_table": 12, "conduit": 11,
         "decorated_pot": 16, "candle": 6, "cake": 8, "stonecutter": 9, "daylight_detector": 6, "farmland": 15, "dirt_path": 15, "mud": 14, "soul_sand": 14}


def shape(state):
    """一格的竖向碰撞区间；None 可穿过，'water' 水，'panel' 竖着的薄板"""
    n, p = S.parse(state)
    if n in WATER:
        return "water"
    if n in ("azalea", "flowering_azalea"):                                         # 开花的那种带着花的标签，可两种都是走不过去的一丛
        return (0, 16)
    if n in PASS or S.has_tag(n, "flowers") and not S.REGISTRY[n].get("f") or n in (
            "short_grass", "tall_grass", "fern", "large_fern", "pink_petals", "dead_bush", "brown_mushroom", "red_mushroom", "sweet_berry_bush",
            "crimson_roots", "warped_roots", "small_dripleaf", "big_dripleaf_stem"):
        return None
    if n.endswith(("_button", "_sign", "_banner", "_pressure_plate", "_sapling", "_torch")):
        return None
    if n.endswith("_carpet"):
        return (0, 1)
    if n.startswith("potted_"):
        return (0, 6)
    if n in FIXED:
        return (0, FIXED[n])
    if n == "big_dripleaf":
        return (11, 15)
    if n == "bamboo":
        return (0, 16)
    if n.endswith("_bed"):
        return (3, 9)
    if n == "snow":
        return (0, 2 * (int(p["layers"]) - 1)) if p["layers"] != "1" else None
    if S.has_tag(n, "slabs"):
        return {"bottom": (0, 8), "top": (8, 16), "double": (0, 16)}[p["type"]]
    if S.has_tag(n, "stairs"):
        return (0, 16)
    if S.has_tag(n, "fence_gates") or n.endswith("_door"):
        return None
    if S.has_tag(n, "trapdoors"):
        return "panel" if p["open"] == "true" else (0, 3) if p["half"] == "bottom" else (13, 16)
    if S.has_tag(n, "fences") or S.has_tag(n, "walls"):
        return (0, 24)
    if n in ("lantern", "soul_lantern"):
        return (1, 10) if p["hanging"] == "true" else (0, 9)
    if n == "chain" or n == "lightning_rod" or n == "end_rod":
        return (0, 16)
    return (0, 16)
