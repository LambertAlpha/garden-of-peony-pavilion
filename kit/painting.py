"""字画与屏：挂轴、横披、座屏的画和裱工只写在这里，画心一处一题。

《長物志》卷八、卷十：「堂中宜挂大幅橫披，齋中宜小景花鳥」「畫不對景，其言亦謬」。所以每间屋子各画各的：
远香堂横披山水（屏风背面接着画平沙落雁），绣房折枝牡丹，闺塾沙洲双鸟，池馆荷下水禽，听雨轩蕉石，翠轩石屏上刻竹石；绣房曲屏四扇，四时各一小枝。
画的都是剧里、园里有的东西，但原文没有说哪间屋子挂什么画，一律算补建；画上不写字，只在角上钤一方小印。

画法：画心是一张薄片，上面一笔一片。一片是一个平行四边形——长条是中锋的线，菱形是两头尖的叶子和花瓣，
竖边平行、上缘斜着的一片用来染山石：几片接着排，上缘就是一条起伏的山脊。后落的笔盖在先落的上面，
层次自动错开不到一毫米，不会两片抢同一个面。墨分五档，由淡到浓；颜色只点一两处。
裱法照《長物志》卷五「裱褫定式」：上下天地用皂绫，垂两条白绫带，画绢四边嵌一道金黄绫条，天头比地头长。
"""

import math

import numpy as np

from core.rand import rng as rand
from kit import fine as F

SILK = "smooth_sandstone"                                                    # 绢：微黄
MIST, PALE, MID = "mushroom_stem", "light_gray_concrete_powder", "light_gray_concrete"                       # 水气、清墨、淡墨
DEEP, DARK, INK = "cyan_terracotta", "gray_concrete", "black_concrete_powder"                                # 重墨、浓墨、焦墨
WHITE, BLUE, OCHRE, UMBER = "bone_block[axis=x]", "clay", "packed_mud", "light_gray_terracotta"              # 蛤粉、花青、赭石、赭墨
LEAF, MOSS, OLIVE = "pale_moss_block", "green_terracotta", "moss_block"                                      # 汁绿掺墨、浓、鲜
ROUGE, LAKE, PINK, FLESH, SHELL = "pink_terracotta", "magenta_terracotta", "stripped_cherry_wood[axis=x]", "cherry_planks", "pale_oak_planks"   # 胭脂由深到浅，最浅的是粉
GOLD, SEAL, MARBLE = "yellow_terracotta", "red_concrete", "mushroom_stem"      # 末一个是石屏的底：大理石日久发黄发暗，不是一块白板
WOOD = "dark_oak_planks"
STEP = .0009                                                                # 一层颜料的厚
FINE, BROAD = 26, .020                                                      # 几格以内一笔不少；多宽的一笔算大块


class Sheet:
    """画心：一笔一笔记下来。坐标以左下角为原点，u 向右、v 向上，单位米"""

    def __init__(self, w, h, seed=0):
        self.w, self.h, self.marks, self.r = w, h, [], rand("画", seed)

    def quad(self, ink, c, e, f):
        """平行四边形：c 是中心，e、f 是两条边"""
        self.marks.append((ink, tuple(map(float, c)), tuple(map(float, e)), tuple(map(float, f))))

    def strip(self, ink, a, b, t, ext=0.):
        """一截直笔，粗 t，两头各多出 ext"""
        (x0, y0), (x1, y1) = a, b
        n = math.hypot(x1 - x0, y1 - y0) or 1e-9
        u, v = (x1 - x0) / n, (y1 - y0) / n
        k = n + 2 * ext
        self.quad(ink, ((x0 + x1) / 2, (y0 + y1) / 2), (u * k, v * k), (-v * t, u * t))

    def leaf(self, ink, a, b, t):
        """两头尖的一笔：从 a 到 b，当中最宽处 t"""
        (x0, y0), (x1, y1) = a, b
        n = math.hypot(x1 - x0, y1 - y0) or 1e-9
        u, v = (x1 - x0) / n, (y1 - y0) / n
        p, q = ((x1 - x0) / 2, (y1 - y0) / 2), (-v * t / 2, u * t / 2)
        self.quad(ink, ((x0 + x1) / 2, (y0 + y1) / 2), (p[0] + q[0], p[1] + q[1]), (p[0] - q[0], p[1] - q[1]))

    def line(self, ink, pts, t, t1=None, ext=.4):
        """一根转折的线，粗细从 t 渐变到 t1"""
        n = len(pts) - 1
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            k = t + ((t if t1 is None else t1) - t) * (i + .5) / n
            self.strip(ink, a, b, k, k * ext)

    def blade(self, ink, pts, t):
        """一片长叶：两头细、当中宽，顺着弯"""
        n = len(pts) - 1
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            k = t * max(.22, math.sin(math.pi * (i + .5) / n) ** .8)
            self.leaf(ink, a, b, k * 1.25) if i in (0, n - 1) else self.strip(ink, a, b, k, k * .35)

    def spot(self, ink, c, d, turn=0.):
        """一点"""
        a = math.radians(turn)
        self.quad(ink, c, (d * math.cos(a), d * math.sin(a)), (-d * math.sin(a), d * math.cos(a)))

    def disc(self, ink, c, d, ratio=1., turn=0.):
        """一个圆点：小的三片合成六角，大的四片合成八角。ratio 是上下压扁几成"""
        for _, q, t in F.slices(d, 3 if d < .05 else 4):
            a = math.radians(turn + q)
            e, f = (d * math.cos(a), d * math.sin(a)), (-t * math.sin(a), t * math.cos(a))
            self.quad(ink, c, (e[0], e[1] * ratio), (f[0], f[1] * ratio))

    def band(self, ink, top, depth, lift=0.):
        """沿着一条线 top 往下染一带，深 depth（一个数，或每个点一个）"""
        d = depth if isinstance(depth, (list, tuple)) else [depth] * len(top)
        top = [(u, v - lift) for u, v in top]
        self.fill(ink, top, [(u, v - k) for (u, v), k in zip(top, d)])

    def fill(self, ink, top, low, deep=3):
        """两条线之间填满：每一段用一片贴着上缘、一片贴着下缘；一头比另一头矮一半以上就对半再分。top、low 的 u 一一对应"""
        for (x0, a0), (x1, a1), (_, b0), (_, b1) in zip(top, top[1:], low, low[1:]):
            h0, h1 = a0 - b0, a1 - b1
            k, m = min(h0, h1), max(h0, h1)
            if m <= .0015:
                continue
            if k < m * .48 and deep and m > .012:
                c = (x0 + x1) / 2
                self.fill(ink, [(x0, a0), (c, (a0 + a1) / 2), (x1, a1)], [(x0, b0), (c, (b0 + b1) / 2), (x1, b1)], deep - 1)
                continue
            k = max(k, m * .45)
            self.quad(ink, ((x0 + x1) / 2, (a0 + a1 - k) / 2), (x1 - x0, a1 - a0), (0, k))
            if m - k > .003:
                self.quad(ink, ((x0 + x1) / 2, (b0 + b1 + k) / 2), (x1 - x0, b1 - b0), (0, k))

    def layers(self):
        """每一笔该落在第几层：压着别的颜色就高一层，同一种颜色相接只要错开"""
        n = len(self.marks)
        C, E, G = (np.array([m[k] for m in self.marks]) for k in (1, 2, 3))
        inks, out = [m[0] for m in self.marks], np.zeros(n, int)
        for i in range(n):
            if not i:
                out[i] = 1
                continue
            d, hit = C[:i] - C[i], np.ones(i, bool)
            for X in (np.broadcast_to(E[i], (i, 2)), np.broadcast_to(G[i], (i, 2)), E[:i], G[:i]):
                N = np.stack([-X[:, 1], X[:, 0]], 1)
                N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)
                R = (np.abs((E[:i] * N).sum(1)) + np.abs((G[:i] * N).sum(1)) + np.abs(N @ E[i]) + np.abs(N @ G[i])) / 2
                hit &= np.abs((d * N).sum(1)) < R - 5e-4
            j = np.nonzero(hit)[0]
            at = 1 + max((out[k] for k in j if inks[k] != inks[i]), default=0)
            same = {out[k] for k in j if inks[k] == inks[i]}
            while at in same:
                at += 1
            out[i] = at
        return out

    def lay(self, w, o, u, v, anchor, k=1.):
        """把画落到世界里：o 是画心左下角，u、v 是向右、向上的单位向量，都是世界坐标；看画的人在 u×v 那一边。k 是放大几倍。

        一幅画的笔要在一齐在、不在一齐不在：少了几笔，剩下的像乱码。FINE 格以内一笔不少（大画再远些）；再远细笔若有若无，只留够宽的几笔，远看还是一幅画，不是一块白板
        """
        o, u, v = (np.array(q, float) for q in (o, u, v))
        n, at, n0 = np.cross(u, v), np.array(anchor, float), len(w.displays)
        u, v = u * k, v * k
        near = FINE * min(1.4, max(.6, math.sqrt(self.w * self.h) * k / 1.3))
        for (ink, c, e, f), q in zip(self.marks, self.layers()):
            t = STEP * q
            mid, ex, ey = o + u * c[0] + v * c[1], u * e[0] + v * e[1], u * f[0] + v * f[1]
            p, m = np.linalg.norm(ex), np.linalg.norm(ey)
            if abs(float(ex @ ey)) < 1e-6 * p * m + 1e-12:                    # 方正的一笔用不着斜切
                F.place(w, ink, mid + n * t / 2, np.stack([ex / p, ey / m, n], 1), (p, m, t), at)
            else:
                F.affine(w, mid - (ex + ey) / 2, ex, ey, n * t, ink, anchor=at)
            broad = abs(float(np.cross(ex, ey) @ n)) > BROAD * max(p, m)
            w.displays[-1].update(least=round(near * (2.4 if broad else 1), 1), one=-(n0 + 1) if broad else n0 + 1)

    def carve(self, w, o, u, v, thick, anchor):
        """当成透雕的木花落到世界里：每一笔是一条厚 thick 的木头，两面都看得见；叠着的地方后落的高出一线"""
        o, u, v = (np.array(q, float) for q in (o, u, v))
        n, at = np.cross(u, v), np.array(anchor, float)
        for (ink, c, e, f), q in zip(self.marks, self.layers()):
            t = thick / 2 + STEP * q
            ex, ey = u * e[0] + v * e[1], u * f[0] + v * f[1]
            F.affine(w, o + u * c[0] + v * c[1] - (ex + ey) / 2 - n * t, ex, ey, n * 2 * t, ink, anchor=at)


# ─────────────────────────── 画心：一处一题 ───────────────────────────

SIZE = {"landscape": (2.4, .8), "waters": (2.4, .8), "peony": (.74, 1.30), "shoal": (.92, 1.56), "egret": (.84, 1.45), "plantain": (.76, 1.40), "bamboo": (2.2, 1.35),
        "begonia": (.37, 1.08), "lotus": (.37, 1.08), "aster": (.37, 1.08), "bamboo_bird": (.37, 1.08)}


def _ridge(s, a, b, peaks, rough=.012, n=24):
    """一条山脊线：peaks 是 (u, v) 的几个峰谷，当中按正弦接起来，再抖一抖"""
    out = []
    for i in range(n + 1):
        u = a + (b - a) * i / n
        for (x0, y0), (x1, y1) in zip(peaks, peaks[1:]):
            if x0 <= u <= x1 + 1e-9:
                k = (1 - math.cos(math.pi * (u - x0) / (x1 - x0))) / 2
                out.append((u, y0 + (y1 - y0) * k + (s.r.normal(0, rough) if 0 < i < n else 0)))
                break
    return out


def landscape(s):
    """横披山水：平远一角。右边近坡上两松一亭，左边远山浮在水气上，当中一片空白是湖，湖心一叶小舟"""
    r, bell = s.r, lambda n, a, b: [a + b * math.sin(math.pi * i / n) for i in range(n + 1)]
    # 远山三重：越远越淡，山脚化在水气里
    s.band(MIST, _ridge(s, .98, 1.98, ((.98, .415), (1.18, .475), (1.34, .455), (1.56, .53), (1.76, .47), (1.98, .43)), .005, 14), bell(14, .012, .06))
    mid = _ridge(s, .30, 1.40, ((.30, .40), (.48, .50), (.58, .47), (.76, .62), (.88, .54), (1.02, .56), (1.2, .45), (1.40, .405)), .008, 20)
    s.band(MIST, mid, bell(20, .02, .15))
    s.band(BLUE, mid, bell(20, .012, .055))
    near = _ridge(s, .0, .64, ((0, .52), (.12, .57), (.24, .47), (.36, .455), (.50, .375), (.64, .335)), .008, 12)
    s.band(MIST, near, [.24, .25, .23, .20, .18, .16, .14, .12, .10, .07, .05, .03, .01])
    s.band(PALE, near, [.10, .11, .10, .09, .08, .08, .07, .06, .05, .04, .03, .02, .005])
    for i in range(12):                                                      # 近山的皴：顺着山势往下的几笔
        (u, v), k = near[i], .04 + .05 * r.random()
        s.leaf(MID, (u + .01, v - .01), (u + .01 + k * .5, v - .01 - k), .009)
    # 沙脚与水纹
    for a, b, v, t in ((.64, 1.02, .302, .010), (.86, 1.20, .280, .007), (.12, .42, .232, .008), (1.18, 1.40, .335, .006)):
        s.leaf(PALE, (a, v), (b, v), t)
    for a, b, v in ((.52, .66, .15), (.74, .84, .118), (.30, .39, .128), (1.18, 1.29, .165), (1.32, 1.40, .122)):
        s.leaf(PALE, (a, v), (b, v), .004)
    # 右边近坡：坡脊浓，往下淡，坡脚留白，水边几块石头
    n = 20
    slope = _ridge(s, 1.47, 2.40, ((1.47, .108), (1.62, .160), (1.80, .180), (1.93, .25), (2.03, .285), (2.12, .40), (2.21, .455), (2.31, .585), (2.40, .64)), .007, n)
    s.band(MIST, slope, [.006 + .26 * (i / n) ** 1.2 for i in range(n + 1)])
    s.band(PALE, slope, [.004 + .115 * (i / n) for i in range(n + 1)])
    s.band(UMBER, slope, [.004 + .028 * (i / n) for i in range(n + 1)])
    for i in range(2, n):                                                    # 披麻皴
        u, v = slope[i]
        for k in range(1 + i // 5):
            q, L = .012 + .062 * k + .02 * r.random(), (.05 + .05 * r.random()) * (.6 + i / n)
            s.leaf((MID, DEEP, MID, PALE)[k % 4], (u - .016 * k, v - q), (u - .016 * k - L * .62, v - q - L * .8), .008)
    for i, k in ((3, 1), (6, 2), (9, 1), (11, 3), (14, 2), (17, 3)):         # 点苔
        for j in range(k):
            s.spot(INK, (slope[i][0] + .017 * j, slope[i][1] + .004 + r.normal(0, .003)), .011 - .002 * j, 50 * r.random())
    for u, v, d in ((1.43, .080, .09), (1.60, .052, .15), (1.77, .034, .09), (2.03, .040, .18)):      # 水边石
        _stone(s, u, v, d)
    _pavilion(s, 1.625, .163, .15)
    _pine(s, ((1.985, .27), (1.955, .36), (1.99, .46), (1.955, .55), (1.90, .655)), ((.50, 1, .10), (.62, -1, .15), (.74, 1, .12), (.86, -1, .13), (1., -1, .10)))
    _pine(s, ((1.89, .225), (1.85, .30), (1.79, .345), (1.755, .43)), ((.55, -1, .09), (.72, 1, .08), (1., -1, .10)), .016)
    # 舟：一笔船身，一点人，一根竿
    s.leaf(DARK, (.92, .205), (1.11, .206), .017)
    s.strip(DARK, (.965, .201), (1.065, .201), .008)
    s.leaf(DARK, (1.030, .207), (1.037, .247), .017)
    s.spot(INK, (1.036, .251), .011, 20)
    s.strip(DEEP, (1.036, .232), (1.155, .175), .003)
    for u, v in ((.60, .700), (.645, .712), (.70, .708), (.735, .728)):      # 一行雁
        s.leaf(DEEP, (u - .016, v + .006), (u, v), .004)
        s.leaf(DEEP, (u, v), (u + .015, v + .007), .004)
    seal(s, .06, .07)


def waters(s):
    """平沙落雁：横披山水的背面，接着画湖的远处。大半是空的水天，一抹远渚，一片帆，一行雁落向近处的沙洲"""
    r = s.r
    far = _ridge(s, 1.02, 2.34, ((1.02, .432), (1.24, .462), (1.44, .448), (1.70, .500), (1.92, .470), (2.12, .478), (2.34, .440)), .003, 18)
    s.band(MIST, far, [.012 + .046 * math.sin(math.pi * i / 18) for i in range(19)])
    s.band(PALE, far, [.004 + .017 * math.sin(math.pi * i / 18) for i in range(19)])
    for a, b, v, t in ((.98, 1.62, .418, .006), (1.52, 2.36, .404, .007)):
        s.leaf(PALE, (a, v), (b, v), t)
    # 帆：一片竹篾帆，一笔船身，桅梢一点
    u, v = 1.47, .285
    s.quad(OCHRE, (u + .012, v + .075), (.052, .006), (.010, .108))
    for k in (.040, .066, .092, .118):
        s.strip(UMBER, (u - .016 + .09 * k, v + k - .004), (u + .036 + .09 * k, v + k + .002), .0035)
    s.strip(DARK, (u - .017, v + .012), (u - .006, v + .148), .005)
    s.leaf(DARK, (u - .075, v + .010), (u + .080, v + .012), .020)
    s.leaf(PALE, (u - .060, v - .010), (u + .066, v - .010), .006)
    # 水：近处长、远处短，越往上越淡
    for a, b, v, k in ((1.02, 1.34, .235, 0), (1.70, 1.96, .222, 0), (1.26, 1.52, .178, 0), (1.92, 2.26, .150, 1), (1.42, 1.86, .108, 1), (1.02, 1.30, .092, 1),
                       (1.98, 2.34, .060, 1), (1.34, 1.70, .044, 1), (.74, .98, .158, 0)):
        m = (a + b) / 2
        s.line((PALE, MID)[k], [(a, v), (a + .3 * (m - a), v + .006), (m, v - .002), (m + .6 * (b - m), v + .006), (b, v + .001)], .005 + .002 * k, .003, .2)
    # 近处沙洲与芦苇：全画只有这一角是浓的
    bank = _ridge(s, 0, .86, ((0, .150), (.16, .168), (.34, .128), (.55, .096), (.72, .064), (.86, .040)), .003, 12)
    s.band(MIST, bank, [.10, .11, .10, .09, .08, .07, .06, .05, .04, .03, .02, .014, .006])
    s.band(UMBER, bank, [.022, .022, .020, .018, .017, .015, .013, .012, .010, .009, .007, .005, .003])
    for u, ln, bow in ((.05, .30, .10), (.10, .38, .13), (.15, .26, .06), (.20, .34, .15), (.27, .22, .11), (.33, .27, .15)):
        v = .15 - .10 * max(0, u - .16)
        tip = (u + bow, v + ln)
        s.line(DARK, [(u, v), (u + bow * .22, v + ln * .5), tip], .006, .003)
        s.blade(LEAF, [tip, (tip[0] + .028, tip[1] + .002), (tip[0] + .055, tip[1] - .016), (tip[0] + .075, tip[1] - .044)], .015)      # 芦花，都朝一边倒
        for k, d in ((.30, 1), (.55, -1)):
            p = (u + bow * k * .6, v + ln * k)
            s.blade(MID if d < 0 else DEEP, [p, (p[0] + .035 * d, p[1] + .050), (p[0] + .085 * d, p[1] + .064), (p[0] + .125 * d, p[1] + .050)], .010)
    # 雁：一行九只，从右上斜着下来，最后两只已经收翅
    for i in range(9):
        k = i / 8
        u, v, d = 1.30 - .74 * k + r.normal(0, .008), .725 - .40 * k ** 1.35 + r.normal(0, .006), .030 + .022 * k
        if i < 7:
            lift = .55 if i % 2 else .20
            s.leaf(DARK, (u, v), (u + d * .92, v + d * lift), .0065 + .003 * k)
            s.leaf(DARK, (u, v), (u - d * .70, v + d * (lift + .25)), .0065 + .003 * k)
        else:                                                                # 翅膀贴着背，梢子搭过尾巴；脖子朝前伸
            s.leaf(DARK, (u - d * .22, v + d * .02), (u + d * .62, v + d * .20), .0085 + .003 * k)
            s.strip(INK, (u - d * .30, v - d * .13), (u - d * .56, v - d * .02), .0035)
        s.leaf(INK, (u - d * .34, v - d * .16), (u + d * .26, v + d * .06), .0075 + .003 * k)
    s.spot(SEAL, (2.335, .715), .026)

def _stone(s, u, v, d):
    """水边一块石头：阳面留白，阴面两笔，脚下一线水痕"""
    j = lambda k: s.r.uniform(-k, k)
    P = [(u - d * .5, v), (u - d * (.43 + j(.03)), v + d * (.20 + j(.04))), (u - d * (.18 + j(.05)), v + d * (.38 + j(.04))), (u + d * (.10 + j(.05)), v + d * (.33 + j(.04))),
         (u + d * (.34 + j(.03)), v + d * (.17 + j(.03))), (u + d * .5, v)]
    s.fill(PALE, P, [(a, v) for a, _ in P])
    s.fill(DEEP, P[2:], [(a, max(v, b - d * .14)) for a, b in P[2:]])
    s.line(DARK, P[:5], d * .035 + .002, d * .02 + .002)
    s.leaf(DARK, (P[2][0] + d * .05, P[2][1] - d * .03), (u - d * .03, v + d * .06), .006)
    s.leaf(MID, (P[1][0] + d * .09, P[1][1] - d * .02), (u - d * .26, v + d * .03), .005)
    s.leaf(PALE, (u - d * .8, v - .006), (u + d * .85, v - .006), .005)


def _pavilion(s, u, v, w):
    """草亭：四根细柱，一顶茅檐，里头没有人"""
    s.strip(DARK, (u - w * .42, v + w * .02), (u + w * .42, v + w * .02), .006)
    s.leaf(OCHRE, (u - w * .66, v + w * .50), (u + w * .66, v + w * .50), w * .62)
    s.quad(SILK, (u, v + w * .345), (w * 1.3, 0), (0, w * .30))
    for k in (-.36, -.2, .2, .36):
        s.strip(DARK, (u + k * w, v + w * .03), (u + k * w, v + w * .50), .006)
    s.strip(DARK, (u - w * .62, v + w * .50), (u + w * .62, v + w * .50), .009)
    for k in (-.4, -.18, .06, .28):                                          # 茅草的几笔
        s.leaf(UMBER, (u + k * w * .5, v + w * .74), (u + k * w * 1.2, v + w * .53), .006)
    s.strip(DARK, (u, v + w * .76), (u, v + w * .86), .010)


def _pine(s, trunk, tufts, t=.021):
    """松：一根曲干，几团平平伸出去的针叶。tufts 是 (在干上几成高, 朝哪边, 多长)"""
    r = s.r

    def at(k):
        q = k * (len(trunk) - 1)
        i = min(int(q), len(trunk) - 2)
        return tuple(a + (b - a) * (q - i) for a, b in zip(trunk[i], trunk[i + 1]))
    s.line(DARK, [at(k / 8) for k in range(9)], t, t * .35)
    for k, side, L in tufts:
        x, y = at(k)
        c, h = (x + side * L * .62, y + .012 + .012 * r.random()), .03 + L * .06
        s.line(DARK, [(x, y - .018), ((x + c[0]) / 2, y - .004), (c[0], c[1] - .004)], .006, .003)
        s.leaf(DEEP, (c[0] - L * .62, c[1]), (c[0] + L * .60, c[1] + .006), h)
        for q in range(4):
            b = c[0] + (q - 1.5) * L * .27 + r.normal(0, .004)
            s.leaf(INK, (b - L * .19, c[1] + .006 * (q % 2)), (b + L * .19, c[1] + .010), h * .42)
        s.leaf(DEEP, (x - side * L * .30, y + .012), (x + side * L * .10, y + .014), h * .55)


def seal(s, u, v, d=.034):
    """一方朱印，没有字"""
    s.spot(SEAL, (u, v), d)


def _turn(c, k, a, flip=1):
    """把一组以 (0,0) 为原点的点放大 k 倍、转 a 度、搬到 c；flip=-1 左右反过来"""
    co, si = math.cos(math.radians(a)), math.sin(math.radians(a))
    return lambda x, y: (c[0] + flip * k * (x * co - y * si), c[1] + k * (x * si + y * co))


def _petal(s, ink, c, a, ln, wd, wash=None):
    """一片花瓣：根窄头阔，瓣边微微起伏。左右两片斜方，瓣尖当中补一笔；wash 是瓣根往外晕开的一层深色"""
    P = _turn(c, 1, a)
    j = [s.r.uniform(-.05, .05) for _ in range(3)]
    for q, k in zip((-1, 1), j):
        m, e = P(ln * .52, wd * .5 * q), P(ln * (.96 + k), wd * .27 * q)
        s.quad(ink, ((c[0] + e[0]) / 2, (c[1] + e[1]) / 2), (m[0] - c[0], m[1] - c[1]), (e[0] - m[0], e[1] - m[1]))
    s.strip(ink, P(ln * .50, 0), P(ln * (1 + j[2]), 0), wd * .40)
    if wash:
        s.leaf(wash, P(ln * .02, 0), P(ln * .78, 0), wd * .46)


def _bloom(s, c, R, flat, rings):
    """一朵重瓣花。rings 自外而内：(几瓣, 离心多远, 多长, 多宽, 两种颜色, 瓣根晕的颜色, 从几度起)；每圈先画单数的，再画双数的"""
    r = s.r
    for n, d, ln, wd, inks, wash, a0 in rings:
        turn = [a0 + 360 * i / n + r.normal(0, 4) for i in range(n)]
        for i in [*range(0, n, 2), *range(1, n, 2)]:
            a = math.radians(turn[i])
            q = math.degrees(math.atan2(flat * math.sin(a), math.cos(a)))
            k = 1 - (1 - flat) * abs(math.sin(a))
            _petal(s, inks[i % 2], (c[0] + d * R * math.cos(a), c[1] + d * R * flat * math.sin(a)), q, ln * R * k, wd * R, wash)


def peony(s):
    """折枝牡丹：一枝从左下角斜上来，一朵盛开，一朵半开，一个蕾。「牡丹雖好，他春歸怎占的先」（驚夢）"""
    r, bark = s.r, "brown_terracotta"
    s.line(bark, [(.06, .14), (.15, .25), (.21, .37), (.30, .47), (.36, .60), (.42, .74)], .020, .010)
    s.line(bark, [(.21, .37), (.195, .52), (.135, .66), (.160, .80), (.19, .92)], .011, .006)
    s.line(bark, [(.36, .60), (.48, .655), (.585, .70), (.622, .83), (.60, .95)], .009, .005)
    s.leaf(OCHRE, (.045, .155), (.070, .118), .024)                          # 剪口

    def spray(c, a, k, inks, rib):                                           # 一片三出的叶
        for d, m, ink in ((-40, .74, inks[1]), (40, .74, inks[0]), (0, 1., inks[0])):
            P = _turn(c, k * m, a + d)
            s.leaf(ink, P(0, 0), P(1, 0), k * m * .40)
            for q in (-1, 1):
                s.leaf(ink, P(.22, 0), P(.76, .27 * q), k * m * .20)
            s.leaf(rib, P(.0, 0), P(.86, 0), .004)
    pale, dark, young = (LEAF, "tuff"), (MOSS, DEEP), (UMBER, LEAF)
    for c, a, k, inks in (((.41, .70), 212, .19, pale), ((.31, .50), 148, .16, pale), ((.50, .68), -40, .20, pale), ((.23, .40), -30, .18, pale), ((.163, .80), 196, .12, pale),
                          ((.37, .62), -64, .22, dark), ((.48, .66), 6, .20, dark), ((.29, .47), 187, .20, dark), ((.17, .56), 166, .14, dark),
                          ((.165, .82), 22, .13, dark), ((.13, .24), 116, .15, dark),
                          ((.615, .86), -14, .10, young), ((.187, .90), 160, .08, young)):
        spray(c, a, k, inks, SILK if inks is dark else MID)

    _bloom(s, (.45, .845), .190, .86, ((8, .14, .84, .78, (FLESH, SHELL), PINK, 12), (7, .10, .66, .62, (SHELL, FLESH), PINK, 30),
                                       (6, .04, .52, .50, (FLESH, PINK), ROUGE, 4), (5, 0, .34, .34, (PINK, ROUGE), LAKE, 40)))
    for i in range(6):
        a = 60 * i + r.normal(0, 6)
        s.spot(GOLD, (.45 + .026 * math.cos(math.radians(a)), .845 + .021 * math.sin(math.radians(a))), .010, a)
    c = (.195, .945)                                                         # 半开的一朵，侧着
    for a in (-160, -20, -120, -60):
        s.leaf(MOSS, c, (c[0] + .058 * math.cos(math.radians(a)), c[1] + .040 * math.sin(math.radians(a)) + .026), .020)
    for a, k, ink, wash in ((20, .96, FLESH, PINK), (160, .96, FLESH, PINK), (52, 1.08, SHELL, PINK), (128, 1.08, SHELL, PINK), (90, 1.14, FLESH, PINK),
                            (66, .82, PINK, ROUGE), (114, .82, PINK, ROUGE), (90, .72, ROUGE, LAKE)):
        _petal(s, ink, c, a, .108 * k, .086 * k, wash)
    s.disc(MOSS, (c[0], c[1] - .002), .026)
    c = (.596, .955)                                                         # 蕾
    for a, ink in ((108, FLESH), (72, FLESH), (90, PINK)):
        _petal(s, ink, c, a, .070, .042, ROUGE)
    for a in (58, 122, 90):
        s.leaf(MOSS, (c[0], c[1] - .012), (c[0] + .042 * math.cos(math.radians(a)), c[1] - .012 + .046 * math.sin(math.radians(a))), .017)
    seal(s, .66, .10, .030)


def _body(s, ink, P, top, low):
    """用上下两条轮廓线围成的一块，P 是把局部坐标搬到画上的函数"""
    s.fill(ink, [P(x, y) for x, y in top], [P(x, y) for x, y in low], 2)


def _curve(pts, n=2):
    """折线削角，削 n 遍就圆了"""
    for _ in range(n):
        pts = [pts[0], *(q for a, b in zip(pts, pts[1:]) for q in (tuple(u + (v - u) * .25 for u, v in zip(a, b)), tuple(u + (v - u) * .75 for u, v in zip(a, b)))), pts[-1]]
    return pts


def _waterfowl(s, c, k, flip, stand=False):
    """一只水鸟，头朝右；k 是从嘴尖到尾尖的长度，stand 是立在沙上的"""
    P = _turn(c, k, 0, flip)
    if stand:
        for x, y in ((.40, -.02), (.50, .02)):
            s.line(UMBER, [P(x, .06), P(x + .015, -.13 + y), P(x - .01, -.24 + y)], .020 * k)
            for d in (-.05, .02, .08):
                s.strip(UMBER, P(x - .01, -.24 + y), P(x + d, -.265 + y), .014 * k)
    X = (0, .10, .22, .36, .50, .62, .72, .79)
    T, B = (.31, .29, .31, .345, .35, .32, .27, .20), (.29, .18, .09, .03, .01, .03, .08, .15)
    _body(s, WHITE, P, list(zip(X, T)), list(zip(X, B)))
    _body(s, OCHRE, P, [(.56, .335), (.64, .32), (.72, .29), (.80, .22)], [(.56, .10), (.64, .08), (.72, .10), (.80, .17)])        # 胸
    s.line(OCHRE, [P(*q) for q in _curve([(.68, .22), (.745, .34), (.735, .47)], 1)], .110 * k, .085 * k, .3)
    s.strip(WHITE, P(.675, .385), P(.785, .405), .022 * k)                  # 白颈环
    s.disc(DARK, P(.745, .50), .125 * k)
    s.leaf(DARK, P(.76, .545), P(.52, .47), .055 * k)                       # 冠羽
    s.leaf(DARK, P(.74, .52), P(.55, .425), .040 * k)
    s.leaf(ROUGE, P(.775, .505), P(.945, .47), .045 * k)                    # 嘴
    s.leaf(WHITE, P(.73, .525), P(.80, .515), .022 * k)
    s.spot(INK, P(.775, .515), .018 * k)
    for a, b, t, ink in (((.64, .27), (-.06, .335), .17, DEEP), ((.60, .22), (.04, .22), .13, UMBER), ((.56, .19), (.12, .13), .085, DARK)):            # 翅与尾
        s.leaf(ink, P(*a), P(*b), t * k)
    for q in range(3):
        s.leaf(SILK, P(.56 - .09 * q, .245 + .01 * q), P(.30 - .09 * q, .262 + .012 * q), .014 * k)
    s.line(DARK, [P(x, y) for x, y in zip(X, T)][:5], .012 * k)
    if not stand:                                                            # 浮在水上：身下一层倒影，几道水纹
        for a, b, y in ((.02, .90, -.015), (-.12, .55, -.075), (.35, 1.05, -.10), (.10, .62, -.150)):
            s.leaf(PALE, P(a, y), P(b, y), .022 * k)


def _reed(s, foot, tip, bend, blades, plume):
    """一茎芦苇：秆微弯，几片长叶，顶上一穗"""
    (x0, y0), (x1, y1) = foot, tip
    at = lambda k: (x0 + (x1 - x0) * k + bend * math.sin(math.pi * k / 2) ** 2, y0 + (y1 - y0) * k)
    s.line(OLIVE if plume else LEAF, [at(k / 7) for k in range(8)], .007, .004)
    for k, side, L, drop in blades:
        (x, y), n = at(k), 5
        s.blade(MOSS if side > 0 else DEEP, [(x + side * L * i / n, y + L * (.62 * (i / n) - drop * (i / n) ** 2)) for i in range(n + 1)], .017)
    if plume:
        (x, y), d = at(1.), 1 if bend >= 0 else -1
        for i in range(9):
            a, L = (x + d * .010 * i, y + .012 * i - .0012 * i * i), .050 + .010 * (i % 3)
            s.leaf((UMBER, OCHRE, LAKE)[i % 3], a, (a[0] + d * L * (.4 + .08 * i), a[1] + L * (.75 - .13 * i)), .009)


def shoal(s):
    """沙洲双鸟：一只立在沙上回头，一只浮在水里，身后几茎芦苇。塾师正讲「關關雎鳩，在河之洲」（閨塾），画就配这一课"""
    r = s.r
    s.band(MIST, _ridge(s, 0, .60, ((0, 1.150), (.16, 1.178), (.34, 1.150), (.60, 1.120)), .003, 9), [.050, .055, .050, .045, .04, .03, .022, .014, .008, .002])          # 对岸
    for i in range(8):
        s.leaf(PALE, (.05 + .045 * i, 1.150), (.058 + .045 * i, 1.186 + .012 * r.random()), .006)
    for a, b, v in ((.16, .44, 1.075), (.44, .70, 1.045), (.06, .22, .985), (.50, .64, .955)):
        s.leaf(PALE, (a, v), (b, v), .005)
    n = 16                                                                   # 沙洲：自右下伸出一角
    top = _ridge(s, .20, .92, ((.20, .395), (.36, .440), (.52, .452), (.66, .500), (.80, .505), (.92, .545)), .003, n)
    s.band(MIST, top, [.006 + .19 * math.sin(math.pi / 2 * i / n) for i in range(n + 1)])
    s.band(PALE, top, [.004 + .065 * i / n for i in range(n + 1)])
    s.band(UMBER, top, [.003 + .012 * i / n for i in range(n + 1)])
    for a, b, v in ((.40, .74, .385), (.56, .90, .355), (.46, .66, .330), (.70, .92, .420)):
        s.leaf(PALE, (a, v), (b, v), .008)
    for i in range(9):                                                       # 沙上石子
        s.disc((MID, UMBER, DEEP)[i % 3], (.42 + .055 * i + r.normal(0, .01), .405 + .010 * i + r.normal(0, .012)), .012 + .008 * r.random(), .6)
    for f, t, b, bl, p in (((.80, .50), (.70, 1.24), -.06, ((.30, -1, .20, .9), (.46, 1, .13, .8), (.62, -1, .22, 1.0), (.80, 1, .12, .9)), 1),
                           ((.85, .51), (.86, 1.36), -.04, ((.26, 1, .06, .6), (.44, -1, .24, 1.0), (.70, -1, .18, .9)), 1),
                           ((.74, .50), (.55, 1.02), -.05, ((.34, -1, .17, 1.0), (.60, 1, .12, .9), (.82, -1, .14, 1.1)), 1),
                           ((.89, .53), (.885, 1.05), .01, ((.50, -1, .15, .8), (.80, -1, .13, 1.0)), 0)):
        _reed(s, f, t, b, bl, p)
    for x, h, q in ((.70, .12, -.05), (.72, .16, .02), (.78, .13, .05), (.60, .09, -.03), (.62, .11, .03), (.90, .14, -.05)):                                          # 根下杂草
        s.leaf(MOSS, (x, .485), (x + q, .485 + h), .010)
    _waterfowl(s, (.30, .505), .33, 1, True)
    _waterfowl(s, (.52, .165), .33, -1)
    for a, b, v in ((.58, .80, .235), (.66, .86, .130), (.08, .22, .290), (.30, .44, .085)):
        s.leaf(PALE, (a, v), (b, v), .005)
    seal(s, .83, .09, .032)


def _lotus(s, c, w, h, droop, ink, rib, tilt=0.):
    """侧面看的一张荷叶：上缘一道缓弧，下缘起伏翻卷，叶脉从叶心散开。droop 越大越残"""
    n, P = 14, _turn(c, 1, tilt)
    x = [w * (i / n - .5) for i in range(n + 1)]
    arch = [math.sin(math.pi * i / n) for i in range(n + 1)]
    top = [(x[i], h * (.40 * arch[i] ** .6 + .05 * math.sin(i * 1.9) * (0 < i < n))) for i in range(n + 1)]
    low = [(x[i], top[i][1] - h * (.02 + arch[i] ** .42 * (.62 + droop * abs(2 * i / n - 1) + .13 * math.sin(i * 2.4)))) for i in range(n + 1)]
    s.fill(ink, [P(*q) for q in top], [P(*q) for q in low], 2)
    for i in range(2, n - 2, 3):                                             # 翻过来的叶边，颜色浅
        a, b = low[i], low[i + 2]
        s.leaf(LEAF if ink != LEAF else MID, P(a[0], a[1] + h * .04), P(b[0], b[1] + h * .04), h * .15)
    for i in range(1, n):
        q = low[i] if i % 2 else top[i]
        s.leaf(rib, P(0, h * .14), P(q[0] * .93, h * .14 + (q[1] - h * .14) * .90), .006)
    s.disc(rib, P(0, h * .14), .022, .6)


def _stem(s, ink, a, b, bend, t=.008):
    s.line(ink, [(a[0] + (b[0] - a[0]) * k / 6 + bend * math.sin(math.pi * k / 6), a[1] + (b[1] - a[1]) * k / 6) for k in range(7)], t, t * .75)


def egret(s):
    """荷下水禽：一只白鹭缩着一只脚，立在大荷叶底下；一茎莲蓬，一枝红蕾，半张残叶。对着池馆外头的金鱼池"""
    _stem(s, MOSS, (.36, .10), (.40, 1.02), .05, .011)
    _stem(s, DEEP, (.62, .12), (.655, 1.17), -.03)
    _stem(s, MOSS, (.24, .11), (.165, 1.13), -.02)
    _stem(s, UMBER, (.70, .13), (.70, .68), .05)
    _lotus(s, (.70, .685), .24, .20, 1.5, UMBER, DARK, -10)                 # 残叶耷下来
    _lotus(s, (.40, 1.02), .62, .30, .5, MOSS, DEEP, 5)
    _lotus(s, (.18, .74), .30, .15, .5, "tuff", DEEP, -8)
    s.fill(LEAF, [(.612, 1.222), (.632, 1.236), (.660, 1.240), (.688, 1.232), (.704, 1.214)], [(.612, 1.215), (.632, 1.185), (.660, 1.165), (.688, 1.180), (.704, 1.208)])      # 莲蓬
    s.leaf(MOSS, (.606, 1.222), (.710, 1.222), .030)
    for q in (.632, .655, .680):
        s.disc(DARK, (q, 1.226), .010, .7)
    for a, k, ink in ((66, .92, PINK), (114, .92, PINK), (90, 1.12, FLESH), (78, .70, ROUGE)):                                             # 红蕾
        _petal(s, ink, (.163, 1.125), a, .105 * k, .055 * k)
    c = (.405, .345)                                                         # 鹭：一身白，用淡墨勾边
    P = _turn(c, 1, 0)
    for a, b in (((.055, .055), (.050, -.225)),):
        s.line(DARK, [P(*a), P(.060, -.09), P(*b)], .009)
        for d in (-.035, .0, .038):
            s.strip(DARK, P(*b), P(b[0] + d, b[1] - .012), .006)
    s.line(DARK, [P(.020, .050), P(-.015, -.035), P(.045, -.060)], .008)
    X = (-.165, -.12, -.06, .0, .06, .11, .145)
    T, B = (-.005, .065, .125, .170, .200, .205, .175), (-.020, -.005, .015, .030, .045, .075, .135)
    s.line(MID, [P(x, y + .004) for x, y in zip(X, T)], .010)
    s.line(MID, [P(x, y - .003) for x, y in zip(X, B)], .009)
    _body(s, WHITE, P, list(zip(X, T)), list(zip(X, B)))
    neck = _curve([(.105, .160), (.158, .205), (.150, .262), (.108, .305), (.094, .352), (.108, .392), (.138, .406)], 2)
    s.line(MID, [P(*q) for q in neck], .046, .036, .3)
    s.line(WHITE, [P(*q) for q in neck], .038, .028, .3)
    s.disc(MID, P(.140, .408), .056)
    s.disc(WHITE, P(.140, .408), .047)
    s.leaf(DARK, P(.150, .408), P(.275, .388), .017)
    s.leaf(OCHRE, P(.148, .412), P(.180, .408), .012)
    s.spot(INK, P(.150, .416), .008)
    for a, b in (((.130, .420), (.035, .385)), ((.128, .414), (.045, .360))):                                                              # 脑后两根长翎
        s.leaf(WHITE, P(*a), P(*b), .010)
    for a, b, t in (((.075, .165), (-.150, .010), .045), ((.055, .130), (-.115, .000), .032), ((.045, .100), (-.075, -.004), .022)):
        s.leaf(PALE, P(*a), P(*b), t)
        s.leaf(WHITE, P(a[0], a[1] + .008), P(b[0] + .01, b[1] + .010), t * .7)
    for x, y in ((.115, .135), (.128, .120), (.100, .115)):                 # 胸前蓑羽
        s.leaf(WHITE, P(x, y), P(x + .012, y - .075), .010)
    for a, b, v, t in ((.30, .62, .105, .008), (.10, .34, .080, .006), (.52, .78, .070, .006), (.20, .30, .135, .005), (.60, .74, .140, .005), (.36, .52, .048, .005)):
        s.leaf(PALE, (a, v), (b, v), t)
    for x, h, q in ((.08, .20, -.03), (.10, .27, .02), (.77, .22, .02), (.75, .16, -.03)):
        s.leaf(DEEP, (x, .09), (x + q, .09 + h), .009)
    seal(s, .075, 1.33, .030)


def _lake_stone(s, c, k, tones=(PALE, DEEP, DARK), hole=SILK):
    """一块湖石：瘦而高，头大脚小，往右探出去，几个窟窿大小不一；左受光右背光"""
    P = _turn(c, k, 0)
    X = (-.36, -.28, -.18, -.06, .06, .16, .26, .36, .44)
    T = (.72, 1.00, 1.24, 1.38, 1.28, 1.04, .97, .88, .68)
    B = (.52, .30, .03, 0, 0, .01, .34, .46, .54)
    top, low = list(zip(X, T)), list(zip(X, B))
    _body(s, tones[0], P, top, low)
    _body(s, tones[1], P, [(-.02, 1.34), (.06, 1.27), (.16, 1.03), (.26, .96), (.36, .87), (.44, .67)], [(-.02, 1.20), (.06, .84), (.16, .62), (.26, .52), (.36, .50), (.44, .55)])
    _body(s, tones[1], P, [(-.04, .14), (.06, .34), (.16, .46), (.26, .50)], [(-.04, 0), (.06, 0), (.16, .02), (.26, .35)])
    for x, y, d, q, a in ((-.10, .93, .19, 1.45, 24), (.15, .73, .12, .9, 10), (-.20, .52, .085, 1.6, -18), (.02, .30, .13, .75, 24), (.03, 1.17, .06, 1.2, 0), (.33, .69, .06, 1.1, 0)):
        s.disc(tones[2], P(x + .013, y + .013), d * k * 1.18, q, a)
        s.disc(hole, P(x, y), d * k * .90, q, a)
    s.line(tones[2], [P(*q) for q in top], .022 * k + .002)
    s.line(tones[2], [P(*q) for q in low[:4]], .020 * k + .002)
    s.line(tones[2], [P(*q) for q in low[5:]], .030 * k + .002)
    for a, b in (((-.27, .92), (-.29, .62)), ((-.16, 1.16), (-.19, 1.02)), ((-.02, 1.30), (.02, 1.02)), ((-.13, .74), (-.10, .46)), ((-.22, .40), (-.13, .12)), ((.06, .60), (.02, .42)),
                 ((.20, .94), (.23, .60)), ((.10, .28), (.11, .06)), ((-.08, .20), (-.05, .04)), ((.38, .80), (.36, .56)), ((.09, 1.02), (.06, .84))):
        s.leaf(tones[2], P(*a), P(*b), .022 * k)


def _plantain_leaf(s, a, b, sag, t, ink, rib, tears=5):
    """一张芭蕉叶：从 a 弯到 b，当中一根白筋，叶边撕开几道口"""
    n = 9
    at = lambda k: (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k + sag * math.sin(math.pi * k))
    pts = [at(i / n) for i in range(n + 1)]
    s.blade(ink, pts, t)
    for i in range(tears):
        k, q = .16 + .70 * i / max(1, tears - 1), 1 if i % 2 else -1
        (x, y), (x2, y2) = at(k), at(min(1, k + .02))
        m = math.hypot(x2 - x, y2 - y)
        ux, uy = (x2 - x) / m, (y2 - y) / m
        w = t * .56 * max(.3, math.sin(math.pi * k) ** .8)
        s.leaf(SILK, (x + ux * .035 - uy * q * w * 1.12, y + uy * .035 + ux * q * w * 1.12), (x - uy * q * w * .25, y + ux * q * w * .25), .013)
        s.leaf(rib[1], (x, y), (x + ux * .05 + uy * q * w * .92, y + uy * .05 - ux * q * w * .92), .005)
    s.line(rib[0], pts, .010, .004)


def plantain(s):
    """蕉石：一块湖石，石后一株芭蕉，四五张大叶。窗外就种着芭蕉，画的是窗外这一株"""
    r = s.r
    s.leaf(PALE, (.02, .185), (.74, .175), .016)
    for i, x in enumerate((.420, .440, .462)):                               # 假茎
        s.line((LEAF, UMBER, LEAF)[i], [(x, .20), (x + .004, .52), (.442, .80)], .026, .014)
    _plantain_leaf(s, (.442, .78), (.690, .52), .15, .125, "tuff", (SILK, DEEP), 4)
    _plantain_leaf(s, (.440, .80), (.095, .62), .17, .130, "tuff", (SILK, DEEP), 4)
    _plantain_leaf(s, (.442, .79), (.150, 1.24), .05, .150, MOSS, (SILK, DEEP), 6)
    _plantain_leaf(s, (.444, .79), (.665, 1.10), .10, .140, MOSS, (SILK, DEEP), 5)
    _plantain_leaf(s, (.442, .80), (.430, 1.30), .0, .060, OLIVE, (SILK, MOSS), 0)                                                     # 当中一卷新叶
    _lake_stone(s, (.270, .150), .43)
    for x, h, q in ((.56, .15, .06), (.565, .19, .02), (.57, .14, -.03), (.60, .11, .05), (.075, .10, -.03), (.09, .13, .02)):          # 石脚书带草
        s.blade(MOSS, [(x + q * k * k, .165 + h * (1.6 * k - .75 * k * k)) for k in (0, .33, .66, 1.)], .011)
    for x, y in ((.150, .560), (.196, .668), (.262, .745), (.345, .575), (.172, .265)):
        for j in range(3):
            s.spot(MOSS, (x + r.normal(0, .012), y + r.normal(0, .010)), .013, 90 * r.random())
    seal(s, .69, .10, .030)


def _bamboo_leaf(s, ink, a, deg, L, t=.030):
    P = _turn(a, L, deg)
    s.leaf(ink, P(0, 0), P(1, 0), t)


def _veins(s):
    """大理石自己带的纹：右边三重云山，山头一线深，往下一层比一层淡，山脚是平的，化成一缕一缕横着的雾。「天成山水雲煙」的最贵（《長物志》）；走远了竹叶看不清，还看得出是一面石屏"""
    r = s.r
    for peaks, inks in ((((.84, .82), (1.02, .90), (1.20, .84), (1.40, 1.02), (1.55, .95), (1.75, 1.10), (1.93, 1.00), (2.20, 1.05)), ((BLUE, .13),)),
                        (((1.08, .50), (1.29, .62), (1.46, .57), (1.67, .77), (1.85, .68), (2.03, .80), (2.20, .75)), ((BLUE, .17), (PALE, .060))),
                        (((1.46, .19), (1.70, .32), (1.86, .29), (2.06, .46), (2.20, .42)), ((BLUE, .17), (PALE, .110), (MID, .045)))):
        m = _ridge(s, peaks[0][0], peaks[-1][0], peaks, .008, 30)
        body, mean, n = inks[0], sum(v for _, v in m) / len(m), len(m)
        for ink, deep in inks:                                               # 墨越淡的一层越往平里收，山头那一端慢慢起来
            k, q = r.uniform(0, 6.28, 2)
            low = [(deep + min(.62, 4 * deep) * (v - mean)) * (1 + .16 * math.sin(13 * u + k) + .12 * math.sin(31 * u + q)) for u, v in m]
            s.band(ink, m, [max(.004, d * min(1, 7 * (i + .3) / n)) for i, d in enumerate(low)])
            if ink == body[0]:
                foot = [v - d for (_, v), d in zip(m, low)]
        for i in range(52):                                                  # 雾：前几缕是石头的底色，咬进山脚；后几缕是山的颜色，飘出去，越往下越短、越细、越稀
            j, t, cut = int(r.integers(3, n - 1)), r.random() ** 1.5, i < 14
            ln = r.uniform(.14, .40) * (1 - .55 * t)
            x, y = min(m[j][0], s.w - ln / 2 - .01), foot[j] + (.55 * t * body[1] if cut else .012 - 1.05 * t * body[1])
            ink = MARBLE if cut else body[0] if t > .3 or len(inks) == 1 else PALE
            if y > .03 and x - ln / 2 > peaks[0][0] - .1:
                s.leaf(ink, (x - ln / 2, y - r.normal(0, .005)), (x + ln / 2, y + r.normal(0, .005)), r.uniform(.010, .024) * (1 - .6 * t))


def bamboo(s):
    """竹石：石屏上刻的，填墨，没有颜色。三竿竹子从石后斜出来，叶子朝下垂。翠轩外头就是竹林"""
    r, H = s.r, s.h
    _veins(s)
    for x0, x1, t, ink in ((.64, .86, .034, DARK), (.76, 1.16, .026, DEEP), (.55, .47, .022, MID)):
        n, at = 7, lambda k, x0=x0, x1=x1: (x0 + (x1 - x0) * k ** 1.25, .10 + (H - .12) * k)
        for i in range(n):                                                   # 一节一节，节间断开
            a, b = at(i / n + .012), at((i + 1) / n - .012)
            s.strip(ink, a, b, t * (1 - .06 * i))
            s.strip(ink, (b[0] - t * .62, b[1] + .006), (b[0] + t * .62, b[1] + .006), .006)
        for k, side, L in ((.36, 1, .30), (.50, -1, .26), (.64, 1, .34), (.76, -1, .24), (.88, 1, .26)):
            if ink == MID and k < .5:
                continue
            x, y = at(k)
            tip = (x + side * L * .82, y + L * .34)
            s.line(ink, [(x, y), (x + side * L * .4, y + L * .24), tip], .007, .004)
            for c in ((x + side * L * .42, y + L * .24), tip):
                base = -58 if side > 0 else -122
                for d, m in ((-34, .84), (0, 1.), (30, .80)) + (((62, .55),) if c is tip else ()):
                    _bamboo_leaf(s, INK if ink == DARK else ink, c, base + d + r.normal(0, 6), .19 * m * r.uniform(.85, 1.1), .030)
    _lake_stone(s, (.36, .06), .52, (PALE, MID, DARK), MARBLE)
    for x, h, q in ((.10, .12, -.05), (.12, .17, .03), (.74, .13, .07), (.77, .18, .04), (.80, .12, .10), (1.36, .10, -.05), (1.38, .15, .02), (1.41, .11, .07)):
        s.blade(DARK, [(x + q * k * k, .07 + h * (1.6 * k - .75 * k * k)) for k in (0, .33, .66, 1.)], .011)
    s.leaf(MID, (.02, .066), (1.62, .060), .010)


def _bloom5(s, c, d, inks, heart=GOLD, turn=0.):
    """一朵五瓣小花"""
    for i in range(5):
        a = turn + 72 * i
        s.disc(inks[i % len(inks)], (c[0] + d * .33 * math.cos(math.radians(a)), c[1] + d * .33 * math.sin(math.radians(a))), d * .46)
    s.spot(heart, c, d * .18, turn)


def _two(s, ink, a, deg, L, t=.42):
    """一片阔叶，当中留一道筋"""
    P = _turn(a, L, deg)
    s.leaf(ink, P(0, 0), P(1, 0), L * t)
    s.leaf(SILK if ink != LEAF else MID, P(.02, 0), P(.86, 0), .0035)


def begonia(s):
    """春：垂丝海棠一枝，自上角斜下来，花都垂着"""
    w, h, r = s.w, s.h, s.r
    A = _curve([(w * 1.0, h * .93), (w * .72, h * .81), (w * .46, h * .76), (w * .20, h * .63)], 2)
    B = _curve([(w * .60, h * .79), (w * .54, h * .66), (w * .60, h * .52)], 2)
    s.line("brown_terracotta", A, .013, .006)
    s.line("brown_terracotta", B, .008, .005)
    at = lambda L, k: L[min(len(L) - 1, round(k * (len(L) - 1)))]
    for L, k, a in ((A, .15, 70), (A, .42, 105), (A, .70, 140), (A, 1., 205), (B, .55, -10), (B, .9, 200), (A, .55, 60)):
        _two(s, MOSS if a % 20 else LEAF, at(L, k), a, .078)
    for i, (L, k, dx, dy) in enumerate(((A, .28, .012, .075), (A, .50, -.018, .090), (A, .66, .010, .070), (A, .82, -.012, .085), (A, 1., -.004, .062),
                                        (B, .45, -.034, .070), (B, .72, .026, .066), (B, 1., -.008, .074))):
        x, y = at(L, k)
        c = (x + dx, y - dy)
        s.line("green_terracotta", [(x, y), (x + dx * .7, y - dy * .5), c], .0035)
        _bloom5(s, c, .050 * r.uniform(.85, 1.1), (PINK, FLESH), turn=30 * i)
    seal(s, w * .86, h * .08, .020)


def lotus(s):
    """夏：一叶一花"""
    w, h = s.w, s.h
    _stem(s, MOSS, (w * .46, h * .04), (w * .42, h * .50), .02, .009)
    _stem(s, MOSS, (w * .56, h * .04), (w * .66, h * .74), -.02, .008)
    _lotus(s, (w * .42, h * .50), w * .86, .17, .5, MOSS, DEEP, -5)
    c = (w * .66, h * .74)
    for a, k, ink in ((18, .8, FLESH), (162, .8, FLESH), (46, .95, SHELL), (134, .95, SHELL), (72, 1.05, FLESH), (108, 1.05, FLESH), (90, 1.05, SHELL)):
        _petal(s, ink, c, a, .098 * k, .046 * k, PINK)
    s.leaf(PALE, (w * .10, h * .05), (w * .90, h * .05), .006)
    s.leaf(PALE, (w * .28, h * .025), (w * .70, h * .025), .005)
    seal(s, w * .13, h * .92, .020)


def aster(s):
    """秋：两茎菊，一只蝶"""
    w, h, r = s.w, s.h, s.r
    _stem(s, MOSS, (w * .52, h * .03), (w * .40, h * .62), .03, .008)
    _stem(s, MOSS, (w * .56, h * .03), (w * .70, h * .44), -.01, .007)
    for u, v, a in ((.52, .16, 20), (.50, .22, 160), (.53, .30, 30), (.47, .38, 175), (.47, .46, 15), (.61, .20, -10), (.65, .32, 10), (.43, .54, 160)):
        for d in (-24, 0, 24):
            s.leaf(MOSS if d else LEAF, (w * u, h * v), _turn((w * u, h * v), .072, a + d)(1, 0), .018)
    for (u, v), R, inks in (((.40, .66), .064, ("yellow_terracotta", OCHRE)), ((.70, .47), .050, (WHITE, SHELL))):
        for n, k in ((14, 1.), (9, .62)):
            for i in range(n):
                a = 360 * i / n + r.normal(0, 4) + 10 * k
                s.leaf(inks[i % 2], (w * u, h * v), _turn((w * u, h * v), R * k, a)(1, 0), .013)
        s.disc(OCHRE, (w * u, h * v), .018)
    x, y = w * .76, h * .80
    for q, ink in ((1, WHITE), (-1, SHELL)):
        s.leaf(ink, (x, y), (x + q * .040, y + .034), .026)
        s.leaf(ink, (x, y), (x + q * .026, y - .018), .018)
    s.strip(DARK, (x, y - .014), (x, y + .016), .0045)
    seal(s, w * .14, h * .08, .020)


def bamboo_bird(s):
    """冬：雪竹一竿，歇着一只小雀"""
    w, h, r = s.w, s.h, s.r
    for i in range(6):
        a, b = (w * (.30 + .02 * i), h * (.02 + .16 * i)), (w * (.315 + .02 * i), h * (.165 + .16 * i))
        s.strip(DEEP, a, b, .018 - .001 * i)
        s.strip(DARK, (b[0] - .012, b[1] + .004), (b[0] + .012, b[1] + .004), .004)
    s.line(DEEP, [(w * .37, h * .50), (w * .60, h * .56), (w * .88, h * .55)], .006, .004)
    for (u, v), base in (((.88, .55), -50), ((.62, .56), -80), ((.38, .82), -30), ((.36, .66), 205), ((.42, .90), -20)):
        for d in (-34, 0, 30):
            _bamboo_leaf(s, DARK if d else DEEP, (w * u, h * v), base + d + r.normal(0, 5), .115, .019)
    P = _turn((w * .62, h * .575), .115, 0)                                  # 雀
    _body(s, OCHRE, P, [(0, .10), (.22, .34), (.5, .46), (.74, .44)], [(0, .06), (.22, .06), (.5, .04), (.74, .20)])
    s.leaf(UMBER, P(.60, .36), P(-.16, .10), .030)
    s.leaf(DARK, P(.30, .20), P(-.46, .02), .012)
    s.disc(UMBER, P(.74, .50), .034)
    s.leaf(DARK, P(.84, .50), P(1.02, .46), .009)
    s.spot(INK, P(.79, .53), .005)
    for u in (.40, .50):
        s.strip(DARK, P(u, .06), P(u, -.08), .003)
    seal(s, w * .84, h * .07, .020)


# ─────────────────────────── 裱与挂 ───────────────────────────

class Board:
    """一块板面：竖着的墙、歪了的轴、斜靠的屏都是它。o 是板面原点，u 向右、v 向上、n 朝看的人，都是世界坐标"""

    def __init__(self, fr, o, tilt=0., lean=0., face=1, anchor=None):
        """o 用局部坐标，朝局部的 +z（face=-1 朝 -z）。tilt 是在板面里歪几度，lean 是往后仰几度；anchor 也用局部坐标，要落在有光的空气格里"""
        W = lambda *p: np.array(fr.pt(*p), float)
        z0 = W(0, 0, 0)
        n, v = (W(0, 0, 1) - z0) * face, np.array((0., 1., 0.))
        u, a, b = np.cross(v, n), math.radians(tilt), math.radians(lean)
        v, n = v * math.cos(b) - n * math.sin(b), n * math.cos(b) + v * math.sin(b)
        self.u, self.v, self.n = u * math.cos(a) + v * math.sin(a), v * math.cos(a) - u * math.sin(a), n
        self.w, self.o = fr.w, W(*o)
        self.at = W(*anchor) if anchor is not None else self.o + n * .5

    @classmethod
    def of(cls, s, v, t, face=1):
        """立在家具座 s 上的板面：离地 v，往前 t；face=-1 是背面"""
        b = cls.__new__(cls)
        b.w, b.o, b.at, b.v, b.n = s.w, s.pt(0, v, t), s.at, s.M[:, 1], s.M[:, 2] * face
        b.u = np.cross(b.v, b.n)
        return b

    def pt(self, x, y, d=0.):
        return self.o + self.u * x + self.v * y + self.n * d

    def slab(self, state, c, size, d0, d1, turn=0.):
        """一片：中心 c、宽高 size，从离板面 d0 厚到 d1，在板面里转 turn 度"""
        a = math.radians(turn)
        e, f = self.u * math.cos(a) + self.v * math.sin(a), self.v * math.cos(a) - self.u * math.sin(a)
        F.place(self.w, state, self.pt(*c, (d0 + d1) / 2), np.stack([e, f, self.n], 1), (*size, d1 - d0), self.at)

    def paint(self, sheet, c, d, k=1.):
        """把画心铺上去：c 是画心正中，d 是绢面离板面多远"""
        sheet.lay(self.w, self.pt(c[0] - sheet.w * k / 2, c[1] - sheet.h * k / 2, d), self.u, self.v, self.at, k=k)


def sheet_of(paint, w=None, h=None):
    """按题目画一张；不给尺寸就用它自己的"""
    w0, h0 = SIZE[paint]
    s = Sheet(w or w0, h or h0, paint)
    globals()[paint](s)
    return s


def _stain(w, h):
    """受潮的旧绢：水从地头一角洇上来，边是一瓣一瓣的，停在哪里就在哪里积一道茶色，往里渐渐化开；退下去，下一回又一道。天头再漏下来一小片，散着几点霉"""
    t, tea, rim = Sheet(w, h, "水渍"), "stripped_oak_wood[axis=x]", "stripped_jungle_wood[axis=x]"
    r = t.r
    for sign, base, rise, n, deep in ((1, .10, .40, 13, .042), (1, .02, .22, 11, .028), (-1, .015, .14, 11, .026)):      # 朝上洇的两回，从天头往下漏的一回
        lobes = []
        for i in range(n):
            q, R = (i + r.uniform(0, 1)) / n, w * r.uniform(.045, .13)
            lobes.append((q * w, base * h + rise * h * (q if sign > 0 else 1 - q) ** 1.9 - R, R))
        U = np.linspace(0, w, 49)
        V = np.max([np.where(np.abs(U - c) < R, y + np.sqrt(np.maximum(R * R - (U - c) ** 2, 0)), -1) for c, y, R in lobes], 0)
        U, V = U[V > .004], V[V > .004] + r.normal(0, .003, int((V > .004).sum()))
        D = np.minimum(V, deep * h * (.55 + .45 * np.sin(U * 9 + r.uniform(0, 6)) ** 2))
        top, low = [(u, v if sign > 0 else h - v + d) for u, v, d in zip(U, V, D)], [(u, v - d if sign > 0 else h - v) for u, v, d in zip(U, V, D)]
        t.fill(tea, top, low)
        t.line(rim, top if sign > 0 else low, .006, .005)
        for _ in range(40):                                                  # 往里化开的几缕
            j, ln = int(r.integers(2, len(U) - 2)), r.uniform(.04, .12)
            y = V[j] - D[j] - r.uniform(-.3, 1.6) * deep * h
            if y > .01:
                y = y if sign > 0 else h - y
                t.leaf(tea, (max(U[j] - ln / 2, .004), y), (min(U[j] + ln / 2, w - .004), y + r.normal(0, .006)), r.uniform(.006, .014))
    for x, y in ((.24, .66), (.80, .80)):                                    # 霉点
        for _ in range(9):
            t.spot(rim, (min(max(w * x + r.normal(0, .07), .02), w - .02), h * y + r.normal(0, .09)), r.uniform(.004, .010), r.uniform(0, 90))
    return t


def scroll(fr, x, y, z, w=.95, h=1.95, paint="plantain", tilt=0., silk=SILK, cloth="cyan_terracotta", old=False):
    """挂轴：(x, y) 是地杆正中，z 是墙面，朝局部 +z。w、h 连裱在内；画心照自己的比例放进去，天头比地头长。

    裱法照《長物志》裱褫：上下天地皂绫，画心四边白绫玉池，贴画绢一道金黄细条，天头垂两条白绫带，轴身杉木、轴头牙角。
    tilt 是绳子滑了、歪了几度；old 是受潮的旧画，绢上有水渍和霉点
    """
    s = sheet_of(paint)
    k = min((w - .13) / s.w, (h - .34) / s.h)
    pw, ph = s.w * k, s.h * k
    gap = h - ph
    foot = gap * .40                                                         # 地头四成，天头六成
    b = Board(fr, (x, y + h, z), tilt, anchor=(x, y + h * .5, z + .45))
    m = foot + ph / 2 - h                                                    # 画心正中离天杆多远
    b.slab(cloth, (0, -h / 2), (w, h), .010, .018)
    b.slab("white_concrete", (0, m), (w, ph + .15), .018, .0205)    # 玉池
    b.slab(GOLD, (0, m), (pw + .022, ph + .022), .0205, .0225)
    b.slab(silk, (0, m), (pw, ph), .0225, .0250)
    if old:
        b.paint(_stain(s.w, s.h), (0, m), .0246, k)
    b.paint(s, (0, m), .0300 if old else .0250, k)                           # 水渍厚几层，画垫得比它高，笔墨不被它盖住
    top = -(gap - foot - .075)
    for q in (-1, 1):                                                        # 两条垂带
        b.slab("white_concrete", (q * w * .18, top / 2 - .01), (.030, -top - .02), .018, .0215)
    b.slab(WOOD, (0, 0), (w + .012, .030), .004, .036)
    b.slab(WOOD, (0, -h), (w + .015, .048), .002, .050)
    for q in (-1, 1):
        b.slab("bone_block[axis=x]", (q * (w / 2 + .030), -h), (.050, .058), -.002, .056)
        b.slab("brown_terracotta", (q * w * .20, .055), (w * .42, .007), .014, .021, turn=-q * math.degrees(math.atan2(.095, w * .40)))      # 挂绳
    b.slab("polished_blackstone", (0, .108), (.022, .022), -.004, .040, 45)
