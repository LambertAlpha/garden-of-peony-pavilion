"""远近两档：竹叶、碎叶走近了一片一片都看得清，隔远了只是一团影子。离人几格以外，一小方里的几件并成一件大的来替：
件数少四分之三，遮住的天光一样多，贴图的一点在屏幕上也还不到三个像素。柳丝、花树、藤花各有各的并法，见 strands、trade、twin。

替身另放在 w.afar 里，出图、检查看的都是真件；只有摆法（core/mount.py）认得它们，照人离这一小方多远，两档里挑一档。
"""

import math
from collections import Counter, defaultdict
from types import SimpleNamespace

import numpy as np

from core.mount import SIZE
from core.turn import affine
from kit import fine as F

# 哪一类贴图：(一小方的宽, 高, 几格以外换, 一件最多顶几件, 只加宽还是整个放大)
KINDS = {"cave_vines_plant": (1.3, 1.3, 20, 4, True), "cave_vines": (1.3, 1.3, 20, 4, True), "bamboo": (2., 2., 28, 5, False),
         "spruce_sapling": (1.8, 1.8, 28, 5, False), "pink_petals": (1.4, 1.4, 22, 5, False)}          # 柳丝不在此列（strands）
LEAVES = 1.6, 1.6, 26, 5, False
DIM = 20                                                                          # 花树隔到这么远，几片花影再并成一片
TWIN = 10 ** 6                                                                    # 成朵的花编号从这里往上，不和匾联的字重号（kit/letters.py）


def build(w):
    """给够密的那些小方各做一件替身，写进 w.afar；原来那几件记下 swap：(当中, 几格以内用它)"""
    ds, box = w.displays, defaultdict(list)
    M, t = affine(ds)
    mid = t + M @ (.5, .5, .5)
    for i, d in enumerate(ds):
        n = d["state"].split("[")[0]
        k = KINDS.get(n) or (LEAVES if n.endswith("_leaves") else None)
        if k and not d.keys() & {"least", "upto", "swap"}:
            box[(n, d["part"], *np.floor(mid[i] / (k[0], k[1], k[0])).astype(int).tolist())].append(i)
    edge = np.sort(np.linalg.norm(M, axis=1), axis=1)
    cover = edge[:, 1] * edge[:, 2]                                               # 一件遮住多大一片：最大的那一面。梅叶平铺，只有一厘米厚，拿厚度去乘就成了没有
    for key, q in sorted(box.items()):
        *_, reach, most, wide = KINDS.get(key[0], LEAVES)
        heads = _heads(mid[q], max(1, math.ceil(cover[q].sum() / cover[q].max() / most)))
        if len(heads) * 2 > len(q):
            continue
        c = _heart(mid[q])
        whose = np.linalg.norm(mid[q][:, None] - mid[q][heads], axis=2).argmin(1)
        for k, h in enumerate(heads):
            mine = np.array(q)[whose == k]
            i = q[h]
            grow = cover[mine].sum() / cover[i]
            if not wide:                                                          # 不许大过它顶替的那一丛
                grow = min(grow, ((np.ptp(mid[mine], axis=0).max() + np.median(edge[mine, 2])) / edge[i, 2]) ** 2)
            A = M[i] * ((grow, 1.06, grow) if wide else (math.sqrt(grow),) * 3)
            one = SimpleNamespace(displays=w.afar, parts=[ds[i]["part"]], cur=0)
            F.affine(one, mid[mine].mean(0) - A @ (.5, .5, .5), *A.T, Counter(ds[j]["state"] for j in mine).most_common(1)[0][0], anchor=ds[i]["pos"])
            w.afar[-1]["swap"] = (*c, -reach)
        for i in q:
            ds[i]["swap"] = (*c, reach)


def twin(w, n0, reach, upto, coarse, whole=True, then=None):
    """一样东西分远近两档。近的是 w.displays 里从第 n0 件起的那几件：离它 reach 格以内用；再远换成 coarse(one) 画的几大片，颜色、大小、朝向都照着真的来，
    upto 格以内望得见就一定在。whole 是一朵花：近处一瓣不少，要在一齐在。then=(几格, 画法)：过了这么多格再省一档。

    一瓣只有两三厘米见方，隔十来格就小得挑不上了（core/seen.py），满台牡丹走近了才冒出来；合成几大片，隔着湖也还是一朵
    """
    near, m0 = w.displays[n0:], len(w.afar)
    M, t = affine(near)
    c = _heart(t + M @ (.5, .5, .5))
    coarse(_far(w))
    m1, last = len(w.afar), then[0] + 2 * SIZE if then else upto                  # 换的那一圈叠着一点，不留空当
    if then:
        then[1](_far(w))
        for d in w.afar[m0:m1]:
            d["upto"] = last
    for k, (ds, least, r) in enumerate(((near, reach + 2 * SIZE, reach), (w.afar[m0:m1], last, -reach), (w.afar[m1:], upto, -then[0] if then else 0))):
        for d in ds:
            d["swap"], one = (*c, r), TWIN + 3 * n0 + k
            if whole:
                d["one"] = one
            if whole or r < 0:
                d["least"] = least


def mass(w, n0, reach, upto, keep=.45, size=.035, stem=None):
    """一丛花木隔远了的样子。从第 n0 件起的叶片、花片一片只有一掌大，隔十来格就挑不上了，满坡只剩光杆；这里把挨着的、同是叶或同是花的并成一片大的，
    reach 格以外添上，upto 格以内望得见就一定在。keep 是留几成（原来的一片叠着一片），size 是一片多大。近的不收：照自己的大小渐渐淡出，换的那一步才看不出来。
    枝也细，也挑不上：挑主要的几根放粗些添上（_limbs），叶和花才不飘在半空。stem 是枝从第几件画起，不给就是 n0
    """
    _limbs(w, [d for d in w.displays[n0 if stem is None else stem:] if "swap" not in d], reach, upto)
    ds = w.displays[n0:]
    mid, thin, a, b, face = plates = _plates(ds)
    green = np.array([d["state"].startswith(("moss_block", "green_")) for d in ds])
    flat = (np.linalg.norm(thin, axis=1) < .012) & (np.linalg.norm(a, axis=1) > .02)
    for q in (np.flatnonzero(flat & green), np.flatnonzero(flat & ~green)):
        if len(q):
            _melt(w, ds, plates, q, max(1, round(np.linalg.norm(face[q], axis=1).sum() * keep / size)), size, swap=(*_heart(mid), -reach), least=upto)


def _limbs(w, ds, reach, upto, most=9, thick=.030):
    """ds 里一节一节的枝接成几根长的，挑最粗最长的 most 根，一根一两件，放粗到至少 thick"""
    if not ds:
        return
    M, t = affine(ds)
    size = np.linalg.norm(M, axis=1)
    order = np.argsort(size, axis=1)
    (thin, wide, tall), at = np.take_along_axis(size, order, 1).T, np.arange(len(ds))
    rod = np.flatnonzero((thin > .5 * wide) & (wide < .10) & (tall > 2.2 * wide))
    mid, half = t + M @ (.5, .5, .5), M[at, :, order[:, 2]] / 2
    ends, left, lines = {i: (mid[i] - half[i], mid[i] + half[i]) for i in rod.tolist()}, set(rod.tolist()), []
    while left:                                                                   # 从最粗的一节起，两头接下去：头尾相碰、拐得不急的算同一根
        i = max(left, key=lambda k: (wide[k], tall[k], -k))
        left.remove(i)
        line, whose = list(ends[i]), [i]
        for side in (-1, 0):
            while True:
                p, q = line[side], line[side - 1 if side else 1]
                near = [(np.linalg.norm(ends[k][g] - p), k, 1 - g) for k in left for g in (0, 1)
                        if np.linalg.norm(ends[k][g] - p) < .05 and F.unit(ends[k][1 - g] - ends[k][g]) @ F.unit(p - q) > .3]
                if not near:
                    break
                _, k, g = min(near)
                left.remove(k)
                whose.append(k)
                line.insert(len(line) if side else 0, ends[k][g])
        long = sum(float(np.linalg.norm(b - a)) for a, b in zip(line, line[1:]))
        lines.append((long * max(wide[whose].mean(), .012), long, line, whose))
    heart, one = _heart(mid), _far(w)
    for _, long, line, whose in sorted(lines, key=lambda q: -q[0])[:most]:
        cut = [line[0], line[len(line) // 2], line[-1]] if len(line) > 2 and long > .35 else [line[0], line[-1]]
        for a, b in zip(cut, cut[1:]):
            k = max(thick, float(wide[whose].mean()) * 1.3)
            F.bar(one, a, b, k, k, ds[whose[0]]["state"], anchor=ds[whose[-1]]["pos"], ext=k * .3)
            w.afar[-1].update(swap=(*heart, -reach), least=upto)


def strands(w, n0, lines, reach, wide=1.15):
    """一树柳丝分两档。w.displays 里从第 n0 件起是一节一节的真件，lines 是各缕的 (各节的头尾, 宽, 转几分)；reach 格以外一缕不少，除了扬起来的头一节，两节并作一节，件数减半。
    横着并过：四缕并一缕、挨着的两缕并一缕，隔着水看都是一片片碎叶子，不是丝。树有几格宽，照摆法的格子一格一格地换"""
    m0, one = len(w.afar), _far(w)
    for at, wd, roll in lines:
        cut = at[:1] + at[1::2] + at[-1:] * (len(at) % 2)
        for a, b in zip(cut, cut[1:]):
            F.spray(one, a, b - a, wd * wide, float(np.linalg.norm(b - a)) * 1.03, "cave_vines_plant[berries=false]", roll)
    for ds, r in ((w.displays[n0:], reach), (w.afar[m0:], -reach)):
        M, t = affine(ds)
        for d, c in zip(ds, (np.floor((t + M @ (.5, .5, .5)) / SIZE) + .5) * SIZE):
            d["swap"] = (*c, r)


def trade(w, n0, reach, upto, coarse):
    """一棵花树分三档：w.displays 里从第 n0 件起的一瓣一瓣近处用；reach 格以外换成 coarse(one) 画的一片片花影；过了 DIM 格，挨着的几片花影再并成一片。
    一棵树上千片花影，隔着湖望得见十几棵，都要在场，别处的细件就挤没了。树有几格宽，照摆法的格子一格一格地换"""
    m0 = len(w.afar)
    coarse(_far(w))
    far = w.afar[m0:]
    for ds, r in ((w.displays[n0:], reach), (far, -reach)):
        M, t = affine(ds)
        for d, c in zip(ds, (np.floor((t + M @ (.5, .5, .5)) / SIZE) + .5) * SIZE):
            d["swap"] = (*c, r)
    for d in far:
        d["least"] = d["upto"] = DIM + 2 * SIZE                                   # 换的那一圈叠着一点，不留空当
    mid, *_, face = plates = _plates(far)
    cell = np.floor(mid / SIZE)
    for c in np.unique(cell, axis=0):
        q = np.flatnonzero((cell == c).all(1))
        n = math.ceil(len(q) / 4)
        _melt(w, far, plates, q, n, np.linalg.norm(face[q], axis=1).sum() * .6 / n, swap=(*(c + .5) * SIZE, -DIM), least=upto)


def _plates(ds):
    """一批薄片的 (当中, 厚, 长, 宽, 法线)：法线的长就是面积，都朝丛外翻"""
    M, t = affine(ds)
    order = np.argsort(np.linalg.norm(M, axis=1), axis=1)
    thin, a, b = (np.take_along_axis(M, order[:, None, k:k + 1].repeat(3, 1), 2)[:, :, 0] for k in range(3))
    mid, face = t + M @ (.5, .5, .5), np.cross(a, b)
    return mid, thin, a, b, face * np.where(((mid - mid.mean(0) + (0, .2, 0)) * face).sum(1) < 0, -1, 1)[:, None]


def _melt(w, ds, plates, q, n, size, **tag):
    """ds 里的 q 这几片并成 n 片，一片 size 大：挨着的归一片，面朝大家合起来的那一边，尖朝哪边、什么料照领头的那一片"""
    mid, _, a, b, face = plates
    heads, one = _heads(mid[q], n), _far(w)
    whose = np.linalg.norm(mid[q][:, None] - mid[q][heads], axis=2).argmin(1)
    for k, h in enumerate(heads):
        mine, i = q[whose == k], q[h]
        u = max(a[i] + b[i], a[i] - b[i], key=np.linalg.norm)                     # 菱形长的那条对角线
        u = u * (1 if u @ (mid[i] - mid.mean(0)) > 0 else -1)
        F.blade(one, mid[mine].mean(0) - F.unit(u) * math.sqrt(size), u, face[mine].sum(0), 2 * math.sqrt(size), math.sqrt(size), ds[i]["state"], t=.010, anchor=ds[i]["pos"])
        w.afar[-1].update(tag)


def _heart(mid):
    """远近从摆法那一格的当中量起：同一格里的一道换，两档不会一齐在场"""
    return (np.floor(mid.mean(0) / SIZE) + .5) * SIZE


def _far(w):
    """替身往哪里放：几样画法（kit/fine.py）都认的一个架子，部件名照旧"""
    return SimpleNamespace(displays=w.afar, parts=[w.parts[w.cur]], cur=0)


def _heads(p, n):
    """n 件领头的：头一件最靠当中，往后每次挑离已挑的最远的"""
    out = [int(np.linalg.norm(p - p.mean(0), axis=1).argmin())]
    while len(out) < min(n, len(p)):
        out.append(int(np.linalg.norm(p[:, None] - p[out], axis=2).min(1).argmax()))
    return out
