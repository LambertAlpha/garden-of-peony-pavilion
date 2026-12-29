"""石舫「不繫舟」（借名）：石头做的船，三面临水，开不走。《牡丹亭》里没有这一处。

原文的船只有「雨絲風片，煙波畫船」（驚夢），泊在湖西；园子东南角再停一只假的，一真一假，隔着湖相望。
真船是木头的，低舷、窄身、挂布幔；这一只舷是条石，舱是房子，船头立一根系缆石，不拴缆，名字取的就是「不繫」。
园中石舫的实物（拙政园香洲、狮子林石舫）都是清代的，算不得明代的凭据；早一点的依据是欧阳修《畫舫齋記》：
官署里一间船形的屋，「齋廣一室，其深七室，以戶相通」，两旁有栏可倚。所以这里取画舫斋的意思，借香洲的形体：
  船头三格露台，低石栏；前舱是敞轩，卷棚歇山，山花朝船头；中舱低，两排和合窗，中排撑起几扇；尾楼两层，下层粉墙，上层四面开窗。
檐下净高 5、3、7 格，前高、中低、尾最高（《營造法原》说旱船的后梢像楼阁），三段屋顶才不会挤成一团。
前后两段用歇山，和《明史》卷六十八「不許歇山轉角」相抵；取舍与远香堂、水阁一样，跟着 1617 年刻本的插图走。
要像一只船，靠的是横线：舷边石从腰里往船头慢慢翘起，中舱的檐口绕过船尾一直连着，水从船帮底下的阴影里过去。
局部坐标：船头朝 +z（世界的北），+x 是西边，朝着远香堂。
"""

import math

import numpy as np

from config import site_plan as P
from core import noise
from core.rand import pick
from core.rand import rng as rand
from kit import bloom, shan
from kit import fine as F
from kit import furniture as U
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

TILES = R.Tiles(wear=.08, moss=0)                        # 只旧，不生苔：苔瓦颜色浅，小屋面上一片就像污迹
OAK = "dark_oak_planks"
SIDES = ((1, "west"), (-1, "east"))                                        # 左右两舷，和窗子背着的一面
# 舷边石的外沿，船尾 → 船头：(z, 离船心, 顶高)。腰里最低，船头翘起半格
SHEER = ((-8, 3.5, 1.36), (-7, 3.5, 1.32), (-6, 3.5, 1.27), (-3, 3.5, 1.18), (2, 3.5, 1.17), (7, 3.5, 1.36), (8.8, 2.6, 1.67))
# 船帮三道条石，从水里往上：(下口多高, 比甲板的外沿收进多少, 上口多高, 收进多少, 深浅一档)。一道比一道往外撇，压着底下那道，横里几条阴影线
STRAKES = ((-.36, .88, .05, .58, 0), (.02, .47, .50, .13, 1), (.45, -.04, None, -.012, 2))


def build(g):
    fr, bo = g.frame(), g.frame(facing="east")                             # bo 转了 90 度，给屋面用：脊要顺着船身
    hull(fr)
    fore(fr, bo)
    mid(fr, bo)
    tower(fr, bo)
    furnish(fr)
    neglect(fr)
    ashore(g, fr)


# ─────────────────────────── 船身 ───────────────────────────

def hull(fr):
    """石船身：7 格宽，船头收成 5 格。边上一圈倒扣的石阶，底下缩进半格——船帮有了阴影，才像浮着，不像一块砖。外头包三道顺着船身走的条石（strakes）"""
    floor, damp = K.pattern("square"), noise.point("石舫", 2.4)
    fr.box(-2, -2, -7, 2, -1, 6, "stone_bricks")
    deck = [(x, z) for z in range(-8, 9) for x in range(-3, 4) if abs(x) < 3 or z < 7]
    deck.sort(key=lambda c: damp(*c) + (.2 if abs(c[0]) < 3 and c[1] < 6 else 0))               # 苔先长在淋得到雨的船头和舷边，屋檐底下少
    mossy = set(deck[:len(deck) // 5])
    for x, z in deck:
        half = 3 if z < 7 else 2
        m = "mossy_stone_brick" if (x, z) in mossy else "stone_brick"
        d = "north" if z == 8 else "south" if z == -8 and abs(x) < half else {half: "west", -half: "east"}.get(x)
        wx, _, wz = fr.xyz(x, 0, z)
        fr.set(x, 0, z, f"{m}_stairs[facing={d},half=top]" if d and z != 7 else m + "s" if d or (x, z) in mossy else floor(wx, wz))
    stone = lambda a, b, tall, wide, at, ext=0.: F.bar(fr.w, fr.pt(*a), fr.pt(*b), tall, wide, "stone", anchor=fr.pt(*at), ext=ext)
    for s in (1, -1):
        X = lambda x: .5 + s * x
        line = SHEER if s > 0 else SHEER[:1] + SHEER[3:]
        for (z0, x0, y0), (z1, x1, y1) in zip(line, line[1:]):
            if (z0, z1) == (-7, -6):
                continue                                                    # 西舷空一格，搭跳板
            tall = .68 if z1 > 7 else .36                                    # 船头两块高些，才有昂起来的样子
            stone((X(x0 - .15), y0 - tall / 2, z0), (X(x1 - .15), y1 - tall / 2, z1), tall, .34, (X(2.8), 2.2, (z0 + z1) / 2), .03)
        stone((X(3.05), .753, 6.775), (X(2.05), .753, 8.775), .5, 1.0, (X(2), 1.6, 7.5))   # 船头两角斜切，里边压住台面的缝
    stone((-1.95, 1.36, 8.85), (2.95, 1.36, 8.85), .68, .3, (.5, 2.2, 8.5))
    strakes(fr)
    for x, z in [(x, 9) for x in range(-2, 3)] + [(s * 3, z) for s in (1, -1) for z in (7, 8)]:           # 船头的石栏是细件，栏外给一圈看不见的，靠得上去，掉不下水
        fr.set(x, 1, z, "barrier")
    for h, wide, y in ((.62, .30, 1.31), (.13, .40, 1.68)):                 # 系缆石，没有缆
        F.box(fr, "stone", (2.1, y, 7.2), (wide, h, wide), anchor=(2.1, 2.2, 7.2))


def strakes(fr):
    """船帮：三道长条石顺着船身走，绕过船头船尾，仿的是木船一块压一块的船板。最上一道跟着舷边石的翘势，船头高、腰里低"""
    w, r, damp, k = fr.w, rand("船帮"), noise.point("船帮苔", 2.6), math.sqrt(5)
    sides = ((-1, 0, 3.5), (0, -1, 8), (1, 0, 3.5), (2 / k, 1 / k, 14 / k), (0, 1, 9), (-2 / k, 1 / k, 14 / k))      # 甲板的外沿，一条边一项：朝哪边，离船心多远
    at = lambda q, h: np.array(fr.pt(.5 + q[0], h, q[1]))                    # q 是离船心的 (横, 纵)
    corner = lambda i, e: np.linalg.solve([sides[i % 6][:2], sides[(i + 1) % 6][:2]], [sides[i % 6][2] - e, sides[(i + 1) % 6][2] - e])      # 外沿收进 e，第 i 条边和下一条交在哪里
    sheer = lambda z: float(np.interp(z, [q[0] for q in SHEER], [q[2] for q in SHEER])) - (.68 if z > 7 else .36) + .04      # 舷边石的下口：最上一道的上口掖在它里头
    for lo, e0, hi, e1, tier in STRAKES:
        for i, side in enumerate(sides):
            n = np.array(side[:2])
            a, b = ((corner(q, e0) + corner(q, e1)) / 2 for q in (i - 1, i))
            ln = float(np.linalg.norm(b - a))
            for s, t in W.cuts(0, ln, 1.3, 2.4, r):
                st, m = pick(r, W.ASHLAR[tier]), max(1, round((t - s) / .72))
                for j in range(m):
                    p, q = (a + (b - a) * (s + .004 + (t - s - .008) * f / m) / ln for f in (j, j + 1))
                    top = hi or (sheer((p[1] + q[1]) / 2) if n[1] >= 0 else .99)
                    lean = n * (e0 - e1) / 2                                 # 往外撇
                    foot, air = -lean - n * .04, at((p + q) / 2 + n * .6, .4)
                    up = at((p + q) / 2 + lean, top) - at((p + q) / 2 - lean, lo)
                    F.bar(w, at(p + foot, lo), at(q + foot, lo), 2 * float(np.linalg.norm(up)), .08, f"{st}_slab[type=top]", up=F.unit(up), anchor=air)
            if not tier:                                                     # 水线返潮，苔往上爬
                for s in np.arange(.3, ln, .55):
                    c = a + (b - a) * s / ln
                    if (q := damp(*c)) < .5:
                        bloom.felt(w, *at(c + n * .10, .02), .12 + .5 * max(0, .5 - q), r, at(n, 0) - at((0, 0), 0), float(r.uniform(1.8, 2.8)))
    for x in (-1, 1):                                                        # 船尾两只角上的角石
        for lo, e0, hi, e1, tier in STRAKES:
            p, q = (np.array((x * (3.5 - e - .13), -8 + e + .13)) for e in (e0, e1))
            F.bar(w, at(p, lo), at(q, hi or .99), .27, .27, pick(r, W.ASHLAR[tier]), up=(1, 0, 0), anchor=at(q + (x * .7, -.7), .4))


# ─────────────────────────── 三段舱 ───────────────────────────

def fore(fr, bo):
    """前舱：四根细柱，两舷各一截朱漆坐槛，前后敞着——坐在这里看湖。

    《長物志》嫌卷棚像官府听讼的地方，《園冶》许它用在轩上；船舱是轩一类，所以前舱用卷棚，不起正脊
    """
    T.posts(fr, [(x, z) for x in (-2, 2) for z in (2, 5)], 1, 5)
    T.beam(fr, -2, 2, 2, 2, 5)
    T.beam(fr, -2, 5, 2, 5, 5, eave=True)
    for s, back in SIDES:
        T.beam(fr, 2 * s, 2, 2 * s, 5, 5, eave=True)                        # 从柱心写到柱心，两头才伸得进前后两根枋
        T.seat(fr, 2 * s, 3, 4, "east" if s > 0 else "west", 1, T.RED)
    sh = xieshan(bo, 1, 6, 6, "SFTS", .95, short=-1, seed=1)
    sh.frame((2.5, 5.5, -1.5, 2.5))
    T.plaque(fr, "不繫舟", .5, 4.76, 5.62, scale=1.9)
    H.lamp4(fr, 0, 4, 2, lit=False)


def mid(fr, bo):
    """中舱：比前舱低两格，檐口压到人头上一点，窗一扇挨一扇——这一段最像船"""
    propped = ((1, 0), (1, -2), (-1, -1))                                   # 和合窗：中排撑起来的三扇
    for z in range(-3, 2):
        for s, back in SIDES:
            sash(fr, 2 * s, z, 1, 3, back, open_at=(2,) if (s, z) in propped else ())
    for s, z in propped:
        prop(fr, s, z)
    sh = R.Shell(bo, -3, 1, -3, 3, 4, "SFS=", TILES, 2)                     # 两坡，不起正脊，北端滑进前舱的檐下
    beaten = {fr.xyz(3, 0, z)[::2] for z in (-2, -1)}                       # 柳枝抽打的西檐，两格宽的盖瓦滑落了
    sh.slipped = {(x, z): 1 for x in range(-3, 2) for z in (-3, 3) if bo.xyz(x, 0, z)[::2] in beaten}
    sh.slopes(-3, 1)
    sh.hem = {-1: 0, 1: 0}                                                  # 两头都没有垂脊，瓦垄一直铺到尾楼的墙根
    sh.soffit(sides="ns")
    sh.lay()
    sh.frame((-3.5, 2, -1.5, 2.5))                                          # 望砖一直铺到尾楼的梁底下
    transom(fr, sh)
    F.bar(fr.w, fr.pt(-1.1, 4.50, -3.53), fr.pt(.1, 4.50, -3.53), 1.04, .07, OAK, anchor=fr.pt(-.5, 3.9, -3.5))      # 梯口上方要让人头，不架梁，补一块板，把桁条头和望砖的边都盖住
    for x in (-2, 2):
        fr.set(x, 4, 1, "stripped_dark_oak_wood[axis=z]")
    for x in (-1.5, 2.5):
        T.ceiling(fr, (x, 3.97, -.5), (.98, .05, 5.0), (.5, -.5))
    H.dusk(fr, [(0, 3, -1), (0, 3, 1)])
    fr.box(-1, 0, -7, 1, 0, 1, "spruce_planks")                             # 舱里一直到楼梯脚都铺木板；窗底下那半格贴薄片接过去
    for z in range(-3, 2):
        for x in (-1.24, 2.24):
            F.box(fr, "spruce_planks", (x, 1.002, z + .5), (.48, .004, 1.0), anchor=(x + (.6 if x < 0 else -.6), 1.5, z + .5))


def transom(fr, sh):
    """前舱与中舱之间：中舱矮，屋面伸进前舱的檐下，断面拿板封到顶；板前一排横披窗，糊的纸黄了"""
    shan.close(sh, 2.012, 1, -.02, 1.5, -.28, OAK, drop=.1)
    shan.close(sh, 2.012, 1, 1.5, sh.n + .5, -.28, OAK, high=1.98)
    F.box(fr, OAK, (.5, 4.35, -3.02), (4.0, .74, .02), anchor=(-.5, 4.3, -3.6))      # 靠尾楼的一头，从楼梯脚抬头看得见
    for y, tall in ((3.81, .18), (5.43, .14)):                              # 上槛、中槛
        F.bar(fr.w, fr.pt(-1.5, y, 2.1), fr.pt(2.5, y, 2.1), tall, .13, "stripped_dark_oak_wood[axis=x]", anchor=fr.pt(.5, 4.5, 2.5))
    for x in range(4):
        T.leaf(fr, (x - 1.5, 3.9, 2.08), (1, 0, 0), (0, 1, 0), 1, 1.46, "squares", paper="mushroom_stem", anchor=(x - 1, 4.6, 2.5))


def tower(fr, bo):
    """尾楼：下层粉墙，只在船尾开一道门；上层是一间四面开窗的小阁，楼梯贴着东墙上去"""
    for x in (-2, 2):
        fr.box(x, 1, -8, x, 3, -4, "smooth_quartz")
    fr.box(-1, 1, -8, -1, 3, -8, "smooth_quartz")                           # 门让到西边两格，这一格后面是楼梯的高头
    for c, size in (((.05, 2.5, -7.5), (.14, 3.0, 1.08)), ((1.95, 2.5, -7.5), (.14, 3.0, 1.08)), ((1, 3.92, -7.5), (2.0, .16, 1.08))):
        F.box(fr, OAK, c, size, anchor=(1, 2.5, -7.5))
    waist(fr)
    # 楼板与楼梯：梯井占东边一条，四级正好一层；头一级上方也要空出来，不然迈步就碰头
    for z in (-8, -4):
        T.beam(fr, -2, z, 2, z, 4)
    for x in (-2, 2):
        T.beam(fr, x, -7, x, -5, 4)
    fr.box(0, 4, -7, 1, 4, -5, OAK)
    fr.set(-1, 4, -4, "air")
    for i, z in enumerate((-4, -5, -6, -7)):
        fr.set(-1, 1 + i, z, "spruce_stairs[facing=north,half=bottom]")
    guard(fr)
    # 尾门：两扇长窗朝里开着，贴着两边
    for hx, s, deg in ((.17, 1, 84), (1.83, -1, 71)):
        a = math.radians(deg)
        T.leaf(fr, (hx, 1.03, -6.98), (s * math.cos(a), 0, math.sin(a)), (0, 1, 0), .84, 2.80, "squares", .78, anchor=(1, 2.4, -6.2))
    F.box(fr, OAK, (.04, 2.78, -5.0), (.07, .42, 5.6), 0, 45, anchor=(.6, 2.5, -5.5))
    # 上层：每面当中一扇摘了，凭窗看湖
    T.posts(fr, [(x, z) for x in (-2, 2) for z in (-8, -4)], 5, 7, drum=False)
    for k in (-1, 0, 1):
        gap = (6, 7) if k == 0 else ()
        for s, back in SIDES:
            sash(fr, 2 * s, k - 6, 5, 7, back, open_at=gap)
        for z, back in ((-8, "south"), (-4, "north")):
            sash(fr, k, z, 5, 7, back, open_at=gap)
    sh = xieshan(bo, -9, -3, 8, "SFT", 1.05, short=1, seed=3)
    sh.frame((-7.5, -3.5, -1.5, 2.5))
    for s in (-1, 1):
        T.ceiling(fr, (.5 + 2 * s, 7.97, -5.5), (.98, .05, 4.98), (.5, -5.5))
        T.ceiling(fr, (.5, 7.97, -5.5 + 2 * s), (3.0, .05, .98), (.5, -5.5))
    H.dusk(fr, [(0, 3, -4), (0, 3, -6), (0, 3, -8), (0, 7, -5), (0, 7, -7)])


def sash(fr, x, z, y1, y2, back, open_at=()):
    """一扇窗：最下一格裙板，上面是格心；open_at 是摘了或撑起来的几格"""
    fr.box(x, y1, z, x, y2, z, "barrier")
    ends = back in ("north", "south")                                       # 船头船尾两面的窗横着排
    o, u = (lambda y: (x, y, z + .5) if ends else (x + .5, y, z)), (1, 0, 0) if ends else (0, 0, 1)
    T.leaf(fr, o(y1), u, (0, 1, 0), 1, 1, "bare", .74)
    k = y1 + 1
    while k <= y2:
        n = 0
        while k + n <= y2 and k + n not in open_at:
            n += 1
        if n:
            T.leaf(fr, o(k), u, (0, 1, 0), 1, n, "squares")
        k += n + 1


def skirt(fr, x, z):
    """一块裙板，样子与 sash 最下一格相同，只是不占格子——窗下那一格要放家具"""
    T.leaf(fr, (x + .5, 1, z), (0, 0, 1), (0, 1, 0), 1, 1, "bare", .74, anchor=(x + (1.5 if x > 0 else -.5), 1.6, z + .5))


def prop(fr, s, z, deg=52):
    """和合窗撑起的一扇：上边铰着，下边向外挑"""
    a = math.radians(deg)
    x, y = s * math.sin(a), math.cos(a)
    T.leaf(fr, (.5 + s * 2.04 + x * .98, 3.0 - y * .98, z + .02), (0, 0, 1), (-x, y, 0), .96, .98, "squares", anchor=(.5 + s * 3, 2.3, z + .5))
    F.bar(fr.w, fr.pt(.5 + s * 2.1, 2.04, z + .14), fr.pt(.5 + s * 2.04 + x * .93, 3.0 - y * .93, z + .14), .03, .03, OAK, anchor=fr.pt(.5 + s * 3, 2.3, z + .5))


# ─────────────────────────── 小歇山 ───────────────────────────

def xieshan(bo, x0, x1, y0, code, lift, short, seed=0):
    """七格跨的小歇山：收山只一格，脊顺着船身，山花对着船头船尾。kit 的歇山是给大屋面的，用在这里翼角和正脊都太重。

    short 是贴着另一段屋顶的那一头（±1）：两只翘角迎面撞着不好看，这头的梢放短
    """
    sh = R.Shell(bo, x0, x1, -3, 3, y0, code, TILES, seed)
    sh.rings(2)
    sh.slopes(x0 + 1, x1 - 1, 2)
    sh.soffit()
    for sx in (-1, 1):
        for sz in (-1, 1):
            wing(sh, sx, sz, lift, tip=(.3, .3) if sx == short else (.62, .72))
    if not sh.roll:                                                         # 正脊小一号：脊只有五格长，厚了像砌了一堵墙
        for a in range(x0 + 1, x1):
            sh.B[(a, int(sh.top), 0)] = TILES.block
        shan.ridge(sh, x0 + 1, x1 - 1, "cimao", .62)
    shan.dress(sh, 2, 1.0, "su")
    lo, hi = sh.ceil(2), sh.ceil(sh.n + .5) + .04
    for x in (x0 + 2.02, x1 - 1.02):                                        # 山花里面也封一道板，舱里抬头不露瓦块
        sh.stick((x, (lo + hi) / 2, -1), (x, (lo + hi) / 2, 2), hi - lo, .03, OAK)
    return sh.lay()


def wing(sh, sx, sz, lift, tip, out=.6, reach=2.2, size=.27):
    """小屋面的翼角：kit 的 wing 从三格外起翘，六七格宽的屋面会整片卷起来；这里只动角上四格"""
    X, Z = sh.x1 + 1 if sx > 0 else sh.x0, sh.z1 + 1 if sz > 0 else sh.z0

    def at(u, v, low=False):
        up, o = R.flare(max(u, v), lift, out, reach)
        return np.array([X + sx * (o - u), (0 if low else sh.p(min(u, v))) + up, Z + sz * (o - v)])

    sh.wings[(sx, sz)] = (lift, out, reach)
    for a, b in ((0, 0), (1, 0), (0, 1)):                                   # 这三格的瓦改由斜瓦片承担
        sh.plated.add((sh.x1 - a if sx > 0 else sh.x0 + a, sh.z1 - b if sz > 0 else sh.z0 + b))
        for y in (-1, 0):
            sh.B.pop((sh.x1 - a if sx > 0 else sh.x0 + a, y, sh.z1 - b if sz > 0 else sh.z0 + b), None)
    for a, b, low in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1)):       # 四片瓦、三片望板
        t, m, k = (.19, sh.t.board + "_planks", 1.0) if low else (.5, sh.t.block, 1.0) if min(a, b) == 0 else (.17, sh.t.block, 1.02)
        for i, c in enumerate(R.patches(lambda u, v: at(u, v, low), a, b)):
            sh._plate(*c, t, -.002 * i, m, k)
    pts = [at(s, s) + (0, .1, 0) for s in (2.0, 1.4, .8, .3)]
    sh.rod(pts, (size, size + .03))
    sh.rod([pts[-1], *R.spur(at(0, 0) + (0, .12, 0), (sx, sz), *tip)], (size, size), taper=.42)
    sh.rod([at(d, d, True) - (0, .31, 0) for d in (1.9, 1.2, .7, .3, .02)], (.24, .22), OAK)     # 角梁跟着望板弯，椽子才钉在它侧面，不从底下穿过去


# ─────────────────────────── 腰檐、梯井栏 ───────────────────────────

def waist(fr):
    """腰檐：与中舱的檐口同高、同坡，绕过船尾，把两层楼压低，长檐一线到底。檐口是平的，只把两角戗脊的梢挑起来（水戗）"""
    w, t = fr.w, TILES
    for x, z in [(x, z) for z in range(-9, -3) for x in (-3, 3)] + [(x, -9) for x in range(-2, 3)]:
        fr.set(x, 4, z, "deepslate_tile_slab[type=bottom]")
        fr.keep_clear(x, 3, z, x, 5, z)
    # 三面：Q(顺着走, 朝外, 高)；s0..s1 是檐口的起止，lo、hi 是墙的起止，斜脊在两者之间
    for Q, s0, s1, lo, hi in ((lambda s, o, y: (3 + o, y, s), -9, -3, -8, -3), (lambda s, o, y: (-2 - o, y, s), -9, -3, -8, -3), (lambda s, o, y: (s, y, -8 - o), -3, 4, -2, 3)):
        bar = lambda a, b, *k, up=(0, 1, 0), **kw: F.bar(w, fr.pt(*Q(*a)), fr.pt(*Q(*b)), *k, up=up, **kw)
        cut = lambda s: max(lo - s, s - hi, 0)                              # 这一溜从斜脊还是从墙根起
        air, low = lambda s: fr.pt(*Q(s, .9, 5.6)), lambda s: fr.pt(*Q(s, .5, 3.3))
        a, b = (lo, hi) if hi - lo == 5 and s1 == 4 else (lo + .5, hi)      # 楼上的窗立在墙当中，外半截墙头是白的：盖一皮瓦，接住窗脚
        bar((a, -.23, 5.0), (b, -.23, 5.0), .08, .54, t.block, anchor=air((a + b) / 2))
        n = round((hi - lo) / 2.6)
        for i in range(n):                                                   # 瓦坡：从墙根的 5.0 斜到檐口的 4.5
            a, b = lo + (hi - lo) * i / n, lo + (hi - lo) * (i + 1) / n
            o, e, d = (np.array(fr.pt(*Q(*q)), float) for q in ((a, 0, 4.86), (b, 0, 4.86), (a, 1.03, 4.36)))
            F.affine(w, o, e - o, (0, .13, 0), d - o, t.block, anchor=air((a + b) / 2))
        for i in range(3 * (s1 - s0)):
            s = s0 + (i + .5) / 3
            c = cut(s)
            if c < .8:
                bar((s, c, 5.03 - c / 2), (s, 1.08, 4.49), .10, .15, t.pale if i % 7 in (2, 5) else t.curve, anchor=air(s))
        for i in range(3 * (s1 - s0) + 1):
            s = s0 + i / 3
            F.box(fr, t.curve, Q(s, 1.03, 4.43), (.17, .17, .03), 90 if Q(0, 1, 0)[0] != Q(0, 0, 0)[0] else 0, 0, 45, anchor=Q(s, 1.5, 4.4))
        for i in range(4 * (s1 - s0)):                                       # 椽子，到转角顺着斜脊截短
            s = s0 + .125 + .25 * i
            if cut(s) < .85:
                bar((s, cut(s), 3.77), (s, 1.04, 3.77), .085, .085, OAK, anchor=low(s))
        m = round((s1 - s0) / 3)
        for i in range(m):
            a, b = s0 + (s1 - s0) * i / m, s0 + (s1 - s0) * (i + 1) / m
            bar((a - .05 * (i == 0), 1.027, 3.96), (b + .05 * (i == m - 1 and s1 > hi), 1.027, 3.96), .33, .05, OAK, anchor=fr.pt(*Q((a + b) / 2, 1.5, 3.9)))
            a, b = lo + (hi - lo) * i / m, lo + (hi - lo) * (i + 1) / m
            bar((a, .5, 3.806), (b, .5, 3.806), .014, 1.0, t.board + "_planks", anchor=low((a + b) / 2))
            for y, tall, deep in ((5.02, .16, .26), (5.12, .07, .18)):         # 博脊：压住瓦坡的上口
                bar((a, .09, y), (b, .09, y), tall, deep, t.curve, anchor=air((a + b) / 2))
    for s in (-1, 1):
        q = [(.5 + s * 2.45, 5.02, -7.95), (.5 + s * 3.0, 4.80, -8.5), *R.spur((.5 + s * 3.42, 4.70, -8.92), (s, -1), .42, .56)]
        n0 = len(w.displays)
        for k, (a, b) in enumerate(zip(q, q[1:])):
            F.bar(w, fr.pt(*a), fr.pt(*b), .24 - .02 * k, .25 - .02 * k, t.curve, anchor=fr.pt(b[0], b[1] + .6, b[2]), ext=.03)
        F.whole(w.displays[n0:])
        F.bar(w, fr.pt(.5 + s * 2.5, 3.73, -8.0), fr.pt(.5 + s * 3.46, 3.73, -8.96), .16, .14, OAK, anchor=fr.pt(.5 + s * 3.0, 3.3, -8.5))      # 角梁
        F.box(fr, t.board + "_planks", (.5 + s * 3.0, 3.812, -8.5), (1.0, .014, 1.0), anchor=(.5 + s * 3.0, 3.3, -8.5))


def guard(fr):
    """梯井口上的矮栏：一框卍字，扶手尽头一根莲头望柱；最高一级的旁边空着，好迈出来"""
    B = lambda c, size, yaw=0: F.box(fr, OAK, c, size, yaw, anchor=(.6, 5.9, -5))
    T.leaf(fr, (-.05, 5.0, -5.92), (0, 0, 1), (0, 1, 0), 1.92, .74, "wan", anchor=(.6, 5.7, -5))
    B((-.05, 5.83, -4.96), (.09, .08, 1.96))
    B((-.05, 5.48, -5.98), (.12, .96, .12))
    for y, size, h in ((5.98, .16, .04), (6.07, .13, .14), (6.17, .07, .08)):
        for q in (0, 45):
            B((-.05, y + q / 9e4, -5.98), (size, h, size), q)


# ─────────────────────────── 陈设、荒废、岸上 ───────────────────────────

def furnish(fr):
    """舱里窄，家具都贴着窗，当中走人。东窗下一张小桌、两只藤墩，茶具还在；西窗下一张窄榻；楼上一张矮几、一个蒲团"""
    at = lambda x, z, face=0, y=1, **kw: U.Spot(fr, x, y, z, face, **kw)
    s = at(-1.16, -.5, 90, anchor=(-.6, 2.6, -.5))
    U.square_table(s, w=.88, d=.56, h=.74)
    U.teapot(s.on(.08, .74, -.06, 200))
    U.teacup(s.on(-.20, .74, .10))
    U.teacup(s.on(.27, .74, .13))
    fr.set(-2, 1, -1, "barrier")
    skirt(fr, -2, -1)
    for z in (-1.40, .40):
        U.rattan(at(-1.14, z, anchor=(-.6, 2.5, z)))
    s = at(2.10, 0, -90, anchor=(1.4, 2.4, 0))
    U.couch(s, w=1.94, d=.68)
    U.bolster(s.on(-.74, .394, 0, 86), ln=.44, d=.15)
    for z in (-1, 0):
        fr.set(2, 1, z, "barrier")
        skirt(fr, 2, z)
    s = at(1.5, -5.5, 90, y=5)
    U.square_table(s, w=1.02, d=.60, h=.40, wood=U.WARM)
    U.candle(s.on(.30, .40, -.06), h=.24)
    U.cushion(at(1.46, -4.44, 12, y=5), w=.52, cloth="brown_terracotta")
    fr.set(1, 5, -6, "barrier")
    for i in range(4):                                                       # 楼板接到窗下，不然从楼上低头看得见粉墙的顶
        a, b = -.5625 + .875 * i, -7 + i
        for c, size in (((2.25, b), (.5, 1.)), ((-1.25, b), (.5, 1.)), ((a, -7.25), (.875, .5)), ((a, -3.75), (.875, .5))):
            F.box(fr, OAK, (c[0], 4.97, c[1]), (size[0], .06, size[1]), anchor=(min(max(c[0], -.5), 1.5), 5.6, min(max(c[1], -6.6), -4.4)))
    for x, z in [(x, z) for x in (-2, 2) for z in (-8, -4)]:                  # 四角：楼板铺到柱脚外头；柱子细，两边各补一道抱框接到窗扇，往下连到梁底
        s, t = 1 if x < 0 else -1, 1 if z < -5 else -1
        F.box(fr, OAK, (x + .5, 5.0, z + .5), (1.02, .10, 1.02), anchor=(x + .5 + s * .9, 5.6, z + .5 + t * .9))
        F.box(fr, OAK, (x + .5 + s * .35, 5.95, z + .5), (.32, 4.1, .11), anchor=(x + .5 + s * .9, 6.4, z + .5 + t * .9))
        F.box(fr, OAK, (x + .5, 5.95, z + .5 + t * .35), (.11, 4.1, .32), anchor=(x + .5 + s * .9, 6.4, z + .5 + t * .9))


def neglect(fr):
    """没人照管：藤从水边爬上尾楼的粉墙；西檐滑落的盖瓦碎在舷边（檐口那几垄在 mid 里断开，舱面的苔在 hull 里铺）"""
    for x, z, ys, d in ((-2, -9, (1, 2), "south"), (-1, -9, (2,), "south"), (-3, -8, (1, 2), "east"), (-3, -7, (1,), "east"), (3, -4, (1, 2), "west"), (3, -5, (1,), "west")):
        for y in ys:
            fr.set(x, y, z, f"vine[{d}=true]")
    r = rand("石舫碎瓦")
    for _ in range(9):
        c, s = (r.uniform(2.75, 3.25), 1.022, r.uniform(-2.2, .2)), r.uniform(.08, .17)
        F.box(fr, "deepslate_tiles", c, (s, .024, s * r.uniform(.5, .9)), float(r.uniform(0, 180)), float(r.normal(0, 5)), float(r.normal(0, 5)), anchor=(c[0], 1.5, c[2]))


def ashore(g, fr):
    """上船两条路：船尾两块石板接南岸，西舷一块接柳树下。石板架在水上，底下是空的，像跳板，不像路"""
    fr.box(0, 0, -10, 1, 0, -9, "smooth_stone_slab[type=top]")
    fr.box(4, 0, -7, 5, 0, -7, "smooth_stone_slab[type=top]")
    (x0, _, z0), (x1, _, z1) = fr.xyz(1, 0, -11), fr.xyz(0, 0, -13)
    K.pave(g.w, K.rect(x0, z0, x1, z1), fr.y, "flag")
    fr.keep_clear(0, 1, -13, 1, 3, -4)                                      # 跳板、尾门
    fr.keep_clear(-1, 1, -3, 1, 3, 8)                                       # 中舱、前舱当中
    for x in (-3, 3):
        fr.keep_clear(x, 1, -8, x, 3, 7)                                    # 两舷
    fr.keep_clear(4, 1, -7, 6, 3, -7)
    fr.keep_clear(-4, 1, -9, 5, 16, 9)                                      # 岸上的柳丝不许搭到船上
    fr.keep_clear(-4, 4, -11, 5, 16, -10)


def plant(g):
    """岸脚一线水草，让开跳板；草长到了粉墙跟前"""
    fr = g.frame()
    at = lambda *cells: [fr.xyz(x, 0, z)[::2] for x, z in cells]
    G.reeds(g.w, at((3, -11), (2, -11), (-2, -11), (-3, -11)), P.GRASS + 1, seed=2)
    G.edging(g.w, at((-1, -11), (-1, -12), (-2, -12), (-3, -12), (-2, -13), (2, -12)), g.ground, density=.7, seed=2)


STOP = (12, 0, -6, 78, -3)                                  # 导览站在湾东岸上，隔水看整条船
VIEWS = [
    (57.5, -57.4, 46, 296, -2, 44, "dusk"),            # 长堤上看全身：低平的船身，长檐一线，三段屋顶前高、中低、尾最高
    (63, -58.4, 58, 262, 0, 60),                       # 远香堂平台东端：柳丝半掩，船头朝着湖心
    (77.4, -58.4, 54.6, 340, 8, 80, "overcast"),       # 前舱望进中舱：两排窗、方桌、榻，尽头是楼梯和尾门
    (90, -46, 72, 142, 29, 44),                        # 东南高处俯看三段屋顶、腰檐和船尾的石跳板
]
