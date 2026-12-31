"""细件怎么摆进游戏：看得见才现身。

客户端每帧要把在场的细件从头数一遍，看在不在镜头里，光影算影子时再数一遍，每刻还要逐件走一遍；六十多万件一直在场就走不动。
可站在一处，望得见又大得看得清的平均不到三万。core/seen.py 把人能到的地方分成一千两百来片，算好从每一片望去每件露出多大，这里照着摆：

分组：挨在一起、从差不多同样几片望得见的归一组；匾联的字、远近两档的枝叶各归各的组。每组立一个记号（marker，只在服务器上，客户端不知道它），这一组写成文字收在记号身上。
      写成文字而不写成一条条命令，是因为命令解开了要常驻内存，一件约三千字节，六十多万件就是一千八百多兆。
挑选：从一片望去，一组平均每件露出来够一个门槛，或者里头有一件露得多，这一片就要它。要的太多了，先要字和整朵的花，再要露得最多的。
      园里人多了，各人另照一张短些的单子；电脑吃力的，自己也可以挑短些的。刚有人进园，先照最短的放，看着钟，服务器跟得上再一档一档添，跟不上就退。
放收：每片当中也立一个记号。人在哪一片里，就把那一片要的几组照着文字放出来，近的先放，别的收掉；分远近两档的，等替它的那一档放好了再收。
      每片算的时候替人多看了几步，所以走过去时已经在那儿了，不会忽然冒出来。

每件的位置就在它自己底下当中，取景框贴着它：镜头外的不画，多近才画也按它自己的远近算。原来取光的那一格另算好亮度写死，样子不变。
试过让一组的细件骑在一件身上：服务器省了每 60 刻补发一次位置，可客户端每刻要给骑着的逐件找座次，两万件在场时反倒多花三倍（真客户端实测）。
"""

import itertools
import math
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from core import light, seen
from core import states as S
from core.seen import SIZE, WIDE
from core.turn import corners
from core.world import SOFT, spot

FETCH = math.ceil(WIDE * 3 ** .5)                                                 # 收一组的时候，从记号往外找几格
SPLIT = 750                                                                       # 拆成两组，能省下这么多「件 × 片」的白放，才值得多立一个记号。记号不管用不用得着，服务器每刻都要走它一遍，
                                                                                  # 立一个，顶得上在一千两百多片里处处多放半件（六十的时候立了三万九千个，一件细件不放也占掉小半刻）
CAP, FAIR, MUST = 2, .3, 2                                                        # 一件最多算露出几个门槛；一组平均每件够这么多，或者有一件露出这么多，整组都放
LEAF, CLOSE = .5, 8                                                               # 花木、草皮、碎石打几折：窗格少一根一眼就看得出，枝叶少几片看不大出
                                                                                  # 几格以内的不打折：脚边的草花走到跟前才一丛丛冒出来，那是看得出的
DEAR = 8                                                                          # 反过来，有的缺不得，排队时一件顶几件：石皮底下是空的，缺一片就是一个窟窿；戏里的正主也往前排，
                                                                                  # 芍药阑的花板缺几根，就剩个空框子。细件上写 dear，或在 w.dear 里按部件登记；
                                                                                  # 只加给看得清的（够 FAIR 个门槛），看不清的不占位子
LISTS = ("whole", 1), ("few", 0), ("some", 2), ("many", 3), ("throng", 5)          # 几张单子，后一张只从前一张里挑：(名字, 园里有几个人起用它)。记 0 的不看人数，服务器慢、自己要少放的才用
ROOM = 30000, 18000, 10000, 5000, 2500                                            # 照各张单子，一片最多要多少件；再多就从露得最少的减起
                                                                                  # 人每走一步（一秒二十步），服务器都把在场的从头数一遍：这一步没数完，下一步又到了，
                                                                                  # 那一刻就永远完不了，六十秒后服务器自己关掉（真出过）。几个人分头走，步数件数一齐翻倍，人多了要减得更狠。
                                                                                  # 头一张不能再长：M3 上同时开着游戏和光影，边走边放，三万件一刻四十六毫秒，刚好守住一秒二十刻
WALL, SPAN = 59999968, 100000                                                     # 世界边界原来多宽；叫它一百秒收窄十万格，一毫秒正好一格，读它的宽就是看钟：游戏命令里只有它照真的时间走。
                                                                                  # 边界在三千万格外，看不见碰不着；人走光了复原；有人另划过边界的，不动它
LOOK, EVEN, SLOW = 2, 540, 750                                                    # 隔几回（一回 TURN 刻）看一次钟；这十刻本该五百毫秒，不到 EVEN 算跟得上，连着两回到了 SLOW 就退一档
CALM, HOLD = 4, (60, 960)                                                         # 接连几回跟得上才添一档；退过以后先等 HOLD 这么多回再试，再退再加倍
ONES = dict(zip(itertools.combinations(range(len(LISTS) + 1), 2), "abcdefghijlmnop"))        # 贴在记号上的标签，哪一片要：从第几张单子起、到第几张为止，一样一个字母
BLOCKS = "ABCDE"                                                                  # 整块都要的：到第几张为止
TAGS = 1000                                                                       # 一个记号最多贴几个标签。游戏里一件实体最多 1024 个，多出来的不声不响就没了
ALIKE = .7                                                                        # 相邻几片合成的一块里，要它的过了这么多成，就算整块都要：只贴一个标签，少占内存
MOST = 256                                                                        # 一组最多几件
AT_ONCE = (8, 4, 2, 1)                                                            # 一个函数一口气放几件：一组拆成这样几份，几条命令就放完
ROOMY = 2                                                                         # 渲染距离 16 时游戏把距离放宽两倍（÷8，最多 2.5）。view_range 按这个设置写
TURN, REST = 5, 20                                                                # 几刻看一回人换了片没有；没换，也每隔这么多回重看一遍（地块可能才载入）
PACE, REACH = 200, 64                                                             # 一刻放几件（园里有几个人，就几个人分），最多翻看几组。
                                                                                  # 数件数不数组数：一组从一件到 MOST 件都有，照组数放，有的刻太长，有的地方又半天放不满
LATE = 2                                                                          # 换远近两档，新的放好以后过几刻才收旧的：客户端收到一件，下一刻才画得出来


class Laid(NamedTuple):
    """摆法。always：常驻的命令（不知道人站在哪里时才用）；marks：各组、各片的记号；team：[[件号…]]；
    sees：照 LISTS 各张单子，(组, 片) 这一片要不要这一组，后一张套在前一张里；zones：分片（seen.Zones）；far：每件最远从几格外望得见；some：算过的件（全算就都是真）"""
    always: list
    marks: list
    team: list = ()
    sees: tuple = ()
    zones: seen.Zones = None
    far: np.ndarray = None
    some: np.ndarray = None


def lay(w, tag, dist=None, part=1):
    """定下整园细件的摆法。dist 是走得到的格子；没给就全都常驻。part：只摆几成，每片的上限也照着缩（检查用，省时间）"""
    ds = pieces(w)
    if not ds:
        return Laid([], [])
    c, lit = corners(ds), light.levels(w)
    if not dist:
        return Laid([f"summon block_display {t}" for t in written(w, c, range(len(w.displays)), [tag], np.full(len(ds), float(seen.FAR)), lit)], [])
    z, team, far, sees, some = plan(w, c, dist, part)
    return Laid([], marks(w, tag, c, z, team, far, sees, lit), team, sees, z, far, some)


def which(who):
    """园里有 who 个人，用第几张单子（从零数）"""
    return max([k for k, (_, n) in enumerate(LISTS) if 0 < n <= who], default=0)


def pieces(w):
    """全部细件，远看的替身（kit/afar.py）接在后头。组里的件号都照这张表"""
    return w.displays + w.afar


def plan(w, c, dist, part=1):
    """分组与挑选：(分片, [[件号…]], 每件最远从几格外望得见, 各张单子：每片要哪几组, 哪几件算过)"""
    ds = pieces(w)
    h = seen.heap(w, ds)
    z = seen.zones(w, h.m, dist)
    sure, one = np.array([d.get("least", 0) for d in ds], float), np.array([d.get("one", 0) for d in ds])
    dear = np.array([d.get("dear") or (1 if d["state"].startswith("moss") else w.dear.get(d.get("part"), 1)) for d in ds], float)
    leaf, can = (sure == 0) & soft(w, ds) & np.array(["dear" not in d for d in ds]), seen.glance(h, z)
    todo, some = [q for k, q in enumerate(cells(c, ds)) if k * part % 1 < part], np.zeros(len(ds), bool)
    some[np.concatenate(todo)] = True
    with ThreadPoolExecutor() as pool:                                            # 一格一格分给各个核，快的多做
        got = list(pool.map(lambda ids: _sort(h, z, ids, sure, leaf, dear, can, one), todo))
    team = [q for t, *_ in got for q in t]
    far = np.zeros(len(ds))
    for t, reach, *_ in got:
        for q, r in zip(t, reach):
            far[q] = r
    total, top, much = (np.concatenate([q[k] for q in got]) for k in (2, 3, 4))
    _whole(one, team, top, far)
    use = top.max(1) > 0                                                          # 整块牌子哪里都望不见的，这时候才不要
    team, total, top, much = [t for t, u in zip(team, use) if u], total[use], top[use], much[use]
    n = np.array([len(q) for q in team])
    head, sees = [q[0] for q in team], []
    word, at, much = one[head] != 0, h.swap[head], much / n[:, None]
    much = np.where((word & (dear[head] == 1))[:, None] & (much >= FAIR), much * DEAR, much)                         # 认得出的字、看得清的整朵花往前排
    key = np.unique(np.abs(at).round(3), axis=0, return_inverse=True)[1].ravel() + 1
    unit = np.where(at[:, 3] != 0, key * np.sign(at[:, 3]), np.where(word, key.max() + np.abs(one[head]), 0)).astype(int)
    for room in ROOM:
        sees.append(choose(n, total, top, z.block, room * part, word | (sure[head] > 0), unit, *sees[-1:], much=much))
    return z, team, far, tuple(sees), some


def _whole(one, team, top, far):
    """同一行字一笔不能少：哪一片望得见一笔，就一笔不少地放；多远不画了，也一齐不画。各字打头的三笔（记负号）画得更远，别的笔在，它们也一定在"""
    lead = one[[q[0] for q in team]]
    for k in np.unique(np.abs(lead[lead != 0])):
        fine, every = np.flatnonzero(lead == k), np.flatnonzero(np.abs(lead) == k)
        for mine, q in ((fine, fine), (np.flatnonzero(lead == -k), every)):       # 粗的把细的那些片也算上
            if len(mine):
                top[mine] = top[q].max(0)
                far[np.concatenate([team[t] for t in mine])] = max(far[team[t]].max() for t in q)


def soft(w, ds):
    """哪几件是花木、草皮、碎石（登记时就算 SOFT 的部件）"""
    kind = {n: k == SOFT for n, k in zip(w.parts, w.kind)}
    return np.array([kind.get(d.get("part"), True) for d in ds])


def cells(c, ds):
    """[件号的数组]：同在 WIDE 格见方里的，按位置排好，次次一样。分远近两档的看它那一小方的当中落在哪一格（kit/afar.py），真件和替身才归在一处"""
    at, out = np.floor(seats(c, ds)[0] / WIDE).astype(int), {}
    for i, (p, d) in enumerate(zip(map(tuple, at.tolist()), ds)):
        out.setdefault(tuple(math.floor(v / WIDE) for v in d["swap"][:3]) if "swap" in d else p, []).append(i)
    return [np.array(q) for _, q in sorted(out.items())]


def _sort(h, z, ids, sure, leaf, dear, can, one):
    """一格里的细件分组：([[件号…]], [各件最远从几格外望得见], (组, 片) 一共露出几个门槛, (组, 片) 露得最多的一件露出几个，(组, 片) 排队时一共算多大)。
    哪一片都望不见的不摆；字先都留着，见 _whole"""
    v = seen.worth(h, z, ids, sure, can)
    ok = (v.max(1) > 0) | (one[ids] != 0)
    ids, v = ids[ok], v[ok]
    mid = z.heart + (0, seen.TALL, 0)
    away = np.linalg.norm(h.mid[ids][:, None] - mid, axis=2)
    much = v * np.where(v >= FAIR, dear[ids][:, None], 1)
    seen_, v = v, np.where(leaf[ids][:, None], v * np.where(away < CLOSE, 1, LEAF), much)
    kind = np.where(one[ids] != 0, 1e6 + one[ids], h.swap[ids, 3] + 1000 * (sure[ids] > 0))      # 几格以外换远近一样的归一组，一定要在场的另归一组，字是一行一组
    todo, team = [np.flatnonzero(kind == k) for k in np.unique(kind)], []
    while todo:
        two = None if one[ids[(k := todo.pop())[0]]] else _halve(v, k)
        if two:
            todo += two
        else:
            team += _parts(k)
    far = np.minimum(np.where(seen_ > .3, away + z.rim, 0).max(1), h.upto[ids] + .5)
    table = lambda f, t=v: np.array([f(t[k], 0) for k in team], np.float32).reshape(-1, t.shape[1])
    return [ids[k].tolist() for k in team], [far[k] for k in team], table(lambda q, a: np.minimum(q, CAP).sum(a)), table(np.max), table(np.sum, much)


def _parts(k):
    return [q.tolist() for q in np.array_split(k, math.ceil(len(k) / MOST))]


def _gain(v):
    """这几件归一组，各片合起来赚多少：要它的那些片里，露出来的（几个门槛）减去要画的（几件，打 FAIR 折）"""
    s, n = np.minimum(v, CAP).sum(0), len(v) * FAIR
    return ((s - n) * ((s >= n) | (v.max(0) >= MUST))).sum()


def _halve(v, k):
    """按从哪几片望得见分成两堆；赚头抵不过多立一个记号，就不分"""
    if len(k) < 2:
        return None
    e = np.minimum(v[k], 4)
    p = e[e.sum(1).argmin()]                                                      # 露得最少的一件，和与它差得最多的一件，各拉一堆
    q = e[np.abs(e - p).sum(1).argmax()]
    for _ in range(4):
        side = np.abs(e - p).sum(1) <= np.abs(e - q).sum(1)
        if side.all() or not side.any():
            return None
        p, q = e[side].mean(0), e[~side].mean(0)
    a, b = k[side], k[~side]
    return [a, b] if _gain(v[a]) + _gain(v[b]) - _gain(v[k]) > SPLIT else None


def choose(n, total, top, block, room, floor=None, unit=None, among=None, much=None):
    """每片要哪几组，(组, 片)：平均每件露出来够 FAIR 个门槛的，或者里头有一件露得多的。合起来超过 room 件，就从露得最少的减起：
    照一件露出多大（much）排，不能照够几个门槛排——那是封了顶的，过了顶的一大半都算一样，一片条石和一粒碎屑抢位子，谁输谁赢只看编号。

    floor：这几组（一行字、一整朵花、一定要在场的）只要望得见一点就够格；位子不够了，照样和别的比大小。
    unit：要一齐进退的几组记同一个号，平常的记 0。一行字少一笔就成了错字，要么一笔不少，要么整行不放。
    分远近两档的，真件记正的，替身记负的：各片照远近挑一档，不跟着整块走，否则两档会一齐在场。走到近处，真件排不上队，也不留空当——
    替身件数少，先占住位子，再看剩下的够不够把它换成真件。
    among 是人少时的那张单子，只从里头挑；在那张上已经换成替身的，在这张上也只能是替身。
    挑两遍：头一遍各片自己挑；一块里大半都挑中的，第二遍整块都要，位子先给它们留着，别的在剩下的位子里排
    """
    worth, wide = np.maximum(total / n[:, None] / FAIR, top / MUST), np.diff(block)
    if floor is not None:
        worth = np.where(top > 0, np.maximum(worth, floor[:, None]), worth)
    rank, ok, first = worth if much is None else much, worth >= 1, np.zeros(worth.shape, bool)
    unit, among = np.zeros(len(n), int) if unit is None else unit, np.ones(worth.shape, bool) if among is None else among
    each = np.unique(unit[unit > 0])
    real, fake = np.flatnonzero(unit > 0), np.flatnonzero(np.isin(-unit, each))
    a, b = np.searchsorted(each, unit[real]), np.searchsorted(each, -unit[fake])
    full, size = _add(a, n[real, None] * ok[real], len(each)), _add(b, n[fake, None], len(each))[:, 0]                 # 一处的真件要多少件，替身多少件（没有替身的是 0）
    value = _add(a, np.where(ok[real], rank[real] * n[real, None], 0), len(each))                                    # 露出来一共多大
    more = full > size[:, None]                                                   # 真件反倒不比替身多的，照平常的排
    up = more & (_add(a, n[real, None] * (ok & among)[real], len(each)) == full)                                     # 还能是真件的；其余的，上一张是替身，这一张也是
    low = more & (up | (_add(b, (among & ~ok)[fake].astype(int), len(each)) > 0))
    for _ in range(2):
        out = (ok | first) & among
        out[real] &= ~more[a]
        got, stay = up.copy(), low.copy()
        for z in np.flatnonzero(n @ out + np.where(up, full, size[:, None] * low).sum(0) > room):
            k, s, t = np.flatnonzero(out[:, z]), np.flatnonzero(low[:, z] & (size > 0)), np.flatnonzero(up[:, z])
            cost = np.concatenate([n[k], size[s], full[t, z] - size[t]])
            r = np.concatenate([rank[k, z], value[s, z] / size[s], value[t, z] / full[t, z]])
            q, keep = np.lexsort((-r, ~np.concatenate([first[k, z], np.zeros(len(s) + len(t), bool)]))), np.zeros(len(r), bool)
            keep[q[_fit(cost[q], room)]] = True
            out[k, z], stay[s, z], got[t, z] = np.split(keep, [len(k), len(k) + len(s)])
        got &= stay
        out[real] |= got[a] & ok[real]
        out[fake] |= (stay & ~got)[b]
        first = (np.add.reduceat(out, block[:-1], axis=1, dtype=int) > ALIKE * wide).repeat(wide, axis=1)
        first[unit != 0] = False
    return out


def _add(k, v, n):
    """各行照 k 归到 n 堆里，一堆加成一行"""
    out = np.zeros((n, v.shape[1]), v.dtype)
    np.add.at(out, k, v)
    return out


def _fit(cost, room):
    """照次序往里放，放不下的跳过，后头小的还补得上。返回放下了哪几样（第几个）"""
    k, got = np.arange(len(cost)), []
    while len(k):
        s = np.cumsum(cost[k])
        m = np.searchsorted(s, room, "right")
        got.append(k[:m])
        room -= s[m - 1] if m else 0
        k = k[m + 1:]
        k = k[cost[k] <= room]
    return np.concatenate([[], *got]).astype(int)


def marks(w, tag, c, z, team, far, sees, lit):
    """各片、各组的记号。一组的细件写成几份文字，每份 AT_ONCE 件；记号立在它们当中。哪几片要它，写成标签贴在上头"""
    ds = pieces(w)
    out, wide, at = [], np.diff(z.block), seats(c, ds)[0]
    for k, (p, b) in enumerate(zip(z.heart + w.o, np.arange(len(wide)).repeat(wide))):
        names = ",".join([f'{q}:"{tag}_{q}{k}"' for q in ONES.values()] + [f'{q}:"{tag}_{q}{b}"' for q in BLOCKS])
        out.append(f'summon marker {spot(p)} {{Tags:["{tag}","{tag}_{"zone" if k < z.low else "pond" if k < z.wet else "sky"}"],data:{{{names},k:{k + 1}}}}}')
    for g, (ids, want) in enumerate(zip(team, labels(tag, z, sees))):
        t, n = written(w, c, ids, [tag, f"{tag}_g{g}"], far, lit), {}
        for m in AT_ONCE:
            while len(t) >= m:
                n.setdefault(m, []).append("{" + ",".join(f"{chr(97 + k)}:'{v}'" for k, v in enumerate(t[:m])) + "}")
                t = t[m:]
        body = ",".join(f"n{m}:[{','.join(q)}]" for m, q in n.items())
        assert len(want) <= TAGS, f"第 {g} 组要贴 {len(want)} 个标签，游戏里最多 1024 个：把 ALIKE 调低一点"
        p = (at[ids].min(0) + at[ids].max(0)) / 2                                 # 上下左右的正当中：收的时候从这里往外找 FETCH 格，站偏了梢头就收不掉，走一回多留几件
        assert np.linalg.norm(at[ids] - p, axis=1).max() < FETCH - .02, f"第 {g} 组有一件离记号太远，收不掉"
        tags = ",".join(f'"{t}"' for t in (tag, tag + "_group", *[tag + "_afar"] * (ids[0] >= len(w.displays)), *[tag + "_pair"] * ("swap" in ds[ids[0]]), *want))
        out.append(f'summon marker {spot(np.floor(p * 100) / 100)} {{Tags:[{tags}],data:{{g:"{tag}_g{g}",c:{len(ids)},{body}}}}}')
    return out


def labels(tag, z, sees):
    """各组贴哪些标签。哪几张单子上有它，总是连着的几张，一片贴一个就说清了（ONES）。多半是从头一张起：一块里头每片都是这样的，照要得最少的那片贴那一块的（BLOCKS），再给要得更多的几片各贴一个"""
    s, wide = np.array(sees), np.diff(z.block)
    a, b = s.argmax(0), np.where(s.any(0), len(s) - s[::-1].argmax(0), 0)         # 从第几张起，到第几张为止
    assert (s.sum(0) == np.where(b > 0, b - a, 0)).all(), "有一组在几张单子上断断续续"
    times = np.where(a == 0, b, 0)
    least = np.minimum.reduceat(times, z.block[:-1], axis=1)
    lone = np.where(a == 0, times > least.repeat(wide, axis=1), b > 0)
    return [[f"{tag}_{BLOCKS[q[k] - 1]}{k}" for k in np.flatnonzero(q)] + [f"{tag}_{ONES[int(i[k]), int(j[k])]}{k}" for k in np.flatnonzero(m)] for q, i, j, m in zip(least, a, b, lone)]


def reads(k):
    """照第 k 张单子（从零数），认哪几个字母"""
    return "".join(q for (i, j), q in ONES.items() if i <= k < j) + BLOCKS[k:]


def scans(tag, space):
    """{函数名: 命令}：看人站在哪一片、该看见哪几组，近的先放，用不着的收掉。换了片、来了人走了人才重看，平时只看一眼人在哪。space 是函数的命名空间。
    园里人多了，大家都用短些的单子；电脑吃力的，自己也可以挑一张短的：/trigger space.fine set 第几张。
    刚来人从最短的单子放起，服务器跟得上才换长一张的；慢下来就退回去"""
    want, late, near, own, pick, ask = f"{tag}_want", f"{tag}_late", *(f"{space}.{k}" for k in ("near", "list", "pick", "fine"))
    todo, on, us, asking = f"tag={want},tag=!{tag}_on", f"function {space}:near/on", f"@a[predicate={space}:here]", f"@a[scores={{{ask}=1..}}]"
    at, idle = f"storage {space}:near at", f"@e[type=marker,tag={tag}_on,tag=!{want}"
    return {
        "near/tick": [f"execute as {asking} run function {space}:near/ask", f"scoreboard players reset {asking} {ask}", f"scoreboard players enable @a {ask}",
                      f"scoreboard players add #turn {near} 1", f"execute if score #turn {near} matches {TURN}.. run function {space}:near/turn",
                      f"execute if score #todo {near} matches 1.. as {us} at @s run function {space}:near/fill",
                      f"execute if score #todo {near} matches 0 if score #late {near} matches 1.. run function {space}:near/late"],
        "near/fill": [f"scoreboard players set #sum {near} 0", f"execute as @e[type=marker,{todo},sort=nearest,limit={REACH}] at @s run {on}"],
        "near/late": [f"scoreboard players remove #late {near} 1",                                         # 该放的都放好了，再过 LATE 刻，把替下来的那一档收掉
                      f"execute if score #late {near} matches 0 as @e[type=marker,tag={late}] at @s run function {space}:near/off"],
        "near/ask": [f"scoreboard players operation @s {pick} = @s {ask}", f"scoreboard players set #rest {near} {REST}"],
        "near/turn": [f"scoreboard players set #turn {near} 0", f"scoreboard players add #rest {near} 1",
                      f"execute store result score #now {near} if entity {us}", f"execute unless score #now {near} = #who {near} run scoreboard players set #rest {near} {REST}",
                      f"scoreboard players operation #who {near} = #now {near}",
                      f"execute store result score #now {near} if entity @e[type=marker,tag={tag}]",      # 地块刚载入、刚卸下，记号的数目就变了
                      f"execute unless score #now {near} = #there {near} run scoreboard players set #rest {near} {REST}",
                      f"scoreboard players operation #there {near} = #now {near}",
                      f"execute if score #who {near} matches 1.. run scoreboard players add #beat {near} 1",
                      f"execute if score #beat {near} matches {LOOK}.. run function {space}:near/clock",
                      f"execute if score #who {near} matches 0 unless score #clock {near} matches 0 run function {space}:near/still",
                      f"execute as {us} at @s run function {space}:near/where",
                      f"execute if score #todo {near} matches 1.. store result score #todo {near} if entity @e[type=marker,{todo}]",
                      f"execute if score #rest {near} matches {REST}.. run function {space}:near/sort"],
        "near/clock": [f"scoreboard players set #beat {near} 0", f"execute if score #clock {near} matches 1 run function {space}:near/look",
                       f"execute unless score #clock {near} matches 1.. run function {space}:near/wind"],
        "near/wind": [f"execute store result score #edge {near} run worldborder get", f"scoreboard players set #clock {near} 2",      # 上发条。2 是别人在用边界：没有钟可看，照第二张单子
                      f"execute if score #edge {near} matches {WALL - SPAN}.. run scoreboard players set #clock {near} 1",
                      *[f"execute if score #clock {near} matches 1 run worldborder set {to}" for to in (WALL, f"{WALL - SPAN} {SPAN // 1000}")],
                      f"scoreboard players set #last {near} {WALL}",
                      *[f"execute if score #clock {near} matches 2 run scoreboard players set #{k} {near} {v}" for k, v in (("level", 2), ("rest", REST))]],
        "near/look": [f"execute store result score #edge {near} run worldborder get", f"scoreboard players operation #last {near} -= #edge {near}",      # 上回看钟到这回，过了几毫秒
                      *[f"execute {'if' if hit else 'unless'} score #last {near} matches {when} run scoreboard players {do}" for k, when in (("calm", f"..{EVEN}"), ("slow", f"{SLOW}.."))
                        for hit, do in ((1, f"add #{k} {near} 1"), (0, f"set #{k} {near} 0"))],
                      f"scoreboard players operation #last {near} = #edge {near}",
                      f"execute if score #edge {near} matches ..{WALL - SPAN + 5000} run scoreboard players set #clock {near} 0",                      # 快走到头了，这就重上
                      f"execute if score #slow {near} matches 2.. if score #level {near} matches ..{len(LISTS) - 1} run function {space}:near/less",
                      f"execute if score #calm {near} >= #wait {near} if score #todo {near} matches 0 if score #level {near} matches 2.. run function {space}:near/more"],
        "near/more": [f"scoreboard players remove #level {near} 1", f"scoreboard players set #calm {near} 0", f"scoreboard players set #rest {near} {REST}"],
        "near/less": [f"scoreboard players add #level {near} 1", f"scoreboard players operation #wait {near} += #wait {near}",
                      *[f"execute if score #wait {near} matches {when} run scoreboard players set #wait {near} {v}" for when, v in ((f"..{HOLD[0]}", HOLD[0]), (f"{HOLD[1]}..", HOLD[1]))],
                      *[f"scoreboard players set #{k} {near} {v}" for k, v in (("slow", 0), ("calm", 0), ("rest", REST))]],
        "near/still": [f"execute if score #clock {near} matches 1 run worldborder set {WALL}",      # 人走光了，或者服务器刚开
                       *[f"scoreboard players set #{k} {near} {v}" for k, v in (("clock", 0), ("beat", 0), ("slow", 0), ("calm", 0), ("wait", CALM), ("level", len(LISTS)))]],
        "near/find": [f"data remove {at}", f"data modify {at} set from entity @n[type=marker,tag={tag}_zone,distance=..{seen.AFOOT}] data",          # 人在哪一片（seen.Zones.at）
                      *[f"execute unless data {at} run data modify {at} set from entity @n[type=marker,tag={tag}_{q}] data"
                        for q in (f"pond,distance=..{seen.AFLOAT}", f"sky,distance=..{seen.SKY[0]}", "sky")]],
        "near/where": [f"scoreboard players operation @s {space}.was = @s {near}", f"function {space}:near/find", f"execute store result score @s {near} run data get {at}.k",
                       f"execute unless score @s {near} = @s {space}.was run scoreboard players set #rest {near} {REST}"],
        "near/sort": [f"scoreboard players set #rest {near} 0", f"tag @e[type=marker,tag={want}] remove {want}",
                      *[f"execute if score #who {near} matches {n}.. run scoreboard players set #list {near} {k}" for k, (_, n) in enumerate(LISTS, 1) if n],
                      f"scoreboard players set #most {near} {PACE}", f"execute if score #who {near} matches 2.. run scoreboard players operation #most {near} /= #who {near}",
                      f"execute as {us} run scoreboard players operation @s {own} = #list {near}", f"execute as {us} run scoreboard players operation @s {own} > @s {pick}",
                      f"execute as {us} run scoreboard players operation @s {own} > #level {near}",
                      f"execute as {us} at @s run function {space}:near/mine",
                      *[f"execute as {idle},tag={q}] at @s run function {space}:near/off" for q in (f"!{tag}_pair", late)],                              # 上回留着没收的，这回不再留
                      f"tag @e[type=marker,tag={late}] remove {late}", f"tag {idle}] add {late}", f"scoreboard players set #late {near} {LATE}",
                      f"execute store result score #todo {near} if entity @e[type=marker,{todo}]"],
        "near/mine": [f"function {space}:near/find", *[f"execute if score @s {own} matches {k} run function {space}:near/{name} with {at}" for k, (name, _) in enumerate(LISTS, 1)]],
        **{f"near/{name}": [f"$tag @e[type=marker,tag=$({k})] add {want}" for k in reads(i)] for i, (name, _) in enumerate(LISTS)},
        "near/on": [f"execute if score #sum {near} >= #most {near} run return 0",                          # 这一刻放够了，下一刻再放
                    f"execute if entity @s[tag={tag}_on] run return 0",                                    # 几个人站在一处，挑中的是同一批：头一个人已经放过了，后头的不再放
                    f"tag @s add {tag}_on", f"data modify storage {space}:near g set from entity @s data",
                    f"execute store result score #one {near} run data get storage {space}:near g.c", f"scoreboard players operation #sum {near} += #one {near}",
                    *[f"execute if data storage {space}:near g.n{m} run function {space}:near/some{m}" for m in AT_ONCE]],
        **{f"near/some{m}": [f"function {space}:near/put{m} with storage {space}:near g.n{m}[0]", f"data remove storage {space}:near g.n{m}[0]",
                             f"execute if data storage {space}:near g.n{m}[0] run function {space}:near/some{m}"] for m in AT_ONCE},
        **{f"near/put{m}": [f"$summon block_display $({chr(97 + k)})" for k in range(m)] for m in AT_ONCE},
        "near/off": [f"tag @s remove {tag}_on", f"tag @s remove {late}", f"function {space}:near/kill with entity @s data"],
        "near/kill": [f"$kill @e[type=block_display,tag=$(g),distance=..{FETCH}]"]}



def here(laid, eye, who=1, least=0):
    """人眼在 eye（数组坐标）时在场的件号。who：园里几个人；least：服务器慢、或者自己要少放，至少用第几张单子（从零数）"""
    return np.concatenate([[], *(laid.team[t] for t in np.flatnonzero(laid.sees[max(which(who), least)][:, laid.zones.at(eye)]))]).astype(int)


def seats(c, ds):
    """每件站在哪里、取景框多宽多高：在它自己底下当中，框贴着它。分远近两档的，不出它归的那一格"""
    lo, hi = c.min(1), c.max(1)
    at, k = np.stack([(lo[:, 0] + hi[:, 0]) / 2, lo[:, 1], (lo[:, 2] + hi[:, 2]) / 2], 1), [i for i, d in enumerate(ds) if "swap" in d]
    if k:
        o, half = np.array([seen.trade(ds[i])[:3] for i in k])[:, [0, 2]], np.array([[(SIZE if "one" in ds[i] else WIDE) / 2] for i in k])
        at[np.ix_(k, [0, 2])] = at[np.ix_(k, [0, 2])].clip(o - half, o + half - .001)
    at = np.floor(at * 1000 + 1e-6) / 1000                                        # 往下取整，不会取到隔壁区块去
    return at, 2 * np.maximum(np.abs(c - at[:, None])[:, :, 0].max(1), np.abs(c - at[:, None])[:, :, 2].max(1)), hi[:, 1] - at[:, 1]


def written(w, c, ids, tags, far, lit):
    """这几件各写成一段文字：位置和 nbt"""
    ds = pieces(w)
    at, wide, high = seats(c[list(ids)], [ds[i] for i in ids])
    tags, out = ",".join(f'"{t}"' for t in tags), []
    for i, p, x, y in zip(ids, at, wide, high):
        d = ds[i]
        sky, block = _shine(w, d, *lit)
        trans = [a + t - o for a, t, o in zip(d["pos"], d["trans"], p)]
        out.append(f'{spot(p)} {{Tags:[{tags}],block_state:{_state(d["state"])},'
                   f'transformation:{{left_rotation:{nums(d["left"])},right_rotation:{nums(d.get("right", (0, 0, 0, 1)))},translation:{nums(trans)},scale:{nums(d["scale"])}}},'
                   f'brightness:{{sky:{sky},block:{block}}},view_range:{far[i] / 64 / ROOMY:.2f}f,width:{max(x, .02):.2f}f,height:{max(y, .02):.2f}f}}')
    return out


def _shine(w, d, glow, sky):
    """(天光, 方块光)。自己发光的灯写明了就照写的；锚点落在实心块里的当作在露天；其余取锚点那一格的"""
    if d["light"]:
        return tuple(d["light"])
    at = tuple(math.floor(v) for v in d["pos"])
    if not w.inside(*at) or (S.is_full(w.get(*at)) and not S.has_tag(w.name(*at), "leaves")):
        return 15, 0
    i = w.at_idx(*at)
    return int(sky[i]), int(glow[i])


@lru_cache(None)
def _state(state):
    n, p = S.parse(state)
    return f'{{Name:"minecraft:{n}"' + (",Properties:{" + ",".join(f'{k}:"{v}"' for k, v in p.items()) + "}" if p else "") + "}"


def nums(v):
    return "[" + ",".join(f"{c:.4f}".rstrip("0").rstrip(".") + "f" for c in v) + "]"
