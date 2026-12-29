"""家具与案头小件：一件一个函数，放在一个「座」（Spot）上，立着、歪着、倒着都行。

尺寸照《長物志》卷六、卷七：天然几「長不可過八尺，厚不可過五寸」，板足、略雕云头；书桌「中心取闊大……足稍矮而細」；椅「宜矮不宜高，宜闊不宜狹」；
榻坐高一尺二寸、屏高一尺三寸；书架十二格，最下一格空着；琴台高二尺八寸；坐墩高一尺二寸。明尺按 .32 米算。
画法：腿上粗下细，腿间有牙子；一根弯的料拆成几截直的。木料一律用顺纹的去皮木 [axis=x]，长边就是木纹。
家具没有碰撞，要挡人的地方由调用的人用 block() 放看不见的屏障。
"""

import copy
import math

import numpy as np

from core.rand import pick
from core.rand import rng as rand
from kit import afar
from kit import fine as F
from kit import painting as D

DARK, WARM, LACQUER = "stripped_dark_oak_wood[axis=x]", "stripped_spruce_wood[axis=x]", "black_terracotta"                   # 铁梨紫檀、榉木、退光黑漆
FACE = {"south": 0, "east": 90, "north": 180, "west": -90}
BRONZE, BRASS, PEWTER = "gray_terracotta", "yellow_terracotta", "light_gray_concrete"                                      # 旧铜、黄铜、锡
CELADON, PAPER, CLOTH = "weathered_copper", "bone_block[axis=x]", "clay"                                                    # 青瓷、纸、月白绫


class Spot:
    """家具站的地方。(x, y, z) 是脚下中心（局部连续坐标），face 是它朝哪边：0 朝局部 +z，90 朝 +x。

    自己的坐标：u 向右、v 向上、t 朝前。pitch 往前后倒，roll 往左右歪。anchor 是取光的那一点，要落在空气格里，缺省在脚上 1.35 米
    """

    def __init__(self, fr, x, y, z, face=0., pitch=0., roll=0., anchor=None):
        o = np.array(fr.pt(0, 0, 0), float)
        B = np.stack([np.array(fr.pt(*e), float) - o for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], 1)
        self.fr, self.w, self.foot = fr, fr.w, (x, y, z)
        self.M = B @ F._rot(FACE.get(face, face), pitch, roll)
        self.o = np.array(fr.pt(x, y, z), float)
        self.at = np.array(fr.pt(*(anchor or (x, y + 1.35, z))), float)

    def pt(self, u, v, t):
        return self.o + self.M @ np.array((u, v, t), float)

    def on(self, u, v, t, turn=0., pitch=0., roll=0.):
        """在自己身上某一点再放一件小东西"""
        s = copy.copy(self)
        s.o, s.M = self.pt(u, v, t), self.M @ F._rot(turn, pitch, roll)
        return s

    def box(self, state, c, size, turn=0., pitch=0., roll=0.):
        F.place(self.w, state, self.pt(*c), self.M @ F._rot(turn, pitch, roll), size, self.at)

    def bar(self, state, a, b, tall, deep=None, ext=0., up=(0, 1, 0)):
        """从 a 到 b 的一根方料；tall 是沿 up 的厚，deep 是另一边的厚"""
        F.bar(self.w, self.pt(*a), self.pt(*b), tall, tall if deep is None else deep, state, up=self.M @ np.array(up, float), anchor=self.at, ext=ext)

    def bend(self, state, pts, t0, t1=None, flat=1., ext=.35, up=(0, 1, 0)):
        """一根弯料：顺着 pts 一截一截接，粗细从 t0 到 t1；flat 是厚与宽之比"""
        n = len(pts) - 1
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            k = t0 + ((t0 if t1 is None else t1) - t0) * (i + .5) / n
            self.bar(state, a, b, k * flat, k, k * ext, up)

    def round(self, state, c, w, h, n=4, turn=0.):
        """圆的件：n 片方料叠成 2n 角的柱，w 是对边距，c 是中心"""
        for i, q, t in F.slices(w, n):
            self.box(state, (c[0], c[1] + .0006 * i, c[2]), (w, h, t), turn + q)

    def rim(self, state, c, w, d, t, h):
        """一圈边框：外围 w × d，料宽 t，高 h；长边通长，短边嵌在里头"""
        for q in (-1, 1):
            self.box(state, (c[0], c[1], c[2] + q * (d - t) / 2), (w, h, t))
            self.box(state, (c[0] + q * (w - t) / 2, c[1], c[2]), (t, h - .002, d - 2 * t))

    def rim_up(self, state, c, w, h, t, d):
        """竖着的一圈框：外围 w × h，料宽 t，厚 d"""
        for q in (-1, 1):
            self.box(state, (c[0], c[1] + q * (h - t) / 2, c[2]), (w, t, d))
            self.box(state, (c[0] + q * (w - t) / 2, c[1], c[2]), (t, h - 2 * t, d - .002))

    def block(self, *cells, tall=1):
        """挡人：在这些格子（局部整数坐标 x、z）放看不见的屏障，从脚下那一格起"""
        for x, z in cells:
            for k in range(tall):
                self.fr.set(x, int(round(self.foot[1])) + k, z, "barrier")


# ─────────────────────────── 坐具 ───────────────────────────

def _seat(s, wood, w, d, h, soft=None):
    """椅子的下半截：座面、四腿（脚往外撇一点）、券口牙子、步步高的赶枨。后腿伸上去的一截由椅背自己画"""
    s.rim(wood, (0, h - .020, 0), w, d, .05, .040)
    s.box(soft or "birch_planks", (0, h - .018, 0), (w - .098, .026, d - .098))
    x, t, splay = w / 2 - .035, d / 2 - .035, .022
    for a in (-1, 1):
        for b in (-1, 1):
            top, foot = (a * x, h - .03, b * t), (a * (x + splay), 0, b * (t + splay))
            m = tuple((p + q) / 2 for p, q in zip(top, foot))
            s.bar(wood, top, m, .036, up=(0, 0, 1))
            s.bar(wood, m, foot, .036 * .86, up=(0, 0, 1), ext=.004)
    for a in (-1, 1):                                                        # 前面一道券口：上牙条，两边垂下来
        s.box(wood, (a * (x - .034), h - .105, t), (.030, .13, .012))
    s.box(wood, (0, h - .062, t), (2 * x - .02, .044, .014))
    s.box(wood, (0, h - .058, -t), (2 * x - .02, .036, .012))
    for a in (-1, 1):
        s.box(wood, (a * x, h - .058, 0), (.012, .036, 2 * t - .02))
        s.bar(wood, (a * (x + splay * .72), .135, -t - .01), (a * (x + splay * .72), .135, t + .01), .024, .016)
    s.bar(wood, (-x - .012, .085, t + splay * .8), (x + .012, .085, t + splay * .8), .026, .030)                        # 踏脚枨
    s.bar(wood, (-x - .012, .185, -t - splay * .6), (x + .012, .185, -t - splay * .6), .024, .016)


def round_chair(s, wood=WARM, soft=None):
    """圈椅：椅圈从背后一路顺下来就是扶手；靠背板后仰，当中一块开光。座高 .48，扶手高 .72，圈顶 .97"""
    w, d, h = .61, .47, .48
    _seat(s, wood, w, d, h, soft=soft)
    pts = []
    for i in range(13):
        a = math.radians(-122 + 244 * i / 12)
        k = math.cos(a)                                                      # 1 在正后，负数在扶手头上
        pts.append((.335 * math.sin(a) * (1.02 if k > 0 else .98 + .10 * -k), .735 + .225 * max(0., (k + .42) / 1.42) ** 1.25, -.02 - .265 * k))
    s.bend(wood, pts, .034, .034, ext=.30)
    for q, e in ((-1, 0), (1, 12)):                                          # 扶手头往外撇，收成一个圆头
        p = pts[e]
        s.bar(wood, p, (p[0] + q * .028, p[1] - .006, p[2] + .040), .036, ext=.008)
    for q in (-1, 1):
        s.bend(wood, [(q * .262, h, .185), (q * .270, h + .13, .205), (q * .296, .728, .150)], .026, .024)              # 鹅脖
        s.bend(wood, [(q * .272, h, -.02), (q * .312, h + .12, -.02), (q * .325, .785, -.055)], .020, .016)             # 联帮棍
        s.bend(wood, [(q * .262, h, -.200), (q * .262, .72, -.215), (q * .255, .872, -.208)], .032, .028)               # 后腿上截
    s.bend(wood, [(0, h, -.205), (0, .66, -.222), (0, .80, -.262), (0, .955, -.285)], .160, .150, flat=.09, ext=.02, up=(0, 0, 1))
    s.box("brown_terracotta", (0, .815, -.249), (.070, .070, .010), pitch=-12, roll=45)


def cap_chair(s, wood=WARM, soft=None):
    """四出头官帽椅：搭脑两头微微翘起，扶手高 .73，靠背后仰五六度"""
    w, d, h = .60, .48, .48
    _seat(s, wood, w, d, h, soft=soft)
    for q in (-1, 1):
        s.bend(wood, [(q * .262, h, -.205), (q * .258, .78, -.222), (q * .250, 1.100, -.262)], .034, .028)
        s.bend(wood, [(q * .262, h, .185), (q * .272, .60, .190), (q * .285, .715, .165)], .026, .024)
        s.bend(wood, [(q * .270, h, -.02), (q * .305, .60, -.02), (q * .298, .722, -.03)], .020, .016)
        s.bend(wood, [(q * .258, .752, -.225), (q * .300, .738, -.05), (q * .300, .726, .14), (q * .288, .724, .255)], .030, .026)       # 扶手，前头伸出去
        s.bend(wood, [(0, 1.118, -.272), (q * .17, 1.112, -.266), (q * .27, 1.116, -.262), (q * .345, 1.146, -.262)], .044, .030)         # 搭脑
    s.bend(wood, [(0, h, -.205), (0, .70, -.222), (0, .90, -.262), (0, 1.110, -.268)], .165, .155, flat=.09, ext=.02, up=(0, 0, 1))


def rose_chair(s, wood=WARM, soft=CLOTH):
    """玫瑰椅：矮靠背，不高过窗台，闺阁里用。背和扶手都是直的，里头一道圈口"""
    w, d, h = .56, .43, .48
    _seat(s, wood, w, d, h, soft=soft)
    for q in (-1, 1):
        s.bar(wood, (q * .245, h, -.180), (q * .245, .860, -.186), .030, up=(0, 0, 1))
        s.bar(wood, (q * .245, h, .180), (q * .245, .700, .180), .028, up=(0, 0, 1))
        s.bar(wood, (q * .245, .705, -.186), (q * .245, .705, .195), .028)
        s.bar(wood, (q * .245, .560, -.18), (q * .245, .560, .18), .018)
        s.bar(wood, (q * .245, h + .02, 0), (q * .245, .700, 0), .014, up=(0, 0, 1))
        s.box(wood, (q * .215, .700, -.186), (.030, .280, .014))
    s.bar(wood, (-.262, .868, -.186), (.262, .868, -.186), .032)
    s.bar(wood, (-.235, .560, -.184), (.235, .560, -.184), .018)
    s.box(wood, (0, .822, -.186), (.46, .056, .014))


def crock(s, h=.72, k=1.):
    """陶缸：小底、鼓腹、收口、一道厚唇，酱釉，水齐到口。肚子最宽 .64，k 是放大几倍。水面是一片灰青，像映着天：展示实体里放不了真的水"""
    for y0, y1, d in ((0, .083, .44), (.083, .222, .52), (.222, .417, .60), (.417, .639, .64), (.639, .778, .61), (.778, .931, .56), (.931, 1, .62)):
        s.round("brown_terracotta", (0, (y0 + y1) / 2 * h, 0), d * k, (y1 - y0) * h + .002, 6)
    s.round("cyan_terracotta", (0, h + .001, 0), .52 * k, .003, 6)


def drum(s, wood=CELADON, band="gray_concrete", skirt=None):
    """坐墩：腰鼓形，径 .32／.40／.32，高一尺二寸，上下各一道鼓钉。skirt 是罩在上头的锦袱，四角垂下来——闺中的绣墩"""
    for y, w, h in ((.0375, .315, .075), (.121, .375, .100), (.200, .405, .084), (.280, .375, .100), (.355, .315, .058)):
        s.round(wood, (0, y, 0), w, h, 4, 11)
    for y in (.075, .327):
        s.round(band, (0, y, 0), .372, .012, 4, 11)
    if skirt:
        s.round(skirt, (0, .394, 0), .345, .020, 4, 11)
        for q in range(4):
            c = s.on(0, 0, 0, 45 + 90 * q)
            c.box(skirt, (0, .342, .188), (.20, .125, .010), pitch=-14)
            c.box(skirt, (0, .274, .204), (.11, .060, .009), pitch=-6)
            c.bar("yellow_terracotta", (0, .252, .206), (0, .186, .206), .012, .012, up=(0, 0, 1))


def rattan(s, cane="stripped_oak_wood[axis=x]", wood=WARM):
    """藤墩：高也是一尺二寸；上下两道木圈，十根藤条弯出去再收回来，当中一道腰箍，里外透空；坐面藤编。「暑月可置藤墩」（《長物志》）"""
    s.round(wood, (0, .022, 0), .320, .036, 4)
    s.round(wood, (0, .359, 0), .345, .034, 4)
    s.round("stripped_birch_wood[axis=x]", (0, .379, 0), .315, .010, 4)
    n = 10
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        r = lambda k, y, q=a: (k * math.sin(q), y, k * math.cos(q))
        s.bend(cane, [r(.146, .035), r(.196, .115), r(.202, .238), r(.156, .348)], .021, up=(math.sin(a), 0, math.cos(a)))
        s.bar(cane, r(.208, .180), r(.208, .180, b), .022, .012, .004)


def stool(s, wood=WARM, w=.40, h=.47):
    """方杌：四腿有腰，下头内翻马蹄"""
    s.rim(wood, (0, h - .018, 0), w, w, .05, .036)
    s.box("birch_planks", (0, h - .016, 0), (w - .098, .022, w - .098))
    s.box(wood, (0, h - .048, 0), (w - .06, .026, w - .06))
    x = w / 2 - .035
    for a in (-1, 1):
        s.box(wood, (0, h - .082, a * x), (w - .08, .046, .018))
        s.box(wood, (a * x, h - .082, 0), (.018, .046, w - .08))
        for b in (-1, 1):
            s.bend(wood, [(a * x, h - .06, b * x), (a * (x + .004), .10, b * (x + .004)), (a * (x - .010), 0, b * (x - .010))], .040, .034, ext=.1, up=(0, 0, 1))


def toppled(fr, x, z, y=1., face=0., make=round_chair, a=.29, b=.36, up=.74, **kw):
    """倒了的椅凳：侧着躺，脚和扶手着地。(x, z) 是躺下以后的中心；a 是脚离中线多远，b、up 是扶手最外一点离中线多远、离地多高"""
    q = math.atan2(up, b - a) if up else math.pi / 2
    n = F._rot(FACE.get(face, face)) @ (up * .55 if up else .23, 0, 0)
    s = Spot(fr, x + n[0], y + a * math.sin(q), z + n[2], face, roll=math.degrees(q), anchor=(x, y + 1.35, z))
    make(s, **kw)
    return s


# ─────────────────────────── 桌案 ───────────────────────────

def _braces(s, wood, x, z, y, span):
    """罗锅枨：当中拱起的一根横枨。沿自己的 u 方向，中心 (x, z)，高 y，半长 span"""
    s.bend(wood, [(x + q * span, y - drop, z) for q, drop in ((-1, .045), (-.62, .040), (-.44, 0), (.44, 0), (.62, .040), (1, .045))], .024, .024, ext=.3)


def painting_table(s, w=2.10, d=.72, h=.81, wood=WARM, top=None):
    """书案、画案：夹头榫平头案，腿往里收一截，牙条带牙头，侧面两根横枨。腿细，脚往外撇"""
    s.box(top or wood, (0, h - .020, 0), (w - .11, .034, d - .11))
    s.rim(wood, (0, h - .022, 0), w, d, .058, .044)
    x, z = w / 2 - .27, d / 2 - .075
    for a in (-1, 1):
        for b in (-1, 1):
            t, m, f = (a * x, h - .04, b * z), (a * (x + .012), h * .48, b * (z + .010)), (a * (x + .030), 0, b * (z + .026))
            s.bar(wood, t, m, .046, ext=.002, up=(0, 0, 1))
            s.bar(wood, m, f, .040, ext=.002, up=(0, 0, 1))
            s.box(wood, (a * (x - .055), h - .125, b * z), (.070, .100, .016))                       # 牙头
            s.box(wood, (a * (x + .055), h - .115, b * z), (.070, .080, .016))
        for y in (.30, .43):
            s.bar(wood, (a * (x + .016), y, -z - .01), (a * (x + .016), y, z + .01), .026, .020)
    for b in (-1, 1):
        s.box(wood, (0, h - .064, b * z), (w - .16, .044, .018))


def square_table(s, w=.92, d=None, h=.82, wood=DARK, top=None):
    """方桌：「須取極方大古朴」。有束腰，四腿直下、内翻马蹄，腿间罗锅枨"""
    d = d or w
    s.box(top or wood, (0, h - .018, 0), (w - .13, .030, d - .13))
    s.rim(wood, (0, h - .020, 0), w, d, .070, .040)
    s.box(wood, (0, h - .056, 0), (w - .07, .032, d - .07))
    x, z = w / 2 - .045, d / 2 - .045
    for a in (-1, 1):
        s.box(wood, (0, h - .096, a * z), (w - .10, .050, .020))
        s.box(wood, (a * x, h - .096, 0), (.020, .050, d - .10))
        _braces(s, wood, 0, a * z, h - .150, x)
        _braces(s.on(0, 0, 0, 90), wood, 0, a * x, h - .150, z)
        for b in (-1, 1):
            s.box(wood, (a * x, (h - .07) / 2 + .02, b * z), (.052, h - .11, .052))
            s.box(wood, (a * (x - .008), .022, b * (z - .008)), (.064, .044, .064))                 # 马蹄


def scroll_table(s, w=2.44, d=.48, h=.88, wood=DARK):
    """天然几：独板面，两头起翘，板足、不用四足，足上开一个云头；「厚不可過五寸，飛角處不可太尖」"""
    s.box(wood, (0, h - .035, 0), (w - .10, .070, d))
    for a in (-1, 1):
        s.box(wood, (a * (w / 2 - .055), h - .010, 0), (.115, .060, d), roll=a * 24)
        s.box(wood, (a * (w / 2 - .008), h + .030, 0), (.034, .052, d - .004), roll=a * 8)
        x = a * (w / 2 - .30)
        for b in (-1, 1):
            s.box(wood, (x, (h - .07) / 2, b * (d / 2 - .075)), (.052, h - .07, .105))
            s.box(wood, (x, h * .66, b * .066), (.044, .10, .07), pitch=b * 38)                     # 云头的两卷
        s.box(wood, (x, h - .125, 0), (.050, .11, d - .20))
        s.box(wood, (x, .20, 0), (.050, .16, d - .20))
        s.box(wood, (x, .030, 0), (.080, .060, d + .02))                                             # 托泥
        for b in (-1, 1):
            s.box(wood, (x - a * .135, h - .140, b * (d / 2 - .050)), (.20, .140, .020))
            s.box(wood, (x - a * .275, h - .112, b * (d / 2 - .050)), (.10, .084, .019))
    for b in (-1, 1):
        s.box(wood, (0, h - .096, b * (d / 2 - .050)), (w - .72, .052, .018))


def side_table(s, w=.46, d=.40, h=.74, wood=DARK):
    """茶几：两把椅子当中的一张，比扶手略高；下头一层搁板"""
    s.box(wood, (0, h - .016, 0), (w - .10, .026, d - .10))
    s.rim(wood, (0, h - .018, 0), w, d, .052, .036)
    s.box(wood, (0, .20, 0), (w - .07, .020, d - .07))
    x, z = w / 2 - .034, d / 2 - .034
    for a in (-1, 1):
        s.box(wood, (0, h - .062, a * z), (w - .09, .046, .014))
        s.box(wood, (a * x, h - .062, 0), (.014, .046, d - .09))
        for b in (-1, 1):
            s.box(wood, (a * x, (h - .03) / 2, b * z), (.034, h - .03, .034))


def incense_stand(s, w=.40, h=.82, wood=DARK):
    """香几：面圆，束腰，四条蚂蚱腿往外鼓一鼓再收回去，脚下一圈托泥"""
    s.round(wood, (0, h - .018, 0), w, .034, 4, 22.5)
    s.round(wood, (0, h - .056, 0), w * .78, .044, 4, 22.5)
    s.round(wood, (0, h - .100, 0), w * .90, .046, 4, 22.5)
    for q in range(4):
        c = s.on(0, 0, 0, 45 + 90 * q)
        r = w * .40
        c.bend(wood, [(0, h - .10, r), (0, h - .22, r + .038), (0, h - .42, r + .012), (0, .16, r - .030), (0, .045, r + .020)], .038, .024, ext=.25, up=(1, 0, 0))
        c.bar(wood, (-.115, .022, r - .036), (.115, .022, r - .036), .030, .034)


def qin_table(s, w=1.30, d=.42, h=.72, wood=DARK):
    """琴桌：窄长一张，有束腰，马蹄足，罗锅枨。《長物志》卷七琴臺：长过琴一尺，高二尺八寸；坐着弹，收矮到 .72"""
    s.box(wood, (0, h - .018, 0), (w, .036, d))
    s.box(wood, (0, h - .048, 0), (w - .06, .026, d - .06))
    x, z = w / 2 - .036, d / 2 - .036
    for a in (-1, 1):
        s.box(wood, (0, h - .084, a * z), (w - .06, .048, .018))
        s.box(wood, (a * x, h - .084, 0), (.018, .048, d - .06))
        _braces(s, wood, 0, a * z, h - .135, x)
        for b in (-1, 1):
            s.box(wood, (a * x, (h - .06) / 2 + .014, b * z), (.044, h - .088, .044))
            s.box(wood, (a * (x - .007), .018, b * (z - .007)), (.054, .036, .054))


def qin(s, dust=False):
    """七弦琴，琴头在左手边（弹的人坐在 +t 那边，自己的右手是琴头）：面板拱一点，腰间两道凹进去，七条弦、一排徽"""
    body = "black_terracotta"
    for x0, x1, d in ((-.58, -.36, .172), (-.36, -.27, .150), (-.27, .12, .176), (.12, .21, .146), (.21, .58, .150)):
        s.box(body, ((x0 + x1) / 2, .036, 0), (x1 - x0 + .002, .030, d))
        s.box(body, ((x0 + x1) / 2, .056, 0), (x1 - x0 + .001, .014, d * .74))
    s.box("dark_oak_planks", (.475, .074, 0), (.016, .024, .142))                                    # 岳山
    s.box("dark_oak_planks", (-.578, .060, 0), (.018, .020, .080))
    for k in range(7):
        z0, z1 = -.054 + .018 * k, -.024 + .008 * k
        s.bar("light_gray_concrete_powder" if dust else "bone_block[axis=x]", (.475, .087, z0), (-.575, .072, z1), .0024, .0022 + .0003 * (6 - k))
    for k, u in enumerate((.36, .30, .235, .155, .075, -.02, -.14)):                                 # 徽
        s.box("bone_block[axis=x]", (u, .0645, -.052), (.008, .002, .008))
    for q in (-1, 1):
        s.box(body, (.05, .010, q * .045), (.022, .022, .022))


def bookcase(s, w=1.76, h=2.24, d=.40, wood=WARM, fill=.8, seed=0):
    """书架：四面空的格架，十二格；「下格不可置書，以近地卑濕故也」。线装书平放，一函一函，书根朝外"""
    r = rand("书架", seed)
    for a in (-1, 1):
        for b in (-1, 1):
            s.box(wood, (a * (w / 2 - .022), h / 2, b * (d / 2 - .022)), (.044, h, .044))
    ys = [.20, .60, 1.02, 1.44, 1.86, h - .03]
    for i, y in enumerate(ys):
        s.box(wood, (0, y, 0), (w - .05, .026, d - .02))
        s.box(wood, (0, y - .030, d / 2 - .020), (w - .09, .034, .014))
    for y0, y1, cols in ((.20, .60, 1), (.60, 1.02, 3), (1.02, 1.44, 2), (1.44, 1.86, 3), (1.86, h - .03, 3)):
        for k in range(1, cols):
            s.box(wood, (-w / 2 + w * k / cols, (y0 + y1) / 2, 0), (.020, y1 - y0 - .02, d - .03))
        if y0 < .3:
            continue
        for k in range(cols):
            a, b = -w / 2 + w * k / cols + .04, -w / 2 + w * (k + 1) / cols - .04
            x = a + .02
            while x < b - .20:
                ln, n = r.uniform(.17, .22), int(r.integers(2, 6))
                if x + ln > b:
                    break
                if r.random() < fill:
                    books(s.on(x + ln / 2, y0 + .013, .03 * r.random(), r.normal(0, 3)), ln, .28, n, r)
                x += ln + r.uniform(.025, .07) + (.16 if r.random() < .22 else 0)


def books(s, w=.19, d=.28, n=3, r=None, case=None):
    """一摞线装书：n 册，册与册错开一点；case 是函套的颜色"""
    r = r or rand("书", w, n)
    skin = ("blue_terracotta", "brown_terracotta", "light_gray_terracotta", "gray_terracotta")
    c, y = case or skin[int(r.integers(0, 4))], 0.
    for i in range(n):
        t, q = r.uniform(.022, .036), r.normal(0, .005)
        s.box(PAPER, (q, y + t / 2, 0), (w - .008, t - .004, d - .006))
        s.box(c, (q, y + t - .002, 0), (w, .004, d))
        y += t
    s.box(c, (0, .002, 0), (w, .004, d))
    return y


# ─────────────────────────── 榻与屏 ───────────────────────────

def couch(s, w=2.24, d=1.02, h=.384, wood=DARK, backs=0., mat="stripped_birch_wood[axis=x]"):
    """榻：坐高一尺二寸，下承以板，不用四足。backs > 0 是三面的屏，高一尺三寸；mat 是席"""
    s.box(wood, (0, h - .030, 0), (w, .060, d))
    s.box(wood, (0, h - .078, 0), (w - .06, .036, d - .06))
    s.box(mat, (0, h + .006, 0), (w - .09, .012, d - .09))
    for b in (-1, 1):
        s.box("gray_terracotta", (0, h + .007, b * (d / 2 - .058)), (w - .09, .013, .030))            # 席边
    x, z, b = w / 2 - .058, d / 2 - .058, h - .096
    for turn, half, out, n in ((0, x, z, 3), (90, z, x, 1), (180, x, z, 3), (-90, z, x, 1)):         # 四围的板一直落到托泥上；板外起框，长的一面分三格
        p = s.on(0, 0, 0, turn)
        p.box(wood, (0, b / 2, out), (2 * half, b, .022))
        p.box(wood, (0, .020, out + .008), (2 * half + .066, .040 - .002 * (n == 1), .060))
        p.box(wood, (0, b - .020, out + .012), (2 * half, .040, .020))
        for i in range(n + 1):
            u = (half - .012) * (2 * i / n - 1)
            p.bar(wood, (u, .036, out + .012), (u, b, out + .012), .046, .024, up=(1, 0, 0))
    if backs:
        t = .040
        for c, ln, turn in (((0, -(d / 2 - t / 2)), w, 0), ((-(w / 2 - t / 2), t / 2), d - t, 90), ((w / 2 - t / 2, t / 2), d - t, 90)):
            p = s.on(c[0], h, c[1], turn)
            for y in (.020, backs - .018):
                p.box(wood, (0, y, 0), (ln, .036, t))
            for a in (-1, 1):
                p.box(wood, (a * (ln / 2 - .018), backs / 2, 0), (.036, backs - .07, t - .002))
            p.box(wood, (0, backs / 2, 0), (ln - .06, backs - .07, .016))
            p.box("smooth_quartz", (0, backs / 2, 0), (ln * .36, backs - .15, .022))                 # 当中嵌一片云石


def screen(s, w=2.90, h=2.24, foot=.62, paint="landscape", ground=D.SILK, wood=DARK, k=1., lift=0., back=None):
    """座屏：两根立柱插在抱鼓墩里，下头一道绦环板、一道披水牙，上头一整块屏心。

    w、h 连框在内，foot 是屏心下沿离地多高。paint 画在正面，k 放大几倍，lift 是画心比屏心正中高出多少——屏前有几案挡着，画要往上提；
    back 是背面的画，人绕得到后头去的才要。《長物志》卷六：「屏風之製最古，以大理石鑲，下座精細者為貴」
    """
    x = w / 2 - .04
    for a in (-1, 1):
        s.box(wood, (a * x, h / 2 + .03, 0), (.080, h - .06, .080))
        s.box(wood, (a * x, h + .012, 0), (.092, .036, .092))
        s.box(wood, (a * x, .055, 0), (.120, .110, .74))
        for q in (-1, 1):                                                    # 抱鼓与站牙
            c = s.on(a * x, .195, q * .225, 90)
            for i, turn, t in F.slices(.200):
                c.box(wood, (0, 0, 0), (.200, t, .104 + .001 * i), roll=turn)
            s.box(wood, (a * x, .40, q * .105), (.040, .34, .105), pitch=-q * 17)
            s.box(wood, (a * x, .53, q * .065), (.038, .16, .070), pitch=-q * 10)
    for y, tall in ((.175, .070), (foot - .040, .084)):                      # 上面一根顶住屏框，留了缝会漏光
        s.box(wood, (0, y, 0), (w - .16, tall, .066))
    s.box(wood, (0, (.21 + foot - .08) / 2, 0), (w - .16, foot - .29, .024))                           # 绦环板
    for a in (-1, 0, 1):
        s.box(wood, (a * w * .30, (.21 + foot - .08) / 2, 0), (w * .22, foot - .40, .040))
    for a in (-1, 1):
        s.box(wood, (a * w * .15, (.21 + foot - .08) / 2, 0), (.050, foot - .29, .058))
        s.box(wood, (0, .085, a * .062), (w - .18, .125, .018), pitch=a * 24)                          # 披水牙
    pw, ph, c = w - .16, h - foot, foot + (h - foot) / 2
    s.rim_up(wood, (0, c, 0), pw, ph, .056, .062)
    s.box(ground, (0, c, 0), (pw - .10, ph - .10, .022))
    def face(e, name, up):
        q = D.sheet_of(name)
        B = D.Board.of(e, c + up, .011)
        if ground == D.SILK:                                                 # 画嵌在素绫当中，四边一道金黄细条
            B.slab("mushroom_stem", (0, -up), (pw - .11, ph - .11), 0, .0010)
            B.slab(D.GOLD, (0, 0), (q.w * k + .030, q.h * k + .030), .0010, .0022)
            B.slab(ground, (0, 0), (q.w * k + .006, q.h * k + .006), .0022, .0034)
        B.paint(q, (0, 0), .0034, k)
    if paint:
        face(s, paint, lift)
    if back:                                                                 # 背面在屏后取光
        e = s.on(0, 0, 0, 180)
        e.at = s.pt(0, 2.2, -.95)
        face(e, back, 0.)


def fold_screen(s, paints=("begonia", "lotus", "aster", "bamboo_bird"), w=.44, h=1.58, bend=24, wood=WARM):
    """曲屏：几扇窄屏用铰链连着，曲曲折折立得住。「幾曲屏山展，殘眉黛深淺」（尋夢）。绢地，每扇一小枝，四扇四时"""
    n, (u, t) = len(paints), (0., 0.)
    pts = [(0., 0.)]
    for i in range(n):
        a = math.radians(bend if i % 2 else -bend)
        u, t = u + w * math.cos(a), t + w * math.sin(a)
        pts.append((u, t))
    m = u / 2
    for i, name in enumerate(paints):
        (u0, t0), (u1, t1) = pts[i], pts[i + 1]
        p = s.on((u0 + u1) / 2 - m, 0, (t0 + t1) / 2, turn=-math.degrees(math.atan2(t1 - t0, u1 - u0)))
        for a in (-1, 1):
            p.box(wood, (a * (w / 2 - .016), h / 2, 0), (.030, h, .030))
        for y in (.09, .30, h - .16, h - .016):
            p.box(wood, (0, y, 0), (w - .06, .030, .028))
        p.box(wood, (0, .195, 0), (w - .06, .18, .012))
        p.box(wood, (0, .195, 0), (w - .20, .09, .020))
        p.box(wood, (0, h - .088, 0), (w - .06, .115, .012))
        p.box(D.SILK, (0, (.315 + h - .175) / 2, 0), (w - .055, h - .49, .010))
        q = D.sheet_of(name, w - .07, h - .50)
        D.Board.of(p, (.315 + h - .175) / 2, .005).paint(q, (0, 0), 0)


def bolster(s, c=(0, 0, 0), ln=.56, d=.17, cloth=CLOTH, end="yellow_terracotta"):
    """圆枕：横着的一卷，两头绣边"""
    for _, q, t in F.slices(d):
        s.box(cloth, (c[0], c[1] + d / 2, c[2]), (ln, d, t), pitch=q)
    for a in (-1, 1):
        for i in range(2):
            s.box(end, (c[0] + a * (ln / 2 + .002), c[1] + d / 2, c[2]), (.006, d * .55, d * .55), pitch=45 * i)


def cushion(s, c=(0, 0, 0), w=.50, cloth=CLOTH):
    s.box(cloth, (c[0], c[1] + .030, c[2]), (w, .050, w))
    s.box(cloth, (c[0], c[1] + .032, c[2]), (w - .05, .072, w - .05))


# ─────────────────────────── 案头小件：都站在 s 的原点上 ───────────────────────────

def open_book(s, w=.44, d=.27, dust=False):
    """摊开的一册：两叶微微拱起，墨行一道一道，中缝一线"""
    paper = "mushroom_stem" if dust else PAPER
    s.box("blue_terracotta", (0, .003, 0), (w + .012, .006, d + .012))
    for a in (-1, 1):
        p = s.on(a * w / 4, .016, 0, roll=a * 3)
        p.box(paper, (0, 0, 0), (w / 2 - .004, .018, d))
        for k in range(6):
            p.box("gray_concrete", (w * (.17 - .068 * k), .0095, .004), (.0055, .0015, d * (.80 if k % 3 else .62)))
    s.box("gray_concrete_powder", (0, .012, 0), (.006, .014, d))


def inkstone(s, w=.115, d=.175, dry=False):
    """端砚一方：砚池在前，砚堂微凹，木匣衬底"""
    s.box("dark_oak_planks", (0, .006, 0), (w + .024, .012, d + .024))
    s.rim("polished_blackstone", (0, .022, 0), w, d, .014, .022)
    s.box("polished_blackstone", (0, .019, 0), (w - .026, .014, d - .026))
    s.box("black_concrete" if not dry else "gray_concrete", (0, .0265, -d * .30), (w - .032, .002, d * .26))


def brush(s, ln=.215, rod="stripped_bamboo_block[axis=x]"):
    """一管笔，横搁着，笔头朝 -u"""
    s.bar("stripped_oak_wood[axis=x]" if rod is None else rod, (-ln * .28, .008, 0), (ln * .72, .008, 0), .009, .009)
    s.bar("bone_block[axis=x]", (-ln * .28, .008, 0), (-ln * .42, .007, 0), .011, .011)
    s.bar("black_concrete", (-ln * .42, .007, 0), (-ln * .50, .005, 0), .006, .006)


def brush_pot(s, wood=DARK, n=4, h=.145):
    """笔筒：矮矮一截，插三五管笔"""
    s.round(wood, (0, h / 2, 0), .105, h, 4)
    s.round("black_concrete", (0, h + .001, 0), .084, .002, 3)
    for i in range(n):
        a, k = i * 2.4 + .5, .10 + .04 * (i % 3)
        u, t = math.cos(a), math.sin(a)
        s.bar("stripped_oak_wood[axis=x]", (u * .012, h - .03, t * .012), (u * .042, h + k, t * .042), .009, .009, up=(1, 0, 0))
        s.bar(("bone_block[axis=x]", "gray_terracotta")[i % 2], (u * .042, h + k, t * .042), (u * .050, h + k + .034, t * .050), .013, .013, up=(1, 0, 0))


def brush_rest(s):
    """笔觇、笔山：三个尖的小瓷山，搁一管笔"""
    for u, h in ((-.032, .030), (0, .044), (.032, .028)):
        s.box(CELADON, (u, h / 2, 0), (.026, h, .022))
    s.on(.0, .026, 0, 82).bar("stripped_oak_wood[axis=x]", (-.10, .006, 0), (.11, .010, 0), .009, .009)
    s.on(.0, .026, 0, 82).bar("bone_block[axis=x]", (-.10, .006, 0), (-.135, .004, 0), .010, .010)


def papers(s, w=.40, d=.26, n=3, weight=True, tint="bone_block[axis=x]"):
    """一叠笺纸，压一条镇纸"""
    for i in range(n):
        s.box(tint, (.006 * (i % 2), .003 + .0045 * i, .004 * ((i * 7) % 3 - 1)), (w, .0040, d), 1.6 * ((i * 5) % 3 - 1))
    if weight:
        s.box("polished_blackstone", (-w * .40, .012 + .0045 * n, 0), (.028, .018, d * .82))


def _pot(s, ring, state):
    """旋出来的器物：ring 是一串（底高, 顶高, 径）；粗的八角，细的六角"""
    for y0, y1, d in ring:
        s.round(state, (0, (y0 + y1) / 2, 0), d, y1 - y0, 4 if d > .075 else 3, 11)


def vase(s, state=CELADON, h=.24, kind="胆"):
    """花瓶。胆瓶长颈，插单枝；尊阔口，插一把。「春冬用銅，秋夏用磁；堂屋宜大，書屋宜小」（《長物志》）——厅堂、书斋给古铜的，绣房给青瓷的"""
    k = h / .24
    ring = {"胆": ((0, .012, .070), (.012, .045, .098), (.045, .092, .120), (.092, .118, .098), (.118, .140, .066), (.140, .218, .040), (.218, .240, .052)),
            "尊": ((0, .020, .100), (.020, .070, .078), (.070, .135, .108), (.135, .160, .084), (.160, .215, .072), (.215, .240, .118))}[kind]
    _pot(s, [(a * k, b * k, d * k) for a, b, d in ring], state)
    s.round("black_concrete", (0, h + .0008, 0), (.034 if kind == "胆" else .090) * k, .0015, 3)
    return h


def sprig(s, y, reach=.34, lean=.5, blooms=7, petals=("magenta_terracotta", "pink_concrete_powder"), heart="yellow_terracotta", leaf="moss_block", seed=0, size=.030, twigs=3):
    """瓶里的花枝：高下两三枝，「花宜瘦巧，不宜繁雜」；花是几片小瓣围一点蕊"""
    r = rand("瓶花", seed)
    for t in range(twigs):
        a, ln = math.radians(-38 + 118 * t + r.normal(0, 8)), reach * (1 - .24 * t)
        d = (math.sin(a) * lean * (.7 + .3 * t), math.cos(a) * lean * .45)
        at = lambda k: (d[0] * ln * k ** 1.3, y - .02 + ln * k * (1 - .16 * k * abs(lean)), d[1] * ln * k ** 1.3)
        s.bend("brown_terracotta", [at(i / 5) for i in range(6)], .009, .005, up=(0, 0, 1))
        n = max(2, blooms // (t + 1)) if blooms else 0                       # blooms=0 是一把枯枝
        for i in range(n):
            k = 1 - .62 * i / n
            p = at(k)
            q = (p[0] + r.normal(0, .020), p[1] + r.normal(0, .010), p[2] + r.normal(0, .020))
            f = s.on(*q, turn=r.uniform(0, 360), pitch=r.uniform(20, 75))
            for j in range(3):
                f.box(petals[(i + j) % len(petals)], (0, .001 * j, 0), (size * 1.75, .005, size * .72), 60 * j)
            f.box(heart, (0, .006, 0), (size * .34, .008, size * .34))
        for i in range(4 if blooms else 1):
            k = .30 + .17 * i
            p = at(k)
            s.on(*p, turn=r.uniform(0, 360), pitch=r.uniform(-30, 20), roll=r.uniform(-20, 30)).box(leaf, (.028, 0, 0), (.050, .003, .020))


def censer(s, state=BRONZE):
    """小铜炉：三足、双耳，炉里半炉冷灰"""
    for q in range(3):
        a = math.radians(90 + 120 * q)
        s.box(state, (.046 * math.cos(a), .018, .046 * math.sin(a)), (.020, .038, .020), 30 * q)
    _pot(s, ((.032, .052, .098), (.052, .090, .124), (.090, .100, .108), (.100, .110, .126)), state)
    s.round("light_gray_concrete_powder", (0, .1108, 0), .104, .002, 3)
    for a in (-1, 1):
        s.box(state, (a * .064, .132, 0), (.012, .044, .040))


def teacup(s, state="white_concrete"):
    _pot(s, ((0, .010, .036), (.010, .030, .058), (.030, .046, .070)), state)
    s.round("brown_terracotta", (0, .0465, 0), .054, .0012, 3)


def teapot(s, state="gray_terracotta"):
    """砂壶一把，提梁不高"""
    _pot(s, ((0, .012, .080), (.012, .080, .122), (.080, .096, .086), (.096, .106, .050), (.106, .120, .022)), state)
    s.bar(state, (.055, .045, 0), (.108, .088, 0), .020, .018)
    s.bend(state, [(-.054, .078, 0), (-.094, .074, 0), (-.096, .040, 0), (-.058, .024, 0)], .013, .013)


def jue(s):
    """酒爵：三足、长流。「女孩兒敢進三爵之觴」（訓女）"""
    for q in range(3):
        a = math.radians(90 + 120 * q)
        s.bar(PEWTER, (.016 * math.cos(a), .058, .016 * math.sin(a)), (.028 * math.cos(a), 0, .028 * math.sin(a)), .010, up=(1, 0, 0))
    s.round(PEWTER, (0, .082, 0), .056, .052, 3)
    s.box(PEWTER, (.044, .112, 0), (.062, .012, .032), roll=16)
    s.box(PEWTER, (-.038, .110, 0), (.044, .010, .026), roll=-18)
    for q in (-1, 1):
        s.box(PEWTER, (.014, .128, q * .017), (.007, .030, .007))


def tray(s, w=.44, d=.24, state=LACQUER, lip="stripped_mangrove_wood[axis=x]"):
    s.box(state, (0, .008, 0), (w, .012, d))
    s.rim(lip, (0, .015, 0), w + .008, d + .008, .012, .026)


def table_stone(s, k=1., state="tuff"):
    """案上一座供石：瘦而有孔，配木座"""
    s.box(DARK, (0, .022, 0), (.26 * k, .036, .13 * k))
    for a in (-1, 1):
        s.box(DARK, (a * .10 * k, .006, 0), (.05 * k, .012, .14 * k))
    for u, y, w, h, q in ((-.02, .10, .15, .15, 8), (.035, .20, .11, .16, -20), (-.035, .235, .085, .20, 14), (.055, .30, .07, .14, -34), (-.055, .345, .055, .11, 26)):
        s.box(state, (u * k, y * k + .02, 0), (w * k, h * k, (.075 + .3 * w * .3) * k), 12 * (q % 3 - 1), 6, q)


def calamus(s, k=1.):
    """一盆菖蒲：浅石盆，细叶一丛，压两粒白石。《遵生八牋》卷八：斋中几案，蒲石一盆"""
    s.rim("andesite", (0, .036 * k, 0), .24 * k, .15 * k, .016, .060 * k)
    s.box("moss_block", (0, .040 * k, 0), (.21 * k, .044 * k, .12 * k))
    r = rand("菖蒲", k)
    for i in range(16):
        a, ln = 6.28 * i / 16 + r.normal(0, .2), .10 + .06 * r.random()
        c, q = math.cos(a), math.sin(a)
        u, t = (.012 + .05 * r.random()) * c, (.010 + .02 * r.random()) * q
        s.bend(("green_terracotta", "moss_block")[i % 2], [(u + e * c, .06 * k + ln * y, t + e * .65 * q) for e, y in ((0, 0), (.020, .62), (.066, 1.))], .0065, .0045, up=(1, 0, 0))
    s.box("smooth_quartz", (.072 * k, .072 * k, .020), (.036, .028, .030), 25, 0, 12)


def kohl(s):
    """螺子黛：几锭小小的黑锥，盛在浅碟里。「丫頭錯拏了，這是螺子黛，畫眉的」（閨塾）"""
    s.round("white_concrete", (0, .006, 0), .120, .010, 3)
    s.round(CELADON, (0, .012, 0), .104, .003, 3)
    for u, t, k in ((-.024, .012, 1.), (.026, .016, .9), (.004, -.028, .95)):
        for y, d, h in ((.022, .040, .018), (.038, .028, .016), (.053, .015, .014)):
            s.round("black_concrete", (u, y * k, t), d * k, h * k, 3)


def duck_ink(s):
    """鸳鸯砚：一块石头两个砚池，并排着。「鴛鴦硯」（閨塾）"""
    s.box("dark_oak_planks", (0, .006, 0), (.250, .012, .175))
    s.box("gray_concrete_powder", (0, .021, 0), (.226, .020, .150))
    for q in (-1, 1):
        s.round("black_concrete", (q * .055, .0315, .016), .082, .002, 4)
        s.box("black_concrete", (q * .055, .0316, -.050), (.060, .002, .022))
        s.rim("gray_concrete", (q * .055, .0312, 0), .102, .138, .006, .005)


def tally(s):
    """出恭牌：一块小木牌，牌头系一缕绳。「學生領出恭牌」（閨塾）"""
    s.box("birch_planks", (0, .008, 0), (.075, .014, .215))
    s.box("dark_oak_planks", (0, .0158, .012), (.030, .001, .120))
    s.bend("red_terracotta", [(0, .012, -.10), (.020, .010, -.145), (.052, .006, -.160), (.060, .005, -.200)], .010, .007, up=(1, 0, 0))


def switch(s, ln=.62):
    """荆条：三根细枝捆一道，搁在案边吓唬人的。「待俺取荊條來」（閨塾）"""
    for i, (t, e) in enumerate(((-.012, .020), (.004, -.016), (.016, .034))):
        s.bend(("brown_terracotta", WARM)[i % 2], [(-ln / 2, .010 + .004 * i, t), (-.05, .012 + .003 * i, t * .5), (ln / 2, .014 + .006 * i, e)], .013, .007)
        for k in (-.02, .14, .24):                                           # 刺
            s.bar("brown_terracotta", (k + .03 * i, .014, t * .6), (k + .03 * i + .016, .026, t * .6 + .020), .005)
    s.box("red_terracotta", (-.19, .015, 0), (.022, .026, .044))


def cloud_board(s, k=1., drop=.62):
    """云板：铸铁一片，如意云头，两根绳吊着，旁边挂一只小槌。原点是绳头，往下 drop 是铁板当中。「待我敲三聲雲板」（閨塾）"""
    iron = "gray_concrete_powder"
    p = s.on(0, -drop, 0, pitch=90)                                       # 这里 +v 朝看的人，-t 朝上
    for u, t, d, h in ((0, -.055, .190, .030), (-.130, .000, .170, .028), (.130, .000, .170, .028), (-.075, .085, .130, .026), (.075, .085, .130, .026)):
        p.round(iron, (u * k, 0, t * k), d * k, h, 4)
    p.box(iron, (0, 0, .030 * k), (.240 * k, .032, .130 * k))
    for u, t, d in ((0, -.055, .100), (-.130, .000, .088), (.130, .000, .088)):                      # 云头上三道卷纹
        p.round("polished_blackstone", (u * k, .0165, t * k), d * k, .004, 4)
        p.round(iron, (u * k, .0178, t * k), (d - .030) * k, .004, 4)
    p.round("light_gray_concrete", (0, .0165, .066 * k), .062 * k, .005, 4)                  # 当中敲亮了的一块
    for q in (-1, 1):
        s.bar("brown_terracotta", (q * .13 * k, -drop + .07 * k, 0), (q * .10 * k, 0, 0), .012, up=(1, 0, 0))
    s.bar("brown_terracotta", (.31 * k, 0, 0), (.31 * k, -drop + .16, .01), .010, up=(1, 0, 0))
    for q in (-.10, .10, .31):
        F.hook(s.w, s.pt(q * k, 0, 0), "brown_terracotta", .012)
    s.bar(WARM, (.31 * k, -drop + .16, .01), (.31 * k, -drop - .10, .01), .020, up=(1, 0, 0))
    s.bar(WARM, (.31 * k - .055, -drop - .11, .01), (.31 * k + .055, -drop - .11, .01), .050, .046)


def candle(s, h=.30):
    """书灯：一根细柱，托一只油盏"""
    s.round(PEWTER, (0, .008, 0), .096, .016, 3)
    s.bar(PEWTER, (0, .010, 0), (0, h, 0), .013, up=(1, 0, 0))
    s.round(PEWTER, (0, h * .55, 0), .034, .014, 3)
    s.round(PEWTER, (0, h + .006, 0), .074, .016, 3)
    s.box("bone_block[axis=x]", (.016, h + .020, 0), (.030, .006, .006), roll=26)


# ─────────────────────────── 闺中 ───────────────────────────

def cloth(s, w, h, state, folds=6, depth=.035, top=0., gather=0., seed=0, hem=None):
    """垂下来的一幅布：一褶进一褶出。原点在上缘正中，往下挂 h；gather 是下端往中间收几成（钩起来的帐子）"""
    r, p = rand("布", seed, folds), w / folds
    for i in range(folds):
        u = -w / 2 + p * (i + .5)
        q, ln = (1 if i % 2 else -1) * depth * r.uniform(.7, 1.15), h * r.uniform(.985, 1.)
        s.bar(state, (u, top, q * .4), (u * (1 - gather), top - ln, q), p * 1.12, .014, up=(1, 0, .22 if i % 2 else -.22))
    if hem:
        s.box(hem, (0, top - h + .02, 0), (w * (1 - gather), .035, depth * 2 + .02))


def drape(w, q, n, m, ink, at, thick=.008, far=None, then=None):
    """一张软布。q(a, t) 给出布面上的点（世界坐标），a 横着、t 顺着垂下来，都是 0..1；切成 n 条、m 截，每一小块照四角斜切一片，和邻块共一条边：褶子是折过去的，不是一条条木片。

    ink(i, j) 给出第 i 条第 j 截的料，给 None 就是破了；at 是取光的点，要落在空气格里。
    far=(几条, 几截, 几格)：五格以外换成同一张布切得粗些的样子，那么多格以内望得见就在，一片不少；then=(几条, 几截, 几格)：过了这么多格再粗一档。
    小片到了七八格外就挑不上，布会散成几条带子，甚至整幅不见（kit/afar.py）
    """
    n0 = len(w.displays)
    _cloth(w, q, n, m, ink, at, thick)
    if far:
        def rough(k, g):
            return lambda one: _cloth(one, q, k, g, lambda i, j: ink(int((i + .5) * n / k), int((j + .5) * m / g)), at, thick * 2.5)
        afar.twin(w, n0, 5, far[2], rough(*far[:2]), then=then and (then[2], rough(*then[:2])))


def _cloth(w, q, n, m, ink, at, thick):
    P = np.array([[q(i / n, j / m) for j in range(m + 1)] for i in range(n + 1)], float)
    for i, j in np.ndindex(n, m):
        a, b, c, d = P[i, j], P[i + 1, j], P[i, j + 1], P[i + 1, j + 1]
        ex, ey, st = (b - a + d - c) / 2, (c - a + d - b) / 2, ink(i, j)
        up = np.cross(ex, ey)
        if st and np.linalg.norm(up) > 1e-6:
            up *= (thick + .0008 * ((i + 2 * j) % 4)) / np.linalg.norm(up)   # 相邻几片厚薄差一点点，搭着的地方不抢面
            ex, ey = ex * 1.06, ey * 1.06
            F.affine(w, (a + b + c + d) / 4 - (ex + ey + up) / 2, ex, ey, up, st, anchor=at)


def crease(a, n, full, wide):
    """打褶：一幅展开 full 宽的布收到 wide 宽，打 n 个褶。返回横向 a（0..1）处往外鼓多少（正负各半）——收得越紧，褶子越深"""
    deep = math.sqrt(max((full / n / 2) ** 2 - (wide / n / 2) ** 2, 0)) / 2
    return deep * max(-1., min(1., 1.45 * math.sin(2 * math.pi * n * a + math.pi / 4)))


def blind(fr, a, b, top, z, drop, cane=(("stripped_oak_wood[axis=x]", .6), ("stripped_spruce_wood[axis=x]", .4)), roll=.15, tilt=0., cord="red_terracotta", anchor=None):
    """竹帘：细篾一根一根横着编，隔半米一道经线；上头一根竿，放下来 drop 米，余下的卷在帘脚，两根绳兜着。

    a、b 是两头（局部 x），top 是竿的高度，cane 是（篾色，占几成）——新篾发青，旧篾发黄，日头晒久了发褐
    """
    r, L = rand("竹帘", a, b), b - a
    s = Spot(fr, (a + b) / 2, top, z, 0, roll=tilt, anchor=anchor or ((a + b) / 2, top - .8, z + .4))
    s.box("stripped_dark_oak_wood[axis=x]", (0, 0, 0), (L + .10, .045, .045), pitch=45)
    for i in range(int(drop / .031)):
        s.box(pick(r, cane), (r.normal(0, .004), -.036 - .031 * i, .003 * (i % 2)), (L - .02, .0245, .009))
    y = -.03 - drop - roll * .45
    for i, turn, t in F.slices(roll, 3):                                     # 帘脚那一卷
        s.box(cane[i % len(cane)][0], (0, y, .02), (L + .004 * i, roll, t), pitch=turn)
    n = max(2, round(L / .55))
    for i in range(n):                                                       # 经线，和卷上勒的两道
        x = -L / 2 + L * (i + .5) / n
        if drop > .05:
            s.box("brown_terracotta", (x, -.02 - drop / 2, .010), (.014, drop, .006))
    for q in (-1, 1):
        x = q * L * .30
        s.box(cord, (x, y / 2 - .02, .026), (.012, -y + .06, .008))
        s.rim_up(cord, (x, y, .02), .012, roll + .028, .012, roll + .02)
        s.box(cord, (x, y - roll * .5 - .10, .02), (.022, .17, .022))


def dresser(s, w=1.02, d=.50, h=.76, wood=WARM):
    """镜台：一张小桌两只抽屉，桌上支着折镜架，铜镜斜对着人，前头一只开着的奁。「照臺兒未收展」（尋夢）"""
    s.box(wood, (0, h - .018, 0), (w, .036, d))
    s.box(wood, (0, h - .105, 0), (w - .06, .130, d - .06))
    x, z = w / 2 - .035, d / 2 - .035
    for a in (-1, 1):
        s.box("birch_planks", (a * w * .235, h - .105, d / 2 - .028), (w * .41, .098, .012))
        s.box(BRASS, (a * w * .235, h - .108, d / 2 - .016), (.050, .012, .014))
        s.box(wood, (0, .22, a * z), (w - .06, .026, .022))
        for b in (-1, 1):
            s.bend(wood, [(a * x, h - .03, b * z), (a * x, .10, b * z), (a * (x + .010), 0, b * (z + .010))], .044, .034, ext=.05, up=(0, 0, 1))
    m = s.on(0, h, -.085)                                                    # 镜架与镜
    m.rim(wood, (0, .030, .02), .40, .25, .022, .050)
    m.box("cherry_planks", (0, .022, .02), (.36, .030, .21))
    g = m.on(0, .055, .035, pitch=-17)
    for a in (-1, 1):
        g.bar(wood, (a * .165, 0, 0), (a * .165, .36, 0), .018, up=(1, 0, 0))
    g.bar(wood, (-.185, .355, 0), (.185, .355, 0), .018)
    g.bar(wood, (-.165, .030, 0), (.165, .030, 0), .018)
    c = g.on(0, .190, .012, pitch=90)
    c.round("polished_blackstone", (0, 0, 0), .290, .012, 4)
    c.round(BRASS, (0, .008, 0), .276, .006, 4)
    c.round("light_gray_concrete", (0, .0125, 0), .248, .003, 4)             # 磨亮的镜面
    c.box("white_concrete", (.040, .0150, .035), (.012, .0015, .110), 38)
    for u, t, k, st in ((-.36, .10, .075, "white_concrete"), (-.27, .15, .055, "pink_terracotta"), (.38, .06, .070, CELADON)):                 # 粉盒、胭脂盒
        s.round(st, (u, h + .020, t), k, .036, 3)
        s.round(st, (u, h + .043, t), k * 1.06, .012, 3)
    b = s.on(.26, h, .13, 14)                                                # 梳子、一支钗
    b.box("dark_oak_planks", (0, .008, 0), (.110, .010, .018))
    for i in range(7):
        b.box("dark_oak_planks", (-.045 + .015 * i, .007, .024), (.006, .006, .034))
    s.on(-.05, h, .185, -24).bar("yellow_terracotta", (-.07, .006, 0), (.07, .006, 0), .006)


def canopy_bed(s, w=2.06, d=1.46, h=2.12, wood=WARM, drape=CLOTH, quilt="pink_terracotta", seed=0):
    """架子床：六柱，三面矮栏，顶上一圈挂檐，帐子两边钩起。「琢細如竹」的式样，《長物志》卷六说宜闺阁中；不用飘檐拔步，也不用卍字栏"""
    x, z, g = w / 2 - .03, d / 2 - .03, .44
    s.box(wood, (0, g - .035, 0), (w, .070, d))
    s.box(wood, (0, g - .085, 0), (w - .06, .040, d - .06))
    s.box("birch_planks", (0, g + .004, 0), (w - .10, .010, d - .10))
    for a in (-1, 1):
        s.box(wood, (0, g - .140, a * (z - .01)), (w - .16, .075, .024))
        s.box(wood, (a * (x - .01), g - .140, 0), (.024, .075, d - .16))
        for b in (-1, 1):
            s.bend(wood, [(a * x, g - .10, b * z), (a * (x + .006), .10, b * (z + .006)), (a * (x - .016), 0, b * (z - .016))], .076, .062, ext=.05, up=(0, 0, 1))
            s.box(wood, (a * x, (g + h) / 2, b * z), (.042, h - g, .042))
        s.box(wood, (a * w * .24, (g + h) / 2, z), (.040, h - g, .040))
    s.rim(wood, (0, h - .02, 0), w + .05, d + .05, .060, .045)
    s.box("birch_planks", (0, h - .008, 0), (w - .06, .012, d - .06))
    for a in (-1, 1):                                                        # 挂檐：两道枋夹一排矮柱
        s.box(wood, (0, h - .20, a * z), (w - .06, .026, .026))
        s.box(wood, (a * x, h - .20, 0), (.026, .026, d - .06))
        for i in range(1, 12):
            s.box(wood, (-x + 2 * x * i / 12, h - .120, a * z), (.016, .140, .016))
        for i in range(1, 8):
            s.box(wood, (a * x, h - .120, -z + 2 * z * i / 8), (.016, .140, .016))

    def rail(c, ln, turn):                                                   # 矮栏：柳条变井字
        p = s.on(c[0], g, c[1], turn)
        for y in (.030, .345):
            p.box(wood, (0, y, 0), (ln, .028, .030))
        for i in range(1, max(3, round(ln / .09))):
            p.box(wood, (-ln / 2 + ln * i / max(3, round(ln / .09)), .188, 0), (.014, .290, .016))
        for y in (.110, .265):
            p.box(wood, (0, y, 0), (ln, .014, .018))
    rail((0, -z), w - .10, 0)
    for a in (-1, 1):
        rail((a * x, 0), d - .10, 90)
        rail((a * (x + w * .24) / 2, z), x - w * .24 - .04, 0)
    # 帐子：四面打褶，前头两幅往两边钩
    top = h - .055
    s.on(0, 0, -z + .030).box(drape, (0, (top + g + .06) / 2, 0), (w - .10, top - g - .06, .010))
    cloth(s.on(0, 0, -z + .052), w - .12, top - g - .02, drape, 14, .016, top=top, seed=seed + 7)
    for a in (-1, 1):
        s.box(drape, (a * (x - .045), (top + g + .06) / 2, -.02), (.004, top - g - .06, d - .13))                                                 # 褶当中夹一层，褶缝不透光
        cloth(s.on(a * (x - .045), 0, -.02, 90), d - .12, top - g - .02, drape, 9, .018, top=top, seed=seed + a)
        cloth(s.on(a * (x - .235), 0, z - .055), .42, .74, drape, 6, .024, top=top, gather=.45, seed=seed + 3 * a)
        cloth(s.on(a * (x - .115), 0, z - .055), .21, .86, drape, 4, .024, top=top - .72, gather=-.25, seed=seed + 5 * a)
        hook = [(a * (x - u), top - v, z - .021) for u, v in ((-.004, .690), (.110, .742), (.235, .752), (.262, .722))]                            # 帐钩
        s.bend(BRASS, hook, .011, .009, ext=.3)
        s.bar("pink_terracotta", (a * (x - .235), top - .75, z - .018), (a * (x - .240), top - .95, z - .014), .014, up=(0, 0, 1))
    # 褥、被、枕
    s.box("white_concrete", (0, g + .040, 0), (w - .16, .060, d - .16))
    for i in range(3):
        s.box(quilt if i != 1 else "white_terracotta", (x - .46, g + .100 + .055 * i, -z + .28), (.80, .050, .36 - .02 * i))                       # 叠好的被
    bolster(s.on(-x + .34, g + .070, -.02, 90), ln=.46, d=.13, cloth="cherry_planks", end="pink_terracotta")


def clothes_rack(s, w=1.44, h=1.56, wood=WARM):
    """衣桁：两根立柱、抱鼓脚，搭脑两头挑出去，搭着两件衣裳。「衣桁前，妝閣畔，畫屏間」（尋夢）"""
    x = w / 2 - .10
    for a in (-1, 1):
        s.box(wood, (a * x, h / 2, 0), (.040, h - .04, .036))
        s.box(wood, (a * x, .030, 0), (.056, .060, .44))
        for b in (-1, 1):
            s.box(wood, (a * x, .140, b * .070), (.026, .190, .070), pitch=b * 20)
        s.bend(wood, [(0, h, 0), (a * w * .36, h, 0), (a * w * .46, h + .012, 0), (a * w * .52, h + .050, 0)], .036, .030)
    for y in (.46, .98):
        s.bar(wood, (-x, y, 0), (x, y, 0), .026, .024)
    s.box(wood, (0, .72, 0), (2 * x - .04, .016, .018))
    robe = s.on(-w * .19, h + .022, 0)                                       # 一领褙子，两面都垂下来
    for q in (-1, 1):
        cloth(robe.on(0, 0, q * .032), .56, .98 if q > 0 else .74, "cherry_planks", 7, .014, seed=2 + q, hem="pink_terracotta" if q > 0 else None)
    robe.box("cherry_planks", (0, .002, 0), (.56, .012, .090))
    scarf = s.on(w * .27, h + .022, 0)
    for q in (-1, 1):
        cloth(scarf.on(0, 0, q * .030), .24, .62 if q > 0 else .88, CLOTH, 4, .012, seed=8 + q)
    scarf.box(CLOTH, (0, .002, 0), (.24, .012, .085))


def embroidery(s, w=.84, d=.52, h=.74, wood=WARM):
    """绣绷：两只三脚架搁着一副绷子，素绫上绣了半枝，线头还垂着。「炷盡沉煙，拋殘繡線」（驚夢）"""
    for a in (-1, 1):
        u = a * (w / 2 - .06)
        for b in (-1, 1):
            s.bar(wood, (u, h - .03, b * .10), (u, 0, b * .22), .030, .026, up=(1, 0, 0))
        s.bar(wood, (u, h - .02, -.23), (u, h - .02, .23), .030, .034)
        s.bar(wood, (u, .20, -.175), (u, .20, .175), .020)
    p = s.on(0, h + .010, .02, pitch=7)
    for b in (-1, 1):
        p.bar(wood, (-w / 2 - .05, 0, b * (d / 2 - .02)), (w / 2 + .05, 0, b * (d / 2 - .02)), .032, .036)
        p.bar(wood, (b * (w / 2 - .02), .003, -d / 2), (b * (w / 2 - .02), .003, d / 2), .016, .026)
    p.box("white_concrete", (0, .004, 0), (w - .10, .004, d - .09))
    for (a, b), (c, e), t, st in (((-.24, .12), (-.06, .03), .008, "green_terracotta"), ((-.06, .03), (.10, -.09), .007, "green_terracotta"), ((-.06, .03), (.02, .10), .006, "moss_block")):
        p.bar(st, (a, .0072, b), (c, .0072, e), .002, t)
    for u, t, k, st in ((.10, -.09, .046, "pink_terracotta"), (.135, -.055, .038, "cherry_planks"), (.065, -.060, .038, "cherry_planks"), (.02, .10, .034, "pink_terracotta"),
                        (-.13, .035, .040, "green_terracotta"), (-.03, -.02, .036, "moss_block"), (-.17, .115, .034, "moss_block")):
        p.box(st, (u, .0078, t), (k, .002, k * .8), 35)
    for u, st, k in ((.22, "pink_terracotta", .20), (.27, "clay", .27), (.31, "yellow_terracotta", .17)):                                          # 垂下来的线
        p.bend(st, [(u, .010, d / 2 - .05), (u + .01, .012, d / 2 + .012), (u + .012, -k, d / 2 + .026)], .005, .004, up=(1, 0, 0))
    p.on(-.30, .008, -.12, 30).bar("yellow_terracotta", (-.02, .004, 0), (.03, .004, 0), .003)


def basket(s, w=.30, state="stripped_oak_wood[axis=x]"):
    """针线笸箩：几团线"""
    s.round(state, (0, .035, 0), w, .070, 4)
    s.round("stripped_spruce_wood[axis=x]", (0, .072, 0), w * 1.04, .012, 4)
    for u, t, st in ((-.05, .02, "pink_terracotta"), (.05, .045, "clay"), (.03, -.05, "yellow_terracotta"), (-.045, -.055, "green_terracotta")):
        s.round(st, (u, .085, t), .070, .044, 3)


def brazier(s):
    """薰笼：铜盆上罩一只竹编的笼子，空着没生火"""
    s.round(BRONZE, (0, .07, 0), .40, .10, 4)
    for q in range(3):
        a = math.radians(30 + 120 * q)
        s.box(BRONZE, (.15 * math.cos(a), .02, .15 * math.sin(a)), (.04, .05, .04), 30)
    for q in range(12):
        c, e = math.cos(math.radians(30 * q)), math.sin(math.radians(30 * q))
        s.bend("stripped_oak_wood[axis=x]", [(k * c, y, k * e) for k, y in ((.20, .10), (.21, .28), (.12, .42), (0, .46))], .012, .010, up=(e, 0, -c))
    for y, k in ((.14, .42), (.28, .43), (.40, .29)):
        for q in range(8):
            c = s.on(0, y, 0, 45 * q)
            c.box("stripped_oak_wood[axis=x]", (0, 0, k / 2), (k * .42, .012, .010))
