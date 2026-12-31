"""屋檐互不相碰，屋面处处铺了瓦垄：翼角、瓦垄、椽子都是细件，方块的冲突表管不到，这里一件一件量。

规矩在 docs/research/data/roofs-and-timber.json：「任意两座屋顶的外包加翘尖不重叠」。斜挑出去的翼角外包盒太松，没碰上的也会算进来，所以照每件自己的六个面分（分离轴）。
只查总平面上铺了瓦的各处，两两之间。廊和墙本来就要接到房子上，不算一座房子。
"""

import numpy as np

from config import site_plan as P
from core import states as S
from core.turn import affine, corners
from core.world import BUILD
from kit.roof import GREY

APART = .2                                                                  # 两座房子的细件至少离开这么多，再近，看着就是碰上了


def near(w, reach=APART):
    """[(隔多远, 甲, 乙, 在哪)]：隔得比 reach 近的两座房子，各取离得最近的一对细件。负数是穿进去了多深"""
    ds, house = w.displays, {s.name for s in P.SITES + P.EXTRAS}
    house &= {d.get("part") for d in ds if d["state"] == GREY.curve}
    ds = [d for d in ds if d.get("part") in house]
    if not ds:
        return []
    who, c, out = np.array([d["part"] for d in ds]), corners(ds), []
    lo, hi, names = c.min(1) - reach / 2, c.max(1) + reach / 2, sorted(house)
    span = {n: (lo[who == n].min(0), hi[who == n].max(0)) for n in names}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            p, q = np.maximum(span[a][0], span[b][0]), np.minimum(span[a][1], span[b][1])      # 两座的外包叠着的那一块
            A, B = (np.flatnonzero((who == n) & (hi >= p).all(1) & (lo <= q).all(1)) for n in (a, b))
            got = [(gap(c[k], c[m]).min(), k) for k in A if len(m := B[((lo[B] <= hi[k]) & (hi[B] >= lo[k])).all(1)])]
            if got and min(got)[0] < reach:
                g, k = min(got)
                out.append((float(g), a, b, tuple(float(v) for v in c[k].mean(0).round(1))))
    return sorted(out)


def bald(w):
    """从正上方看，整格瓦面上一垄瓦也没搭着的格子：[(x, z, 部件)]。瓦块只是底子，瓦垄是细件；檐口改过做法、山面没有垂脊、廊子叠落的地方容易漏铺，站在地上又看不见。

    只认同一座房子自己的细件，垂到屋面上的柳条不算
    """
    tile = np.array([S.name_of(p).startswith((GREY.tile, GREY.old, GREY.faded)) for p in w.pal])
    solid = np.array([S.name_of(p) not in ("barrier", "light", *S.AIRS) for p in w.pal])[w.g]
    top = np.where(solid.any(1), solid.shape[1] - 1 - solid[:, ::-1].argmax(1), 0)
    i, k = np.indices(top.shape)
    todo = tile[w.g[i, top, k]] & (np.array(w.kind) == BUILD)[w.own[i, top, k]]                           # 铺地也用这几样石头，不算
    face = top + np.array([.4 if p.endswith("_stairs") or "type=bottom" in p or "half=bottom" in p else .9 for p in w.pal])[w.g[i, top, k]]
    if w.displays:
        who = np.array([w.parts.index(d["part"]) if d.get("part") in w.parts else -1 for d in w.displays])
        M, t = affine(w.displays)
        long = np.linalg.norm(M, axis=1).argmax(1)
        u = np.full((len(t), 8, 3), .5)
        u[np.arange(len(t)), :, long] = (np.arange(8) + .5) / 8                                      # 顺着最长的一边取八点
        p = (t[:, None] + np.einsum("nij,nkj->nki", M, u) - w.o).reshape(-1, 3)
        a, c = np.floor(p[:, 0]).astype(int), np.floor(p[:, 2]).astype(int)
        ok = (a >= 0) & (c >= 0) & (a < top.shape[0]) & (c < top.shape[1])
        a, c, y = a[ok], c[ok], p[ok, 1]
        ok = (y > face[a, c]) & (np.repeat(who, 8)[ok] == w.own[a, top[a, c], c])
        todo[a[ok], c[ok]] = False
    return [(int(a) + w.o[0], int(c) + w.o[2], w.parts[w.own[a, top[a, c], c]]) for a, c in np.argwhere(todo)]


def gap(a, B):
    """一件 a（八个角）离 B 里每一件多远：在两件的面法线和棱的叉积上各投一次影，取隔得最开的；都叠着就是负数"""
    e, E = a[[1, 2, 4]] - a[0], B[:, [1, 2, 4]] - B[:, :1]
    flat = [np.broadcast_to(np.cross(e[i], e[i - 1]), (len(B), 3)) for i in range(3)] + [np.cross(E[:, i], E[:, i - 1]) for i in range(3)]
    axes = np.stack(flat + [np.cross(e[i], E[:, j]) for i in range(3) for j in range(3)], 1)
    size = np.linalg.norm(axes, axis=2)
    axes = axes / np.maximum(size, 1e-9)[..., None]
    p, q = axes @ a.T, axes @ B.transpose(0, 2, 1)
    return np.where(size < 1e-9, -np.inf, np.maximum(q.min(2) - p.max(2), p.min(2) - q.max(2))).max(1)      # 两条棱平行，叉积是零，不作数
