"""花木：一株一株地长，不是盖一个绿盒子。

季节钉死在农历三月上中旬（《驚夢》）：杜鹃盛开，垂丝海棠与晚桃正好，荼蘼初开，牡丹还含着苞、只早开几朵（「那牡丹還早」），
芍药才出短芽（尋夢「芽兒淺」），荷只有浮叶，大梅树是绿叶青梅（「葉兒青」「梅子磊磊」）。牡丹、芍药、荼蘼、野花野草一叶一瓣地拼，在 kit/bloom.py。
FULL=True 换成「盛花版」：同一批格子，只换花。

所有函数都以「花木」身份写入：只写进空气，碰到建筑或预留净空会自己让开。y 一律是人站的那一格（地面方块上方第一格）。
"""

import math

import numpy as np

from core import noise
from core import states as S
from core.rand import pick
from core.rand import rng as rand
from kit import afar, bloom
from kit import fine as F
from kit.fine import spray, unit

FULL = False                                             # 盛花版开关

SOILS = ("grass_block", "dirt", "podzol", "moss_block", "rooted_dirt", "coarse_dirt", "mud", "pale_moss_block")
D = S.DIRS


def leaf(kind):
    return f"{kind}[persistent=true]"


def limb(w, pts, wood):
    """沿折线长一段枝干，逐格写；返回经过的格子"""
    out = []
    for a, b in zip(pts, pts[1:]):
        a, b = np.array(a, float), np.array(b, float)
        n = max(1, int(round(max(abs(b - a)))))
        for i in range(n + 1):
            p = tuple(int(round(v)) for v in a + (b - a) * i / n)
            if not out or out[-1] != p:
                w.set(*p, wood)
                out.append(p)
    return out


def puff(w, r, c, rad, mix, h=2, drop=.12, ragged=.45):
    """薄叶团：h 层圆盘，越往上越小；边缘缺口多，看得见天"""
    out = []
    cx, cy, cz = (int(round(v)) for v in c)
    for k in range(h):
        R = rad - .9 * k
        for x in range(cx - int(R) - 1, cx + int(R) + 2):
            for z in range(cz - int(R) - 1, cz + int(R) + 2):
                d = math.hypot(x - cx, z - cz)
                if d > R + .35 or (d > R - .6 and r.random() < ragged) or r.random() < drop * (d / R if R > 0 else 0):
                    continue
                if w.set(x, cy + k, z, leaf(pick(r, mix))):
                    out.append((x, cy + k, z))
    return out


def _holds(w, x, y, z):
    n = w.name(x, y, z)
    return n.endswith(("_leaves", "_wood", "_log")) or n in ("moss_block", "pale_moss_block")


def strands(w, r, cells, floor, p, lo, hi, skip=lambda x, z: False):
    """花架上垂下来的藤：只从叶块侧面起挂，贴叶的那一面为真，往下逐格同面。

    四面都写 true 的藤蔓在游戏里会掉光，旧版柳丝就是这么没的。floor 可以是数，也可以是 f(x,z)
    """
    low = floor if callable(floor) else (lambda x, z: floor)
    cols = {}
    for x, y, z in cells:
        cols[(x, z)] = min(cols.get((x, z), 9999), y)
    done, n = set(), 0
    for (x, z), y in sorted(cols.items()):
        for dx, dz in D.values():
            q = (x + dx, z + dz)
            if q in done or skip(*q) or not w.is_air(q[0], y, q[1]) or r.random() > p:
                continue
            faces = [f for f, (ax, az) in D.items() if _holds(w, q[0] + ax, y, q[1] + az)][:2]
            if not faces:
                continue
            st = "vine[" + ",".join(f"{f}=true" for f in faces) + "]"
            done.add(q)
            for k in range(int(r.integers(lo, hi + 1))):
                if y - k < low(*q) or not w.set(q[0], y - k, q[1], st):
                    break
                n += 1
    return n


# ─────────────────────────── 活枝、斜叶：树的样子靠细件，整格的叶只作撑得住、挡得住视线的芯 ───────────────────────────

SIDES = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
OPEN = ("air", "barrier", "vine")                                       # 外头是这几样，叶面就看得见：方块藤收尾时会拆成细叶，挡不住


def taper(pts, t0, t1):
    """枝干的折线：拐角先削一遍，再一节一节收细（粗 t0 → t1，相邻两节差不过半寸，看不出错台）。返回（削过的折线，各节的粗）"""
    at = [np.array(p, float) for p in pts]
    cut = lambda a, b: a + (b - a) * .3
    at = [at[0], *(q for i in range(1, len(at) - 1) for q in (cut(at[i], at[i - 1]), cut(at[i], at[i + 1]))), at[-1]]
    most = math.ceil((t0 - t1) / .025 / (len(at) - 1))
    at = [at[0], *(a + (b - a) * j / k for a, b in zip(at, at[1:]) for k in [max(1, min(most, int(np.linalg.norm(b - a) / .2)))] for j in range(1, k + 1))]
    return at, [t0 + (t1 - t0) * i / max(len(at) - 2, 1) for i in range(len(at) - 1)]


def stem(w, pts, t0, t1, wood="oak_wood", core=True):
    """一根活枝：一节一节收细（taper），粗的叠两件成八角。pts 是世界连续坐标，返回削过的折线。

    core 沿线放看不见的屏障：碰得到，也托得住叶子；梢头细枝不要
    """
    at, thick = taper(pts, t0, t1)
    for a, b, t in zip(at, at[1:], thick):
        for k in range(2 if t > .26 else 1):
            q = math.radians(20 + 45 * k)
            F.bar(w, a, b, t, t, f"{wood}[axis=x]", up=(math.cos(q), .02, math.sin(q)), anchor=(a + b) / 2, ext=t * .22)
        for v in np.arange(0, 1.001, .4 / max(.4, float(np.abs(b - a).max()))) if core else ():
            for m, n_ in ((0, 0), (.3, 0), (-.3, 0), (0, .3), (0, -.3))[:5 if t > .5 else 1]:      # 老干骑在两格之间的，两格都挡上，免得从半边干里穿过去
                x, y, z = a + (b - a) * v + (m * t, 0, n_ * t)
                if y - t / 2 < math.floor(y) + .5:                                                 # 只占着格子上半截的多半在人头顶上，不拦；真碰着眼睛的，garden.guard 会补
                    w.set(math.floor(x), math.floor(y), math.floor(z), "barrier")
    return at


def along(at, t):
    """折线上走到 t 成处：（那一点，走向）"""
    seg = [float(np.linalg.norm(b - a)) for a, b in zip(at, at[1:])]
    s = t * sum(seg)
    for a, b, n in zip(at, at[1:], seg):
        if s <= n:
            break
        s -= n
    return a + (b - a) * min(s / n, 1), (b - a) / n


def onto(at, p):
    """折线上离 p 最近的一点：削过拐角的干不再经过原来的控制点，枝要从这里长出来才不悬空"""
    k = [float(np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)) for a, b in zip(at, at[1:])]
    return min((a + (b - a) * t for a, b, t in zip(at, at[1:], k)), key=lambda q: float(np.linalg.norm(q - p)))


def flare(w, r, c, t, wood, n=5):
    """老树的露根：从干脚往外趴几条，先陡后平，越走越细，梢头扎进土里；一根直的支在那里，像斜撑着几块木板。c 是干脚中心，t 是干的半径"""
    a0, c = r.random() * 6.28, np.array(c, float)
    for i in range(n):
        a = a0 + i * 6.2832 / n + r.normal(0, .25)
        v, k, u = np.array((math.cos(a), 0, math.sin(a))), t + r.uniform(.35, .75), t * r.uniform(.50, .72)
        e = c + v * k - (0, .08 + u * .4, 0)                         # 梢头整个埋进土里，地面上看不见方方的断口
        if S.is_full(w.get(math.floor(e[0]), math.floor(c[1] - .5), math.floor(e[2]))) and w.is_air(math.floor(e[0]), math.floor(c[1] + .1), math.floor(e[2])):
            knee, at = c + v * (t * .82 + (k - t) * .28) + (0, u * .22, 0), (e[0], c[1] + .7, e[2])
            F.bar(w, c + v * t * .45 + (0, t * r.uniform(1.2, 1.9), 0), knee, u * 1.1, u * 1.2, f"{wood}[axis=x]", anchor=at, ext=u * .3)
            F.bar(w, knee, e, u * .8, u, f"{wood}[axis=x]", anchor=at, ext=.05)


def tuft(w, r, p, s, kind, tilt=28, flat=.82, out=(0, 1, 0)):
    """一团歪着放的小叶。out 是露在外面的那个方向，明暗取那一侧空气里的光"""
    F.box(F._World(w), leaf(kind), p, (s, s * flat, s), float(r.uniform(0, 90)), float(r.uniform(-tilt, tilt)), float(r.uniform(-tilt, tilt)),
          anchor=tuple(a + b * (s * .5 + .35) for a, b in zip(p, out)))


def fringe(w, r, cells, n, mix, s=(.42, .80), tilt=28, skip=lambda x, y, z: False, edge=0):
    """给整格的叶丛破边：露在外面的那些面上随手贴 n 团歪斜的小叶，直边直角就看不见了。edge 是两面都露着的棱上再骑一团的机会，棱最像方块"""
    cells = sorted(set(cells))
    open_ = lambda q: w.name(*q) in OPEN and not skip(*q)
    faces = [(c, d) for c in cells for d in SIDES if open_(tuple(a + b for a, b in zip(c, d)))]
    for i in r.permutation(len(faces))[:n]:
        c, d = faces[int(i)]
        k = r.uniform(.40, .62)
        p = [c[j] + .5 + (d[j] * k if d[j] else r.uniform(-.45, .45)) for j in range(3)]
        tuft(w, r, p, r.uniform(*s), pick(r, mix), tilt, out=d)
    if not edge:
        return
    bare = set(faces)
    for c in cells:
        for d, e in ((d, e) for i, d in enumerate(SIDES) for e in SIDES[i + 1:] if (c, d) in bare and (c, e) in bare):
            v = tuple(a + b for a, b in zip(d, e))
            if any(v) and w.name(*(a + b for a, b in zip(c, v))) in OPEN and r.random() < edge:
                p = [c[j] + .5 + (v[j] * r.uniform(.30, .44) if v[j] else r.uniform(-.40, .40)) for j in range(3)]
                tuft(w, r, p, r.uniform(*s), pick(r, mix), tilt, out=tuple(.72 * a for a in v))


def shingle(w, r, cells, n, mix=(("azalea_leaves", 5), ("birch_leaves", 3)), s=(.30, .56), lift=(6, 42), skip=lambda x, y, z: False):
    """给整叶的芯披一层薄叶片：露在外头的每个面上斜挂 n 片，上边贴着、下边翘起，一片压一片往下披；棱上再往外支两三片，直边才断得开。
    叶片只有几毫米厚，近看是一层层叶子；fringe 的叶团是歪着的小方块，离人一两步远的地方用不得"""
    cells, up = set(cells), np.array((0., 1, 0))
    free = lambda c, d: (q := tuple(int(a + b) for a, b in zip(c, d))) not in cells and w.name(*q) in OPEN and not skip(*q)
    for c in sorted(cells):
        bare = [np.array(d, float) for d in SIDES if free(c, d)]
        for d, e in ((d, e) for i, d in enumerate(bare) for e in bare[i + 1:] if d @ e == 0 and free(c, d + e)):
            for _ in range(int(r.integers(2, 4))):
                o, a, b, k = unit(d + e + r.normal(0, .30, 3)), np.cross(d, e), r.normal(0, .8), r.uniform(*s) * 1.35
                a = unit(a - o * float(a @ o))
                a = a * math.cos(b) + np.cross(o, a) * math.sin(b)
                p = np.array(c) + .5 + (d + e) * .46 + np.cross(d, e) * r.uniform(-.5, .5)
                F.affine(w, p - a * k / 2 - o * k * .45, a * k, np.cross(o, a) * .008, o * k * r.uniform(.8, 1.15), leaf(pick(r, mix)), anchor=p + (d + e) * .2)
        for d in bare:
            for _ in range(n):
                k, a, e = r.uniform(*s), r.uniform(0, 6.28), math.radians(r.uniform(*lift))
                if d[1]:                                      # 顶上铺着，底下垂着
                    t = np.array((math.cos(a), 0, math.sin(a)))
                    v = np.cross(t, up) * math.cos(e) - up * math.sin(e) * .6 if d[1] > 0 else -up * math.cos(e) + np.cross(t, up) * math.sin(e)
                else:
                    t, v = np.array((-d[2], 0, d[0])), d * math.sin(e) - up * math.cos(e)
                    b = r.normal(0, .38)
                    t, v = t * math.cos(b) + v * math.sin(b), v * math.cos(b) - t * math.sin(b)
                v = v / np.linalg.norm(v)
                p = np.array(c) + .5 + d * (.5 + r.uniform(.01, .10)) + (r.uniform(-.48, .48, 3) + (0, .10, 0)) * (1 - np.abs(d))
                F.affine(w, p - t * k / 2, t * k, np.cross(v, t) * .008, v * k * r.uniform(.8, 1.15), leaf(pick(r, mix)), anchor=p + d * .3)


def flowered(w, r, cells, n, tone, skip=lambda x, y, z: False):
    """叶丛上开的杜鹃：露着的面上随手挑 n 处，一处一小簇（bloom.truss），朝天和朝人的都有，底下没有"""
    cells, n0 = set(cells), len(w.displays)
    faces = [(c, d) for c in sorted(cells) for d in SIDES if d[1] >= 0 and (q := tuple(a + b for a, b in zip(c, d))) not in cells and w.name(*q) in ("air", "barrier") and not skip(*q)]
    for i in r.permutation(len(faces))[:n]:
        c, d = faces[int(i)]
        d = np.array(d, float)
        bloom.truss(w, np.array(c) + .5 + d * (.5 + r.uniform(.06, .16)) + r.uniform(-.46, .46, 3) * (1 - np.abs(d)), d, r, tone)
    if len(w.displays) > n0:
        afar.mass(w, n0, 9, 72, .5)


def cloud(w, r, p, rad, mix, n, core=0, s=(.36, .70), flat=.7):
    """一团花叶：n 团歪斜的小叶攒成一朵，心里的大、边上的小，疏处透得见天；core 是中间另垫几格整叶（要挡视线的树才用）。返回整叶的格子"""
    c, p, top = [], np.array(p, float), max(b for _, b in mix)
    for _ in range(core * 3):
        q = tuple(int(math.floor(v)) for v in p + r.normal(0, .5, 3) * (1, .6, 1))
        if len(c) < core and q not in c and w.set(*q, leaf(pick(r, mix))):
            c.append(q)
    for _ in range(n):
        v = r.normal(0, 1, 3)
        v = v / np.linalg.norm(v) * (1, flat, 1)
        k, kind = r.uniform(.08, 1.) ** .6, pick(r, mix)
        small = 1 if dict(mix)[kind] == top else .72       # 掺进去的那一种只露一点
        tuft(w, r, tuple(p + v * rad * k), r.uniform(*s) * (1.30 - .62 * k) * small, kind, 36, out=tuple(v / np.linalg.norm(v)))
    return c


# ─────────────────────────── 乔木 ───────────────────────────

WILLOW = (("birch_leaves", 6), ("azalea_leaves", 2), ("mangrove_leaves", 2))
ELM = (("birch_leaves", 6), ("oak_leaves", 4))
PLUM = (("azalea_leaves", 6), ("oak_leaves", 3))
SOPHORA = (("oak_leaves", 6), ("azalea_leaves", 3))
ELM_FINE = (("azalea_leaves", 1),)
WILLOW_FINE = (("azalea_leaves", 1),)                                   # 细件不吃群系色，破边只能用这几种叶
POD = (("end_stone", 6), ("smooth_sandstone", 3), ("birch_planks", 1))        # 榆荚：嫩的黄绿，将落的发白。不用黄绿的混凝土、陶瓦，验收照那两样认梅子


def willow(w, x, y, z, h=9, R=5, lean=(1, 0), floor=None, seed=0):
    """垂杨：老干带弯，向水略斜，枝先扬后垂，柳丝一缕一缕落到水面（「一絲絲垂楊線」（尋夢））。

    lean 朝水；floor 是柳丝最低到哪一层，可给 f(x,z)（水面上取水面、路上取头顶 3 格）
    """
    r, wood = rand("柳", x, z, seed), "pale_oak_wood"
    low = floor if callable(floor) else (lambda a, b: y + 1 if floor is None else floor)
    q, turn = np.array(lean, float) / max(math.hypot(*lean), 1e-6), r.uniform(0, 6.28)
    p, d, trunk = np.array((x + .5, y - .25, z + .5)), np.array((q[0] * .10, 1, q[1] * .10)), []
    trunk.append(p)
    for k, ln in enumerate((.12, .13, .12, .10)):         # 四节，一节一折，左右来回
        b = r.uniform(.13, .26) * (-1) ** k
        d = d + (q[0] * .06 + math.cos(turn) * b, 0, q[1] * .06 + math.sin(turn) * b)
        p = p + d / np.linalg.norm(d) * h * ln
        trunk.append(p)
    trunk = stem(w, trunk, .95, .60, wood)
    f, a0 = trunk[-1], r.random() * 6.28
    flare(w, r, (x + .5, y, z + .5), .50, wood)
    crown, hang = [], []
    for i in range(5):
        a = a0 + .6 + i * 1.2566 + r.normal(0, .2)
        v, k, up = np.array((math.cos(a), 0, math.sin(a))), R * r.uniform(.58, .86), y + h - 1.3 - f[1]
        s = trunk[-1] if i % 2 else along(trunk, .86)[0]
        at = stem(w, [s, f + v * k * .30 + (0, up * .55, 0), f + v * k * .66 + (0, up * r.uniform(.86, 1.05), 0), f + v * k + (0, up * r.uniform(.60, .80), 0)], .40, .12, wood)
        hang += [(at, .30, v)]
        for t in (.42, .60, .78):                         # 旁枝
            s, _ = along(at, t)
            b = a + r.choice((-1, 1)) * r.uniform(.6, 1.2)
            g, ln = np.array((math.cos(b), 0, math.sin(b))), r.uniform(1.0, 1.7) * R / 5
            hang += [(stem(w, [s, s + g * ln * .5 + (0, .35, 0), s + g * ln + (0, r.uniform(-.25, .15), 0)], .11, .05, wood, core=False), .15, g)]
        c = along(at, .62)[0]
        crown += puff(w, r, (c[0] - .5, c[1], c[2] - .5), 1.25, WILLOW, 1)
    crown += puff(w, r, (f[0] - .5, y + h - 2, f[2] - .5), 1.5, WILLOW, 1)
    fringe(w, r, crown, 40, WILLOW_FINE, (.36, .70), edge=.9)
    n0, lines = len(w.displays), []
    for at, t0, v in hang:
        for _ in range(9 if t0 > .2 else 4):
            lines.append(tress(w, r, along(at, r.uniform(t0, 1))[0], math.atan2(v[2], v[0]) + r.normal(0, .8), low))
    for _ in range(26):                                   # 冠顶上也有枝条翻出来再垂，顶才是圆的
        a, k = r.uniform(0, 6.28), R * r.uniform(.05, .42)
        lines.append(tress(w, r, (f[0] + math.cos(a) * k, y + h - 1 + r.uniform(-.2, .5) - k * .25, f[2] + math.sin(a) * k), a, low, el=r.uniform(.2, .8)))
    afar.strands(w, n0, lines, 20)
    return crown


def tress(w, r, p, a, low, el=None):
    """一缕柳丝：先顺枝梢往外扬一点，随即垂直落下。a 是往哪边扬；low(x,z) 是最低到哪，长短随机。返回 (各节的头尾, 宽, 转几分)"""
    el, p, wd = r.uniform(-.5, .45) if el is None else el, np.array(p, float), r.uniform(.20, .30)
    at = [p]
    end = low(math.floor(p[0] + math.cos(a)), math.floor(p[2] + math.sin(a))) + (r.uniform(.05, .5) if r.random() < .35 else r.uniform(.6, 3.4))
    roll, sway = r.uniform(0, 1.57), r.normal(0, .035, 2)
    for k in range(9):
        e = -1.5708 + (el + 1.5708) * math.exp(-1.25 * k)
        u = np.array((math.cos(a) * math.cos(e) + sway[0], math.sin(e), math.sin(a) * math.cos(e) + sway[1]))
        ln = min(1., max(.35, p[1] - end))
        spray(w, p, u, wd * (1 - .05 * k), ln * 1.03, "cave_vines_plant[berries=false]", roll)
        p = p + u / np.linalg.norm(u) * ln
        at.append(p)
        if p[1] <= end + .15:
            break
    return at, wd, roll


def plum(w, x, y, z, R=5.0, clear=3, fruit=20, seed=0):
    """大梅树，全园唯一：「傘兒般蓋的周全」——老干曲折，枝平出，叶盘平顶，檐缘微垂；叶间「梅子磊磊」。

    clear 是冠下净空（3 或 4），总高 = clear+4。干基占 (x..x+1, z..z+1)，伞心在 (x+1, z+1)
    """
    r = rand("梅", x, z, seed)
    old, twig = "dark_oak_wood", "jungle_wood"
    for dx, dz in ((0, 0), (1, 0), (0, 1), (1, 1)):
        w.set(x + dx, y, z + dz, old)
    for dx, dz in ((0, 0), (1, 0), (1, 1)):
        w.set(x + dx, y + 1, z + dz, old)
    for k in range(2, clear):
        for dx, dz in ((1, 0), (1, 1)) if k == 2 and clear > 3 else ((1, 1), (1, 0)):
            w.set(x + dx, y + k, z + dz, old)
    for dx, dz, s in ((-1, 0, "east"), (2, 1, "west"), (0, 2, "north"), (1, -1, "south")):
        w.set(x + dx, y, z + dz, f"dark_oak_stairs[facing={s}]")
    cx, cz, b = x + 1, z + 1, y + clear                    # b：平枝所在层
    w.set(cx, b, cz, old)
    tips, crown = [], []
    for i in range(6):
        a = .35 + i * 6.2832 / 6 + r.normal(0, .12)
        d = R * (.70 + .12 * r.random())
        m, e = (cx + math.cos(a) * d * .5, b, cz + math.sin(a) * d * .5), (cx + math.cos(a) * d, b, cz + math.sin(a) * d)
        limb(w, [(cx, b, cz), m], old)
        tips += limb(w, [m, e], twig)
    for k, (rad, hole) in enumerate(((R, R - 1.6), (R, 1.8), (R - 1.1, 0), (R - 2.1, 0))):      # 从下往上四层：檐口垂下一圈，往里一层比一层高，伞底是拱的
        for xx in range(int(cx - rad - 1), int(cx + rad + 2)):
            for zz in range(int(cz - rad - 1), int(cz + rad + 2)):
                a, d = math.atan2(zz - cz, xx - cx), math.hypot(xx - cx, zz - cz)
                q = rad * (1 + .07 * math.sin(3 * a + 1.1) + .05 * math.sin(5 * a + .4))
                if not hole <= d <= q or (d > q - 1 and r.random() < .22) or r.random() < (.05 if k else .42):
                    continue
                if w.set(xx, b + k, zz, leaf(pick(r, PLUM))):
                    crown.append((xx, b + k, zz))
    got = 0
    for i in list(r.permutation(len(tips))) * 2:
        p = tips[int(i)]
        if got >= fruit or w.name(*p) != twig:
            continue
        for f in r.permutation(list(D)):
            q = (p[0] - D[f][0], p[1], p[2] - D[f][1])     # 荚果的 facing 指向木头
            if w.is_air(*q) and w.set(*q, f"cocoa[age=0,facing={f}]"):
                got += 1
                break
    for a in range(int(-R), int(R) + 1):                   # 树下只有苔，留人坐卧（「守的箇梅根相見」）
        for c in range(int(-R), int(R) + 1):
            if math.hypot(a, c) < 3.0 + r.random():
                w.soil(cx + a, y - 1, cz + c, "moss_block" if r.random() < .8 else "podzol")
    return crown


def elm(w, x, y, z, h=11, R=4.6, mix=ELM, wood="oak_wood", seed=0):
    """榆；换叶即槐（『槐陰庭院』）：主干低分，五大枝各顶一团云，枝上再分小枝，云边是散的。榆的冠底一圈挂着荚（pods）"""
    r = rand("榆", x, z, seed)
    f = (x, y + int(h * .33), z)
    bend = r.uniform(-.35, .35, 2)
    trunk = [np.array(p, float) for p in ((x, y - .6, z), (x + bend[0], y + h * .16, z + bend[1]), f)]
    # 老干多分几节，一节比一节细一点，不露错台
    stem(w, [(1 - t) ** 2 * trunk[0] + 2 * t * (1 - t) * trunk[1] + t * t * trunk[2] + .5 for t in np.linspace(0, 1, 5)], 1.12, .70, wood)
    crown, side = [], []
    for i in range(5):
        a = i * 1.2566 + r.normal(0, .2)
        d, top = R * (.55 + .2 * r.random()), y + h - 3 + int(r.integers(-2, 2))
        e, m = (f[0] + math.cos(a) * d, top, f[2] + math.sin(a) * d), (f[0] + math.cos(a) * d * .45, (f[1] + top) / 2 + 1, f[2] + math.sin(a) * d * .45)
        at = stem(w, [np.array(p, float) + .5 for p in ((f[0], f[1] - .3, f[2]), m, e)], .50, .14, wood)
        side.append((a, onto(at, np.array(m, float) + .5), at[-1]))
        crown += puff(w, r, e, 2.3, mix, 3) + puff(w, r, (f[0] + math.cos(a) * d * .6, (f[1] + top) / 2 + 2, f[2] + math.sin(a) * d * .6), 1.8, mix)
    crown += puff(w, r, (x, y + h - 2, z), 2.3, mix, 3)
    r = rand("榆梢", x, z, seed)
    flare(w, r, (x + .5, y, z + .5), .62, wood)
    for a, m, e in side:
        for q, g in ((m, -1), (m, 1), (e, 1)):
            b, ln = a + g * r.uniform(.6, 1.1), r.uniform(1.2, 1.9)
            s, v = q, np.array((math.cos(b), 0, math.sin(b)))
            tw = stem(w, [s, s + v * ln * .5 + (0, ln * .28, 0), s + v * ln + (0, ln * r.uniform(.1, .6), 0)], .15, .06, wood, core=False)
            cloud(w, r, tw[-1], .75, ELM_FINE, 7, s=(.40, .75))
    fringe(w, r, crown, 74, ELM_FINE, (.42, .86), edge=.3)
    if mix is ELM:
        pods(w, rand("榆荚", x, z, seed), crown, x + .5, z + .5, wood)
    return crown


def pods(w, r, crown, cx, cz, wood, n=34):
    """「一丟丟榆莢錢」（尋夢）：冠底一圈往外垂下一根根细条，条上一团挨一团结满了荚，一团五枚圆钱，两张方片错着角叠成八角。挂在外沿的底下，人站在树外抬头才望得见；挂在冠里就叫叶子挡了。

    荚只有铜钱大，隔了七八步一枚也挑不上（core/seen.py），换成一团一大片黄绿的：站在亭阑之间望过去，还是一串一串的钱
    """
    tight, hung = set(crown), []
    eaves = [c for c in sorted(tight) if (c[0], c[1] - 1, c[2]) not in tight and w.is_air(c[0], c[1] - 1, c[2]) and math.hypot(c[0] + .5 - cx, c[2] + .5 - cz) > 2.2]
    for i in r.permutation(len(eaves)):
        c = eaves[int(i)]
        a = math.atan2(c[2] + .5 - cz, c[0] + .5 - cx) + r.normal(0, .5)
        v, s, ln = np.array((math.cos(a), 0, math.sin(a))), np.array(c) + (.5, .15, .5), r.uniform(.8, 1.5)
        tip = s + v * .75 - (0, ln, 0)
        if len(hung) == n or any(np.linalg.norm(s - b) < 1.05 for b in hung) or not w.is_air(*(math.floor(q) for q in tip)):
            continue
        hung.append(s)
        n0, bunch = len(w.displays), []
        rod = stem(w, [s, s + v * .38 - (0, .06, 0), s + v * .62 - (0, ln * .48, 0), tip], .026, .012, wood, core=False)
        for t in np.arange(.24, 1.001, .13 / ln):
            p, tone = along(rod, t)[0], pick(r, POD)
            bunch.append((p, tone))
            for _ in range(5):
                bloom.disc(w, p + r.normal(0, .040, 3), r.normal(0, 1, 3), r.uniform(.028, .038), tone if r.random() < .7 else pick(r, POD), r)

        def coarse(one, rod=rod, bunch=bunch):
            for a, b in zip(rod[::2], [*rod[2::2], rod[-1]]):
                F.bar(one, a, b, .026, .026, f"{wood}[axis=x]", anchor=b, ext=.01)
            for p, tone in bunch:
                bloom.disc(one, p, r.normal(0, 1, 3) * (1, .4, 1), r.uniform(.070, .088), tone, r)
        afar.twin(w, n0, 7, 40, coarse, whole=False)


def crab(w, x, y, z, h=6, R=2.8, lean=(0, 0), seed=0):
    """垂丝海棠：「一箇海棠絲、翦不斷香囊怪」（冥判）。丛生三本，斜着分开，枝梢弯下来，花一簇一簇吊在枝下。lean 朝水：头一本斜着探出去，梢头快点到水面"""
    r, wood = rand("海棠", x, z, seed), "acacia_wood"                                            # 海棠皮灰褐，衬得出花
    over = math.hypot(*lean) > .1
    c, a0, limbs = np.array((x + .5, y - .2, z + .5)), math.atan2(lean[1], lean[0]) if over else r.random() * 6.28, []
    for i, (t, k, top) in enumerate(((.30, .62, .98), (.23, .84, .80), (.19, .80, .70))):       # 三本：一直两斜，高低错开
        a = a0 + i * 2.0944 + r.normal(0, .25) * (1 - .8 * (over and i == 0))
        k, top = (1.15, .72) if over and i == 0 else (k, top)
        v, up, s = np.array((math.cos(a), 0, math.sin(a))), h * top - .9, r.choice((-1, 1)) * r.uniform(.10, .20)
        g = np.array((-v[2], 0, v[0])) * s                                                       # 左一拐右一拐，不是一根直杆
        limbs.append(stem(w, [c + v * .10, c + v * k * R * .20 + g + (0, up * .30, 0), c + v * k * R * .42 - g * .8 + (0, up * .58, 0), c + v * k * R * .72 + g * .6 + (0, up * .84, 0),
                              c + v * k * R + (0, up, 0), c + v * (k * R + .45) + (0, up - .12, 0)], t, .045, wood))
    drape(w, r, limbs, R, wood)
    return []


def drape(w, r, limbs, R, wood, t0=.42, n=6):
    """垂丝海棠的枝和花：大枝上抽小枝，先扬后垂，花沿着小枝一簇一簇吊下来。limbs 是大枝的折线，t0 是大枝从几成处开始着花"""
    twigs = [(at, t0 + .1) for at in limbs]
    for i, at in enumerate(limbs):
        for k in range(n):
            s, d = along(at, t0 + (.98 - t0) * (k + r.uniform(.2, .8)) / n)
            b = math.atan2(d[2], d[0]) + (1 if (i + k) % 2 else -1) * r.uniform(.6, 1.7)
            g, ln = np.array((math.cos(b), 0, math.sin(b))), R * r.uniform(.42, .66)
            tw = stem(w, [s, s + g * ln * .36 + (0, ln * .34, 0), s + g * ln * .76 + (0, ln * .36, 0), s + g * ln + (0, ln * r.uniform(.02, .22), 0)], .075, .028, wood, core=False)
            twigs.append((tw, .2))
            for q in (.45, .72):                          # 小枝上再分一杈，往下弯
                s2, _ = along(tw, q)
                e = b + (1 if (k + (q > .6)) % 2 else -1) * r.uniform(.5, 1.1)
                v, m = np.array((math.cos(e), 0, math.sin(e))), ln * r.uniform(.42, .62)
                twigs.append((stem(w, [s2, s2 + v * m * .55 + (0, m * .16, 0), s2 + v * m - (0, m * r.uniform(.0, .3), 0)], .035, .018, wood, core=False), .15))
    spurs, n0 = spaced(twigs, .18), len(w.displays)
    low, buds = set(sorted(range(len(spurs)), key=lambda i: spurs[i][0][1])[:60]), []      # 压得低的那些，人就从底下过：一瓣一瓣地拼
    for i, (p, _) in enumerate(spurs):
        buds += bloom.umbel(w, p, r, i in low)
        if r.random() < .35:
            bloom.sprout(w, p, r)
    afar.trade(w, n0, 5, 60, lambda one: bloom.dots(one, buds, r))


def spaced(twigs, gap):
    """沿着一根根小枝每隔 gap 取一点：[(点, 走向)]。twigs 是 (折线, 从几成处起)"""
    out = []
    for at, t in twigs:
        ln = sum(float(np.linalg.norm(b - a)) for a, b in zip(at, at[1:]))
        out += [along(at, q) for q in np.arange(t, 1.0001, gap / ln)]
    return out


def court(w, x, y, z, h=8, mix=SOPHORA, wood="oak_wood", R=1.7, seed=0):
    """庭院里的一株槐或梧桐：独干，过了墙头才分枝，十几团枝叶错落着收成一个蓬松的卵形。

    elm 是两格粗、冠径十格的大树，窄院放不下。每一团叶子只用一种料，免得斑驳。
    庭里的人离干只有两三步，干要往上收细、略有弯，脚下露根。干的弯另取一支随机数：种子是照冠挑的，冠不能跟着变
    """
    r, k = rand("庭树", x, z, seed), rand("庭树的干", x, z, seed)
    foot, a = np.array((x + .5, y, z + .5)), k.uniform(0, 6.28)
    g = np.array((math.cos(a), 0, math.sin(a)))
    trunk = stem(w, [foot + g * d + (0, u, 0) for d, u in ((0, -.6), (.11, h * .24), (-.07, h * .50), (.09, h * .74), (0, h + .4))], .62, .34, wood)
    flare(w, k, foot, .34, wood, 6)
    crown, t = [], r.random() * 6.28
    for j, (d, rad, n) in enumerate(((.75, 1.5, 4), (1.15, 1.4, 4), (1.1, 1.5, 4), (.8, 1.4, 3), (.4, 1.4, 2))):      # 一层比一层转过去半格
        for i in range(n):
            a = t + .8 * j + i * 6.2832 / n + r.normal(0, .15)
            c = (x + math.cos(a) * d * R, y + h - 3 + j, z + math.sin(a) * d * R)
            if j < 3:                                     # 枝从干上斜着抽出来，先扬后平
                s = onto(trunk, np.array((x + .5, c[1] - .9, z + .5)))
                e = np.array(c) + .5
                stem(w, [s, s + (e - s) * (.42, .62, .42), s + (e - s) * (.86, .96, .86)], .22, .09, wood)
            crown += puff(w, r, c, rad, ((pick(r, mix), 1),), 2, drop=.05, ragged=.35)
    crown += puff(w, r, (x, y + h + 2, z), 1.2, ((mix[0][0], 1),), 1, drop=0)
    fringe(w, rand("庭树的碎叶", x, z, seed), crown, 150, ELM_FINE, (.42, .82), edge=.7)      # 整格的冠从墙外、楼上望过来是一垛绿台阶
    return crown


def peach(w, x, y, z, h=5, R=2.0, lean=(0, 0), seed=0):
    """桃：矮干开三叉，朝水的那一枝斜着探出去。枝是一根根细长的直条，花没有梗，贴着条子一路开上去，叶子刚在梢头冒尖；枝间透天"""
    r, wood = rand("桃", x, z, seed), "mangrove_wood"
    c, over = np.array((x + .5, y - .2, z + .5)), math.hypot(*lean) > .1
    a0 = math.atan2(lean[1], lean[0]) if over else r.random() * 6.28
    f = c + (lean[0] * .18 + r.normal(0, .08), r.uniform(1.05, 1.35), lean[1] * .18 + r.normal(0, .08))
    stem(w, [c, (c + f) / 2 + (r.normal(0, .12), 0, r.normal(0, .12)), f], .28, .22, wood)
    wands = []
    for i in range(3):
        a = a0 + i * 2.0944 + r.normal(0, .2)
        v = np.array((math.cos(a), 0, math.sin(a)))
        k, up = (R + .9, h * .34) if over and i == 0 else (R * r.uniform(.62, .95), h * r.uniform(.46, .66))
        at = stem(w, [f - (0, .12, 0), f + v * k * .36 + (0, up * .42, 0), f + v * k * .70 + (0, up * .74, 0), f + v * k + (0, up, 0)], .19, .05, wood)
        wands.append((at, .45))
        for q in (.34, .46, .58, .70, .82, .94):
            s, _ = along(at, q)
            b = a + (1 if round(q * 100) % 24 == 10 else -1) * r.uniform(.35, 1.2)
            g, ln = np.array((math.cos(b), 0, math.sin(b))), R * r.uniform(.44, .70)
            tw = stem(w, [s, s + g * ln * .5 + (0, ln * .40, 0), s + g * ln + (0, ln * r.uniform(.55, 1.0), 0)], .06, .022, wood, core=q < .5 or s[1] < y + 2.2)
            wands.append((tw, .12))
            for t in (.26, .46, .66, .84):                # 条子上再抽条子，左一根右一根
                s2, d = along(tw, t)
                e = unit(d + r.normal(0, .80, 3) + (0, .10, 0))
                wands.append((stem(w, [s2, s2 + e * ln * .28, s2 + e * ln * r.uniform(.45, .75) + (0, .04, 0)], .024, .012, wood, core=False), .08))
    blossom(w, r, wands, y + 2.9)
    return []


def blossom(w, r, wands, eye):
    """桃花：贴着条子一朵一朵开五瓣的，eye 以下、人凑得近的五瓣一蕊，高处的一朵四瓣（三片菱形拼一朵，看着是个方块的角）；隔几步换成一朵一片，看着还是一条条粉枝"""
    pink, n0, buds = ("pink_concrete_powder", "pink_wool", "cherry_planks", "pink_concrete"), len(w.displays), []
    for i, (p, d) in enumerate(spaced(wands, .072)):
        o = unit(np.cross(d, r.normal(0, 1, 3)) + (0, .2, 0))
        c, tone = p + o * .028, int(r.integers(4))
        buds.append((p + o * .034, o, r.uniform(.105, .140), pink[tone]))
        if p[1] < eye and i % 3:
            bloom.floret(w, c, o, r.uniform(.050, .066), (pink[tone], pink[(tone + 1) % 3]), r, cup=r.uniform(18, 46), heart="red_terracotta", anchor=tuple(p + o * .15))
        else:
            bloom.floret(w, c, o, r.uniform(.064, .082), (pink[tone], pink[(tone + 1) % 3]), r, cup=r.uniform(14, 40), heart=None, petals=4, anchor=tuple(p + o * .15))
        if i % 7 == 0:
            bloom.sprout(w, p, r, 2, .06)
    afar.trade(w, n0, 5, 60, lambda one: bloom.dots(one, buds, r))


def pine(w, x, y, z, k=0, seed=0):
    """偃盖松：老干歪出去又拧回来，弯成 S 形，往上收细，披着翘边的鳞皮；四台平叶，台与台之间露枝。k 转几个 90 度"""
    r, wood = rand("松", x, z, seed), "spruce_wood"

    def at(dx, h, dz):
        for _ in range(k % 4):
            dx, dz = -dz, dx
        return x + dx, y + h, z + dz
    mid = lambda *p: np.array(at(*p), float) + .5
    bends = (0, -.6, 0), (-.10, .8, 0), (.95, 2.3, .15), (1.45, 3.3, .45), (.95, 4.4, .75), (.35, 5.3, .65), (.80, 6.3, .60), (1.75, 7.1, .85), (2.05, 7.8, 1.0)
    trunk = stem(w, [mid(*p) for p in bends], .88, .30, wood)
    flare(w, r, (x + .5, y, z + .5), .46, wood)
    scales(w, rand("松皮", x, z, seed), trunk, .88, .30)
    crown = []
    for c, rad, frm in (((-2, 4, 1), 2.2, (1, 3, 0)), ((4, 5, 0), 2.4, (1, 5, 0)), ((1, 6, -2), 2.0, (1, 5, 0)), ((2, 8, 1), 2.8, (2, 7, 1))):
        a, b = onto(trunk, mid(*frm)), mid(c[0], c[1] - .8, c[2])
        stem(w, [a, a + (b - a) * .4 + (0, .25, 0), a + (b - a) * .75 + (0, -.10, 0), b], .34, .14, wood)
        crown += puff(w, r, at(*c), rad, (("spruce_leaves", 1),))
    r, tight = rand("松针", x, z, seed), set(crown)        # 松针一簇簇翘着，把叶台的方边遮掉
    edge = [(c, d) for c in sorted(tight) for d in SIDES if d[1] >= 0 and tuple(p + q for p, q in zip(c, d)) not in tight]
    for i in r.permutation(len(edge))[:150]:
        c, d = edge[int(i)]
        p = [c[j] + .5 + (d[j] * .42 if d[j] else r.uniform(-.45, .45)) for j in range(3)]
        u = (d[0] * .8 + r.normal(0, .35), .75 + r.uniform(0, .5), d[2] * .8 + r.normal(0, .35))
        spray(w, p, u, r.uniform(.50, .80), r.uniform(.40, .66), "spruce_sapling[stage=0]", r.uniform(0, 1.5), anchor=tuple(a + b * .6 for a, b in zip(p, d)))
    fringe(w, r, crown, 40, (("spruce_leaves", 1),), (.40, .74), edge=.6)     # 隔着湖松针看不见，台沿的直角还得靠叶团磨掉
    return crown


SCALE = (("spruce_wood[axis=x]", 5), ("dark_oak_wood[axis=x]", 3))


def scales(w, r, at, t0, t1, top=.72):
    """松皮：一片一片的鳞甲，上头压着、下头翘起来，一圈错着一圈。只贴到分枝的地方，再高就藏进叶里了。at、t0、t1 同 stem：削过的折线、两头的粗"""
    ln = sum(float(np.linalg.norm(b - a)) for a, b in zip(at, at[1:]))
    rows = int(ln * top / .27)
    for i in range(rows):
        t = .04 + (top - .04) * (i + .5) / rows
        p, d = along(at, t)
        R = (t0 + (t1 - t0) * t) * .5
        u = unit(np.cross(d, (0, 0, 1)))
        v, n = np.cross(d, u), 5 if R > .32 else 4
        for k in range(n):
            a = 6.2832 * (k + .5 * (i % 2)) / n + r.normal(0, .10)
            o = u * math.cos(a) + v * math.sin(a)                                  # 朝外
            side, tilt = np.cross(o, d), math.radians(r.uniform(7, 15))
            long, wide = r.uniform(.24, .36), min(r.uniform(.24, .34), R * 1.15)
            q = p + o * (R * 1.03 + .012) + d * r.normal(0, .03)
            e = d * math.cos(tilt) - o * math.sin(tilt)                            # 往上去是贴着的，往下来是翘着的
            F.bar(w, q - e * long / 2, q + e * long / 2, .035, wide, pick(r, SCALE), up=np.cross(side, e) + side * r.normal(0, .06), anchor=q + o * .35)


def jitter(x, z):
    """竹在真机里按坐标随机挪位，每轴最多四分之一格，整竿一致：细件要对准竹竿，先加上它。算法同游戏的 Mth.getSeed(x, 0, z)"""
    i, m = (x * 3129871) ^ (z * 116129781), (1 << 64) - 1
    i = (i * i * 42317861 + i * 11) & m
    i = (i - (1 << 64) if i >> 63 else i) >> 16
    return tuple(max(-.25, min(.25, ((i >> k & 15) / 15 - .5) * .5)) for k in (0, 8))


def plume(w, r, p, a, s=1., n=3):
    """竹梢：从竿顶 p 起一节比一节斜，弯下来垂着叶。a 是往哪边垂"""
    p, e = np.array(p, float), r.uniform(.10, .28)
    for k in range(n):
        u = np.array((math.cos(a) * math.sin(e), math.cos(e), math.sin(a) * math.sin(e)))
        ln, wd = (.85, .72, .60, .5)[k] * s, (.80, .85, .72, .5)[k] * s
        spray(w, p, u, wd, ln * 1.04, f"bamboo[age=0,leaves={'large' if k < n - 1 else 'small'},stage=0]", r.uniform(0, .8))
        p, e, a = p + u * ln, e + r.uniform(.35, .70), a + r.normal(0, .2)


def sprigs(w, r, p, h0, h1, n):
    """竿节上斜出的小枝，带着叶往外垂。p 是竿脚，枝都长在 h0 到 h1 那一段"""
    a0 = r.uniform(0, 6.28)
    for k in range(n):
        a, e, ln = a0 + k * 2.4 + r.normal(0, .3), r.uniform(1.15, 2.0), r.uniform(.55, .95)
        q = np.array(p, float) + (0, h0 + (h1 - h0) * (k + r.uniform(.1, .9)) / n, 0)
        u, kind = (math.cos(a) * math.sin(e), math.cos(e), math.sin(a) * math.sin(e)), "large" if r.random() < .55 else "small"
        spray(w, q, u, r.uniform(.55, .85), ln, f"bamboo[age=0,leaves={kind},stage=0]", r.uniform(0, .8))


def oldcane(w, r, p, h, t=.15, dead=False, way=None):
    """一竿老竹：黄绿发暗，一节一节略有弯，梢头垂叶；枯死的（dead）是干草黄，光着，歪得多，朝 way 那边歪"""
    p, a = np.array(p, float), r.uniform(0, 6.28)
    a = way if dead and way is not None else a
    lean, n, foot = r.uniform(.10, .30) if dead else r.uniform(.0, .05), max(2, int(round(h / 1.5))), p
    for k in range(n):
        u = np.array((math.cos(a) * lean, 1, math.sin(a) * lean))
        q = p + u * h / n
        F.bar(w, p, q, t * (1 - .30 * k / n), t * (1 - .30 * k / n), "stripped_bamboo_block[axis=x]" if dead else "bamboo_block[axis=x]", up=(.8, .02, .6), ext=.01)
        p, lean = q, lean + (0 if dead else r.uniform(.005, .035))
    if not dead:
        plume(w, r, p, a, .9)
        sprigs(w, r, (foot + p) / 2, 0, h * .46, 4)


def shoot(w, r, p, h):
    """一支笋：笋壳一片裹一片，往上收成尖；每一节撇出一片窄窄的壳尖，左一片右一片，越往上越青"""
    p, yaw, t = np.array(p, float), float(r.uniform(0, 90)), h * .15 + .07
    d, n = np.array((r.normal(0, .07), 1, r.normal(0, .07))), 4 + (h > .4) + (h > .65)
    an, wide = tuple(p + (0, h + .2, 0)), lambda u: t * (1 - u) ** .62
    shell = ("packed_mud", "brown_terracotta", "brown_concrete_powder")
    main = shell[int(r.integers(3))]
    for k in range(n):
        a, b, f = p + d * h * k / n, p + d * h * (k + 1.12) / n, wide(k / n)
        kind = "green_terracotta" if k == n - 1 else main if r.random() < .75 else shell[int(r.integers(2))]      # 一支笋一个色，偶尔换一片
        for m in range(2 if k < n - 2 else 1):              # 叠两件，截面是八角，不是方墩
            v = math.radians(yaw + 17 * k + 45 * m)
            F.bar(w, a, b, f * (1 - .04 * m), f * (1 - .04 * m), kind, up=(math.cos(v), .01, math.sin(v)), anchor=an)
        if k:
            v = math.radians(yaw + 180 * k + r.uniform(-25, 25))
            g, q, ln = np.array((math.cos(v), 0, math.sin(v))), p + d * h * (k + .1) / n, h * r.uniform(.16, .26)
            m = q + g * (f * .5 + ln * .20) + (0, ln * .62, 0)
            F.bar(w, q + g * f * .42, m, .008, f * .46, "green_terracotta" if k > 1 else "brown_concrete_powder", up=g, anchor=an)
            F.bar(w, m, m + g * ln * .24 + (0, ln * .34, 0), .007, f * .20, "green_terracotta", up=g, anchor=an)
    F.bar(w, p + d * h * .96, p + d * h * 1.14, t * .16, t * .16, "green_terracotta", anchor=an)


def litter(w, r, x, y, z, n=11, rad=1.5):
    """竹下的干叶：细长的几片，草黄到浅褐，散在地皮上"""
    for _ in range(n):
        a, b = x + r.normal(0, rad * .6), z + r.normal(0, rad * .6)
        c = (math.floor(a), y, math.floor(b))
        if w.is_air(*c) and w.name(c[0], y - 1, c[2]) in SOILS:
            F.box(F._World(w), ("brown_mushroom_block", "stripped_bamboo_block[axis=x]", "packed_mud", "brown_concrete_powder")[int(r.integers(4))], (a, y + r.uniform(.008, .03), b),
                  (r.uniform(.15, .28), .010, r.uniform(.03, .05)), float(r.uniform(0, 180)), float(r.normal(0, 4)), float(r.normal(0, 6)), anchor=(a, y + .4, b))


def arch(p, yaw, up, bend, ln, n=7):
    """一片叶的中脉：从 p 朝 yaw 以仰角 up 抽出去，全长 ln，一路弯下 bend 度。返回各节的点"""
    out, p = [np.array(p, float)], np.array(p, float)
    for j in range(n + 1):
        b = math.radians(up - bend * (j / n) ** 1.25)
        p = p + np.array((math.sin(yaw) * math.cos(b), math.sin(b), math.cos(yaw) * math.cos(b))) * ln / (n + 1)
        out.append(p)
    return out


def pseudostem(w, r, a, b, t):
    """蕉的假茎：叶鞘一层裹一层，下粗上细；外面披着几片枯鞘，梢头往外翻"""
    for k in range(3):
        p, q = a + (b - a) * k / 3, a + (b - a) * (k + 1.06) / 3
        for m in range(2):
            v = math.radians(20 + 45 * m + 17 * k)
            F.bar(w, p, q, t * (1 - .16 * k), t * (1 - .16 * k), "bamboo_block[axis=x]", up=(math.cos(v), .02, math.sin(v)))
    n = float(np.linalg.norm(b - a))
    for k in range(9):
        v, s, e = r.uniform(0, 6.28), r.uniform(0, .55), r.uniform(.3, .55) / max(n, .6)
        g, wd = np.array((math.cos(v), 0, math.sin(v))), t * r.uniform(.28, .5)
        kind = ("packed_mud", "brown_mushroom_block", "stripped_bamboo_block[axis=x]", "brown_concrete_powder")[int(r.integers(4))]
        p, q = a + (b - a) * s + g * t * .55, a + (b - a) * min(s + e, 1) + g * t * .60
        F.bar(w, p, q, .012, wd, kind, up=g, anchor=tuple(q + g * .3))
        F.bar(w, q, q + (b - a) / n * r.uniform(.08, .2) + g * r.uniform(.04, .12), .010, wd * .6, kind, up=g, anchor=tuple(q + g * .3))


def spear(w, p, u, ln):
    """卷着没展开的新叶：一支嫩绿的长锥"""
    for k in range(3):
        F.bar(w, p + u * ln * k / 3, p + u * ln * (k + 1.05) / 3, .085 - .022 * k, .085 - .022 * k, "green_concrete_powder", up=(.7, .02, .7))


def blade(w, r, rib, side, half, old=""):
    """蕉叶：中脉两边各一溜叶片，往下塌一点；顺着侧脉撕开几道口，撕开的那条自己垂下去。old 是「枯」或「黄」"""
    n, wide, dry = len(rib) - 2, (.55, .90, 1., 1., .90, .70, .38), old == "枯"
    skin = {"枯": "brown_mushroom_block", "黄": "bamboo_block[axis=x]"}.get(old, "moss_block" if r.random() < .55 else "azalea")
    stalk = "packed_mud" if dry else "bamboo_block[axis=x]"
    F.bar(w, rib[0], rib[1], .055, .06, stalk, anchor=tuple(rib[1] + (0, .3, 0)))      # 叶柄
    droop = {1: r.uniform(.15, .40), -1: r.uniform(.15, .40)}
    tear = {(int(r.integers(1, n - 1)), int(r.choice((-1, 1)))) for _ in range(5 if old else 3)}
    for j in range(n):
        a, b = rib[j + 1], rib[j + 2]
        u = b - a
        nm = np.cross(u, side)
        nm = nm / np.linalg.norm(nm) * (1 if nm[1] >= 0 else -1)
        F.bar(w, a, b, .022, .034 * (1 - .09 * j), stalk, up=nm, anchor=tuple(b + (0, .3, 0)), ext=.004)
        for m in (1, -1):
            d = droop[m] + (.95 if dry else 0) + (r.uniform(.25, .55) if (j, m) in tear else r.normal(0, .22 if dry else .04))
            v = side * m * math.cos(d) - nm * math.sin(d)
            wd, cut = half * wide[min(j, 6)] * r.uniform(.94, 1.05), .84 if (j, m) in tear or (j - 1, m) in tear else 1.03
            skew = u / np.linalg.norm(u) * wd * r.uniform(.12, .24)                 # 侧脉斜向叶尖
            F.affine(w, a + u * max(1 - cut, 0) / 2 - nm * .012, v * wd + skew, nm * .012, u * cut, skin, anchor=tuple(b + (0, .35, 0) + v * wd * .5))


def footing(w, x, y, z, stones, greens=()):
    """石脚、丛脚：几块半埋的小石，几棵书带草，才不像搁在地上的。都从 (x, y, z) 量起：stones 是 (料, 中心, 尺寸, 转角)，greens 是 (dx, dz, 草)"""
    for st, c, size, turn in stones:
        c = tuple(a + b for a, b in zip(c, (x, y, z)))
        F.box(F._World(w), st, c, size, *turn, anchor=(c[0], c[1] + .7, c[2] + .3))
    for a, b, st in greens:
        a, b = math.floor(x + a), math.floor(z + b)
        if w.name(a, y - 1, b) in SOILS:
            w.set(a, y, b, st)


def duff(w, x, y, z, kind):
    """竹下换土。坎边露着侧面的那一格只用苔，褐土的断面不朝外"""
    w.soil(x, y, z, kind if all(S.is_full(w.get(x + a, y, z + b)) for a, b in D.values()) else "moss_block")


def culm(w, r, foot, h, t, age="绿", out=0.):
    """一竿细竹：脚下粗、梢头细，立着的七成是直的，梢头三成弯下来；枝叶只长在上半截。age 青（今年的）、绿、老（发黄）、枯（光着，歪着）；out 是往哪边弯"""
    skin = {"青": "green_concrete_powder", "绿": "bamboo_block[axis=x]"}.get(age, "stripped_bamboo_block[axis=x]")
    foot, v, n = np.array(foot, float), np.array((math.cos(out), 0, math.sin(out))), max(4, round(h / .95))
    lean, bow = (r.uniform(.12, .30), 0) if age == "枯" else (r.uniform(.0, .05), r.uniform(.10, .20))
    at = [foot + v * h * (lean * q + bow * max(0, q - .55) ** 2 * 4) + (0, h * (q - bow * max(0, q - .6) ** 2 * 1.6), 0) for q in np.linspace(0, 1, n + 1)]
    n0 = len(w.displays)
    for i, (a, b) in enumerate(zip(at, at[1:])):
        d = t * (1 - .60 * i / n)
        F.bar(w, a, b, d, d, skin, up=(.8, .02, .6), ext=.006)
        if i and i < 4:                                    # 眼前的几道节：鼓出一圈，底下一线白粉
            F.bar(w, a - (0, .012, 0), a + (0, .006, 0), d * 1.26, d * 1.26, "stripped_bamboo_block[axis=x]" if age != "青" else "birch_planks", up=(.8, .02, .6))
    mark = [0, n // 2, n * 3 // 4, n]                      # 隔远了一竿三截，不分节
    afar.twin(w, n0, 14, 60, lambda one: [F.bar(one, at[i], at[j], t * (1 - .60 * i / n), t * (1 - .60 * i / n), skin, up=(.8, .02, .6)) for i, j in zip(mark, mark[1:])], whole=False)
    if age == "枯":
        return
    a0 = r.uniform(0, 6.28)
    for k in range(int(r.integers(4, 7))):                 # 小枝：从节上斜着出来，叶子往下披
        p, _ = along(at, r.uniform(.40, .96))
        a, e, ln = a0 + 2.4 * k + r.normal(0, .3), r.uniform(1.1, 1.9), r.uniform(.45, .80)
        u, kind = (math.cos(a) * math.sin(e), math.cos(e), math.sin(a) * math.sin(e)), "large" if k % 3 else "small"
        spray(w, p, u, ln * r.uniform(.75, 1.), ln, f"bamboo[age=0,leaves={kind},stage=0]", r.uniform(0, .8))
    plume(w, r, at[-1] - (at[-1] - at[-2]) * .3, out, r.uniform(.60, .80))


def thin(w, r, a, y, b, h, out):
    """一格地里一到三竿细竹，粗四到八厘米，高低新老都掺着。脚下立两格屏障：竹窠是钻不进去的"""
    def free(way, tall):
        """梢头往那边弯，碰不碰着檐和墙"""
        spots = [(a + .5 + math.cos(way) * u * tall, y + v * tall, b + .5 + math.sin(way) * u * tall) for u, v in ((.10, .8), (.22, .9))]
        return all(w.name(*(math.floor(q) for q in p)) in ("air", "barrier") for p in spots)
    for _ in range(int(r.choice((1, 2, 3), p=(.35, .40, .25)))):
        age = ("青", "绿", "老", "枯")[int(r.choice(4, p=(.34, .46, .13, .07)))]
        tall, a0 = h * r.uniform(.62, 1.) * (.8 if age == "枯" else 1), out + r.normal(0, .5)
        way = next((q for q in (a0 + .8 * k * (-1) ** k for k in range(8)) if free(q, tall)), None)
        if way is None:                                    # 四面都碰：矮一截
            way, tall = out, tall * .6
        culm(w, r, (a + r.uniform(.14, .86), y - .06, b + r.uniform(.14, .86)), tall - .4, r.uniform(.040, .078) * (.75 + .25 * tall / h), age, way)
    for j in (0, 1):
        w.set(a, y + j, b, "barrier")


POLE = .125                                                # 刻得下字的老竹，碗口粗


def pole(w, x, y, z, h, face="south"):
    """一竿刻得下字的老竹：一样是细件，只是粗些、直些。两件扁料交着叠，棱是削掉的；一节一节，节上鼓一圈，底下一线白粉。
    齐眉以下一般粗，字刻在朝 face 的平面上（scars）。脚下的屏障立三格，graffiti 就靠它认出这一竿"""
    e, up, n, n0 = jitter(x, z), (D[face][0], 0, D[face][1]), max(6, round(h / .42)), len(w.displays)
    at = [np.array((x + .5 + e[0], y - .06 + h * i / n, z + .5 + e[1])) for i in range(n + 1)]
    thick = lambda i: POLE * (1 - .55 * max(0, i / n - .32) / .68)
    for i, (a, b) in enumerate(zip(at, at[1:])):
        for u, v in ((1, .78), (.78, 1)):
            F.bar(w, a, b, thick(i) * u, thick(i) * v, "bamboo_block[axis=x]", up=up)
        F.bar(w, b - (0, .012, 0), b + (0, .005, 0), thick(i) * 1.12, thick(i) * 1.12, "stripped_bamboo_block[axis=x]", up=up)
        F.bar(w, b - (0, .030, 0), b - (0, .012, 0), thick(i) * 1.02, thick(i) * 1.02, "birch_planks", up=up)
    mark = [0, n // 3, n * 2 // 3, n]
    afar.twin(w, n0, 14, 60, lambda one: [F.bar(one, at[i], at[j], thick(i), thick(i), "bamboo_block[axis=x]", up=up) for i, j in zip(mark, mark[1:])], whole=False)
    for j in range(3):
        w.set(x, y + j, z, "barrier")
    return True


def crown(w, r, x, y, z, h, a):
    """给 pole 添梢头和小枝。a 是梢往哪边垂"""
    e = jitter(x, z)
    foot = np.array((x + .5 + e[0], y, z + .5 + e[1]))
    if h > 5:
        plume(w, r, foot + (0, h - .10, 0), a)
    sprigs(w, r, foot, max(2.4, h * .42), h, 5)


def clump(w, x, y, z, n=5, lo=6, hi=11, seed=0, least=1, near=True, bar=(), cut=lambda x, z: False):
    """一窠竹：青竿老竿掺着，高的六成、齐檐的二成五、刚过人头的一成五，脚下冒笋、铺落叶，竿梢弯下来。

    near 是人走得近的：竿子用细件，粗四到八厘米，有新有老、有疏有密；cut(x, z) 的格子要留一竿够粗的（pole）给人刻字，一窠只留一竿。
    离路远的用方块竹，省掉笋和落叶；竿顶已长到头，不会疯长。种得下的不足 least 竿就整窠不种，免得水边路边孤零零立一根。
    hi 是连梢在内的高度，檐下照它限高；bar 是要让开的格子
    """
    r = rand("竹", x, z, seed)
    C = [c for c in ((0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (0, -1), (1, -1), (-1, 1)) if (x + c[0], z + c[1]) not in bar]
    k, gone, carve = 0, False, False
    room = sum(w.name(x + a, y - 1, z + b) in SOILS and all(w.is_air(x + a, y + j, z + b) for j in range(4)) for a, b in C)
    if room < least:
        return 0
    for i in r.permutation(len(C))[:int(r.integers(max(3, n - 1), n + 2))]:
        a, b = x + C[i][0], z + C[i][1]
        if w.name(a, y - 1, b) not in SOILS:
            continue
        free = next((j for j in range(hi) if not w.is_air(a, y + j, b)), hi)
        q = r.random()
        h = min(free, int(r.integers(max(lo, hi - 3), hi + 1)) if q < .60 else int(r.integers(min(lo, 5), lo + 2)) if q < .85 else int(r.integers(3, 5)))
        if free < 4 or h < 3:
            continue
        q = r.random()
        if q < .75:
            duff(w, a, y - 1, b, "coarse_dirt" if q < .40 else "rooted_dirt" if q < .55 else "moss_block")
        if w.clear_by[w.at_idx(a, y, b)] not in (0, w.cur):
            continue                                       # 别处留着的净空
        out = math.atan2(b - z + .01 + r.normal(0, .6), a - x + r.normal(0, .6))
        k += 1
        bend = h >= 6                                      # 高的让出两格给弯下来的梢
        e, top = jitter(a, b), h - 2 if bend else h
        if near and (carve or not cut(a, b)):
            thin(w, r, a, y, b, h, out)
            continue
        if near:
            carve = pole(w, a, y, b, top)
            crown(w, r, a, y, b, top, out)
            continue
        for j in range(top):
            lv = "large" if j == top - 1 and (not bend or r.random() < .4) else "small" if j >= top - 2 and h > 4 else "none"
            if not w.set(a, y + j, b, f"bamboo[age={int(h > lo)},leaves={lv},stage=1]"):
                break
        if bend:
            plume(w, r, (a + .5 + e[0], y + top - .04, b + .5 + e[1]), out)
            sprigs(w, r, (a + .5 + e[0], y, b + .5 + e[1]), max(2.2, top * .45), top, 3)
        if r.random() < .82 and free >= 6:    # 同一格里斜对角再立一竿老的：新竹青、老竹黄绿，掺着才不刺眼
            v = [-math.copysign(.20, c) - c * .5 for c in e]
            dead = r.random() < .12 and not gone            # 枯竿一窠最多一根，往窠外歪，两根才不会叉在一起
            gone |= dead
            oldcane(w, r, (a + .5 + v[0], y - .1, b + .5 + v[1]), (min(free, hi) - 1.6) * r.uniform(.62, 1), r.uniform(.12, .165), dead, way=out)
    if k and near:
        litter(w, r, x + .5, y, z + .5)
        for _ in range(int(r.integers(2, 5))):
            a, b = x + .5 + r.normal(0, 1.1), z + .5 + r.normal(0, 1.1)
            c = (math.floor(a), y, math.floor(b))
            if w.is_air(*c) and w.name(c[0], y - 1, c[2]) in SOILS:
                shoot(w, r, (a, y - .02, b), r.uniform(.22, .85))
    return k


def grove(w, cells, ground, gap=2.7, lo=6, hi=11, seed=0, floor=True, near=None, each=5, least=4, bar=(), cut=lambda x, z: False):
    """竹垅：窠与窠之间留空，密处挨着、疏处透风，地面是落叶、褐土与苔，外缘散几块石。

    cells 是范围，near(x,z) 说离路近不近，each 是一窠大约几格竹，least 是至少要有几格种得下，cut 见 clump。返回种下的各窠窠心
    """
    r, soil, thick = rand("竹垅", seed, len(cells)), noise.point(("竹底", seed), 2.4), noise.point(("竹疏密", seed), 4.5)
    cells = sorted(cells)
    inside = set(cells)
    if floor:
        for x, z in cells:
            g = ground(x, z)
            if g is None:
                continue
            q = soil(x, z)
            rim = sum((x + a, z + b) not in inside for a in range(-2, 3) for b in range(-2, 3)) / 25      # 越靠边褐土越少，边界才不成一条线
            if q > .30 + .9 * rim + r.normal(0, .05):
                duff(w, x, g, z, "coarse_dirt" if q > .62 + .5 * rim else "rooted_dirt" if q > .50 + .7 * rim else "moss_block")
            if any((x + dx, z + dz) not in inside for dx, dz in D.values()) and r.random() < .16 and w.is_air(x, g + 1, z):
                w.set(x, g + 1, z, ("mossy_cobblestone_slab[type=bottom]", "tuff_slab[type=bottom]", "fern", "moss_carpet")[int(r.integers(4))])
    cores = []
    for i in r.permutation(len(cells)):
        x, z = cells[int(i)]
        g = ground(x, z)
        if g is None or any(math.hypot(x - a, z - b) < gap * (1.35 - .6 * thick(x, z)) for a, b in cores):
            continue
        if clump(w, x, g + 1, z, each, lo, hi, seed, least=least, near=near is None or near(x, z), bar=bar, cut=cut):
            cores.append((x, z))
    return cores


def scars(w, x, y, z, face, text="", n=4, seed=0, top=1.95):
    """刻在竹皮上的字：刀口裂成一道暗褐，两边鼓起浅色的疤。text 从 top 往下竖着刻，认得出；接着 n 个是认不出的旧题名——
    拿匾上的字拆开，笔画丢掉一大半，剩下的散了、歪了。竿得先立好（pole），字跟着竿在格子里的偏移走"""
    from kit import letters
    r, e = rand("旧刻", x, z, seed), jitter(x, z)
    half = POLE / 2
    up, out = np.array((0, 1., 0)), np.array((D[face][0], 0., D[face][1]))
    right, skin = np.cross(up, out), np.array((x + .5 + e[0], y, z + .5 + e[1])) + out * (half + .0005)
    old = [letters.WORDS[int(i)] for i in r.integers(0, len(letters.WORDS), n)]
    for k, ch in enumerate(list(text) + old):
        new, bars = k < len(text), letters.strokes(ch)
        size, c = half * (1.72 if new else r.uniform(1.3, 1.7)), skin + (0, top - half * 1.95 * k - (0 if new else r.uniform(0, .03)), 0)
        tilt, keep = (0, len(bars)) if new else (r.normal(0, .12), max(3, int(len(bars) * r.uniform(.25, .46))))
        for i in sorted(r.permutation(len(bars))[:keep]):
            u, v, ln, t, deg = bars[int(i)]
            a, ln = math.radians(deg) + tilt + (0 if new else r.normal(0, .12)), ln * size * (1 if new else r.uniform(.6, 1.))
            d, m = right * math.cos(a) + up * math.sin(a), up * math.cos(a) - right * math.sin(a)
            q = c + (right * (u - .5) + up * (v - .5)) * size + out * .0005 * (int(i) % 6)
            for lay, (st, wide, lift) in enumerate((("packed_mud", max(t * size, .007) + .005, .005), ("brown_terracotta", max(t * size * .55, .005), .009))):
                if new or lay == 0 or r.random() < .6:
                    F.bar(w, q - d * (ln / 2 + .002), q + d * (ln / 2 + .002), wide, lift, st, up=m, anchor=tuple(c + out * .3))


def graffiti(w, cells, ground, roads, skip=(), most=26):
    """「刻畫盡琅玕千箇」（拾畫）：cells 里离路三格以内的青竹，朝路那一面留着认不出的旧刻。先挑在格子里站得正的 most 竿，返回候选有几竿"""
    out = []
    for x, z in cells:
        g = ground(x, z)
        if g is None or (x, z) in skip or w.name(x, g + 3, z) != "barrier" or w.parts[w.own[w.at_idx(x, g + 3, z)]] != "竹":
            continue
        d, a, b = min((math.hypot(p - x, q - z), p - x, q - z) for p, q in roads)
        face = ("east" if a > 0 else "west") if abs(a) > abs(b) else "south" if b > 0 else "north"
        dx, dz = D[face]
        if d < 3.2 and all(w.name(x + dx * k, g + 1 + j, z + dz * k) in ("air", "barrier") for k in (1, 2) for j in (1, 2)):
            out.append((max(map(abs, jitter(x, z))), x, z, face))      # 离线图不画竹的偏移，站得正的差得少些
    r = rand("旧刻")
    for _, x, z, face in sorted(out)[:most]:
        n0 = len(w.displays)
        scars(w, x, ground(x, z) + 1, z, face, n=int(r.integers(2, 6)), top=r.uniform(1.6, 2.1))
        F.whole(w.displays[n0:], 5, one=n0 + 1)                      # 刀口只有几毫米宽，照大小一笔也挑不上；走到竹前，一竿的刻痕要一齐在
    return len(out)


def carved(w, x, y, z, face, text="", h=8, seed=0):
    """一竿刻了字的竹（「題名在竹林之上」拾畫）：刀口早已结成浅褐的疤。text 竖着刻、认得出；不给就只剩几个认不出的旧字。返回竿高，梢头的叶另由 crest 添"""
    r = rand("题名", x, z, seed)
    h = next((j for j in range(h) if not w.is_air(x, y + j, z)), h)
    if h < 4 or w.name(x, y - 1, z) not in SOILS:
        return 0
    w.soil(x, y - 1, z, "coarse_dirt")
    pole(w, x, y, z, h, face)
    scars(w, x, y, z, face, text, 1 if text else int(r.integers(3, 6)), seed, 2.00 if text else r.uniform(1.85, 2.10))
    for k in (1, 2):                                       # 前面空出两格：看字的人站的地方
        a, b = x + D[face][0] * k, z + D[face][1] * k
        if w.is_air(a, y, b) and w.is_air(a, y + 1, b):
            w.keep_clear(a, y, b, a, y + 2, b)
    return h


def crest(w, x, y, z, face, h, seed=0):
    """给 carved 那一竿添梢头和小枝，往背着字的一面垂"""
    r = rand("题名梢", x, z, seed)
    crown(w, r, x, y, z, h, math.atan2(-D[face][1], -D[face][0]) + r.normal(0, .5))


def banana(w, x, y, z, stalks=((0, 0, 1.5, 6),), size=1.1, room=None, seed=0):
    """一丛芭蕉（「斜添他幾葉翠芭蕉」寫真）。假茎裹着枯鞘，大叶从茎顶抽上去，六七节慢慢弯下来；叶面从中脉往两边塌，边上顺着侧脉撕开几道口，最外一片枯了垂着。

    stalks 是各竿的 (dx, dz, 茎高, 几片叶)；叶子只往空处长，碰到墙、柱就换个方向、再不行就短一截；room = (x0, z0, x1, z1) 再把叶梢限在一块地方里
    """
    open_ = ("air", "barrier", "light", "short_grass", "fern", "moss_carpet", "vine")
    free = lambda p: w.name(*(int(math.floor(v)) for v in p)) in open_
    for i, (dx, dz, h, n) in enumerate(stalks):
        a, c = x + dx, z + dz
        r = rand("蕉叶", int(a * 8), int(c * 8), seed)
        w.soil(math.floor(a), y - 1, math.floor(c), "moss_block")
        lean, foot = r.normal(0, .06, 2), np.array((a, y - .08, c))
        top = np.array((a + lean[0] * h, y + h, c + lean[1] * h))
        pseudostem(w, r, foot, top, .17 * size)
        u = np.array((r.normal(0, .10), 1, r.normal(0, .10)))
        spear(w, top - (0, .1, 0), u / np.linalg.norm(u), size * r.uniform(.8, 1.15))      # 蕉心：卷着的一支新叶
        ph, m = r.random() * 360, n + 1 + (n > 3)
        leaves = []
        for k in range(m):
            t = max(0, (k - (n > 3)) + .5) / (n + 1)                         # 0 外圈老叶，弯得低；1 当心新叶，还立着
            old = "枯" if k == 0 and n > 3 else "黄" if k == 1 and n > 4 and r.random() < .6 else ""
            up = -58 if old == "枯" else min(36 + 42 * t + r.normal(0, 5), 80)      # 枯叶贴着茎垂下来
            bend = 24 if old == "枯" else 108 - 52 * t + r.normal(0, 6)
            leaves.append((t, old, up, bend, size * (r.uniform(.70, .92) if old == "枯" else r.uniform(1.5, 1.95) * (1 - .22 * abs(t - .55)))))

        def lay(ph, k, turn):
            """第 k 片叶从 ph 起手、让了 turn 次以后落在哪里：长得下就返回 (中脉, 横向)，长不下是 None"""
            t, _, up, bend, ln = leaves[k]
            yaw = math.radians(ph + k * 137.5 + turn * 31)
            rib = arch(top - (0, .10 + .22 * (1 - t) * min(h, 1.5) / 1.5, 0), yaw, up, bend, ln * (1, .8, .62)[turn // 9])
            side = np.array((math.cos(yaw), 0, -math.sin(yaw)))
            ok = all(free(q + side * .22 * size * v) for q in rib[2:] for v in (-1, 0, 1)) and (room is None or (room[0] < rib[-1][0] < room[2] and room[1] < rib[-1][2] < room[3]))
            return (rib, side) if ok else None
        if room is not None:                               # 夹在墙与窗之间的，先试八个方向，挑叶子剪短得最少的那个
            ph = max((ph + 45 * j for j in range(8)), key=lambda q: sum(next(((1, .8, .62)[turn // 9] for turn in range(24) if lay(q, k, turn)), 0) for k in range(m)))
        for k in range(m):
            for turn in range(24):
                got = lay(ph, k, turn)
                if got:
                    blade(w, r, *got, .285 * size * (.48 if leaves[k][1] == "枯" else 1), leaves[k][1])
                    break


# ─────────────────────────── 花台、花坡 ───────────────────────────

def azaleas(w, cells, ground, seed=0, per=3.0, gap=5.0):
    """杜鹃坡（「遍青山啼紅了杜鵑」）：一簇一簇，心高边低；簇间仍是草坡。返回簇旁该横卧几块石头的地方：坡铺好了才放得稳（landscape/knolls.py）"""
    r = rand("杜鹃", seed, len(cells))
    cells = sorted(cells)
    want, cores = max(1, round(len(cells) / 100 * per)), []
    for i in r.permutation(len(cells)):
        c = cells[int(i)]
        if len(cores) < want and all(math.hypot(c[0] - a, c[1] - b) >= gap for a, b in cores):
            cores.append(c)
    spots = []
    for cx, cz in cores:
        R = r.uniform(1.8, 2.5)
        for x in range(cx - 5, cx + 6):
            for z in range(cz - 5, cz + 6):
                g = ground(x, z)
                if g is None or w.name(x, g, z) not in SOILS:
                    continue
                d = math.hypot(x - cx, 1.2 * (z - cz)) + r.normal(0, .35)
                if d <= .55 * R:
                    w.tall(x, g + 1, z, "rose_bush")
                elif d <= R:
                    q = r.random()
                    w.tall(x, g + 1, z, "rose_bush") if q < .22 else w.set(x, g + 1, z, "flowering_azalea" if q < .85 else "azalea")
                elif d <= R + 1.7 and r.random() < .6:
                    f = pick(r, (("pink_petals[flower_amount=4]", .46), ("azalea", .22), ("flowering_azalea", .16), ("poppy", .10), ("short_grass", .06)))
                    w.set(x, g + 1, z, f)
        spots.append((cx + int(r.choice([-3, 3])), cz + int(r.choice([-2, 2]))))
    return spots


# ─────────────────────────── 水面、地被 ───────────────────────────

def reeds(w, spots, y, seed=0):
    """水边的菖蒲、芦苇：甘蔗换不得，用高草与竹丛代"""
    r = rand("蒲", seed, len(spots))
    for x, z in spots:
        if w.name(x, y - 1, z) in SOILS and w.is_air(x, y, z):
            if r.random() < .6:
                w.tall(x, y, z, "tall_grass")
            else:
                w.set(x, y, z, "fern")


def edging(w, cells, ground, density=.6, seed=0):
    """阶下绣墩草：台基外沿一格宽，密密一线（《學圃雜疏》「階砌間」）"""
    r = rand("绣墩草", seed, len(cells))
    n = 0
    for x, z in sorted(cells):
        g = ground(x, z)
        if g is None or r.random() > density or w.name(x, g, z) not in SOILS or not w.is_air(x, g + 1, z):
            continue
        n += bool(w.set(x, g + 1, z, "fern" if r.random() < .6 else "short_grass"))
    return n


def petals(w, x, z, ground, n=45, wind=(1, 1), seed=0, sig=(2.6, 2.2)):
    """落瓣：偏下风铺一片，中心厚边缘薄"""
    r = rand("落瓣", x, z, seed)
    k = 0
    for _ in range(n):
        a, b = round(x + wind[0] + r.normal(0, sig[0])), round(z + wind[1] + r.normal(0, sig[1]))
        g = ground(a, b)
        if g is not None and w.name(a, g, b) in SOILS and w.is_air(a, g + 1, b):
            k += bool(w.set(a, g + 1, b, f"pink_petals[facing={list(D)[int(r.integers(4))]},flower_amount={int(r.choice([1, 2, 3, 4], p=[.35, .3, .2, .15]))}]"))
    return k


def moss(w, cells, ground, seed=0, amount=.5):
    """「蒼苔滑擦」：成片返苔。只换铺地的石料，不换图案石"""
    f = noise.point(("苔", seed), 3.2)
    swap = {"stone_bricks": "mossy_stone_bricks", "cobblestone": "mossy_cobblestone", "andesite": "mossy_cobblestone", "polished_andesite": "mossy_stone_bricks",
            "tuff_bricks": "mossy_stone_bricks", "stone": "mossy_cobblestone"}
    r = rand("苔毯", seed)
    n = 0
    for x, z in cells:
        g = ground(x, z)
        if g is None or f(x, z) > amount:
            continue
        s = swap.get(w.name(x, g, z))
        if s:
            n += bool(w.repaint(x, g, z, s))
            edge = any(not w.is_air(x + a, g + 1, z + b) or ground(x + a, z + b) != g for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if edge and r.random() < .5 and w.is_air(x, g + 1, z):          # 苔毯只长在墙根、石脚、台边，不当路中间的门垫
                w.set(x, g + 1, z, "moss_carpet")
    return n


def creeper(w, cells, y_of, side, seed=0, p=.55, lo=1, hi=4):
    """墙头薜荔：从墙帽下沿垂下来。cells 是墙身格子，side 是藤所在的那一面，y_of 给起挂的 y"""
    r = rand("薜荔", seed, len(cells))
    dx, dz = D[side]
    n = 0
    for x, z in cells:
        if r.random() > p:
            continue
        a, b, y = x + dx, z + dz, y_of(x, z)
        if not S.is_full(w.get(x, y, z)) or not w.is_air(a, y, b):
            continue
        for k in range(int(r.integers(lo, hi + 1))):
            if not S.is_full(w.get(x, y - k, z)) or not w.set(a, y - k, b, f"vine[{S.OPP[side]}=true]"):
                break
            n += 1
    return n
