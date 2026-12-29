"""山面：歇山、悬山、硬山的两头。歇山好看就好看在这里。

从外往里数：排山的一溜瓦头滴水、博风板、挂在尖上的悬鱼、遮檩头的惹草、挑出来的檩头和椽子、收进去半米多的山花。
博风与垂脊都顺着瓦面弯，半米一节；山脚横一道赶宕脊，垂脊脚下压一只纹座，戗脊从座下伸出去。
1617 年刻本《牡丹亭》里的绣房就是歇山，山花上悬着鱼；《長物志》说鴟吻一类「須如古式為之」。
各座的山花一处一样，花样写在 STYLES 里；座次是这回分派的，原文没有说。
"""

import math
from functools import lru_cache

import numpy as np

from core.rand import rng as rand
from kit import fine as F
from kit import wall as W

WOOD, PLAIN = "stripped_dark_oak_wood[axis=x]", "smooth_quartz"
BRICK = ("polished_andesite", "polished_andesite", "stone", "andesite")     # 砖博风：一块方砖一节
LINE = "light_gray_concrete_powder"                                         # 砖线脚、灰塑：比粉墙深一档，看得出是凸出来的

# face 山花面：fen 粉面 / ban 竖板压缝条 / su 素板 / tou 透空 / jia 梁架嵌粉壁 / juan 灰塑卷草；brick 砖博风（山面砌平，不挑出）；hang 悬鱼的样子；grass 惹草
STYLES = {
    "fen": dict(face="fen", hang="fish"),
    "ban": dict(face="ban", hang="fish"),                                   # 翠轩：竖条木板
    "juan": dict(face="juan", hang="ruyi", brick=True),                     # 远香堂：砖博风，灰塑卷草
    "tou": dict(face="tou", hang="fish", worn=True),                        # 水阁：山花透空，露着檩头和梁架，板也掉过
    "yun": dict(face="fen", hang="cloud"),                                  # 庵：云纹悬鱼
    "su": dict(face="su", hang="drop", k=.74),                              # 石舫：素板；屋面小，样样小一号
    "jia": dict(face="jia", hang="fish"),                                   # 悬山：梁架露在粉壁上
    "ying": dict(face="ying", hang=None, brick=True),                       # 硬山：砖博风，尖上一块灰塑
}


# ─────────────────────────── 花样：a 往右，b 往上，都是米 ───────────────────────────

def _in(a, b, *discs):
    return any((a - x) ** 2 + (b - y) ** 2 <= r * r for x, y, r in discs)


def fish(a, b):
    """悬鱼：一尾倒挂的鱼。上面一朵小如意接着博风，两鳍外翻，尾巴分叉上卷"""
    a = abs(a)
    if _in(a, b, (.0, -.19, .016), (.055, -.235, .017)) or .012 < a < .030 and -.52 < b < -.33:       # 眼，脊线两边各锯一道缝
        return False
    head = a < .035 or _in(a, b, (.055, -.06, .055), (0, -.11, .07))
    body = b < -.12 and (a / .125) ** 2 + ((b + .34) / .235) ** 2 < 1
    fin = _in(a, b, (.15, -.30, .062)) and not _in(a, b, (.175, -.265, .038)) or .09 < a < .16 and abs(b + .335) < .022
    tail = -.80 < b < -.50 and .02 + (-.55 - b) * .15 < a < .05 + (-.55 - b) * .74 or _in(a, b, (.175, -.735, .052)) and not _in(a, b, (.165, -.705, .022))
    return -.80 < b < 0 and (head and b > -.18 or body or fin or tail)


def cloud(a, b):
    """云纹悬鱼：三朵如意云叠着往下垂，收成一个尖"""
    a = abs(a)
    for x, y, r in ((.155, -.20, .058), (.115, -.43, .045)):                 # 云头里的卷：锯掉一圈，留着心子
        q = math.hypot(a - x, b - y)
        if r - .022 < q < r and not (a < x and b < y):
            return False
    if _in(a, b, (0, -.315, .026)):
        return False
    lobes = _in(a, b, (0, -.12, .105), (.155, -.20, .10), (.115, -.43, .082), (.05, -.30, .10), (0, -.55, .07))
    return -.80 < b < 0 and (a < .035 and b > -.1 or lobes or b < -.5 and a < .062 * (b + .80) / .28)


def ruyi(a, b):
    """如意头：灰塑、砖雕都用它"""
    a = abs(a)
    for x, y, r in ((.17, -.155, .062),):
        q = math.hypot(a - x, b - y)
        if r - .024 < q < r and not (a < x and b < y):
            return False
    lobes = _in(a, b, (0, -.10, .10), (.17, -.155, .105), (.07, -.24, .10), (0, -.33, .065))
    return -.52 < b < 0 and (lobes or b < -.33 and a < .05 * (b + .52) / .19)


def big_ruyi(a, b):
    return ruyi(a * .8, b * .8)


def drop(a, b):
    """素悬鱼：一块两头收尖、腰里略鼓的木板"""
    a = abs(a)
    return -.62 < b < 0 and not _in(a, b, (0, -.24, .022)) and a < (.045 if b > -.10 else .045 + .085 * math.sin(math.pi * min((-.10 - b) / .40, 1)) if b > -.50 else .045 * (b + .62) / .12)


def grass(a, b):
    """惹草：遮檩头的一片云头，上沿平，下沿三瓣"""
    a = abs(a)
    q = math.hypot(a - .165, b + .075)
    if .030 < q < .052 and not (a < .165 and b < -.075):
        return False
    return b < 0 and _in(a, b, (.165, -.055, .085), (.055, -.09, .10), (0, -.175, .055))


def nub(a, b):
    """博风的下端：不平切，收成一个云头。a 顺坡往下，b 往上，板的上沿是 0"""
    return a >= 0 and (_in(a, b, (.02, -.25, .125), (.15, -.155, .115), (.245, -.065, .065)) or b > -.24 and a < .10 or b > -.13 and a < .20) and b <= 0


def _limb(P):
    """一条粗细渐变的弯身子：P 是 (a, b, 半径) 的一串点"""
    def inside(a, b):
        for (x0, y0, r0), (x1, y1, r1) in zip(P, P[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = min(max(((a - x0) * dx + (b - y0) * dy) / (dx * dx + dy * dy), 0), 1)
            if math.hypot(a - x0 - t * dx, b - y0 - t * dy) < r0 + (r1 - r0) * t:
                return True
        return False
    return inside


_GILL = _limb(((-.30, .30, .13), (-.05, .36, .15), (.10, .56, .11), (.16, .82, .07)))
_BODY = _limb(((-.52, .30, .17), (-.18, .30, .235), (.10, .50, .20), (.20, .82, .150), (.06, 1.12, .115), (-.20, 1.20, .085), (-.34, 1.04, .050), (-.25, .93, .030)))


def chi_wei(a, b):
    """脊端卷尾：口衔着脊，身子立起来，尾巴朝里一卷。a 往外，b 往上"""
    if _in(a, b, (-.30, .40, .034)) or a < -.44 and abs(b - .22) < .045 + .25 * (-.44 - a) or abs(math.hypot(a + .30, b - .40) - .075) < .013:      # 眼、口、眉
        return False
    fin = any(_in(a, b, (x, y, r)) and not _in(a, b, (x + .02, y + .06, r * .8)) for x, y, r in ((.33, .52, .10), (.37, .80, .10), (.24, 1.12, .10)))
    return b > 0 and (_BODY(a, b) or fin or a < .16 and b < .12)


_WEN = ("111111", "100001", "101101", "001101", "111001", "111111")


def wen_tou(a, b):
    """纹头脊：回纹一转，方方正正地收住"""
    i, j = math.floor(a / .13), math.floor(b / .13)
    return 0 <= i < 6 and 0 <= j < 6 and _WEN[5 - j][i] == "1"


def _ganzhe(a, b):
    """甘蔗脊的头：一小块方方的回纹"""
    return 0 <= a < .39 and 0 <= b < .34 and not (.09 < a < .30 and .09 < b < .17) and not (.21 < a < .30 and .09 < b < .26)


# 脊端蹲坐的小兽，a 往外，b 往上。身、腿、颚、尾是斜放的方料：(起 a, b, 止 a, b, 宽, 厚, 往两边分开多少)
BEAST = ((-.14, .19, .05, .43, .25, .20, 0), (.02, .30, .085, .50, .20, .19, 0), (.06, .46, .10, .62, .18, .17, 0),                              # 身、胸、颈
         (.105, .38, .140, .05, .080, .070, .068), (.100, .027, .215, .027, .054, .080, .068), (-.17, .027, .045, .027, .054, .070, .095),       # 前腿、前爪、后爪
         (.13, .655, .275, .628, .078, .130, 0), (.12, .580, .232, .552, .046, .110, 0),                                                         # 张着的口
         (-.19, .07, -.305, .150, .080, .075, 0), (-.285, .125, -.345, .280, .074, .070, 0), (-.347, .255, -.310, .410, .066, .064, 0), (-.318, .385, -.245, .470, .056, .058, 0))
TUFTS = ((.085, .69, -.02, .845, .075, .035, .055), (.09, .70, -.105, .775, .115, .13, 0), (.06, .615, -.155, .660, .125, .15, 0), (.03, .525, -.190, .540, .125, .16, 0),
         (-.02, .435, -.215, .420, .115, .16, 0), (-.265, .440, -.215, .655, .095, .055, 0))                                                     # 菱形的薄片：耳、鬃、尾尖
KNOBS = ((-.12, .155, .28, .20, 0), (-.095, .165, .20, .050, .095), (.105, .650, .205, .175, 0))                                               # 八角的 (a, b, 对边距, 厚, 分开)：臀、腿根、头


HANG = {"fish": (fish, (-.26, .26, -.81, 0)), "cloud": (cloud, (-.27, .27, -.81, 0)), "ruyi": (ruyi, (-.29, .29, -.53, 0)), "drop": (drop, (-.14, .14, -.63, 0))}


# ─────────────────────────── 顺着瓦面走的线 ───────────────────────────

@lru_cache
def _sized(shape, k):
    return shape if k == 1 else lambda a, b: shape(a / k, b / k)


def arc(sh, d, k=.75):
    """离檐口 d 处的瓦面高，磨掉一格一格的折角"""
    e = sh.n + .5
    f = lambda q: sh.p(min(max(2 * e - q if q > e else q, 0), sh.n))
    w = [(j / 6 * k, 1 - abs(j) / 6.5) for j in range(-6, 7)]
    return sum(f(d + o) * g for o, g in w) / sum(g for _, g in w)


def seam(sh, r0, step=.5):
    """沿山面的斜线每隔 step 米一个点：[(离檐口, 高)]，从山脚到脊"""
    ds = np.arange(r0, sh.n + .5 + 1e-6, .05)
    ds = np.append(ds, sh.n + .5) if ds[-1] < sh.n + .49 else ds
    ys = np.array([arc(sh, d) for d in ds])
    L = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ds), np.diff(ys)))])
    q = np.linspace(0, L[-1], max(1, round(L[-1] / step)) + 1)
    return list(zip(np.interp(q, L, ds), np.interp(q, L, ys)))


def _low(r0, s):
    """两坡的起点可以不一样：r0 给一对数时，s 是哪一坡"""
    return r0 if isinstance(r0, (int, float)) else r0[s > 0]


def _z(sh, s):
    return (lambda d: sh.z1 + 1 - d) if s > 0 else (lambda d: sh.z0 + d)


def _vec(sh):
    o = np.array(sh.pt(0, 0, 0), float)
    return lambda *v: np.array(sh.pt(*v), float) - o


def purlins(sh, r0, gap=1.45):
    """檩子的位置：脊檩一根，往下每隔一架一对"""
    e = sh.n + .5
    return [e, *(d for k in range(1, 6) if (d := e - gap * k) > r0 + .75)]


# ─────────────────────────── 做法 ───────────────────────────

def brow(sh, a, side, r0, keep=None):
    """出际：山面挑出去的那一格不用瓦块，换成斜瓦片，侧面看只有薄薄一层；底下是望砖和两根椽。keep 是要留着的瓦块的最高一层（歇山下檐那一圈）。
    悬山没有下檐，出际一直挑到檐口：三根椽照屋里的疏密接着排，檐口立一条瓦口木，和隔壁瓦块的断面一样高，封檐板上头才不透天
    """
    t, low, bare = sh.t, -99 if keep is None else keep, keep is None
    for r in range(r0, sh.n + 1):
        for z in {sh.z0 + r, sh.z1 - r}:
            for y in [y for (x, y, q) in sh.B if (x, q) == (a, z) and y > low]:
                del sh.B[(a, y, z)]
            sh.plated.add((a, z))
    sh.fr.keep_clear(a, sh.y0 + max(low, 0) + 1, sh.z0 + r0, a, sh.y0 + int(sh.top) + 1, sh.z1 - r0)       # 树冠见空就长，别伸进檐下
    y, v = lambda d: sh.p(min(d, sh.n)), _vec(sh)
    cuts = [r0, *(r for r in range(r0 + 1, sh.n) if sh._bend(r)), sh.n, sh.n + .5]
    for s in (-1, 1):
        z = _z(sh, s)
        for r in [*range(r0, sh.n), sh.n]:
            e = min(r + 1, sh.n + .5)
            mid, ez = (a + .5, (y(r) + y(e)) / 2, (z(r) + z(e)) / 2), (0, y(e) - y(r), z(e) - z(r))
            sh._plate(mid, (1.0, 0, 0), ez, .17, 0, sh.shown(a, sh.z0 + r if s < 0 else sh.z1 - r))
        for p, q in zip(cuts, cuts[1:]):
            mid, ez = (a + .5, (y(p) + y(q)) / 2, (z(p) + z(q)) / 2), (0, y(q) - y(p), z(q) - z(p))
            sh._plate(mid, (1.0, 0, 0), ez, .03, -.17, "light_gray_concrete_powder", lit=-.6)
            for o in (.375, .625, .875) if bare else (.27, .66):
                x = a + (1 - o if side > 0 else o)
                sh.stick((x, y(max(p, .07)) - .24, z(max(p, .07))), (x, y(q) - .24, z(q)), .075, .075, t.wood + "_planks")       # 檐口的椽头缩在瓦口木后面
            x = a + (0 if side > 0 else 1) - side * .006                     # 隔壁的瓦块是台阶形的，凹处低半格：立一条瓦色的边，山花的粉面不从凹处冒出来
            F.affine(sh.fr.w, sh.pt(x - .005, y(p) - .52, z(p)), v(0, y(q) - y(p), z(q) - z(p)), v(0, .38, 0), v(.010, 0, 0), t.whole(sh.shown(a, sh.z0 + p if s < 0 else sh.z1 - p)),
                     anchor=sh.pt(a + .5 - side, (y(p) + y(q)) / 2 + .6, (z(p) + z(q)) / 2))
        if bare:
            F.box(sh.fr, sh.shown(a, sh.z0 if s < 0 else sh.z1) + "_slab[type=bottom]", (a + .5, sh.y0 + .5, z(.037)), (1, 1, .08), anchor=(a + .5, sh.y0 + .3, z(-.5)))


def heads(sh, side, edge, back, r0, state=WOOD):
    """檩头：从山花面里伸出来，顶到博风背后。两件方料错 45 度，看着是圆的"""
    for d in purlins(sh, r0):
        y = sh.p(min(d, sh.n)) - .38
        for s in (-1, 1) if d < sh.n + .4 else (1,):
            z = _z(sh, s)(d)
            p, q = sh.pt(edge - side * back, y, z), sh.pt(edge - side * .03, y, z)
            for up in ((0, 1, 0), _vec(sh)(0, .7071, .7071)):
                F.bar(sh.fr.w, p, q, .165, .165, state, up=up, anchor=sh.pt(edge - side * .3, y - .35, z))


def drip(w, k, c, u, n, out, state, anchor, size=(.24, .085, .055)):
    """排山的一件，k 是第几件：单数是盖瓦的瓦头，双数是两垄当中挂下来的滴水。

    c 是瓦边上的一点；u 顺坡往上、n 离开瓦面、out 朝山面外头，都是单位向量。size = (瓦头往里压多长, 往外探多少, 滴水离瓦边多远)
    """
    back, fore, off = size
    if k % 2:
        F.bar(w, c - out * back, c + out * fore, .10, .14, state, up=n, anchor=anchor)
    else:
        q, c = (u + n) / math.sqrt(2), c - n * .045 + out * off
        F.bar(w, c - q * .08, c + q * .08, .16, .03, state, up=(n - u) / math.sqrt(2), anchor=anchor)


def tiles(sh, edge, side, r0, pitch=1 / 3):
    """排山：顺着山边一溜瓦头，瓦头之间挂滴水"""
    t, v = sh.t, _vec(sh)
    out = v(side, 0, 0)
    for s in (-1, 1):
        z, pts = _z(sh, s), seam(sh, _low(r0, s) - .1, pitch / 2)
        for k in range(1, len(pts) - 1):
            (d0, y0), (d1, y1) = pts[k - 1], pts[k + 1]
            u = v(0, y1 - y0, z(d1) - z(d0))
            u = u / np.linalg.norm(u)
            n = np.cross(u, v(1, 0, 0))
            n = n if n[1] > 0 else -n
            d, y = pts[k]
            drip(sh.fr.w, k, np.array(sh.pt(edge, y + .02, z(d))), u, n, out, t.pale if k % 2 and (k * 7 + s) % 11 < 3 else t.curve, sh.pt(edge + side * .6, y - .1, z(d)))


def board(sh, edge, side, r0, style, seed=0):
    """博风：木的一条弯板，下端收成云头，檩头的地方挂惹草、钉梅花钉；砖的是两道拔檐、一溜方砖、一道收边"""
    w, v = sh.fr.w, _vec(sh)
    r, g = rand("博风", seed, side), style.get("k", 1.)
    brick, hang = style.get("brick"), style.get("hang")
    out = lambda y, z: sh.pt(edge + side * .7, y, z)
    lost = set()
    if style.get("worn"):
        lost = {(1, 1), (1, 2)} if side > 0 else {(-1, 2)}                    # 掉了一截，挨着塌角的一头掉得多
    for s in (-1, 1):
        z, pts, n0 = _z(sh, s), seam(sh, _low(r0, s), .40 if brick else .5), len(w.displays)

        def lay(p, q, drop, tall, x0, x1, state, ext=.012, z=z):
            (d0, y0), (d1, y1), x = p, q, edge + side * (x0 + x1) / 2
            F.bar(w, sh.pt(x, y0 - drop, z(d0)), sh.pt(x, y1 - drop, z(d1)), tall, x1 - x0, state, anchor=out((y0 + y1) / 2 - .3, z((d0 + d1) / 2)), ext=ext)
        long = pts if lost else F.fair(pts, .010)
        for k, (p, q) in enumerate(zip(long, long[1:])):
            if brick:
                lay(p, q, .075, .06, -.05, .13, LINE)
                lay(p, q, .145, .06, -.05, .085, LINE)
                lay(p, q, .55, .045, -.05, .060, LINE)
            elif (s, k) not in lost:
                lay(p, q, .055 + .20 * g, .40 * g, -.035, .035 + .0015 * (k % 2), WOOD)
                lay(p, q, .075, .045, -.035, .055, WOOD)
        for k, (p, q) in enumerate(zip(pts, pts[1:]) if brick else ()):       # 一溜方砖
            lay(p, q, .355, .35, -.05, .035 + .002 * (k % 2), BRICK[int(r.integers(len(BRICK)))], 0)
        F.whole(w.displays[n0:], one=n0 + 1)                                  # 少一节就露出一截白灰
        if brick:
            continue
        (d0, y0), (d1, y1) = pts[0], pts[1]
        u = v(0, y0 - y1, z(d0) - z(d1))
        u = u / np.linalg.norm(u)
        n = np.cross(u, v(1, 0, 0))
        n = n if n[1] > 0 else -n
        o = np.array(sh.pt(edge, y0 - .06, z(d0))) - n * .01
        F.cut(w, _sized(nub, g), (0, .32 * g, -.38 * g, 0), o, u, n, .07, WOOD, .03, out(y0 - .3, z(d0)))
        for d in purlins(sh, _low(r0, s)):
            if d > sh.n + .4:
                continue
            y, e = arc(sh, d), (arc(sh, d + .1) - arc(sh, d - .1)) / .2
            u = v(0, e, z(1) - z(0)) / math.hypot(1, e)
            n = np.cross(u, v(1, 0, 0))
            n = n if n[1] > 0 else -n
            o = np.array(sh.pt(edge + side * .062, y, z(d)))
            a = out(y - .5, z(d))
            if style.get("grass", True) and not (style.get("worn") and s > 0):
                F.cut(w, grass, (-.26, .26, -.24, 0), o - n * .40, u, n, .045, WOOD, .04, a)
            for q in (u, (u + n) / math.sqrt(2)):                            # 梅花钉：两片错开 45 度，远看是一朵
                F.bar(w, o - n * .25 - q * .036, o - n * .25 + q * .036, .072, .045, "polished_deepslate", up=np.cross(v(1, 0, 0), q), anchor=a)
    if hang:
        shape, box = HANG[hang]
        y, zc = arc(sh, sh.n + .5) - (.50 if brick else .32), sh.zc + .5
        o = sh.pt(edge + side * (.05 if brick else .085), y, zc)
        F.cut(w, _sized(shape, g), tuple(e * g for e in box), o, v(0, 0, 1), (0, 1, 0), .05, LINE if brick else WOOD, .03, out(y - .4, zc))


def truss(sh, x, side, r0, foot, state=WOOD, deep=.12, base=True):
    """山面的梁架：一层一层短下去的梁，梁背上的矮柱，尖上的脊瓜柱"""
    w, zc = sh.fr.w, sh.zc + .5
    out = x + side * .5
    ds = purlins(sh, r0)
    ys = [sh.p(min(d, sh.n)) - .44 for d in ds]
    low = foot
    for k in range(len(ds) - 1, 0, -1):
        half, y = zc - _z(sh, -1)(ds[k]), ys[k] - .20
        for s in (-1, 1):
            if y - low > .1:
                F.bar(w, sh.pt(x, low - .02, zc + s * half), sh.pt(x, y, zc + s * half), deep, .18, state, up=(0, 0, 1), anchor=sh.pt(out, (low + y) / 2, zc + s * half))
        n = max(1, round(half * 2 / 1.0))
        if base or k < len(ds) - 1 or y - foot > .3:
            for j in range(n):
                p, q = zc - half - .16 + (2 * half + .32) * j / n, zc - half - .16 + (2 * half + .32) * (j + 1) / n
                F.bar(w, sh.pt(x, y + .02, p), sh.pt(x, y + .02, q), .25, deep + .02, state, anchor=sh.pt(out, y, (p + q) / 2))
            low = y + .14
    F.bar(w, sh.pt(x, low - .02, zc), sh.pt(x, ys[0] + .06, zc), deep, .20, state, up=(0, 0, 1), anchor=sh.pt(out, (low + ys[0]) / 2, zc))


def boards(sh, x, side, r0, foot, kind, seed=0):
    """木山花：竖板一块挨一块，ban 还在缝上压一道细条；下端插在赶宕脊后面"""
    w, zc, e = sh.fr.w, sh.zc + .5, sh.n + .5
    v, r = _vec(sh), rand("山花板", seed, side)
    wide = .25 if kind == "ban" else .40
    half = next(e - d for d in np.arange(r0 - .5, e, .05) if sh.p(max(d, 0)) - .12 > foot)
    m = max(2, 2 * round(half / wide))
    y = lambda c: sh.p(min(e - abs(c), sh.n)) - .12
    mats = ("stripped_dark_oak_log",) * 4 + ("dark_oak_log",) if kind == "ban" else ("stripped_spruce_log",) * 5 + ("stripped_dark_oak_log",)
    for j in range(m):
        a, b = -half + 2 * half * j / m, -half + 2 * half * (j + 1) / m
        top = max(y(a), y(b))
        h = top - foot + .05
        mat = mats[int(r.integers(len(mats)))] + "[axis=y]"
        air = sh.pt(x + side * .4, (y(a) + foot) / 2, zc + (a + b) / 2)
        F.affine(w, sh.pt(x - .02 + .0015 * (j % 2), y(a) - h, zc + a), v(0, y(b) - y(a), b - a), (0, h, 0), v(.04, 0, 0), mat, anchor=air)
        if kind == "ban" and j and y(a) - foot > .1:
            F.bar(w, sh.pt(x + side * .035, foot - .04, zc + a), sh.pt(x + side * .035, y(a) + .02, zc + a), .035, .05, "dark_oak_planks", up=(0, 0, 1), anchor=air)


def scroll(sh, x, side, foot, wide):
    """灰塑卷草：当中一朵如意托着，左右各一条藤，一俯一仰地卷过去，越远越小；藤背上翻出一瓣一瓣的叶。整幅一个号：只剩几笔，就成了一张睁着眼的怪脸"""
    w, zc, n0 = sh.fr.w, sh.zc + .5, len(sh.fr.w.displays)
    n = _vec(sh)(side, 0, 0)
    P = lambda s, a, b: sh.pt(x, foot + b, zc + s * a)

    def put(pts, wd, s, deep=.055):
        F.stroke(w, [P(s, a, b) for a, b in pts], wd, deep, LINE, n, anchor=sh.pt(x + side * .5, foot + pts[0][1] + .1, zc + s * pts[0][0]))
    for s in (-1, 1):
        a, up, r = .26, 1, wide * .150
        while a + r < wide * .90:
            cx, cy = a + r, .50 + (.10 if up > 0 else -.04) - .10 * a / wide
            put(F.spiral(cx, cy, r, r * .20, 180 + up * 30, 180 - up * 520, 18), (.095, .045), s)
            for q, ln in ((8, .34), (52, .42), (96, .40), (140, .30)):       # 叶：从藤背上翻出去，越翻越尖
                t = math.radians(180 - up * q)
                bx, by, k = cx + r * math.cos(t), cy + r * math.sin(t), ln * r / .55
                tx, ty = math.sin(t) * up, -math.cos(t) * up                 # 藤走的方向
                put([(bx + k * (math.cos(t) * o + tx * f), by + k * (math.sin(t) * o + ty * f)) for o, f in ((0, 0), (.42, .26), (.50, .74))], (.11 * r / .5, .02), s, .045)
            a, up, r = a + 1.80 * r, -up, r * .82
    F.cut(w, big_ruyi, (-.36, .36, -.66, 0), P(1, 0, 1.12), _vec(sh)(0, 0, 1), (0, 1, 0), .07, LINE, .03, sh.pt(x + side * .5, foot + .7, zc))
    F.whole(w.displays[n0:], 60, one=n0 + 1)


def beast(sh, x, y, s, k=1.):
    """脊端的立兽：矮矮一只座，上头蹲一只小兽，头朝外（s 是哪一头）。(x, y) 是座底当中。身子各块有厚有薄，腿、耳、爪左右各一，不是锯出来的一片"""
    w, st, zc, v, n0 = sh.fr.w, sh.t.curve, sh.zc + .5, _vec(sh), len(sh.fr.w.displays)
    air, out = sh.pt(x, y + 1.4 * k, zc), v(0, 0, 1)
    at = lambda a, b, o=0.: np.array(sh.pt(x + s * a * k, y + b * k, zc + o * k), float)
    for b0, b1, long, deep in ((0, .08, .50, .36), (.08, .25, .40, .28), (.25, .32, .52, .38)):
        F.bar(w, at(-long / 2, (b0 + b1) / 2), at(long / 2, (b0 + b1) / 2), (b1 - b0) * k, deep * k, st, anchor=air)

    def lay(a0, b0, a1, b1, wide, deep, o, leaf=False):
        for e in (-o, o) if o else (0,):
            p, q = at(a0, b0 + .32, e), at(a1, b1 + .32, e)
            if leaf:
                F.blade(w, p, q - p, out, np.linalg.norm(q - p), wide * k, st, deep * k, air)
            else:
                F.bar(w, p, q, wide * k, deep * k, st, up=F.unit(np.cross(out, q - p)), anchor=air)
    for q in BEAST:
        lay(*q)
    for q in TUFTS:
        lay(*q, leaf=True)
    for a, b, d, deep, o in KNOBS:
        for i, turn, thin in F.slices(d):
            u, r = math.cos(math.radians(turn)) * d / 2, math.sin(math.radians(turn)) * d / 2
            lay(a - u, b - r, a + u, b + r, thin, deep + .0014 * i, o)
    F.whole(w.displays[n0:], one=n0 + 1)


def ridge(sh, a, b, style="wen", k=1.):
    """正脊：攀脊、滚筒、一道瓦条、一排斜立的筑脊瓦、又一道瓦条、顶上盖筒，一层一层砌上去，不到八寸高；两端按样式收头。

    cimao 雌毛 / wen 纹头 / shou 鸱尾卷起（1617 年刻本绣房的「脊端卷尾」）/ zhu 立兽（同一刻本《旁疑》的庵房，脊端立着一件）/ ganzhe 甘蔗。k 是大小，小屋面用小的
    """
    w, t, y0, zc, v = sh.fr.w, sh.t, int(sh.top) + 1, sh.zc + .5, _vec(sh)
    x0, x1, mid = a, b + 1, (a + b + 1) / 2
    up = lambda x: .13 * k * abs((x - mid) / max(x1 - mid, 1)) ** 3                                   # 脊身两头略略扬起
    P = lambda x, y, z=zc: sh.pt(x, y0 + y * k + up(x), z)
    sh.fr.keep_clear(a, sh.y0 + y0, sh.zc, b, sh.y0 + y0 + 1, sh.zc)
    m, n0 = max(2, math.ceil((x1 - x0) / 1.4)), len(w.displays)
    for i in range(m):
        p, q = x0 + (x1 - x0) * i / m, x0 + (x1 - x0) * (i + 1) / m
        c = P((p + q) / 2, 1.3)
        for y, tall, deep, st, turn in ((.05, .20, .66, t.curve, 0), (.22, .250, .250, t.curve, 1), (.345, .04, .42, t.curve, 0), (.475, .22, .13, t.ridge, 0), (.605, .04, .38, t.curve, 0),
                                        (.668, .170, .170, t.curve, 1)):
            F.bar(w, P(p, y), P(q, y), tall * k, deep * k, st, up=v(0, .7071, .7071) if turn else (0, 1, 0), anchor=c, ext=.004)
    F.whole(w.displays[n0:], one=n0 + 1)
    n = round((x1 - x0 - .2) / (.155 * k))
    for i in range(n):                                                       # 筑脊瓦：斜斜地一片挨一片
        x = x0 + .1 + (x1 - x0 - .2) * (i + .5) / n
        lean = (.050 if x < mid else -.050) * k
        F.bar(w, P(x - lean, .372), P(x + lean, .582), .038 * k, .26 * k, t.pale if (i * 7) % 11 < 3 else t.curve, up=v(1, 0, 0), anchor=P(x, 1.3))
    for x, s in ((x0, -1), (x1, 1)):
        q = lambda *pts: [(x + s * u * k, y0 + h * k, zc) for u, h in pts]
        rod = lambda pts, size, **kw: sh.rod(pts, (size[0] * k, size[1] * k), **kw)

        def cut(shape, box, u, h, thick, o=0., px=.045):
            at, air = sh.pt(x + s * u * k, y0 + h * k, zc + o * k), sh.pt(x + s * u, y0 + 2.4, zc + 5 * o)
            F.cut(w, _sized(shape, k), tuple(e * k for e in box), at, v(s, 0, 0), (0, 1, 0), thick * k, t.curve, px, air)
        if style == "cimao":                                                 # 一条越来越细的翘尾
            rod(q((-1.5, .62), (-.75, .74), (-.1, .93), (.42, 1.14), (.76, 1.32), (.90, 1.44)), (.32, .30), taper=.36)
            rod(q((-.9, .60), (-.25, .78), (.18, 1.02)), (.24, .22))
        elif style == "wen":
            cut(wen_tou, (0, .78, 0, .78), -.62, .60, .20)
        elif style == "shou":
            cut(chi_wei, (-.70, .48, 0, 1.32), -.30, .56, .20)
            for d in (-1, 1):                                                # 鳞、鳃：两面各贴一层窄的，身子才有厚薄
                cut(_GILL, (-.45, .28, .12, .92), -.30, .56, .05, d * .12)
        elif style == "zhu":
            rod(q((-.9, .74), (.1, .78)), (.30, .32))
            beast(sh, x - s * .28 * k, y0 + .84 * k, s, k)
        elif style == "ganzhe":
            cut(_ganzhe, (0, .39, 0, .34), -.33, .62, .26)


def seat(sh, x, y, z, s, size=.33):
    """压纹座：垂脊到头压一只，三层，迎面一卷；戗脊从它底下伸出去"""
    t, w = sh.t, sh.fr.w
    a = sh.pt(x, y + .8, z + s * .4)
    B = lambda st, dy, h, k: F.bar(w, sh.pt(x, y + dy, z - size * k / 2 * s), sh.pt(x, y + dy, z + size * k / 2 * s), h, size * k, st, anchor=a)
    B(t.ridge, .04, .12, 1.25)
    B(t.curve, .19, .20, .95)
    B(t.ridge, .31, .05, 1.30)
    B(t.curve, .37, .08, .80)
    pts = [sh.pt(x, y + b, z + s * a_) for a_, b in F.spiral(.19, .22, .10, .03, 260, -80, 6)]
    F.stroke(w, pts, .06, .20, t.curve, _vec(sh)(1, 0, 0), anchor=a)


def sill(sh, x, side, r0, d):
    """赶宕脊：山花脚下横一道，压住下檐瓦垄的头。d 是它离檐口多远"""
    z0, z1, y = _z(sh, -1)(r0), _z(sh, 1)(r0), sh.p(d) + .13
    sh.rod([(x, y, z0 + .1), (x, y, z1 - .1)], (.28, .27))
    p, q = sh.pt(x - side * .06, y - .27, z0), sh.pt(x - side * .06, y - .27, z1)      # 脊脚往下再垫一条，两垄瓦当中就不露粉面的脚
    F.bar(sh.fr.w, p, q, .30, .10, "deepslate_tiles", anchor=sh.pt(x + side * .5, y + .5, (z0 + z1) / 2))


def face(sh, x, side, r0, foot, style, seed=0, wide=None):
    """山花面本身。x 是面所在的位置"""
    kind = style["face"]
    if kind in ("ban", "su"):
        return boards(sh, x, side, r0, foot, kind, seed)
    t = sh.t
    if kind == "tou":
        sh.pediment(x, r0, foot, "black_concrete", (-.12, .08))
        return truss(sh, x + side * .10, side, r0, foot)
    sh.pediment(x, r0, foot, t.gable, (-.06, .1) if style.get("brick") else (-.12, .08))
    if kind == "jia":
        truss(sh, x + side * .05, side, r0, foot, base=False)
    if kind == "juan":
        scroll(sh, x + side * .035, side, foot, wide)


# ─────────────────────────── 整座山面 ───────────────────────────

def dress(sh, c, foot, style="fen"):
    """歇山的两头。c 是檐口到山花墙的格数，foot 是山花脚下瓦面的高度。挑出的山花往里收半米多；砖博风的山面砌平"""
    look = STYLES[style]
    k = look.get("k", 1.)
    sh.deep = 0. if look.get("brick") else .62
    for a, side in ((sh.x0 + c - 1, -1), (sh.x1 - c + 1, 1)):
        edge, r0 = a + (side > 0), c - .4
        if sh.deep:
            brow(sh, a, side, c, keep=sh.rg[c - 1][0])
            heads(sh, side, edge, sh.deep, r0)
        sh.verge(edge - side * .3, side, r0, (.32 * k, .34 * k), style=style)
        x = edge - side * (sh.deep or -.011)
        face(sh, x, side, r0, foot, look, (sh.fr.cx, sh.fr.cz), sh.n + .5 - r0)
        sill(sh, x + side * .14, side, r0, c - 1 + (sh.deep or -.02) - .14)
        for s in (-1, 1):
            seat(sh, edge - side * .3, arc(sh, r0) - .02, _z(sh, s)(r0), s, .33 * k)


def crest(sh, x, side):
    """硬山尖上的一块灰塑：如意当中，两边各甩出一卷草"""
    w, zc, y0, v = sh.fr.w, sh.zc + .5, sh.p(sh.n) - .80, _vec(sh)
    a = sh.pt(x + side * .5, y0 - .3, zc)
    F.cut(w, big_ruyi, (-.36, .36, -.66, 0), sh.pt(x, y0, zc), v(0, 0, 1), (0, 1, 0), .06, LINE, .03, a)
    for s in (-1, 1):
        P = lambda p, q: sh.pt(x, y0 + q, zc + s * p)
        for pts, wd in (([(.10, -.52), (.26, -.62), *F.spiral(.44, -.46, .20, .05, 230, 640, 12)], (.075, .03)), ([(.24, -.62), (.40, -.80), (.60, -.82), (.74, -.74)], (.07, .02)),
                        ([(.62, -.40), (.74, -.34), (.80, -.22)], (.06, .02))):
            F.stroke(w, [P(*q) for q in pts], wd, .05, LINE, v(side, 0, 0), anchor=a)


def horn(sh, a, side, s, wall):
    """硬山的檐角：瓦块的断面拿白灰封上，底下一只垛头接住。a 是山墙那一格，墙砌到 z=±wall 为止"""
    q = (sh.z1 - sh.zc if s > 0 else sh.zc - sh.z0) - wall                  # 檐口挑出墙头几格
    if q < .5:
        return
    edge, z = a + (side > 0), sh.zc + .5 + s * (wall + .5 + q / 2)
    F.box(sh.fr, PLAIN, (edge + side * .004, sh.y0 + .17, z), (.016, .74, q - .02), anchor=(edge + side * .5, sh.y0, z))
    W.corbel(sh.fr, a, sh.zc + s * wall, sh.y0 - .19, out=q - .06, way=s)


def close(sh, x, side, r0, r1, low, state, high=None, drop=.12):
    """檐口以上、瓦面以下的断面封一块板：从离檐口 r0 到 r1，下缘平在 low，上缘跟着坡走（或者平在 high）"""
    w, v, z0 = sh.fr.w, _vec(sh), {s: _z(sh, s) for s in (-1, 1)}
    y = lambda d: high if high is not None else sh.p(min(d, sh.n)) - drop
    cuts = [r0, *(r for r in range(math.floor(r0) + 1, math.ceil(r1)) if r - r0 > .05 and r1 - r > .05), r1]
    for s in (-1, 1):
        z = z0[s]
        for a, b in zip(cuts, cuts[1:]):
            rise, air = y(b) - y(a), sh.pt(x + side * .5, (y(a) + low) / 2, (z(a) + z(b)) / 2)
            if y(a) - low - rise > .02:
                F.affine(w, sh.pt(x, low + rise, z(a)), v(0, 0, z(b) - z(a)), v(0, y(a) - low - rise, 0), v(.016, 0, 0), state, anchor=air)
            if rise > .02:
                F.affine(w, sh.pt(x + .002, y(a) - rise, z(a)), v(0, rise, z(b) - z(a)), v(0, rise, 0), v(.016, 0, 0), state, anchor=air)
                F.affine(w, sh.pt(x + .001, low, z(a)), v(0, 0, z(b) - z(a)), v(0, rise, 0), v(.016, 0, 0), state, anchor=air)


def ends(sh, over, wall, style):
    """悬山、硬山的两头"""
    look = STYLES[style]
    for a, side in ((sh.x0, -1), (sh.x1, 1)):
        edge = a + (side > 0)
        if over:
            brow(sh, a, side, 0)
            if wall is not None:                                             # 梁架以外的檐口也封到瓦底，不露瓦块的断面
                q, x = sh.n - wall, edge - side * .985                       # 墙以内是粉壁，墙头以外的檐口用木板
                heads(sh, side, edge, .98, .3)
                face(sh, x, side, max(q, .3), -.19, look, (sh.fr.cx, sh.fr.cz), wall + .5)
                close(sh, x - .008, side, max(q, .3), sh.n + .5, -.19, sh.t.gable, sh.p(max(q, .3)) - .10)
                if q > .4:
                    close(sh, x - .008, side, .05, q, -.235, sh.t.wood + "_planks")
        else:
            close(sh, edge + side * .0015 - .008, side, .05, 1, 0, PLAIN, drop=0)              # 瓦块的断面都拿白灰封上
            close(sh, edge + side * .0015 - .008, side, 1, sh.n + .5, 0, PLAIN, .68)
            sh.pediment(edge + side * .011, .15)
            crest(sh, edge + side * .035, side)
            for s in (-1, 1) if wall is not None else ():
                horn(sh, a, side, s, wall)
        sh.verge(edge - side * .3, side, .15, style=style)
