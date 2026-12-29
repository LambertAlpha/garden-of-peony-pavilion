"""能不能走到：按原版玩家的身高、台阶高度和跳跃高度，在体素世界里找路。

高度单位是 1/16 格。走路能上 9.6/16 的台阶；楼梯从低的一侧走上去不用跳；其余一格高要跳。
"""

import heapq

import numpy as np

from core import states as S
from core.shape import WATER, shape  # noqa: F401  （水是哪几种，验收里几处从这里取）

BODY, STEP, JUMP, FALL = 29, 9, 20, 48


class Walk:
    def __init__(self, w):
        self.w = w
        self.sh = [shape(s) for s in w.pal]
        self.nm = [S.name_of(s) for s in w.pal]
        self.stair = [(S.props_of(s)["facing"], S.props_of(s)["half"]) if S.has_tag(n, "stairs") else None for s, n in zip(w.pal, self.nm)]
        self.panel = [(S.props_of(s)["facing"]) if v == "panel" else None for s, v in zip(w.pal, self.sh)]
        self._col, self._st, self._go = {}, {}, {}

    def solids(self, x, z):
        k = (x, z)
        if k not in self._col:
            iv, wet = [], set()
            if self.w.inside(x, self.w.o[1], z):
                col = self.w.g[x - self.w.o[0], :, z - self.w.o[2]]
                for i in np.nonzero(col)[0]:
                    v, s = col[i], self.sh[col[i]]
                    y = (int(i) + self.w.o[1])
                    if s is None or s == "panel":
                        continue
                    if s == "water":
                        wet.add(y)
                        continue
                    iv.append((y * 16 + s[0], y * 16 + s[1], v))
            self._col[k] = (iv, wet)
        return self._col[k]

    def free(self, x, z, lo, hi):
        return all(b <= lo or a >= hi for a, b, _ in self.solids(x, z)[0])

    def stands(self, x, z):
        """这一列能站人的脚底高度（干的）"""
        k = (x, z)
        if k not in self._st:
            iv, wet = self.solids(x, z)
            out = set()
            for a, b, _ in iv:
                if (b // 16) in wet or ((b + 8) // 16) in wet:
                    continue
                if self.free(x, z, b, b + BODY):
                    out.add(b)
            self._st[k] = sorted(out)
        return self._st[k]

    def blocked_by_panel(self, x, z, nx, nz, h):
        """竖着的花格板是否挡在两格之间。从脚到头都要查：站在半砖上，头会伸进第三格"""
        d = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}[(nx - x, nz - z)]
        for yy in range((h + 2) // 16, (h + BODY - 1) // 16 + 1):
            for (a, b, side) in ((x, z, S.OPP[d]), (nx, nz, d)):
                if self.w.inside(a, yy, b):
                    f = self.panel[self.w.g[self.w.at_idx(a, yy, b)]]
                    if f == side:
                        return True
        return False

    def step(self, x, z, h, nx, nz, nh):
        """(能不能过去, 要不要跳)"""
        up = nh - h
        if up > JUMP or up < -FALL:
            return False, False
        top = max(h, nh) + BODY
        if not self.free(nx, nz, nh, top) or not self.free(x, z, h, top) or self.blocked_by_panel(x, z, nx, nz, max(h, nh)):
            return False, False
        if up <= STEP:
            return True, False
        d = {(1, 0): "east", (-1, 0): "west", (0, 1): "south", (0, -1): "north"}[(nx - x, nz - z)]
        y = (nh - 1) // 16
        st = self.stair[self.w.g[self.w.at_idx(nx, y, nz)]] if self.w.inside(nx, y, nz) else None
        if st and st[1] == "bottom" and st[0] != S.OPP[d] and up <= 16:
            return True, False
        return True, True

    def moves(self, x, z, h):
        """从这一格迈得出去的下一步：[((x, z, 脚底高), 要不要跳)]"""
        k = (x, z, h)
        if k not in self._go:
            self._go[k] = [((nx, nz, nh), jump) for nx, nz in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)) if self.w.inside(nx, self.w.o[1], nz)
                           for nh in self.stands(nx, nz) for ok, jump in [self.step(x, z, h, nx, nz, nh)] if ok]
        return self._go[k]

    def explore(self, start, block=(), jumps=True):
        """从 (x, z, 脚底格 y) 出发的最短路；返回 dist, prev, 每步是否跳"""
        x, z, y = start
        hs = [h for h in self.stands(x, z) if abs(h - y * 16) <= 16]
        if not hs:
            return {}, {}, {}
        s = (x, z, min(hs, key=lambda h: abs(h - y * 16)))
        dist, prev, hop, q = {s: 0.0}, {}, {}, [(0.0, s)]
        block = set(block)
        while q:
            d, n = heapq.heappop(q)
            if d > dist[n]:
                continue
            for m, jump in self.moves(*n):
                if m[:2] in block or (jump and not jumps):
                    continue
                c = d + 1 + (1.5 if jump else 0)
                if c < dist.get(m, 1e18):
                    dist[m], prev[m], hop[m] = c, n, jump
                    heapq.heappush(q, (c, m))
        return dist, prev, hop


def near(dist, x, y, z, r=1):
    """目标附近最近的一个可站位置"""
    best = None
    for dx in range(-r, r + 1):
        for dz in range(-r, r + 1):
            for h in range((y - 1) * 16, (y + 1) * 16 + 17, 1):
                n = (x + dx, z + dz, h)
                if n in dist and (best is None or dist[n] < dist[best]):
                    best = n
    return best


SIDES = (1, 0), (-1, 0), (0, 1), (0, -1)


def home(W, dist):
    """dist 里走得回起点的那些站位：从起点倒着找"""
    back, todo = {}, [n for n, d in dist.items() if not d]
    for n in dist:
        for m, _ in W.moves(*n):
            back.setdefault(m, []).append(n)
    ok = set(todo)
    while todo:
        new = set(back.get(todo.pop(), ())) - ok
        ok |= new
        todo += new
    return ok


def stuck(W, dist, area):
    """出不来的地方，两样：走得进却走不回起点的站位（几竿竹子围出来的一口井，落进去就只好退出游戏），挨着水的不算，人会游开；
    area 里游不到岸边的水面。从水里蹬得上高出水面不到半格的台面，顺着水往低处游得过去，逆着跌水不行"""
    ok = home(W, dist)
    top = {(x, z, y): W.free(x, z, y * 16 + 8, y * 16 + 8 + BODY) for x, z in area for wet in (W.solids(x, z)[1],) for y in wet if y + 1 not in wet}
    top = {q: up for q, up in top.items() if up or q[2] - 1 in W.solids(*q[:2])[1]}                               # 头上有桥、水深两格的，潜得过去
    beside = lambda x, z: [(x + a, z + b) for a, b in SIDES]
    dry = [(x, z, h) for x, z, h in dist if (x, z, h) not in ok and not any(abs((y + 1) * 16 - h) <= 24 for q in beside(x, z) for y in W.solids(*q)[1])]
    todo = [(x, z, y) for x, z, y in top if any((*q, h) in ok and y * 16 <= h <= y * 16 + 24 for q in beside(x, z) for h in W.stands(*q))]
    out = set(todo)
    while todo:
        x, z, y = todo.pop()
        new = {(*q, y + k) for q in beside(x, z) for k in (0, 1, 2)} & top.keys() - out
        out |= new
        todo += new
    return sorted(dry), sorted(q for q, up in top.items() if up and q not in out)                                 # 石板底下封着的一洼，人进不去，不算


def roofs(w, dist):
    """人跳得上去的瓦面 [(x, z, 哪一处)]，近的在前：脚下是瓦，或者隔着一层屏障是瓦。坡上的土、石头挨着檐口就会有"""
    out = []
    for x, z, h in sorted(dist, key=dist.get):
        y = (h - 1) // 16
        y -= w.name(x, y, z) == "barrier"
        if w.name(x, y, z).startswith("deepslate_tile"):
            out.append((x, z, w.parts[w.own[w.at_idx(x, y, z)]]))
    return out


def path(prev, n):
    out = [n]
    while n in prev:
        n = prev[n]
        out.append(n)
    return out[::-1]
