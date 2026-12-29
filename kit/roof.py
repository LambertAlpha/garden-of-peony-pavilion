"""屋顶：小青瓦屋面、起翘的翼角、屋脊与宝顶。

江南屋面的味道在三处：
  提栈    檐口平缓、近脊陡峻，剖面是向下凹的曲线，不是 45 度斜面；
  薄檐    檐口总厚不到七成格：半砖瓦下贴一层活板门当望板，木纹垂直檐口，像一根根椽子；
  发戗    檐口中段水平，只有靠角五分之一处扬起，戗脊细长，尖端挑出檐外。
前两样用方块，第三样方块拼不圆，改用展示实体的斜切瓦片和细杆（kit/fine.py），所以是真的弧线。

剖面写成一串代码，从檐口往脊数，一格一个字母：
  S 半砖（+0.5）  = 与外一格同高  F 整块（+0.5）  T 楼梯（+1）
S、T 只能接在整数高度之后，F 只能接在半格之后。屋面高度与跨度的比例依香山帮提栈和 1617 年刻本《牡丹亭》插图换算。
"""

import math
from dataclasses import dataclass
from functools import partial

import numpy as np

from core import noise
from core import states as S
from core.rand import rng as rand
from kit import bloom, shan
from kit import fine as F
from kit import wall as W


@dataclass(frozen=True)
class Tiles:
    """瓦作用料"""
    tile: str = "deepslate_tile"            # 小青瓦：_slab / _stairs / s（整块）
    ridge: str = "polished_deepslate"       # 脊料：比瓦浅一档，脊线才看得出来
    curve: str = "gray_concrete_powder"     # 盖瓦垄与弯起来的脊（细件）：颗粒细，拉长了也不起木纹，一节一节的接缝看不出来
    pale: str = "cyan_terracotta"           # 盖瓦里夹的浅色瓦：新换的、退了色的
    board: str = "pale_oak"                 # 檐底的望砖：浅色，衬得出底下一根根椽子
    wood: str = "dark_oak"                  # 博风、角梁
    gable: str = "smooth_quartz"            # 山花
    old: str = "cobbled_deepslate"          # 旧瓦
    faded: str = "deepslate_brick"          # 退了色的瓦，夹在旧瓦边上，成片才不像补丁；同 old 就只有一种旧瓦
    mossy: str = "mossy_cobblestone"        # 生苔的瓦
    wear: float = 0.0                       # 旧瓦比例
    moss: float = 0.0                       # 生苔的比例
    sick: tuple = ()                        # 病根：漏雨的那一格（屋面局部的 x, z），越靠近它旧瓦和苔越密，离得远的比平常还少些

    @property
    def block(self):
        return self.whole(self.tile)

    @staticmethod
    def whole(m):
        """这种瓦的整块叫什么：deepslate_tile → deepslate_tiles"""
        return m + "s" if m in ("deepslate_tile", "deepslate_brick") else m


GREY = Tiles()

# 总跨（含两侧出檐）→ 剖面
HALL = {7: "SFT", 9: "S=FT", 11: "S=FTT", 13: "S=FSFT", 15: "S=FSFTT", 17: "S=FSFTTT"}                       # 厅堂：平正
XUAN = {7: "SFT", 9: "SFTT", 11: "SFSFT", 13: "SFSFTT", 15: "SFSFTTT", 17: "SFSFTTTT"}                       # 轩、亭榭：高敞
ROLL = {3: "S=", 5: "SF=", 7: "SFS=", 9: "SFTS=", 11: "SFTTS=", 13: "SFSFTS=", 15: "SFSFTTS="}                # 卷棚：无正脊，含中心格
TING = {5: "SF", 7: "SFT", 9: "SFTT", 11: "SFTTT", 13: "SFSFTT", 15: "SFSFTTT", 17: "SFSFTTTT"}               # 攒尖

LIFT, OUT, REACH = 1.1, .7, 3.3                                            # 翼角：角上抬高几格，向外撇几格，从离角几格处开始扬
WING = ((0, 0), (1, 0), (0, 1), (2, 0), (0, 2), (1, 1), (2, 1), (1, 2))    # 翼角自己铺瓦的八格（离角几格）


def flare(d, lift=LIFT, out=OUT, reach=REACH):
    """翼角的走线，全园只此一条：离角 d 格处（抬高多少, 外撇多少）"""
    k = max(0., 1 - d / reach) ** 2
    return lift * k, out * k


def spur(p, u, d, h):
    """戗脊梢头的走线，全园也只此一条：从角上 p 往外（u 是水平的朝向）挑 d、扬 h。起头几乎顺着脊走，越往外越陡，末了再往上卷两节，中间没有折角。梢头小的，卷也跟着小"""
    p, u, k = np.array(p, float), np.array((u[0], 0, u[1]), float), min(1., h / .85)
    line = *((t, h * t * (.2 + .8 * t)) for t in (0, .3, .55, .78, 1.0)), (1.09, h + .20 * k), (1.05, h + .36 * k)
    return [p + u * d * t + (0, y, 0) for t, y in line]


def patches(f, a, b):
    """翼角上一格的瓦片或望板，f(u, v) 是那张曲面；每片给出（中心, 两条棱）。斜脊穿过的一格，脊两边是两个坡，各拼三条窄板，锯齿藏在脊底下；只用一块平板，和挨着的两格就错开一道台阶"""
    legs = [((0, .5), (1, .5), (.5, 0), (.5, 1))]
    if a == b:
        legs = [((v, v), (1, v), ((1 + v) / 2, v - 1 / 6), ((1 + v) / 2, v + 1 / 6)) for v in (1 / 6, .5, 5 / 6)]
        legs += [[(j, i) for i, j in q] for q in legs]
    for q in legs:
        c = np.array([f(a + i, b + j) for i, j in q])
        yield list(c.mean(0)), list(c[1] - c[0]), list(c[3] - c[2])


def _worn(seed, t):
    """旧瓦成片，不逐格撒：檐口先朽，近脊少；片心最潮的几格生苔。有病根的，旧迹都往那里聚。返回 f(x, z, 第几圈) → 瓦料"""
    if not t.wear and not t.moss:
        return lambda x, z, r: t.tile
    big, fine, r0 = noise.point(seed, 2.6), noise.point((seed, "碎"), 1.2), rand(*seed)
    f = lambda x, z: .55 * big(x, z) + .45 * fine(x, z)
    q = sorted(f(a + .37, b + .61) for a in range(-24, 25) for b in range(-24, 25))
    cut = lambda p: q[min(int(p * len(q)), len(q) - 1)]

    def pick(x, z, r):
        k = 1.5 if r < 2 else .75
        if t.sick:
            k *= .2 + 3.2 * math.exp(-math.hypot(x - t.sick[0], z - t.sick[1]) / 3)
        v = f(x, z) + r0.normal(0, .05)
        if t.moss and k > .5 and v < cut(t.moss * k):                    # 离漏雨处远的不生苔：孤零零一道绿，像贴上去的
            return t.mossy
        return t.old if v < cut((t.wear * .55 + t.moss) * k) else t.faded if v < cut((t.wear * 1.25 + t.moss) * k) else t.tile
    return pick


def rows(code):
    """剖面代码 → [(所在层, 种类)] 与脊下高度"""
    out, t = [], 0.0
    for c in code:
        if c == "=":
            out.append(out[-1])
        elif c == "F":
            if t == int(t):
                raise ValueError(f"F 只能接在半格之后：{code}")
            out.append((int(t), "F"))
            t += .5
        else:
            if t != int(t):
                raise ValueError(f"{c} 只能接在整数高度之后：{code}")
            out.append((int(t), c))
            t += .5 if c == "S" else 1
    return out, t


class Shell:
    """一张屋面。局部坐标 x0..x1、z0..z1（含），y0 是檐口瓦那一层；先铺在字典里，lay() 时一次写入"""

    def __init__(self, fr, x0, x1, z0, z1, y0, code, tiles=GREY, seed=0):
        self.fr, self.t = fr, tiles
        self.x0, self.x1, self.z0, self.z1, self.y0 = x0, x1, z0, z1, y0
        self.n = (z1 - z0) // 2                       # 中心行到檐口的格数
        self.zc = (z0 + z1) // 2
        self.rg, self.top = rows(code)
        self.B = {}
        self.worn = _worn(("瓦", seed, fr.cx, fr.cz, x0, z0), tiles)
        self.roll = len(self.rg) == self.n + 1        # 卷棚的代码含中心格
        self.hip, self.body, self.wings, self.plated, self.kinds = 0, None, {}, set(), {}        # 铺瓦垄要知道的：四坡铺了几圈、两坡从哪到哪、翼角怎么翘、哪几格是斜瓦片
        self.inner = lambda x, z: False               # 哪些格子在露明的屋架里头：椽子望砖由 frame、cage8 铺，lining 不再补
        self.slipped = {}                             # 檐口盖瓦滑落了的几格 {(x, z): 往上滑掉了几格}：底瓦、望板都在，那几垄从里头一截才起，参差不齐
        self.deep = 0.                                # 歇山的山花从博风往里收了多少，下檐的瓦垄要跟进去
        self.hem = {-1: .5, 1: .5}                    # 两坡顶两头各留多宽给垂脊；没有垂脊的那一头是 0，瓦垄铺到山边
        self.peak = self.top if self.roll else int(self.top) + 1

    # ── 高度曲线 ──
    def p(self, d):
        """离檐口 d 格处的瓦面高（连续），与每圈瓦的外沿相切"""
        e = [k + (1 if t == "F" else .5) for k, t in self.rg]
        e += [self.peak] * 3
        d = min(max(d, 0), len(e) - 1.001)
        i = int(d)
        return e[i] + (e[i + 1] - e[i]) * (d - i)

    # ── 铺瓦 ──
    def cell(self, x, z, r, up):
        k, t = self.rg[r]
        lo = 0 if r == 0 else self.rg[r - 1][0] + (0 if self.rg[r - 1][1] == "S" else 1)
        T = self.t
        self.kinds[(x, z)] = self.worn(x, z, r)
        m = self.shown(x, z)
        full = T.whole(m)
        self.B[(x, k, z)] = f"{m}_slab[type=bottom]" if t == "S" else full if t == "F" else f"{m}_stairs[facing={up},half=bottom]"
        for j in range(min(lo, k), k):
            self.B.setdefault((x, j, z), T.block)

    def shown(self, x, z):
        """这一格看得见的是哪种瓦。生苔的仍是瓦：苔长在瓦沟里，铺瓦垄时才加（row）。斜着贴的瓦片照这个取料，不要再抽 worn，抽一回变一回"""
        k = self.kinds.get((x, z), self.t.tile)
        return self.t.tile if k == self.t.mossy else k

    def rings(self, upto=None):
        """四坡：一圈一圈往里铺"""
        self.hip = min(upto or len(self.rg), len(self.rg))
        for r in range(min(upto or len(self.rg), len(self.rg))):
            a, b, c, d = self.x0 + r, self.x1 - r, self.z0 + r, self.z1 - r
            if a > b or c > d:
                break
            for x in range(a, b + 1):
                self.cell(x, c, r, "south")
                self.cell(x, d, r, "north")
            for z in range(c + 1, d):
                self.cell(a, z, r, "east")
                self.cell(b, z, r, "west")

    def slopes(self, a, b, r0=0):
        """南北两坡"""
        self.body = (a, b + 1)
        for r in range(r0, len(self.rg)):
            for z, up in ((self.z0 + r, "south"), (self.z1 - r, "north")):
                for x in range(a, b + 1):
                    self.cell(x, z, r, up)

    def soffit(self, depth=2, sides="nsew"):
        """望板：檐口两圈瓦下贴闭合的活板门"""
        for x in range(self.x0, self.x1 + 1):
            for z in range(self.z0, self.z1 + 1):
                dn, dw = min(z - self.z0, self.z1 - z), min(x - self.x0, self.x1 - x)
                if "e" not in sides:
                    dw = 99
                if min(dn, dw) < depth and (x, 0, z) in self.B and (x, -1, z) not in self.B:
                    self.B[(x, -1, z)] = f"{self.t.board}_trapdoor[facing={'north' if dn <= dw else 'west'},half=top,open=false]"

    def lay(self):
        for (x, y, z), s in self.B.items():
            if y >= 0 or self.fr.is_air(x, self.y0 + y, z):         # 望板让着先立好的枋与墙
                self.fr.set(x, self.y0 + y, z, s)
        if self.hip or self.body:
            self.fr.w.later += [self.courses, self.trim]
        self.fr.w.later.append(self.lining)
        return self

    def lining(self):
        """柱头、檐枋占着的那一圈格子放不进望板，抬头会从枋子两边看见瓦块的底：贴着瓦底补一层望砖。底下空着、也没有望板的（翼角斜脊两边）一样补"""
        t, low = self.t, {}
        for (x, y, z), s in self.B.items():
            if S.name_of(s).startswith((t.tile, t.old, t.faded, t.mossy)) and not self.inner(x, z):
                low[z, x] = min(y, low.get((z, x), y))
        held = lambda s: s.startswith("stripped_") or not (S.is_full(s) or s.endswith("_trapdoor"))       # 枋和柱有的还没换成细件，也算
        run = []
        for z, x in [*sorted(c for c, y in low.items() if held(S.name_of(self.fr.get(c[1], self.y0 + y - 1, c[0])))), (None, None)]:
            if run and (run[-1] != (z, None if x is None else x - 1) or low[z, x] != low[run[0]] or len(run) == 4):
                (a, b), n = run[0], len(run)
                at, y = b + n / 2, self.y0 + low[a, b]
                F.box(self.fr, "light_gray_concrete_powder", (at, y - .013, a + .5), (n - .004, .014, .996), anchor=(at, y - .5, a + .5))
                run = []
            run.append((z, x))

    def _cell(self, side, s, r):
        """某一坡上沿檐口 s 处、离檐口第 r 格是哪一格"""
        return {"s": (math.floor(s), self.z1 - r), "n": (math.floor(s), self.z0 + r), "e": (self.x1 - r, math.floor(s)), "w": (self.x0 + r, math.floor(s))}[side]

    def _deep(self, side, s):
        """沿檐口 s 处，椽子、望板从檐口往里铺几格：望板贴到哪里算哪里，再往里是檐枋的，搭到桁条上"""
        def one(s):
            below = [S.name_of(self.fr.get(x, self.y0 - 1, z)) for x, z in (self._cell(side, s, r) for r in range(3))]
            m = next((m for m in (0, 1) if not below[m].endswith("_trapdoor")), 2)
            return m + .5 * (m > 0 and below[m] in ("barrier", f"stripped_{self.t.wood}_wood")), below[m] == "chain"
        m, post = one(s)
        return max([m, *(d for d, core in (one(s - 1), one(s + 1)) if not core)]) if m and post else m       # 柱头占着的那一格，照左右两边铺：望板绕过柱子接着走

    # ── 瓦垄 ──
    def skin(self, x, z, r):
        """这一格现在铺的是哪种瓦；瓦没了返回 None"""
        t = self.t
        if (x, z) in self.plated:
            return self.kinds.get((x, z), t.tile)
        k, kind = self.rg[r] if r < len(self.rg) else (int(self.top), "F")
        name = S.name_of(self.fr.get(x, self.y0 + k, z))
        if kind == "F" and name.endswith("_slab"):
            return None
        return self.kinds.get((x, z), t.tile) if name.startswith((t.tile, t.old, t.faded, t.mossy)) else None

    def on(self, side, s, d, u):
        """某一坡上的一点：side 是朝哪边的坡，s 沿檐口，d 离檐口，u 离最近的角。近翼角处跟着扬起、外撇"""
        ns = side in "ns"
        mid = (self.x0 + self.x1 + 1) / 2 if ns else (self.z0 + self.z1 + 1) / 2
        near, face = 1 if s > mid else -1, 1 if side in "se" else -1
        up, out = flare(max(u, d), *self.wings.get((near, face) if ns else (face, near), (0, 0)))
        edge = {"s": self.z1 + 1, "n": self.z0, "e": self.x1 + 1, "w": self.x0}[side]
        a, b, y = s + near * out, edge + face * (out - d), self.p(d) + up
        return (a, y, b) if ns else (b, y, a)

    def courses(self, sides=None, pitch=1 / 3):
        """瓦垄：盖瓦一垄一垄顺坡而下，搭在台阶的棱上，台阶就看不见了，剩一张下凹的曲面。

        掏了洞的地方断开；底下是旧瓦、苔瓦，垄也跟着旧、跟着长苔
        """
        for side in sides or ("nsew" if self.hip else "ns"):
            ns = side in "ns"
            lo, hi = (self.x0, self.x1 + 1) if ns else (self.z0, self.z1 + 1)
            full = (self.z1 + 1 - self.z0 if ns else self.x1 + 1 - self.x0) / 2
            m = round((hi - lo) / pitch)
            for j in range(m):
                s = lo + (j + .5) * (hi - lo) / m
                u = min(s - lo, hi - s)
                if self.body and ns:
                    top = full if self.body[0] + self.hem[-1] < s < self.body[1] - self.hem[1] else u if self.hip else 0     # 山面压着垂脊的那一垄不用铺
                else:
                    top = min(u, self.hip - 1.02 + max(0, self.deep - .22) if self.body else full)
                reach = self.wings.get(((1 if s > (lo + hi) / 2 else -1), 1 if side == "s" else -1) if ns else (1 if side == "e" else -1, 1 if s > (lo + hi) / 2 else -1), (0, 0, 0))
                have = [self.skin(*self._cell(side, s, r), r) for r in range(math.ceil(top - .1))]
                stop = {r for r in range(1, len(have)) if have[r] != have[r - 1] or self._bend(r) or (reach[0] and r <= reach[2] and u < reach[2])}
                gone = self.slipped.get(self._cell(side, s, 0), 0)
                first = gone - .70 + .65 * rand("掉瓦", self.fr.cx, self.fr.cz, side, j).random() if gone else 0
                cuts = [first, *(r for r in sorted(stop) if r > first), top]
                for a, b in zip(cuts, cuts[1:]):
                    if b - a > .12 and have[int(a)]:
                        self.row(self.on(side, s, a, u), self.on(side, s, b, u), have[int(a)], not first and not any(have[:int(a)]))
            for c, gone in self.slipped.items():
                s = c[0] if ns else c[1]
                if self._cell(side, s, 0) == c:
                    self.bald(side, s, gone, min(s + .5 - lo, hi - s - .5))

    def bald(self, side, s, gone, u):
        """滑掉了盖瓦的一溜：顺着坡铺一层底瓦，瓦块的台阶不露出来；滑得长的，上头剩着一摊摊苫背的泥，长了苔和几茎草"""
        w, r, at = self.fr.w, rand("苫背", self.fr.cx, self.fr.cz, side, s), lambda s, d, h=0.: np.array(self.on(side, s, d, u), float) + (0, h, 0)

        def put(o, a, n, b, st):
            p = np.array(self.pt(*o))
            F.affine(w, p, *(np.array(self.pt(*(o + v))) - p for v in (a, n, b)), st, anchor=np.array(self.pt(*(o + a / 2 + b / 2))) + (0, .6, 0))
        for d in range(math.ceil(gone)):
            e = min(d + 1., gone + .1)
            o = at(s, d - .04 * (d == 0), -.045)
            put(o, at(s + 1, d - .04 * (d == 0), -.045) - o, np.array((0, .06, 0)), at(s, e, -.045) - o, self.t.block)
        for i in range(int(9 * (gone - 1))):
            a, d = s + r.uniform(.06, .94), r.uniform(.25, gone - .25)
            v, g = F.unit(at(a, d + .2) - at(a, d - .2)), F.unit(at(s + 1, d) - at(s, d))
            n, q, k = F.unit(np.cross(g, v)), r.uniform(0, 3.14), r.uniform(.16, .42) * (1 if i % 3 else .6)
            n = n if n[1] > 0 else -n
            x, y = (g * math.cos(q) + v * math.sin(q)) * k, (v * math.cos(q) - g * math.sin(q)) * k * r.uniform(.5, .9)
            put(at(a, d, .012 + .004 * (i % 4)) - (x + y) / 2, x, n * .022, y, ("packed_mud", "rooted_dirt", W.MOSS[int(r.integers(4))])[i % 3])
            if i % 4 == 1:
                bloom.sedge(w, *self.pt(*at(a, d, .02)), r, h=.26)

    def trim(self, sides=None, pitch=1 / 3):
        """檐口：里口木遮住望板的浅色侧边，底下排椽头，瓦头之间挂滴水；到翼角都跟着弧线扬起来，不断成几截"""
        wood, t, span = self.t.wood + "_planks", self.t, {q: (self.x0, self.x1 + 1) if q in "ns" else (self.z0, self.z1 + 1) for q in "nsew"}
        far = {q: max(self._deep(q, i + .5) for i in range(*span[q])) for q in ("nsew" if self.hip else sides or "ns")}      # 每一面的檐口离檐枋多远
        far = {q: v or max(far.values()) for q, v in far.items()}                             # 塌得只剩翼角的一面量不出来，照别的面
        for side in sides or far:
            ns, (lo, hi) = side in "ns", span[side]
            face, mid = 1 if side in "se" else -1, (lo + hi) / 2
            corner = lambda s: (1 if s > mid else -1, face) if ns else (face, 1 if s > mid else -1)
            zone = lambda s: self._zone(*corner(s))
            there = lambda s: lo < s < hi and self.skin(*self._cell(side, s, 0), 0)
            hub = lambda s: min(far[side], far[("we" if ns else "ns")[s > mid]])              # 角柱离檐口多远；两面出檐不一样深，照浅的

            def at(s, d, y):
                p = self.on(side, s, d, min(s - lo, hi - s))
                return p[0], p[1] - self.p(d) + y, p[2]

            def flat(s, d, y):                                                                # 不跟翼角扬起：活板门是平的，盖它的望板和椽子也得平
                p = self.on(side, s, d, 99)
                return p[0], y, p[2]
            half = [lo + .5 * i for i in range(2 * (hi - lo) + 1)]
            cuts = [s for s in half if s in (lo, hi) or (min(s - lo, hi - s) <= 3.5 and zone(s)) or not there(s - .25) or not there(s + .25) or (s - lo) % 4 == 0]
            o, t0 = (-.045, .09) if zone(lo) or zone(hi) else (-.027, .05)                    # 翼角的望板是几片平板拼的，边不齐，里口木厚一点才盖得住；一面檐只用一种，接头不错台
            for a, b in zip(cuts, cuts[1:]):
                if there((a + b) / 2):
                    self.stick(at(a, o, -.04), at(b, o, -.04), .33, t0, wood, .012)
            deep = lambda s: 0 if not there(s) else far[side] if min(s - lo, hi - s) < zone(s) else self._deep(side, s)
            for i in range(4 * (hi - lo)):
                s = lo + .125 + .25 * i
                u, m = min(s - lo, hi - s), deep(s)
                if m and corner(s) in self.wings and u < hub(s) - .3:                         # 屋角：摔网椽，从角柱头撒开；越靠角梁的越短，一根根钉在角梁侧面，不会陷进扬起的望板里
                    k, r = 1 if s > mid else -1, hub(s) - .2
                    w = min(r, .36 * hub(s) + u)
                    a, b = at(s, -.05, -.23), at((hi if k > 0 else lo) - k * w, w, -.25)
                    b = b if w < r else (b[0], -.23, b[2])
                    self.stick(tuple(p + (q - p) * .93 for p, q in zip(a, b)), a, .085, .085, wood)
                elif m:
                    p, m = at if u < zone(s) else flat, min(m, u + .05) if self.hip else m    # 直椽到斜脊为止，不越到旁边那一面坡底下去
                    self.stick(p(s, m, -.23), p(s, -.05, -.23), .085, .085, wood)
            wide = [deep(lo + i + .5) if min(i, hi - lo - 1 - i) >= zone(lo + i + .5) else 0 for i in range(hi - lo)]      # 椽上一层平整的望板，盖住活板门的铁件
            for i in range(hi - lo):                                                          # 翼角旁边零散的几格，一格一片
                for m in (0, 1):
                    if not wide[i] and min(i, hi - lo - 1 - i) >= (m if ns else m + 1) and there(lo + i + .5) and self._deep(side, lo + i + .5) > m + .9:
                        x, y, z = self.pt(*flat(lo + i + .5, m + .5, -.198))
                        F.box(F._World(self.fr.w), t.board + "_planks", (x, y, z), (1.0, .014, 1.0), anchor=(x, y - .5, z))
            for a in [i for i in range(hi - lo) if wide[i] and not (i and wide[i - 1] == wide[i])]:
                b = next((i for i in range(a, hi - lo) if wide[i] != wide[a]), hi - lo)
                for c in range(a, b, 4):
                    e = min(c + 4, b)
                    p, q = (self.pt(*flat(lo + v, wide[a] / 2, -.198)) for v in (c, e))
                    F.bar(self.fr.w, p, q, .014, wide[a], t.board + "_planks", anchor=((p[0] + q[0]) / 2, p[1] - .5, (p[2] + q[2]) / 2))
            for s, k in ((lo, -1), (hi, 1)):
                if ns and corner(s) in self.wings and not zone(s) and there(s - k * .5):      # 水戗的檐角是平的，角梁也平；扬起来的那种在 wing 里
                    self.rod([at(s - k * d, d, -.31) for d in (hub(s) - .1, .02)], (.24, .22), wood)
                if ns and zone(s) and there(s - k * .5):                                      # 转角那根立木，挡住两片望板的断口
                    x, y, z = self.pt(*at(s, 0, -.04))
                    F.box(F._World(self.fr.w), wood, (x, y, z), (.13, .36, .13), 45, anchor=(x, y - .6, z))
            for i in range(round((hi - lo) / pitch) + 1):
                s = lo + i * pitch
                if there(s - .1) and there(s + .1):
                    x, y, z = at(s, -.03, .43)
                    F.box(self.fr, t.curve, (x, self.y0 + y, z), (.17, .17, .03), 0 if ns else 90, 0, 45,
                          anchor=(x + (0 if ns else .5 * face), self.y0 + .3, z + (.5 * face if ns else 0)))

    def stick(self, p, q, tall, deep, state, ext=0.):
        a, b = self.pt(*p), self.pt(*q)
        F.bar(self.fr.w, a, b, tall, deep, state, anchor=((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - .5, (a[2] + b[2]) / 2), ext=ext)

    def row(self, p, q, tile, eave=False, up=.03):
        """一段盖瓦；檐口那一头多挑出一点，当瓦头。旧瓦缺几块，苔长在两垄之间的瓦沟里"""
        t = self.t
        p, q = np.array(p, float) + (0, up, 0), np.array(q, float) + (0, up, 0)
        luck = (int(p[0] * 9.1) * 57 + int(p[2] * 9.1) * 57 + int(p[1] * 7) * 13) % 100      # 挨着的两垄不会一齐缺
        if tile == t.old and luck < 14:
            return
        if tile == t.mossy and luck < 48:
            self.moss(p, q)
        if eave:
            p -= (q - p) / np.linalg.norm(q - p) * .08
        a, b = self.pt(*p), self.pt(*q)
        mat = t.pale if luck % 10 < (5 if tile in (t.old, t.faded) else 2) else t.curve
        F.bar(self.fr.w, a, b, .10, .15, mat, anchor=((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + .6, (a[2] + b[2]) / 2), ext=.015)

    def moss(self, p, q):
        """p → q 这一垄旁边的瓦沟里的苔：积了土的地方一小团一小团，近檐口密，颜色有深有浅。通长一条绿，从高处望下来像刷了一道漆"""
        L, r = float(np.linalg.norm(q - p)), rand("屋面苔", *(round(float(v), 2) for v in p))
        d = (q - p) / L
        g = F.unit(np.cross(d, (0, 1, 0)))
        n = np.cross(g, d)
        for o in r.beta(1.5, 2.2, 1 + int(r.poisson(1.5 * L))) * L:
            for _ in range(int(r.integers(4, 9))):                       # 一团几小片，角度都错开，边才是毛的
                s, k = float(np.clip(o + r.normal(0, .10), .04, L - .04)), 1 / 6 + float(r.normal(0, .022))
                long, turn, tall = float(r.uniform(.025, .075)), float(r.uniform(-.6, .6)), float(r.uniform(.03, .06))
                a, b = (self.pt(*(p + d * (s + m * long) + g * (k + float(np.clip(m * turn * long, -.03, .03))) + n * (tall / 2 - .028))) for m in (-1, 1))
                F.bar(self.fr.w, a, b, tall, float(r.uniform(.04, .09)), W.MOSS[int(r.integers(4))], anchor=((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + .6, (a[2] + b[2]) / 2))

    # ── 屋架 ──
    def low(self, r):
        """第 r 圈瓦块的最低处"""
        k = self.rg[r][0] if r < len(self.rg) else int(self.top)
        return min(k, 0 if r == 0 else self.rg[r - 1][0] + (0 if self.rg[r - 1][1] == "S" else 1))

    def ceil(self, d):
        """露明的望砖在离檐口 d 处有多高（从 y0 起算）：比瓦面低一截，正好藏住瓦块的底"""
        return self.p(d) - max(self.p(r + 1) - self.low(r) for r in range(self.n)) - .02

    def frame(self, room, cols=(), hole=(), mat="light_gray_concrete_powder", pitch=.30, ceil=None):
        """彻上露明：屋里抬头看见的望砖、椽子、桁条和梁架，瓦块的底都藏在上面。

        room = (x0, x1, z0, z1) 是柱、墙以内的净空（局部连续坐标）；cols 是立梁架的几条轴线 x，最下面那根大梁由 T.beam 做；
        hole 是塌了的几格，椽子望砖都断在边上；ceil 自己定望砖的高度（离檐口 d 的函数），屋面陡、按提栈算会压到枋子上的时候用
        """
        x0, x1, z0, z1 = room
        self.inner = lambda x, z: x0 < x + .5 < x1 and z0 < z + .5 < z1
        wood, log = self.t.wood + "_planks", f"stripped_{self.t.wood}_wood[axis=x]"
        top, u = self.n + .5, ceil or self.ceil
        inner = lambda d: d if not self.body or not self.hip else min(d, self.hip)             # 歇山：收到山花墙为止
        at = {"n": lambda s, d, y: (s, y, self.z0 + d), "s": lambda s, d, y: (s, y, self.z1 + 1 - d),
              "w": lambda s, d, y: (self.x0 + d, y, s), "e": lambda s, d, y: (self.x1 + 1 - d, y, s)}
        first = {"n": z0 - self.z0, "s": self.z1 + 1 - z1, "w": x0 - self.x0, "e": self.x1 + 1 - x1}
        bends = [r for r in range(1, self.n + 1) if self._bend(r)]                                 # 椽子望砖逢折就断开，不然一张斜板从折角底下抄近路，瓦块的角就戳出来
        marks = [r for r in bends if first["n"] + .4 < r]                                         # 立桁条的只有离墙远的几折
        if u(top) - u(marks[-1] if marks else first["n"]) > 2.2:                                   # 太高了就多抬一架
            marks.append((max(marks, default=first["n"]) + top) / 2)
        whole = lambda p: (math.floor(p[0]), math.floor(p[2])) not in hole
        for side in "nsew" if self.hip else "ns":
            ns = side in "ns"
            a0, end, P = first[side], top if ns or not self.body else self.hip, at[side]
            lo, hi, L0, L1 = (x0, x1, self.x0, self.x1 + 1) if ns else (z0, z1, self.z0, self.z1 + 1)
            if end - a0 < .3:
                continue
            if a0 % 1 and u(a0) > .06:                                                            # 靠柱的一面，桁条背上到望砖还空一截：立一道椽稳板，不露瓦块的里侧
                for l, r in [(s, min(s + 1, hi)) for s in np.arange(lo, hi)] if hole else [(lo, hi)]:
                    if whole(P((l + r) / 2, a0, 0)):
                        self.stick(P(l, a0, u(a0) / 2 - .03), P(r, a0, u(a0) / 2 - .03), u(a0) + .06, .03, wood)
            for x, _, z in [map(math.floor, P(s + .5, a0 - .5, 0)) for s in range(math.floor(lo), math.ceil(hi))] if a0 % 1 == 0 and u(a0) > .06 else ():
                if self.fr.is_air(x, self.y0, z):                                                 # 靠墙的一面，墙头也空着：粉墙砌到瓦底
                    self.fr.set(x, self.y0, z, self.t.gable)
            cuts = [a0, *(r for r in (range(1, self.n + 1) if self.hip or hole else bends) if a0 + .3 < r < end - .3), end]
            for a, b in zip(cuts, cuts[1:]):                                                      # 望砖：每段一张斜板，两头伸到邻坡背后
                l, r = (max(lo, L0 + inner(a)) - .006, min(hi, L1 - inner(a)) + .006) if self.hip else (lo - .006, hi + .006)      # 两头插进墙里一线，不与墙面齐平
                m = max(1, math.ceil((r - l) / (1 if hole else 4)))
                for i in range(m):
                    if not whole(P(l + (r - l) * (i + .5) / m, (a + b) / 2, 0)):
                        continue
                    p, q, e = P(l + (r - l) * i / m, a, u(a)), P(l + (r - l) * (i + 1) / m, a, u(a)), P(l + (r - l) * i / m, b, u(b))
                    c = self.pt(*[(q[k] + e[k]) / 2 - (.5 if k == 1 else 0) for k in range(3)])
                    F.affine(self.fr.w, self.pt(*p), np.array(self.pt(*q)) - self.pt(*p), (0, .03, 0), np.array(self.pt(*e)) - self.pt(*p), mat, anchor=c)
            for i in range(max(1, round((hi - lo) / pitch))):                                     # 椽子：到斜脊为止
                s = lo + (i + .5) * (hi - lo) / round((hi - lo) / pitch)
                stop = min(s - L0, L1 - s) if self.hip else end
                stop = end if stop >= inner(end) else min(stop, end)
                pts = [a0, *(r for r in (range(1, self.n + 1) if hole else bends) if a0 + .1 < r < stop - .1), stop]
                for a, b in zip(pts, pts[1:]):
                    if b - a > .15 and whole(P(s, (a + b) / 2, 0)):
                        self.stick(P(s, a, u(a) - .045), P(s, b, u(b) - .045), .075, .075, wood)
        if self.hip and self.body and (gap := self.rg[self.hip - 1][0] - u(self.hip)) > .06:       # 歇山：两头的望砖到山花脚还空一截，粉壁往下接到望砖
            for side in "we":
                self.stick(*(at[side](s, self.hip + .02, u(self.hip) + gap / 2 + .01) for s in (self.z0 + self.hip, self.z1 + 1 - self.hip)), gap + .04, .03, self.t.gable)
        for x in (self.x0 + self.hip + .5, self.x1 - self.hip + .5) if self.hip and self.body else ():      # 踩步金：山花的粉墙砌在它上头，中间垫一条比墙略宽的厚板，抬头不露墙底的白
            y, l, r = self.rg[self.hip - 1][0], self.z0 + self.hip, self.z1 + 1 - self.hip
            self.stick((x, y - .03, l), (x, y - .03, r), .06, 1.04, wood)
            self.stick((x, y - .21, l), (x, y - .21, r), .32, .28, log)
        for d in [*marks, top]:                                                                   # 桁条
            for side in "ns" if d < top else "n":
                l, r = (x0, x1) if not self.hip else (max(x0, self.x0 + inner(d)), min(x1, self.x1 + 1 - inner(d)))
                if r - l > .4:
                    self.stick(at[side](l, d, u(d) - .18), at[side](r, d, u(d) - .18), .19, .19, log, .006)
        for x in cols:
            foot = -.30
            for d in marks:
                y = u(d) - .27
                if y - foot < .2 or (self.hip and not self.x0 + inner(d) <= x <= self.x1 + 1 - inner(d)):
                    continue
                for side in "ns":
                    self.stick(at[side](x, d, foot), at[side](x, d, y), .17, .17, log)
                self.stick(at["n"](x, d - .3, y - .16), at["s"](x, d - .3, y - .16), .30, .19, log)
                foot = y - .02
            if u(top) - .27 - foot > .15:
                self.stick(at["n"](x, top, foot), at["n"](x, top, u(top) - .27), .17, .17, log)

    def cage(self, d0):
        """攒尖的内里：四根由戗沿斜脊升上去，搭在正中一根灯心木上，木头下端雕成垂莲。返回垂莲底的高度（局部）"""
        log, top = f"stripped_{self.t.wood}_wood[axis=x]", self.n + .5
        for sx in (-1, 1):
            for sz in (-1, 1):
                at = lambda d: (self.x0 + d if sx < 0 else self.x1 + 1 - d, self.ceil(d) - .19, self.z0 + d if sz < 0 else self.z1 + 1 - d)
                pts = [d0, *(r for r in range(math.ceil(d0 + .3), self.n) if self._bend(r)), top - .12]
                for a, b in zip(pts, pts[1:]):
                    self.stick(at(a), at(b), .21, .16, log, .03)
        y, c = self.ceil(top), ((self.x0 + self.x1 + 1) / 2, (self.z0 + self.z1 + 1) / 2)
        self.pendant(c[0], c[1], y - 1.35, y)
        return self.y0 + y - 1.7

    def pendant(self, x, z, y0, y1):
        """灯心木与它下端的垂莲"""
        log, anchor = f"stripped_{self.t.wood}_wood[axis=y]", (x, self.y0 + y0 - .6, z)
        F.prism8(self.fr, log, (x, self.y0 + (y0 + y1) / 2, z), .27, y1 - y0, anchor=anchor)
        for w, a, b in ((.34, -.05, .02), (.42, -.18, -.05), (.34, -.28, -.18), (.18, -.35, -.28)):
            F.prism8(self.fr, log, (x, self.y0 + y0 + (a + b) / 2, z), w, b - a, anchor=anchor)

    # ── 细件 ──
    def pt(self, x, y, z):
        return self.fr.pt(x, self.y0 + y, z)

    def rod(self, pts, size, state=None, taper=None, light=None, over=.03):
        """沿折线放一串细杆；size=(高, 宽)，taper 是末端缩到几成。瓦料的脊砌出三层：脊身、两边挑出的瓦条、顶上一溜圆背的盖筒，直处一米半一节，弯处才断开"""
        st, rich, n0 = state or self.t.curve, state is None and min(size) >= .26, len(self.fr.w.displays)
        layers = ((-.20, .68, .60, 0), (.19, .13, 1.0, 0), (.40, .47, .47, 1)) if rich else ((0, 1, 1, 0),)       # (离脊心多高, 高几成, 宽几成, 转不转 45 度)
        pts = F.fair(pts) if rich and taper is None else pts
        m = len(pts) - 1
        for i in range(m):
            k = 1 if taper is None else 1 + (taper - 1) * (i / max(m - 1, 1))
            a, b = np.array(self.pt(*pts[i])), np.array(self.pt(*pts[i + 1]))
            n = max(1, math.ceil(np.linalg.norm(b - a) / (1.6 if rich else .9) - .05))
            u = (b - a) / max(np.linalg.norm(b - a), 1e-6)
            v = np.array((0, 1., 0)) - u * u[1]
            slant = (v + np.cross(u, v)) / max(np.linalg.norm(v), 1e-6)
            for j in range(n):
                p, q = a + (b - a) * j / n, a + (b - a) * (j + 1) / n
                for up, tall, wide, turn in layers:
                    lift = np.array((0, up * size[0] * k, 0))
                    F.bar(self.fr.w, p + lift, q + lift, size[0] * k * tall, size[1 - turn] * k * wide, st, up=slant if turn else (0, 1, 0), anchor=(p + q) / 2 + (0, .6, 0),
                          ext=over if j in (0, n - 1) else .01, light=light)
        if state is None:
            F.whole(self.fr.w.displays[n0:], one=n0 + 1)                       # 从檐下仰望，一条戗脊上半截藏在瓦后头，只算望得见的几节就断成几段

    def wing(self, sx, sz, lift=LIFT, out=OUT, reach=REACH, start=None, size=.33, sail=True, tip=(.85, .85)):
        """一个翼角：瓦面沿曲线扬起并向外撇，戗脊顺着它挑出去。sx, sz 是角的方向（±1）；lift、out、reach 见 flare"""
        X = self.x1 + 1 if sx > 0 else self.x0
        Z = self.z1 + 1 if sz > 0 else self.z0
        self.wings[(sx, sz)] = (lift, out, reach)

        def under(u, v):                                         # 望板底：平的，只随翼角扬起
            up, o = flare(max(u, v), lift, out, reach)
            return X + sx * (-u + o), up, Z + sz * (-v + o)

        def at(u, v):
            x, up, z = under(u, v)
            return x, self.p(min(u, v)) + up, z

        if sail:
            for a, b in WING:
                rim = min(a, b) == 0                             # 檐口一排与方块檐口同厚，接得上
                x, z = (self.x1 - a if sx > 0 else self.x0 + a), (self.z1 - b if sz > 0 else self.z0 + b)
                if rim or a == b:                                # 檐口一排和里角一格的方块撤掉，全由曲面瓦承担
                    self.plated.add((x, z))
                    self.B.pop((x, 0, z), None)
                for i, c in enumerate(patches(at, a, b)):
                    self._plate(*c, .5 if rim else .17, -.002 * i, self.shown(x, z), 1.0 if rim else 1.02)
                if max(a, b) < self._zone(sx, sz):               # 望板跟着扬起，一直扬到走线放平的地方，中间不留一道错台
                    self.B.pop((x, -1, z), None)
                    for i, c in enumerate(patches(under, a, b)):
                        self._plate(*c, .19, .002 * i, self.t.board + "_planks", 1.0, lit=-.55)
        # 戗脊：沿对角线下来，到角上扬起，再挑出一截尖梢
        s0 = self.n if start is None else start
        marks = [s for s in (s0, *[r for r in range(int(s0) - 1, 2, -1) if self._bend(r)], 2.9, 1.9, 1.0, .3) if s <= s0]
        pts = []
        for s in marks:
            x, y, z = at(s, s)
            pts.append((x, y + .10, z))
        x, y, z = at(0, 0)
        body = len(pts) - 1
        pts += spur((x, y + .12, z), (sx, sz), *tip)
        self.rod(pts[:body + 1], (size, size + .04))
        self.rod(pts[body:], (size, size), taper=.42)
        if sail:                                                 # 角梁：从柱头伸到角上，露在望板底下，两边的椽子都钉在它身上
            line = [under(d, d) for d in (2.4, 1.7, 1.0, .45, .02)]
            self.rod([(x, up - .31, z) for x, up, z in line], (.24, .22), self.t.wood + "_planks")

    def _zone(self, sx, sz):
        """这只翼角的檐下几格是扬起来的；没有翼角、檐口全平的是 0"""
        lift, _, reach = self.wings.get((sx, sz), (0, 0, 0))
        return min(3, int(reach)) if lift else 0

    def _bend(self, r):
        e = [self.p(r - 1), self.p(r), self.p(r + 1)]
        return abs((e[2] - e[1]) - (e[1] - e[0])) > .01

    def _plate(self, mid, ex, ez, thick, drop, state, grow=1.0, lit=.7):
        """一片斜瓦：上表面在 mid + drop，向下厚 thick；grow 略放大一点，盖住片与片之间的缝。lit 是取光的那一点高出瓦面多少，望板要取在板底下"""
        ex, ez, state = [v * grow for v in ex], [v * grow for v in ez], self.t.whole(state)
        o = self.fr.pt(0, 0, 0)
        vec = lambda v: [a - b for a, b in zip(self.fr.pt(*v), o)]
        c = self.pt(mid[0], mid[1] + drop - .0022 * ((math.floor(mid[0]) + 2 * math.floor(mid[2])) % 3), mid[2])      # 挨着的两片高低错开一线，压边的地方不闪
        X, Zv = vec(ex), vec(ez)
        org = [c[i] - X[i] / 2 - Zv[i] / 2 for i in range(3)]
        org[1] -= thick
        F.affine(self.fr.w, org, X, (0, thick, 0), Zv, state, anchor=(c[0], c[1] + lit, c[2]))

    def pediment(self, x, r0, foot=None, state=None, trim=None):
        """山花补平：方块只砌得出台阶，外面贴一层粉面。一层用两片平行四边形，底边水平、外边顺坡，左右各一片在当中叠上。

        x 是贴面的位置；foot 是山花脚下瓦面的高度（歇山），上缘藏在博风板背后；不给 foot 是硬山，上缘紧跟瓦线。
        trim=(上缘比瓦面低多少, 容许多大误差)
        """
        zc, end, r = self.zc + .5, self.n + .5, np.arange(r0, self.n + .51, .05)
        drop, tol = trim or ((-.06, .1) if foot is None else (-.34, .25))
        y = np.array([self.p(min(q, self.n)) for q in r]) + drop                                  # 粉面的上缘
        out = x + (.5 if x > (self.x0 + self.x1) / 2 else -.5)                                   # 锚点放在山墙外面的空气里
        o = np.array(self.pt(0, 0, 0), float)
        vec = lambda *v: np.array(self.pt(*v), float) - o
        a, n = 0 if foot is None else int(np.argmax(y >= foot)), 0
        while y[a] < y[-1] - (.05 if foot is None else .45):                                       # 尖上那一点在博风板背后，不用管
            ok = [b for b in range(a + 1, len(r)) if 2 * (end - r[b]) >= end - r[a] and np.abs(y[a:b + 1] - np.interp(r[a:b + 1], r[[a, b]], y[[a, b]])).max() <= tol]
            b = int(np.argmax(y >= y[ok[-1]])) if ok else a + 1
            for s, edge in ((-1, self.z0), (1, self.z1 + 1)):
                F.affine(self.fr.w, self.pt(x - .01, y[a], edge - s * r[a]), vec(0, y[b] - y[a], -s * (r[b] - r[a])), vec(0, 0, -s * 2 * (end - r[b])), vec(.02 + .001 * (s + 1 + n), 0, 0),
                         state or self.t.gable, anchor=self.pt(out, (y[a] + y[b]) / 2 + .3, zc + s * (end - r[b]) / 2))
            a, n = max(b, a + 1), n + 3

    def verge(self, x, side, r0, size=(.32, .34), board=True, style="fen"):
        """垂脊与它外头的排山、博风（kit/shan.py）：沿 x 处的山面，从第 r0 圈到脊；side=±1 是朝外的方向，瓦的外沿在 x 外面 .3。

        r0 可以是一对数 (z 小的那一坡, z 大的那一坡)：前后檐不一样深的房子用
        """
        if not size:
            self.hem[side] = 0
        for s in (-1, 1) if size else ():
            z = shan._z(self, s)
            self.rod([(x, y + .10, z(d)) for d, y in shan.seam(self, shan._low(r0, s))], size)
        if board:
            shan.tiles(self, x + side * .3, side, r0)
            shan.board(self, x + side * .3, side, r0, shan.STYLES[style], (self.fr.cx, self.fr.cz))


# ─────────────────────────── 屋脊与宝顶 ───────────────────────────

def ridge(sh, a, b, ends="wen"):
    """正脊，占 a..b 几格；两端的样式 ends：cimao 雌毛 / wen 纹头 / shou 卷尾 / zhu 立柱 / ganzhe 甘蔗。做法在 kit/shan.py"""
    shan.ridge(sh, a, b, ends)


def crown(sh, x=0, z=0, kind="square", y=None):
    """攒尖宝顶。square：方座、束腰、方盖（1617 年《寻梦》插图）；ball：八角的座、束腰、仰盂托一个圆球，球是一层层八角叠圆的"""
    y = (int(sh.top) + 1 if y is None else y) - .25
    if kind == "square":
        yaw = {"south": 0, "north": 0, "east": 90, "west": 90}[sh.fr.side("south")]
        for i, (s, h, u) in enumerate(((1.70, .34, .0), (1.15, .30, .34), (.58, .55, .64), (1.02, .20, 1.19), (.66, .20, 1.39), (.30, .42, 1.59))):
            F.slab(sh.fr.w, sh.pt(x + .5, y + u + h / 2, z + .5), (s, h, s), sh.t.curve if i else sh.t.ridge, yaw=yaw, anchor=sh.pt(x + .5, y + 1.2, z + .5))
        return
    ball = [(.92 * math.sqrt(1 - ((k + .5) / 4 - 1) ** 2), .115, .84 + .115 * k) for k in range(8)]
    for s, h, u in ((1.26, .26, .0), (1.00, .10, .26), (.56, .30, .36), (.76, .09, .66), (.90, .10, .75), *ball, (.15, .20, 1.72)):
        F.prism8(sh.fr, sh.t.curve, (x + .5, sh.y0 + y + u + h / 2, z + .5), s, h, anchor=(x + .5, sh.y0 + y + 1.2, z + .5))


# ─────────────────────────── 整座屋顶 ───────────────────────────

def pavilion(fr, n, y0, code=None, tiles=GREY, corner="nen", top="square", seed=0, **wing):
    """四角攒尖。n 是含出檐的半宽"""
    sh = Shell(fr, -n, n, -n, n, y0, code or TING[2 * n + 1], tiles, seed)
    sh.rings()
    sh.B[(0, int(sh.top), 0)] = tiles.block
    sh.soffit()
    corners(sh, corner, **wing)
    sh.lay()
    if top:
        crown(sh, kind=top)
    return sh


def corners(sh, kind, start=None, which=((1, 1), (1, -1), (-1, 1), (-1, -1)), **over):
    """翼角：nen 嫩戗（檐口随之扬起）/ shui 水戗（檐口全平，只翘戗脊的梢）/ none。which 写成字典，可以给某一只角另定走线的大小"""
    if kind == "none":
        return
    flat = dict(lift=0., out=0., sail=False, tip=(.75, 1.15)) if kind == "shui" else {}
    for sx, sz in which:
        own = which[sx, sz] if isinstance(which, dict) else {}
        sh.wing(sx, sz, **{**flat, "start": start, **over, **own})


def xieshan(fr, ax, az, y0, code=None, tiles=GREY, corner="nen", ends="cimao", roll=False, c=None, seed=0, x=None, style="fen", **wing):
    """歇山（roll=True 为卷棚歇山）。ax/az 是含出檐的半宽；c 是檐口到山花墙的格数；x=(x0,x1) 可指定不对称的长度；style 是山花的做法，见 kit/shan.py"""
    W = 2 * az + 1
    x0, x1 = x or (-ax, ax)
    c = c or (3 if W <= 13 else 4)
    sh = Shell(fr, x0, x1, -az, az, y0, code or (ROLL if roll else XUAN)[W], tiles, seed)
    sh.rings(c)
    sh.slopes(x0 + c - 1, x1 - c + 1, c)
    mid = range(x0 + c - 1, x1 - c + 2)
    if not sh.roll:
        for a in mid:
            sh.B[(a, int(sh.top), 0)] = tiles.block
    # 山花
    base = sh.rg[c - 1][0] + 1
    for xw, xv in ((x0 + c, x0 + c - 1), (x1 - c, x1 - c + 1)):
        for z in range(-az + c, az - c + 1):
            sh.B.setdefault((xw, base - 1, z), tiles.gable)          # 山花脚下补一皮，不然两山对穿一道缝
            r = az - abs(z)
            k = sh.rg[r][0] if r < len(sh.rg) else int(sh.top)
            for y in range(base, k):
                sh.B[(xw, y, z)] = tiles.gable
                sh.B.pop((xv, y, z), None)
    sh.soffit()
    corners(sh, corner, start=c - .4, **wing)
    if not sh.roll:
        ridge(sh, x0 + c - 1, x1 - c + 1, ends)
    shan.dress(sh, c, base - (.5 if sh.rg[c - 1][1] == "S" else 0), style)
    return sh.lay()


def gable(fr, ax, az, y0, code=None, tiles=GREY, ends="ganzhe", roll=False, over=1, seed=0, x=None, wall=None, style=None):
    """两坡：over=1 悬山（两端各悬出一格，带博风），over=0 硬山（瓦与山墙齐）。wall=(半宽) 时顺手把山墙砌到瓦底；style 是山面的做法，见 kit/shan.py"""
    W = 2 * az + 1
    x0, x1 = x or (-ax, ax)
    sh = Shell(fr, x0, x1, -az, az, y0, code or (ROLL if roll else HALL)[W], tiles, seed)
    sh.slopes(x0, x1)
    if not sh.roll:
        for a in range(x0, x1 + 1):
            sh.B[(a, int(sh.top), 0)] = tiles.block
        ridge(sh, x0, x1, ends)
    if over:
        for a in (x0, x1):
            for z in range(-az, az + 1):
                r = min(az - abs(z), len(sh.rg) - 1)
                for j in range(sh.rg[r][0]):
                    sh.B.pop((a, j, z), None)
    if wall is not None:
        for a in (x0 + over, x1 - over):
            for z in range(-wall, wall + 1):
                r = min(az - abs(z), len(sh.rg) - 1)
                for j in range(sh.rg[r][0]):
                    sh.B.setdefault((a, j, z), tiles.gable)
    sh.soffit(sides="ns")
    shan.ends(sh, over, wall, style or ("jia" if over else "ying"))
    return sh.lay()


def lean(fr, x0, x1, z0, depth, y0, code=None, tiles=GREY, seed=0, bare=()):
    """单坡：檐口在 z0+depth-1（正面），往里升高、靠墙。bare 是顶着别的墙的一头（-1、1）：封板收在自己这边，不压博风"""
    code = code or ("SF" * depth)[:depth]
    rg, _ = rows(code)
    sh = Shell(fr, x0, x1, z0, z0 + 2 * depth - 1, y0, code, tiles, seed)
    for r in range(depth):
        for x in range(x0, x1 + 1):
            sh.cell(x, z0 + depth - 1 - r, r, "north")
    for x in range(x0, x1 + 1):
        for r in (0, 1):
            sh.B.setdefault((x, -1, z0 + depth - 1 - r), f"{tiles.board}_trapdoor[facing=north,half=top,open=false]")
    half = Shell(fr, x0, x1, z0 - depth, z0 + depth - 1, y0, code, tiles, seed)       # 只为铺瓦垄：当它是两坡顶的南半边
    half.body, half.kinds = (x0 - 1, x1 + 2), sh.kinds
    fr.w.later += [partial(half.courses, "s"), partial(half.trim, "s")]
    _lean_in(sh, depth, bare)
    return sh.lay()


def _lean_in(sh, depth, bare=()):
    """单坡廊的里子和两头。檐口两格是平的望板，再往里顺着椽子斜上去，搭到墙上，把瓦块的底和当中那一级都藏住；两头竖板封山，压一条博风"""
    dark, up = sh.t.wood + "_planks", sh.low(depth - 1) - .03
    z = lambda d: sh.z0 + depth - d
    y = lambda d: -.2 if d < 2 else -.2 + (up + .2) * (d - 2) / (depth - 2)          # 望砖的底
    W, x0, x1, L = sh.fr.w, sh.x0, sh.x1 + 1, math.hypot(depth - 2, up + .2)
    V = lambda *v: np.array(sh.pt(*v)) - np.array(sh.pt(0, 0, 0))
    n, m = V(0, (depth - 2) / L, (up + .2) / L), (2 + depth) / 2
    for a in range(x0, x1, 2):
        b = min(a + 2, x1)
        F.bar(W, sh.pt(a, y(m) + .012, z(m)), sh.pt(b, y(m) + .012, z(m)), .02, L + .02, sh.t.board + "_planks", up=n, anchor=sh.pt((a + b) / 2, y(m) - .6, z(m)))
    for i in range(4 * (x1 - x0)):
        s = x0 + .125 + .25 * i
        sh.stick((s, y(2) - .035, z(1.98)), (s, y(depth) - .04, z(depth - .02)), .085, .085, dark)
    for d, r in ((2, .13), (depth - .09, .16)):                              # 一根桁条压着折角，一根靠墙
        for a in range(x0, x1, 2):
            b = min(a + 2, x1)
            sh.stick((a, y(d) - .08 - r / 2, z(d)), (b, y(d) - .08 - r / 2, z(d)), r, r, f"stripped_{sh.t.wood}_wood[axis=x]")
    for side, edge in ((-1, x0), (1, x1)):
        o = lambda k, t=-side if side in bare else side: edge + t * k
        for i in range(4 * depth):                                           # 山板
            d = .125 + .25 * i
            F.bar(W, sh.pt(o(.03), y(d) - .06, z(d)), sh.pt(o(.03), sh.p(d) - .08, z(d)), .252, .04 + .003 * (i % 2), dark, up=V(0, 0, 1), anchor=sh.pt(o(.6), .3, z(d)))
        sh.stick((o(.05), y(0) - .05, z(.06)), (o(.05), y(2) - .05, z(2)), .12, .09, dark)
        sh.stick((o(.05), y(2) - .05, z(2)), (o(.05), y(depth) - .05, z(depth)), .12, .09, dark)
        for i, (a, b) in enumerate(((-.10, 1), (1, 2), (2, depth)) if side not in bare else ()):         # 博风，跟着瓦面走
            q = sh.pt(o(.08), sh.p(a) + .5 * min(a, 0) - .10, z(a)), sh.pt(o(.08), sh.p(b) - .10, z(b))
            F.bar(W, *q, .30, .07 + .004 * (i % 2), dark, anchor=sh.pt(o(.7), .8, z((a + b) / 2)), ext=.01)


def octagon(fr, n, s, y0, code="SFTT", tiles=GREY, top="ball", seed=0, deep=2.):
    """八角攒尖。外半宽 n + .5，直边半长 s + .5，斜边补齐；deep 是檐口到檐枋。

    翼角与四角顶同一条走线（flare、spur），照最短的半边缩小：八面檐口都在靠角一段抬起来，斜脊两边对得上。
    """
    sh = Shell(fr, -n, n, -n, n, y0, code, tiles, seed)
    sh.eight = ap, half = n + .5, s + .5
    reach = min(half, (ap - half) * math.sqrt(.5))
    k = reach / REACH
    sh.rise = LIFT * k, OUT * k, reach
    for x in range(-n, n + 1):
        for z in range(-n, n + 1):
            if abs(x) + abs(z) > n + s:
                continue
            near = [_plan8(sh, x + i, z + j) for i in (-.5, .5) for j in (-.5, .5)]
            sh.kinds[x, z] = sh.worn(x, z, int(_plan8(sh, x, z)[0]))
            if flare(min(u for _, u in near), *sh.rise)[0] > .17:                                # 翼角底下不留方块：望板抬起来了，会露出一块平的
                continue
            m = sh.shown(x, z)
            for y in range(int(sh.top) + 1):                                                     # 方块只作芯子，不许戳出斜瓦
                room = min(sh.p(d) for d, _ in near) + .01 - y
                if room >= .5:
                    sh.B[x, y, z] = tiles.whole(m) if room >= 1 else f"{m}_slab[type=bottom]"
    sh.lay()
    faces = [_face8(sh, k) for k in range(8)]
    for f in faces:
        _tiles8(sh, *f)
        _rows8(sh, *f)
        _eaves8(sh, deep, *f)
    for k in range(0, 8, 2):                                                                     # 八条戗脊：从宝顶下来，到角上扬起，再挑出一截尖梢
        _, wd, at = faces[k]
        for e in (-1, 1):
            hip = lambda d, y=None: np.array(at(e * wd * (1 - d / ap), d, y))
            out = hip(-1, 0) - hip(0, 0)
            out = out / math.hypot(out[0], out[2])
            marks = [ap - .4, *(d for d in range(n, 1, -1) if sh._bend(d)), 1.5, 1.0, .6, .25]
            pts = [hip(d) + (0, .10, 0) for d in marks]
            tail = spur(hip(0) + (0, .12, 0), (out[0], out[2]), .52, .42)
            sh.rod(pts, (.28, .32))
            sh.rod([pts[-1], *tail], (.28, .28), taper=.42)
            sh.rod([hip(d, -.31) for d in (deep, 1.0, .5, .02)], (.22, .20), tiles.wood + "_planks")      # 角梁，露在望板底下
            x, y, z = hip(0, -.04)
            F.box(fr, tiles.wood + "_planks", (x, y0 + y, z), (.15, .36, .15), math.degrees(math.atan2(out[0], out[2])), anchor=(x, y0 + y - .6, z))      # 转角一根立木
    if top:
        crown(sh, kind=top)
    return sh


def _plan8(sh, x, z):
    """平面上一点（从屋心量起的 x, z）：（离檐口多远，离翼角多远），都照正面的格数折算"""
    (ap, half), x, z = sh.eight, abs(x), abs(z)
    far, u = max((x / ap, half - z), (z / ap, half - x), ((x + z) / (ap + half), (ap - half - abs(x - z)) * math.sqrt(.5)))
    d = ap * (1 - far)
    return d, max(u, d)


def _face8(sh, k):
    """八角顶的第 k 面，从东起隔 45 度一面：（面心离屋心多远, 半边长, at）。at(c, d, y) 是这一面上的一点：c 沿檐口离正中多远，d 离檐口多远（照正面的格数折算），
    y 是翼角没有扬起时的高度，不给就是瓦面。靠角处照 flare 扬起，顺着角的方向撇出去"""
    ap, half = sh.eight
    far, wd = ((ap + half) * math.sqrt(.5), (ap - half) * math.sqrt(.5)) if k % 2 else (ap, half)
    ox, oz, long = math.cos(k * math.pi / 4), math.sin(k * math.pi / 4), math.hypot(ap, half)

    def at(c, d, y=None):
        up, out = flare(max(wd - abs(c), d, 0), *sh.rise)
        r, c = far * (1 - d / ap) + out * far / long, c + math.copysign(out * wd / long, c)
        return .5 + ox * r - oz * c, (sh.p(d) if y is None else y) + up, .5 + oz * r + ox * c
    return far, wd, at


def _patch8(sh, wd, at, a, b, m, y=None):
    """某一面上从 a 到 b（离檐口多远）的一排，均分成 m 片：每片的中心与两条棱。外沿照实，里沿跟邻片叠一点，不露缝"""
    ap = sh.eight[0]
    p, q = ([np.array(at(wd * (1 - d / ap) * (2 * i / m - 1), d, y)) for i in range(m + 1)] for d in (a, b))
    return [((p[i] + p[i + 1] + q[i] + q[i + 1]) / 4, p[i + 1] - p[i], (q[i] + q[i + 1] - p[i] - p[i + 1]) / 2) for i in range(m)]


def _tiles8(sh, far, wd, at):
    """瓦面：斜边上的方块只能堆成乱石阶，八面都盖一层顺坡的斜瓦。翼角一段半米一片，往上一米一片；檐口一排厚些，和四角顶的檐口一样厚"""
    ap, reach = sh.eight[0], sh.rise[2]
    cuts = [*np.arange(0, math.ceil(reach * 2) / 2, .5), *range(math.ceil(reach), sh.n + 1), ap]
    for a, b in zip(cuts, cuts[1:]):
        m = max(1, round(2 * wd * (1 - a / ap) / (.5 if a < reach else 1)))
        for mid, ex, ez in _patch8(sh, wd, at, a, b, m):
            sh._plate(mid, ex, ez, .17 if a else .5, .02, sh.shown(math.floor(mid[0]), math.floor(mid[2])), 1.02 if a else 1.0)


def _rows8(sh, far, wd, at, pitch=1 / 3):
    """瓦垄：各顺自己的一面，到斜脊为止"""
    ap, reach = sh.eight[0], sh.rise[2]
    m = round(2 * wd / pitch)
    for j in range(m):
        c = ((j + .5) / m * 2 - 1) * wd
        top = ap * (1 - abs(c) / wd) - .2
        turns = {d for d in range(1, sh.n + 1) if sh._bend(d)} | (set(np.arange(.5, reach, .5)) if wd - abs(c) < reach else set())
        cuts = [0, *sorted(d for d in turns if d < top - .2), top]
        for a, b in zip(cuts, cuts[1:]):
            if b - a > .12:
                p, q = (np.array(at(c, d)) + (0, .02, 0) for d in (a, b))
                sh.row(p, q, sh.kinds.get((math.floor((p[0] + q[0]) / 2), math.floor((p[2] + q[2]) / 2)), sh.t.tile), a == 0)


def _eaves8(sh, deep, far, wd, at):
    """檐下：望板、里口木、椽子、滴水，全跟着翼角扬起。椽子当中的顺坡，靠角的撒成扇面，一根根钉在角梁侧面"""
    ap, t, wood = sh.eight[0], sh.t, sh.t.wood + "_planks"
    m = round(4 * wd)
    for a, b in zip((0, .5, 1.0), (.5, 1.0, deep + .05)):
        for mid, ex, ez in _patch8(sh, wd, at, a, b, m, 0):
            sh._plate(mid, ex, ez, .19, 0, t.board + "_planks", lit=-.55)
    edge = [at(wd * (2 * i / m - 1) * (1 + .045 / ap), -.045, -.04) for i in range(m + 1)]
    for p, q in zip(edge, edge[1:]):
        sh.stick(p, q, .33, .09, wood, .012)
    m = round(2 * wd / .25)
    for i in range(m):
        c = ((i + .5) / m * 2 - 1) * wd
        k = (wd - abs(c)) * ap / (wd * deep)                                                     # 照直走，走到檐枋的几成会碰上斜脊
        e = deep * min(1, .45 + .55 * k)
        p, q = np.array(at(c, -.05, -.23)), np.array(at(c if k >= 1 else math.copysign(wd * (1 - e / ap), c), e, -.23))
        sh.stick(p, q if k >= 1 else p + (q - p) * .93, .085, .085, wood)
    out = np.array(at(0, -1, 0)) - at(0, 0, 0)
    yaw = math.degrees(math.atan2(out[0], out[2]))
    m = round(6 * wd)
    for i in range(1, m):
        x, y, z = at((i / m * 2 - 1) * wd, -.03, .43)
        F.box(sh.fr, t.curve, (x, sh.y0 + y, z), (.17, .17, .03), yaw, 0, 45, anchor=(x + out[0] * .5, sh.y0 + .3, z + out[2] * .5))


def cage8(sh, d0, pitch=.28, mat="light_gray_concrete_powder", ceil=None):
    """八角攒尖的内里：八面椽子望砖、八根由戗，正中一根灯心木。d0 是檐枋离檐口多远；ceil 自己定望砖的高度，同 Shell.frame。返回垂莲底的高度"""
    (ap, half), q, wood, log = sh.eight, math.sqrt(.5), sh.t.wood + "_planks", f"stripped_{sh.t.wood}_wood[axis=x]"
    u = ceil or sh.ceil                                                                          # d 按正面的坡算
    sh.inner = lambda x, z: _plan8(sh, x, z)[0] > d0
    face, wide, long = (ap + half) * q, (ap - half) * q, math.hypot(ap, half)
    corner = math.atan2(half, ap)                                                                # 八个边长短不等，角不在正当中
    P = lambda k, r, c, y: (.5 + math.cos(k * math.pi / 4) * r - math.sin(k * math.pi / 4) * c, y, .5 + math.sin(k * math.pi / 4) * r + math.cos(k * math.pi / 4) * c)
    for x, y, z in list(sh.B):                                                                   # 芯子是平底的，里角会低过望砖，抬头是一个个黑三角：低过的削掉半块，还低就整块不要
        d = ap * (1 - max((max(abs(x), abs(z)) - .5) / ap, (abs(x) + abs(z) - 1) / (ap + half)))
        if 0 <= y < u(d) - .001:
            sh.B[x, y, z] = f"{sh.shown(x, z)}_slab[type=top]" if "slab" not in sh.B[x, y, z] and y + .5 >= u(d) - .001 else "air"
            sh.fr.set(x, sh.y0 + y, z, sh.B[x, y, z])
    cuts = [d0, *range(math.ceil(d0 + .3), sh.n + 1), ap]
    for k in range(8):
        far_, wd = (face, wide) if k % 2 else (ap, half)
        for a, b in zip(cuts, cuts[1:]):
            r0, r1, h = far_ * (1 - a / ap), far_ * (1 - b / ap), wd * (1 - a / ap)
            p, e, i = (np.array(sh.pt(*v)) for v in (P(k, r0, -h, u(a)), P(k, r0, h, u(a)), P(k, r1, -h, u(b))))
            F.affine(sh.fr.w, p, e - p, (0, .03, 0), i - p, mat, anchor=((e + i) / 2) * (1, 0, 1) + (0, sh.fr.y + sh.y0 + u(a) - .5, 0))
        m = max(1, round(2 * wd * (1 - d0 / ap) / pitch))
        for j in range(m):
            c = ((j + .5) / m * 2 - 1) * wd * (1 - d0 / ap)
            stop = ap * (1 - abs(c) / wd)
            pts = [d0, *(d for d in cuts[1:-1] if d < stop - .15 and sh._bend(d)), stop]
            for a, b in zip(pts, pts[1:]):
                if b - a > .15:
                    sh.stick(P(k, far_ * (1 - a / ap), c, u(a) - .045), P(k, far_ * (1 - b / ap), c, u(b) - .045), .075, .075, wood)
        turn = k * math.pi / 4 + corner if k % 2 == 0 else (k + 1) * math.pi / 4 - corner
        pts = [d0, *(d for d in cuts[1:-1] if sh._bend(d)), ap - .12]
        hip = lambda d: (.5 + math.cos(turn) * long * (1 - d / ap), u(d) - .18, .5 + math.sin(turn) * long * (1 - d / ap))
        for a, b in zip(pts, pts[1:]):
            sh.stick(hip(a), hip(b), .19, .14, log, .03)
    y = u(ap)
    sh.pendant(.5, .5, y - 1.0, y)
    return sh.y0 + y - 1.35
