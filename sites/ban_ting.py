"""半亭：「只見半亭瓦礫，滿地荊榛。繡帶重尋，裊裊藤花夜合；羅裙欲認，青青蔓艸春長。」（《回生》）

断垣里头、小径边上一座四柱攒尖小亭，塌得只剩一半。原文只有「半亭」二字；四柱、柱距四格、嫩戗发戗、小青瓦，照香山帮的方亭补。
塌法按木构的道理来：西南角的台基先陷下去，柱子失了脚，南坡的屋面整片坐到地上，把东南柱带得齐腰折断；
北面一榀还正——两柱、一枋、一条坐槛，顶着北坡和西北角的瓦。从北口来，先看见完好的一角，走过去回头才知道只剩一半。
蝴蝶门正在亭子背后，隔着断枋望得见：「倚逗著斷垣低垜，因何蝴蝶門兒落合」（《拾畫》）。
藤花缠着站着的柱子往断口垂，像一条绣带；台基四面是野花和蓬草：「寒花遶砌，荒草成窠」（《拾畫》）。
「又不是曾經兵火，似這般狼籍呵」（《拾畫》），所以只见朽坏、苔和草，没有焦痕。也没有匾：原文没给它名字，不替它取。
"""

import math

import numpy as np

from config import site_plan as P
from core.rand import rng as rand
from kit import afar
from kit import bloom as B
from kit import fine as F
from kit import plant as G
from kit import roof as R
from kit import timber as T

WOOD, BOARD, TILE, OLD, RAW = "dark_oak_planks", "spruce_planks", "deepslate_tiles", "cobbled_deepslate", "stripped_spruce_log"
BARE = "acacia_wood[axis=z]"                            # 瓦没了、日晒雨淋三年的望板，褪成灰的
TILES = R.Tiles(wear=.22, moss=.16)
EAVE = 6                                                # 檐口瓦那一层（局部 y）；柱子连枋占 2–5
# 局部坐标：x 向南，z 向西（正面朝着小径）
# 俯看屋面，行是 x（-4 北 → 0），列是 z（4 西 → -4 东）：# 瓦  b 只剩望板  . 没了
ROOF = ("######b..",
        "#######b.",
        "#######b.",
        "bb####...",
        ".........")
# 台基，行是 x（-2 北 → 2 南），列是 z（2 西 → -2 东）：e 阶条石 s 方砖 c 碎砖 m 生苔 . 砖没了露土；P 站着的柱 S 断柱
FLOOR = ("PemeP",
         "ess.e",
         "msss.",
         ".cscm",
         "....S")
SLAB = dict(e="andesite", s="stone_brick", c="mossy_cobblestone", m="mossy_stone_brick", P="andesite", S="andesite")
SOIL = ("coarse_dirt", "rooted_dirt", "coarse_dirt", "podzol")


class Tilted:
    """歪倒的局部坐标系：掉在地上的构件仍按原尺寸做，再整个放倒。pivot 是构件自己的中心，at 是它落在哪里"""

    def __init__(self, fr, pivot, at, yaw=0., pitch=0., roll=0.):
        self.fr, self.w, self.cx, self.cz = fr, fr.w, fr.cx, fr.cz
        self.o, self.c, self.M = np.array(at, float), np.array(pivot, float), F._rot(yaw, pitch, roll)

    def pt(self, x, y, z):
        return self.fr.pt(*(self.o + self.M @ (np.array((x, y, z), float) - self.c)))


def build(g):
    fr = g.frame()
    floor(fr)
    timbers(fr)
    bench(fr)
    bones(roof(fr))
    slope(fr)
    litter(fr)
    fr.keep_clear(-1, 1, 0, 0, 3, 3)                    # 从小径踏上来、站住看一会儿的地方


def floor(fr):
    """半砖厚的台基：抬脚就上去。缺砖的地方露土，西南角整个陷了"""
    r = rand("半亭地", 1)
    for i, row in enumerate(FLOOR):
        for j, c in enumerate(row):
            x, z = i - 2, 2 - j
            if c == ".":
                fr.w.soil(*fr.xyz(x, 0, z), SOIL[int(r.integers(4))])
                continue
            fr.set(x, 0, z, "stone_bricks")
            fr.set(x, 1, z, f"{SLAB[c]}_slab[type=bottom]")


def rods(fr, anchor):
    return lambda a, b, t, d, st=WOOD: F.bar(fr.w, fr.pt(*a), fr.pt(*b), t, d, st, anchor=fr.pt(*anchor))


def timbers(fr):
    """两根半柱子；北面的枋还在，西枋断在半中间，东枋一头滑下来搭在断柱上"""
    rod = rods(fr, (.5, 4.4, .5))
    for x, z, top in ((-2, -2, 5), (-2, 2, 5), (2, -2, 2)):                  # 柱芯从第二格起，底下那半格是鼓磴，正好站在半砖上
        fr.box(x, 2, z, x, top, z, T.CORE)
        T.column(fr, x + .5, z + .5, 1.5, top + 1.002, d=.32)
    for dx, dz, h in ((-.06, -.06, .50), (.05, .06, .26), (.06, -.05, .12)):                       # 断口的木茬
        rod((2.5 + dx, 2.9, -1.5 + dz), (2.5 + dx * 1.5, 3.0 + h, -1.5 + dz * 1.5), .11, .11, RAW)
    # 北枋、随枋、挂落；挂落东头掉了一截
    rod((-1.5, 5.62, -2.0), (-1.5, 5.62, 3.0), .34, .20)
    rod((-1.5, 5.10, -1.4), (-1.5, 5.10, 2.4), .16, .12)
    p, q = fr.pt(-1.5, 5.0, -.2), fr.pt(-1.5, 5.0, 2.375)
    F.frieze(fr.w, (p[0], p[2]), (q[0], q[2]), p[1])
    # 西枋：从西北柱挑出一截
    rod((-1.9, 5.62, 2.5), (.15, 5.52, 2.5), .34, .20)
    for dy, dz, ln in ((.10, .04, .34), (-.08, -.04, .50)):
        rod((.1, 5.52 + dy, 2.5 + dz), (.15 + ln, 5.50 + dy, 2.5 + dz), .10, .09, RAW)
    rod((-1.40, 4.95, -1.34), (2.62, 2.98, -1.46), .34, .20)            # 东枋：北头脱了榫坠下一截，南头架在断柱上
    rod((2.15, 1.13, 3.0), (3.0, 1.13, -1.2), .24, .24)                 # 西南柱倒在陷下去的那一角，屋面压着它


def bench(fr):
    """北面一间的坐槛和鹅颈靠背：朱漆褪了，靠背东头掉了两尺"""
    red, rod = T.RED.bar, rods(fr, (-.5, 2.6, .5))
    rod((-1.5, 1.98, -1.36), (-1.5, 1.98, 2.36), .07, .42, red)
    rod((-1.5, 1.72, -1.36), (-1.5, 1.72, 2.36), .44, .07)
    for h, x, a in ((2.66, -2.06, .05), (2.34, -1.88, -.25)):
        rod((x, h, a), (x, h, 2.40), .07, .07, red)
    for i in range(6):
        rod((-1.68, 2.0, .22 + i * .40), (-2.06, 2.68, .22 + i * .40), .05, .06, red)
    fr.box(-2, 2, -1, -2, 2, 1, "barrier")              # 细件没有碰撞，免得人从坐槛里穿过去


def roof(fr):
    """屋面照整座的做法先铺满，再按 ROOF 裁。檐口两圈留着方块，上面和断口用斜贴的薄瓦，看得见瓦有多薄"""
    sh = R.Shell(fr, -4, 4, -4, 4, EAVE, R.TING[9], TILES)
    sh.rings()
    sh.soffit()
    keep = {(i - 4, 4 - j): c for i, row in enumerate(ROOF) for j, c in enumerate(row)}
    ring = lambda x, z: 4 - max(abs(x), abs(z))
    for x, y, z in list(sh.B):
        c, r = keep.get((x, z), "."), ring(x, z)
        if c != "#" or r > 1:
            del sh.B[(x, y, z)]
        elif (x, y, z) in ((-3, -1, -2), (-2, 0, 4)):   # 断口上孤零零的两格，一片望板、一块檐口瓦，旁边没有方块接它；檐口那一格下面改用斜贴的厚瓦补上
            del sh.B[(x, y, z)]
        elif r == 1 and y == 0:                         # 瓦下的里口木；断口上和角上的几格掏空
            if (x, z) in ((-2, 3), (-3, -2), (-3, 3)):
                del sh.B[(x, y, z)]
            else:
                sh.B[(x, y, z)] = WOOD
    sh.wing(-1, 1, start=4.3)
    plate(sh, -2, 4, .5, -.012, sh.shown(-2, 4))
    spine(sh, -1, 1, (4.2, 3, 2, 1, .2))
    for (x, z), c in keep.items():
        r = ring(x, z)
        if c == ".":
            continue
        if c == "#":
            sh.plated.add((x, z))                       # 里面几圈是斜瓦片，不是方块；记下来，瓦垄和滴水才跟着铺
        if c == "#" and (x + 4, 4 - z) not in R.WING:
            plate(sh, x, z, state=sh.shown(x, z))
        if r > 1 or c == "b" or (x, z) == (-3, -2):     # 望板钉在椽子上，跟着坡走
            plate(sh, x, z, .06, -.19, BARE if c == "b" else BOARD)
    sh.rod([(-1.97, .48, -1.6), (-1.97, .48, 3.0)], (.98, .05), WOOD)                              # 檐檩底下的垫板
    sh.rod([(-2.0, .48, 2.98), (-1.05, .48, 2.98)], (.98, .05), WOOD)
    for p, q in (((-4.02, -.095, -1.012), (-2.0, -.095, -1.012)), ((-.988, -.095, 3.0), (-.988, -.095, 5.02))):      # 断口上望板的白边，各挡一条褪灰的旧木
        sh.rod([p, q], (.21, .024), BARE)
    return sh.lay()


def plate(sh, x, z, thick=.17, drop=0., state=TILE, grow=1.02):
    """一格斜瓦：看它在哪一坡，顺着提栈曲线贴；戗角上的一格取两坡的平均"""
    r = sh.n - max(abs(x), abs(z))
    a, b = sh.p(r), sh.p(r + 1)
    kx, kz = abs(x) >= abs(z), abs(z) >= abs(x)
    e = (b - a) / (kx + kz)
    sx, sz = -1 if x > 0 else 1, -1 if z > 0 else 1
    sh._plate((x + .5, (a + b) / 2 - (e / 2 if kx and kz else 0), z + .5), (1, e * sx * kx, 0), (0, e * sz * kz, 1), thick, drop, state, grow)


def spine(sh, sx, sz, marks):
    """戗脊底下的灰背：脊压在两坡瓦的折线上，折线比瓦片的平面高，不垫就透光。跟着这只翼角的走线"""
    X, Z = (sh.x1 + 1 if sx > 0 else sh.x0), (sh.z1 + 1 if sz > 0 else sh.z0)
    line = [(s, *R.flare(s, *sh.wings[sx, sz])) for s in marks]
    sh.rod([(X + sx * (out - s), sh.p(s) + up - .20, Z + sz * (out - s)) for s, up, out in line], (.46, .15), TILE)


def rafter(sh, side, at, lo, hi, dy=-.33, t=.11):
    """一根椽：side 是哪一坡，at 是沿檐口的位置，从离檐 lo 处到 hi 处，折线跟着提栈走（两头剩不到半格的不折）"""
    ds = [lo, *[k for k in (2, 3) if lo + .5 < k < hi - .5], hi]
    put = {"w": lambda d: (at, 5 - d), "e": lambda d: (at, d - 4), "s": lambda d: (5 - d, at), "n": lambda d: (d - 4, at)}[side]
    sh.rod([(put(d)[0], sh.p(d) + dy, put(d)[1]) for d in ds], (t, t), WOOD)


def bones(sh):
    """断口上露着的骨头：雷公柱、断了的由戗、长短不齐的椽子"""
    hip = lambda sx, sz: lambda s: (.5 + sx * (4.5 - s), sh.p(s) - .46, .5 + sz * (4.5 - s))
    sh.rod([(.5, 2.1, .5), (.5, 4.0, .5)], (.20, .20), WOOD)                                       # 雷公柱，底下雕成一枚垂莲
    sh.rod([(.5, 1.92, .5), (.5, 2.2, .5)], (.32, .32), WOOD)
    for sx, sz, d in ((1, 1, 2.9), (1, -1, 3.4)):                                                 # 南边两根由戗的断茬
        q = hip(sx, sz)
        sh.rod([q(4.46), q(d)], (.20, .16), WOOD)
    for x, lo, hi in ((-1.35, -.1, 2.4), (-.75, .3, 3.4), (-.2, 1.6, 3.8)):
        rafter(sh, "w", x, lo, hi)
    for x, lo, hi in ((-2.95, -.1, 1.5), (-2.45, .5, 2.0), (-1.95, -.2, 2.4), (-1.45, 1.6, 3.3), (-.95, 2.0, 3.5), (-.45, 2.6, 3.9)):
        rafter(sh, "e", x, lo, hi)
    q = hip(-1, -1)                                                                               # 东北角梁还伸在外面，瓦没了
    sh.rod([q(4.46), q(3), q(2), q(.6)], (.20, .16), WOOD)


def slope(fr):
    """塌下来的南坡：三格宽一片，朝西南扭着坐到地上，檐口埋在草里，上边斜搁在残台上，断了的椽子还伸着，蔓草已经爬上来（「青青蔓艸春長」）"""
    sh = R.Shell(Tilted(fr, (4, 1, .5), (2.0, 1.72, .85), yaw=-28, pitch=4, roll=8), -4, 4, -4, 4, 0, R.TING[9], TILES)
    for x, z in ((4, 1), (4, 0), (4, -1), (3, 1), (3, 0), (3, -1), (2, 1), (2, 0)):
        plate(sh, x, z, .30 if x == 4 else .17, 0, OLD if (x, z) in ((3, 1), (4, -1)) else TILE)
        if x < 4:
            plate(sh, x, z, .06, -.19, BOARD)
    for z, lo, hi in ((-.8, .4, 2.5), (-.25, .4, 3.0), (1.75, .4, 3.4)):
        rafter(sh, "s", z, lo, hi)
    for j in range(9):                                  # 瓦垄：摔下来震散了几截；檐口的滴水还剩一半
        z = -1 + (j + .5) / 3
        for d in range(2 if z < 0 else 3):
            if (j * 7 + d * 5) % 11 not in (3, 8):
                sh.row((5 - d, sh.p(d), z), (4 - d, sh.p(d + 1), z), OLD if (j + d) % 4 == 0 else TILE, d == 0)
        if j % 3 != 1:
            o, k = np.array((5.03, .42, z + 1 / 6)), np.array((0, .06, .06))
            F.bar(sh.fr.w, sh.pt(*(o - k)), sh.pt(*(o + k)), .17, .03, TILES.curve, up=np.array(sh.pt(5, .5, -.5)) - sh.pt(5, 0, 0), anchor=sh.pt(5.6, .9, z))
    r = rand("半亭蔓草", 1)
    for x, z in ((4.45, 1.3), (4.6, 1.05), (4.3, 1.5), (4.55, -.15), (4.7, -.4), (4.4, .1), (3.45, -.6), (3.3, -.45)):          # 几小撮叠成一片
        d, a, (p, q) = 5 - x, math.radians(r.uniform(0, 90)), r.uniform(.22, .46, 2)
        e = sh.p(int(d)) - sh.p(int(d) + 1)
        u, v = np.array((math.cos(a), 0, math.sin(a))) * p, np.array((-math.sin(a), 0, math.cos(a))) * q
        u[1], v[1] = e * u[0], e * v[0]
        sh._plate((x, sh.p(d), z), u, v, .07, .05, G.leaf("azalea_leaves"))
    fr.box(2, 1, -1, 2, 1, 1, "barrier")                # 走不过去
    fr.box(3, 1, 0, 3, 1, 1, "barrier")
    fr.box(1, 2, -1, 1, 2, 1, "barrier")
    fr.box(0, 2, -1, 0, 2, 1, "barrier")                # 屋面上头斜在台子当中，齐胸高，一直搭到靠墙的坐槛前
    fr.box(-1, 2, 0, -1, 2, 1, "barrier")


def litter(fr):
    """碎瓦一小摞一小摞"""
    r = rand("半亭瓦", 3)
    for x, z in ((3.3, -2.2), (3.4, -3.3), (2.4, -2.8), (1.4, -2.7), (.6, -3.2), (-.5, -2.6), (-1.4, -3.2),
                 (1.2, -1.75), (.2, .9), (.5, 2.5), (1.75, 2.7), (3.5, 2.2), (-.5, -.9), (-2.6, .4)):
        y = 1.5 if -2 <= x < 2 and -2 <= z < 3 and FLOOR[math.floor(x) + 2][2 - math.floor(z)] != "." else 1.0
        yaw = r.uniform(0, 180)
        for k in range(int(r.integers(1, 3))):
            F.box(fr, TILE if r.random() < .75 else OLD, (x + r.normal(0, .15), y + .05 + .05 * k, z + r.normal(0, .15)), (.36, .055, .30),
                  yaw + r.normal(0, 22), r.normal(0, 14), r.normal(0, 14), anchor=(x, y + 1.1, z))


def wisteria(fr):
    """藤花：老藤从柱脚拧着上去，沿断枋爬到断口，一串串垂下来（「裊裊藤花」）。花一朵一朵串着，上宽下尖，叶是羽状的"""
    w, r = fr.w, rand("半亭藤", 2)
    rod = rods(fr, (-.6, 3.6, 3.4))
    for size, thin, V in (
            (.20, .014, ((-2.45, .92, 2.62), (-2.05, 1.6, 2.90), (-1.35, 2.2, 2.82), (-1.16, 2.85, 2.42), (-1.60, 3.5, 2.16), (-1.84, 4.1, 2.60), (-1.38, 4.7, 2.86), (-1.12, 5.3, 2.72),
                         (-.55, 5.80, 2.72), (.3, 5.68, 2.45))),
            (.12, .008, ((-2.30, .95, 2.90), (-1.55, 1.75, 2.92), (-1.86, 2.75, 2.70), (-1.62, 3.6, 2.86), (-1.16, 4.3, 2.60), (-1.62, 5.2, 2.14)))):      # 两股拧着
        for i, (a, b) in enumerate(zip(V, V[1:])):
            rod(a, b, size - thin * i, size - thin * i, "acacia_wood[axis=x]")
    top = [np.array(p) for p in ((-1.12, 5.3, 2.72), (-.55, 5.80, 2.72), (.3, 5.68, 2.45), (1.05, 5.62, 2.60))]      # 爬到断口的那一段，花叶都从这里垂
    rod(top[2], top[3], .09, .07, "acacia_wood[axis=x]")
    n = 26
    for i in range(n):                                   # 花串：一条短蔓挑出来，梢上垂一串，上宽下尖，长短参差
        p, _ = G.along(top, (i + r.uniform(.1, .9)) / n)
        a, out = r.uniform(0, 6.28), r.uniform(.10, .46)
        q = p + (math.cos(a) * out, r.uniform(-.10, .06), math.sin(a) * out * .8 + .10)
        rod(p, q, .018, .018, "acacia_wood[axis=x]")
        B.raceme(w, fr.pt(*q), r.uniform(.36, .74), r, r.uniform(.10, .135))
    n0 = len(w.displays)
    for i in range(24):                                  # 叶：羽状的，从蔓上披下来，盖在花串上头
        p, _ = G.along(top, (i + r.uniform(.1, .9)) / 24)
        a = r.uniform(0, 6.28)
        B.pinnate(w, fr.pt(*(p + (0, r.uniform(-.02, .12), 0))), (math.cos(a), r.uniform(.1, .6), math.sin(a)), r.uniform(.30, .46), r)
    afar.mass(w, n0, 9, 60, .5, .045)
    veil(fr, rod)


# 北檐底下藤叶最厚的几格：(x, z): (从第几层, 到第几层)
VEIL = {(-3, 2): (3, 4), (-3, 1): (3, 5), (-3, 0): (3, 5), (-3, -1): (4, 5)}


def veil(fr, rod):
    """藤从西北柱头分出一枝，贴着北檐底下爬过去，蔓子一条条披下来：西头长、东头短，底边参差。
    当中几格整叶是芯——从水阁隔着亭子望过来，梅冠叫它挡住，「忽然大梅樹一株」要留给转过湖石的那一步。芯外头披薄叶片，再叫蔓上的羽叶盖住，看不出方块"""
    w, r = fr.w, rand("半亭藤帘")
    core = [fr.xyz(x, y, z) for (x, z), (a, b) in VEIL.items() for y in range(a, b)]
    for c in core:
        w.set(*c, G.leaf("oak_leaves"))
    G.shingle(w, r, core, 5)
    arm = [np.array(p) for p in ((-1.62, 4.3, 2.86), (-2.35, 5.05, 2.74), (-2.86, 5.42, 1.9), (-2.98, 5.50, .8), (-2.84, 5.40, -.3), (-2.95, 5.16, -1.5))]
    for i, (a, b) in enumerate(zip(arm, arm[1:])):
        rod(a, b, .085 - .012 * i, .085 - .012 * i, "acacia_wood[axis=x]")
    away, n0 = np.array(fr.pt(-1, 0, 0)) - fr.pt(0, 0, 0), len(w.displays)  # away 是亭子外头那一边
    for i in range(17):
        t = (i + r.uniform(.2, .8)) / 17
        top, _ = G.along(arm, .30 + .70 * t)
        ln, p, u = (2.55 - 1.65 * t) * r.uniform(.62, 1.08), np.array(fr.pt(*(top + (r.uniform(-.42, .16), .02, 0)))), B.unit(away * r.uniform(-.1, .5) + (0, -1, 0))
        for k in range(max(3, round(ln / .21))):                           # 一节一片羽叶，左一片右一片，朝外的多
            q = p + u * .21
            F.bar(w, p, q, .016 - .0006 * k, .016 - .0006 * k, "green_terracotta", ext=.003)
            side = np.cross(away, (0, 1, 0)) * (1 if (i + k) % 2 else -1)
            B.pinnate(w, q, side * r.uniform(.5, 1) + away * r.uniform(.1, .9) + (0, r.uniform(-.2, .3), 0), r.uniform(.24, .38) * (1 - .02 * k), r, 4)
            p, u = q, B.unit(u + r.normal(0, .10, 3) - (0, .06, 0))
    afar.mass(w, n0, 9, 60, .5, .045)
    for i in range(7):                                                     # 叶底下也垂着几串花
        p, _ = G.along(arm, .22 + .10 * i + r.uniform(-.03, .03))
        B.raceme(w, fr.pt(*(p + (r.uniform(-.55, -.25), -.06, 0))), r.uniform(.34, .60), r, r.uniform(.095, .125))


# 台基四周，行是 x（-5 北 → 3 南），列是 z（2 西 → -4 东）：d 枯榛 b 荆棘 f 蕨 F 大蕨 g 草 w y 野花  _ 空着  . 随它长
WILD = (".gf....",
        "gw.gf..",
        "wgdfyg.",
        "#####bf",
        "###g#f_",
        "####fd_",
        "d####bg",
        "f_###dF",
        "g___Fbd")
PLANTS = dict(d="dead_bush", b="sweet_berry_bush[age=0]", f="fern", g="short_grass", w="azure_bluet", y="oxeye_daisy")


def plant(g):
    """「滿地荊榛」：塌的那半边长满了，来路这边只有草和零星的花"""
    w, fr = g.w, g.frame()
    roads = set().union(*g.routes.values())
    wisteria(fr)
    for name in ("半亭北", "半亭南", "竹径西"):          # 竹窠挨着曲水和断墙：岸石换回土，才长得成一窠
        for a, b in P.GROVES[name]:
            for x, z in [(a + i, b + k) for i in (-1, 0, 1) for k in (-1, 0, 1)]:
                y = g.ground(x, z)
                if y is not None and (x, z) not in roads and w.name(x, y, z) not in G.SOILS:
                    w.soil(x, y, z, "podzol")
    for i, row in enumerate(WILD):
        for j, c in enumerate(row):
            x, z = i - 5, 2 - j
            at = fr.xyz(x, 0, z)
            if c in "#." or at[::2] in roads or g.ground(*at[::2]) is None:
                continue
            if w.name(*at) not in G.SOILS:
                w.soil(*at, "moss_block")
            if c == "F":
                w.tall(*fr.xyz(x, 1, z), "large_fern")
            elif c in PLANTS:
                fr.set(x, 1, z, PLANTS[c])
            fr.keep_clear(x, 1, z, x, 2, z)


STOP = (-8.1, 0, 4.9, 238, -12)                             # 导览站在湖边路上：半边在天上，半边坐在地上
VIEWS = [
    (87.4, -58.4, 34.4, 238, -12, 66),                  # 湖边路：半边在天上，半边坐在地上；左边是太湖石和梅树，右边是断垣、蝴蝶门、篱门
    (91.5, -58.4, 23, 335, -4, 78),                     # 小径北口：先看见完好的一角
    (91.5, -58.4, 33.5, 205, -6, 78),                   # 小径南口回望：断口露椽、露望板
    (88, -50, 37, 215, 28, 50),                         # 俯看
]
