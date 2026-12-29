"""戏里点了名的陈设（config/named.py）在不在、够不够数、人走得到的地方望不望得见。

账是建园时记的（garden.ledger）：哪个做法在哪个部件里用了一回，摆了哪几件细件。摆了又叫别的工序收走的，拿账和园子里现有的细件一比就知道。
"""

from collections import defaultdict

import numpy as np

from config.named import NAMED
from core import seen

NEAR, BIG = 24, 12                                      # 就近挑几处站着看；一样东西先看它最大的几件
CLEAR = 10 ** 2                                         # 露出来十个像素见方，才算望得见


def found(g):
    """名物表上的每一样如今在园里的：[(哪一样, [[细件]])]，件数多的在前，一件不剩的不算"""
    here, kept = {id(d) for d in g.w.displays}, defaultdict(list)
    for make, part, _, ds in g.made:
        kept[make, part].append([d for d in ds if id(d) in here])
    return [(t, sorted(filter(None, kept[t.make, t.part]), key=len, reverse=True)) for t in NAMED]


def missing(g):
    """不在的、不够数的：[一句话说明]，现有几件、要几件都写上"""
    out = []
    for t, got in found(g):
        n = sum(len(ds) >= t.m for ds in got)
        if n < t.n:
            now = f"现有 {len(got)} 样、每样 {' 到 '.join(map(str, sorted({len(got[-1]), len(got[0])})))} 件，够数的 {n} 样" if got else "不见了"
            out.append(f"{t.part}的{t.name}{now}，要 {t.n} 样、每样 {t.m} 件：{t.text}")
    return out


def hidden(g, dist):
    """在园里、却没有一处望得见的：[一句话说明]。每一样就近挑几处走得到的地方，站着朝它看，露得最多的那一处也不到 CLEAR 个像素，就算望不见。dist 见 report.afoot"""
    w, at, out = g.w, {id(d): i for i, d in enumerate(g.w.displays)}, []
    h = seen.heap(w, w.displays)
    feet = np.array([(x + .5, y / 16, z + .5) for x, z, y in sorted(dist)]) - w.o
    every = np.full((NEAR, len(at) // 8 + 1), 255, np.uint8)                    # 不必先撒线，每一处都看
    for t, got in found(g):
        got, n = [ds for ds in got if len(ds) >= t.m], 0
        for ds in got:
            every_one, shown = sorted((at[id(d)] for d in ds), key=lambda i: -(h.A[i] ** 2).sum()), 0
            for ids in (every_one[:BIG], every_one[BIG:] and every_one):             # 最大的几件不够，再全部算上：竹上的旧刻是上千道细划
                if shown >= CLEAR or not ids:
                    break
                off = ((feet[:, None] - h.mid[ids]) ** 2).sum(2).min(1)              # 离这一样最近的那一件多远：风铃挂在四个角上，不能只照头一只找
                near = feet[np.argsort(off, kind="stable")[:NEAR]]
                z = seen.Zones(near, near + (0, seen.TALL, 0), np.arange(len(near) + 1), None, len(near), np.zeros(len(near)))
                shown = seen.worth(h, z, ids, can=every).sum(0).max() * seen.PIXELS ** 2
            n += shown >= CLEAR
        if n < min(t.n, len(got)):
            out.append(f"{t.part}的{t.name}望得见的只有 {n} 样，要 {t.n} 样")
    return out
