"""站得住吗：依附的东西有没有靠山，水会不会漏、底下露着什么，沙石会不会掉，灯占没占实心的格子，有没有悬在半空的零件。"""

from collections import defaultdict

import numpy as np

from core import states as S
from core.shape import WATER

SOIL = {"grass_block", "dirt", "podzol", "coarse_dirt", "rooted_dirt", "moss_block", "pale_moss_block", "mud", "muddy_mangrove_roots", "farmland", "mycelium"}
DOUBLE = {"peony", "rose_bush", "lilac", "sunflower", "tall_grass", "large_fern", "tall_seagrass", "pitcher_plant", "small_dripleaf"}
ANY_FLOOR = ("lantern", "soul_lantern")
SILT = {"mud", "clay", "moss_block", "pale_moss_block", "stone", "andesite", "tuff", "cobblestone", "mossy_cobblestone", "stone_bricks", "mossy_stone_bricks"}


def check(w):
    """返回 {问题类别: [(x,y,z,方块)]}"""
    bad = defaultdict(list)
    g, pal, o = w.g, w.pal, w.o
    X, Y, Z = g.shape
    at = lambda i, j, k: pal[g[i, j, k]] if 0 <= i < X and 0 <= j < Y and 0 <= k < Z else "air"
    names = [S.name_of(p) for p in pal]
    interesting = [i for i, n in enumerate(names) if _rule(n)]
    for i, j, k in np.argwhere(np.isin(g, interesting)):
        i, j, k = int(i), int(j), int(k)
        st = pal[g[i, j, k]]
        n, p = S.parse(st)
        why = _rule(n)(n, p, lambda di, dj, dk: at(i + di, j + dj, k + dk))
        if why:
            bad[why].append((i + o[0], j + o[1], k + o[2], st))
    return dict(bad)


def _nb(d):
    dx, dz = S.DIRS[d]
    return dx, 0, dz


def _plant(n, p, at):
    if n in DOUBLE and p.get("half") == "upper":
        return None if S.name_of(at(0, -1, 0)) == n else "双格花草缺下半截"
    if n in DOUBLE and S.name_of(at(0, 1, 0)) != n:
        return "双格花草缺上半截（没有花头）"
    b = S.name_of(at(0, -1, 0))
    if n == "small_dripleaf":
        return None if b in ("clay", "moss_block") else "花草没有土"
    return None if b in SOIL else "花草没有土"


def _mushroom(n, p, at):
    return None if S.sturdy(at(0, -1, 0), "up") else "蘑菇没有地"


def _seagrass(n, p, at):
    if n == "tall_seagrass" and p.get("half") == "upper":
        return None if S.name_of(at(0, -1, 0)) == n else "水草缺下半截"
    if n == "tall_seagrass" and S.name_of(at(0, 1, 0)) != n:
        return "水草缺上半截"
    if S.name_of(at(0, 1, 0)) in S.AIRS and n == "tall_seagrass":
        return "水草露出水面"
    return _silt(at) if S.sturdy(at(0, -1, 0), "up") else "水草没有根"


def _silt(at):
    """水是透的，看得见底：只许是泥、苔、石"""
    return None if S.name_of(at(0, -1, 0)) in SILT | WATER else "水底露着泥、苔、石以外的料"


def _vine(n, p, at):
    up = at(0, 1, 0)
    ok = 0
    for d in S.RING:
        if p.get(d) != "true":
            continue
        host = at(*_nb(d))
        if S.sturdy(host, S.OPP[d]) or S.has_tag(S.name_of(host), "leaves"):
            ok += 1
        elif S.name_of(up) == "vine" and S.props_of(up).get(d) == "true":
            ok += 1
        else:
            return "藤蔓有一面没有依附"
    if p.get("up") == "true" and not (S.sturdy(up, "down") or S.has_tag(S.name_of(up), "leaves")):
        return "藤蔓有一面没有依附"
    return None if ok or p.get("up") == "true" else "藤蔓没有依附"


def _lantern(n, p, at):
    if p["hanging"] == "true":
        up = at(0, 1, 0)
        un = S.name_of(up)
        ok = S.sturdy(up, "down") or S.has_tag(un, "fences") or S.has_tag(un, "walls") or un in ("hopper", "iron_bars") or (un == "chain" and S.props_of(up)["axis"] == "y")
        return None if ok else "灯笼没有挂处"
    dn = at(0, -1, 0)
    return None if S.name_of(dn) not in S.AIRS else "灯笼悬空"


def _carpet(n, p, at):
    return None if S.name_of(at(0, -1, 0)) not in S.AIRS else "地毯悬空"


def _bamboo(n, p, at):
    if p["stage"] == "0" and S.name_of(at(0, 1, 0)) != "bamboo":
        return "竹梢没有封顶，会疯长"
    b = S.name_of(at(0, -1, 0))
    return None if b == "bamboo" or b in SOIL or b in ("gravel", "sand") else "竹子没有土"


def _cane(n, p, at):
    b = S.name_of(at(0, -1, 0))
    if b == n:
        return None
    if b not in SOIL and b != "sand":
        return "芦苇没有土"
    wet = any(S.name_of(at(dx, -1, dz)) == "water" or S.props_of(at(dx, -1, dz)).get("waterlogged") == "true" for dx, dz in S.DIRS.values())
    return None if wet else "芦苇脚下没有水"


def _dripleaf(n, p, at):
    b, u = S.name_of(at(0, -1, 0)), S.name_of(at(0, 1, 0))
    if b not in SOIL and b not in ("clay", "big_dripleaf_stem", "big_dripleaf"):
        return "芭蕉没有土"
    if n == "big_dripleaf_stem" and u not in ("big_dripleaf_stem", "big_dripleaf"):
        return "芭蕉茎上没有叶"


def _pad(n, p, at):
    return None if S.name_of(at(0, -1, 0)) == "water" else "荷叶不在水面上"


def _fall(n, p, at):
    b = S.name_of(at(0, -1, 0))
    return "沙石会掉落" if b in S.AIRS or b == "water" else None


def _water(n, p, at):
    for d in S.RING:
        s = at(*_nb(d))
        if S.name_of(s) in S.AIRS or (not S.REGISTRY[S.name_of(s)].get("f") and _soft(S.name_of(s))):
            return "水会往旁边流"
    b = at(0, -1, 0)
    return "水会往下漏" if S.name_of(b) in S.AIRS or _soft(S.name_of(b)) else _silt(at)


def _soft(n):
    """水能冲掉的东西"""
    return n in DOUBLE and n != "tall_seagrass" or S.has_tag(n, "small_flowers") or n in ("short_grass", "fern", "vine", "torch", "pink_petals") or n.endswith("_carpet")


def _moss_hang(n, p, at):
    up = at(0, 1, 0)
    un = S.name_of(up)
    return None if un == n or S.sturdy(up, "down") or S.has_tag(un, "leaves") else "垂苔没有挂处"


def _cave_vine(n, p, at):
    up = at(0, 1, 0)
    return None if S.name_of(up).startswith("cave_vines") or S.sturdy(up, "down") else "洞穴藤没有挂处（树叶不行）"


def _cocoa(n, p, at):
    return None if "jungle" in S.name_of(at(*_nb(p["facing"]))) else "可可豆要长在丛林木上"


def _leaf(n, p, at):
    return None if p.get("persistent") == "true" else "树叶没有设成常驻，会枯落"


def _hang(n, p, at):
    return None if S.sturdy(at(0, 1, 0), "down") else "悬垂物没有挂处"


def _torch(n, p, at):
    return None if S.sturdy(at(0, -1, 0), "up") or S.has_tag(S.name_of(at(0, -1, 0)), "fences") or S.has_tag(S.name_of(at(0, -1, 0)), "walls") else "火把没有座"


def _pot(n, p, at):
    return None if S.name_of(at(0, -1, 0)) not in S.AIRS else "花盆悬空"


def _button(n, p, at):
    f = p.get("face")
    host = at(0, -1, 0) if f == "floor" else at(0, 1, 0) if f == "ceiling" else at(*_nb(S.OPP[p["facing"]]))
    need = "up" if f == "floor" else "down" if f == "ceiling" else p["facing"]
    return None if S.sturdy(host, need) else "按钮没有依附"


def _bed(n, p, at):
    d = p["facing"] if p["part"] == "foot" else S.OPP[p["facing"]]
    return None if S.name_of(at(*_nb(d))) == n else "床只有半张"


def _door(n, p, at):
    if p["half"] == "lower":
        return None if S.name_of(at(0, 1, 0)) == n and S.sturdy(at(0, -1, 0), "up") else "门不完整"
    return None if S.name_of(at(0, -1, 0)) == n else "门不完整"


def _light(n, p, at):
    """看不见的灯要放在空处。左右、前后、上下有两对都是实的，它就是墙、地或顶上缺的那一格，看过去是个窟窿"""
    pairs = [all(_hard(at(*(s * v for v in d))) for s in (1, -1)) for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    return "看不见的灯占了实心的一格" if sum(pairs) >= 2 else None


def _hard(s):
    n = S.name_of(s)
    return S.has_tag(n, "slabs") or S.has_tag(n, "stairs") or S.is_full(s) and not S.has_tag(n, "leaves") and n != "barrier" and "glass" not in n


def _rule(n):
    if n == "light":
        return _light
    if n in ("seagrass", "tall_seagrass"):
        return _seagrass
    if n in DOUBLE or (S.has_tag(n, "small_flowers") and not n.startswith("potted")) or n in (
            "short_grass", "fern", "azalea", "flowering_azalea", "pink_petals", "sweet_berry_bush") or n.endswith("_sapling"):
        return _plant
    if n in ("brown_mushroom", "red_mushroom"):
        return _mushroom
    if n == "vine":
        return _vine
    if n in ANY_FLOOR:
        return _lantern
    if n.endswith("_carpet"):
        return _carpet
    if n == "bamboo":
        return _bamboo
    if n == "sugar_cane":
        return _cane
    if n in ("big_dripleaf", "big_dripleaf_stem"):
        return _dripleaf
    if n == "lily_pad":
        return _pad
    if n == "water":
        return _water
    if n in ("gravel", "sand", "red_sand") or n.endswith("_concrete_powder") or n.endswith("anvil"):
        return _fall
    if n == "pale_hanging_moss":
        return _moss_hang
    if n in ("cave_vines", "cave_vines_plant"):
        return _cave_vine
    if n == "cocoa":
        return _cocoa
    if S.has_tag(n, "leaves"):
        return _leaf
    if n in ("hanging_roots", "spore_blossom"):
        return _hang
    if n in ("torch", "soul_torch"):
        return _torch
    if n == "flower_pot" or n.startswith("potted_"):
        return _pot
    if n.endswith("_button"):
        return _button
    if n.endswith("_bed"):
        return _bed
    if n.endswith("_door"):
        return _door
    return None


def floating(w, cells=False):
    """与地面不相连的零件：六向相邻（含棱相接的 18 向，瓦片常靠棱搭着）。返回 [(大小, 部件名, 一个坐标)]"""
    g = w.g
    air = np.array([S.name_of(p) in S.AIRS or S.name_of(p) in ("water", "lily_pad", "light") for p in w.pal])            # 屏障算实的：树枝靠它托着叶子
    solid = ~air[g]
    keep = np.zeros_like(solid)
    keep[:, 0] = solid[:, 0]
    while True:
        grow = _spread(keep) & solid
        if (grow == keep).all():
            break
        keep = grow
    left = solid & ~keep
    bare = np.array([S.name_of(p) == "barrier" for p in w.pal])[g]                                                       # 单独立在半空的屏障不算：看不见，也不用托
    out, n = [], 0
    todo = left.copy()
    while todo.any():
        s = np.unravel_index(np.argmax(todo), todo.shape)
        comp = np.zeros_like(todo)
        comp[s] = True
        while True:
            grow = _spread(comp) & left
            if (grow == comp).all():
                break
            comp = grow
        todo &= ~comp
        if bare[comp].all():
            continue
        n += 1
        one = (int(comp.sum()), w.parts[w.own[s]], tuple(int(s[i]) + w.o[i] for i in range(3)), w.pal[g[s]])
        out.append((*one, [tuple(map(int, c)) for c in np.argwhere(comp)]) if cells else one)
    return sorted(out, key=lambda q: -q[0])


def _spread(m):
    """向 18 邻域扩一格（面与棱）"""
    out = m.copy()
    for ax in range(3):
        a = [slice(None)] * 3
        b = [slice(None)] * 3
        a[ax], b[ax] = slice(1, None), slice(None, -1)
        out[tuple(a)] |= m[tuple(b)]
        out[tuple(b)] |= m[tuple(a)]
    one = out.copy()
    for p, q in ((0, 1), (0, 2), (1, 2)):
        for s1 in (1, -1):
            for s2 in (1, -1):
                a = [slice(None)] * 3
                b = [slice(None)] * 3
                a[p], b[p] = (slice(1, None), slice(None, -1)) if s1 > 0 else (slice(None, -1), slice(1, None))
                a[q], b[q] = (slice(1, None), slice(None, -1)) if s2 > 0 else (slice(None, -1), slice(1, None))
                one[tuple(a)] |= m[tuple(b)]
    return one
