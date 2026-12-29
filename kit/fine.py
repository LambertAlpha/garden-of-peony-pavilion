"""细件：用方块展示实体（block_display）做不受方格限制的东西——真正的圆门框、冰裂窗棂、斜撑。

方块负责体量与碰撞，细件负责线条。件数不设上限，以做得像为准；每一件都是一个实体，要占一点画面时间。
多远还画，不在这里定：core/mount.py 算出每件从园里哪几片地方望得见，照最远的那一片来。另有三样例外：石皮用 upto 分远近两档（kit/stone.py），
枝叶远了换粗的替身（kit/afar.py），匾联的字认得出时一笔不少（kit/letters.py 的 least）。
"""

import math

import numpy as np

from core import states as S
from core import turn


def _quat(R):
    """旋转矩阵 → 四元数，收到五位小数"""
    return [round(v, 5) for v in turn.quats(R[None])[0].tolist()]


TINTED = {"grass_block", "short_grass", "tall_grass", "fern", "large_fern", "vine", "sugar_cane", "lily_pad", "water", "oak_leaves", "jungle_leaves", "acacia_leaves",
          "dark_oak_leaves", "mangrove_leaves"}


TREES = {"oak", "spruce", "birch", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak"}


def grain(state, size):
    """板材贴图的板缝是横的。件立得高、或顺着自身 z 伸得长，缝就横穿过去，拉成一节深一节浅：换成同一种树去了皮的木头，纹路顺着长边"""
    tree, (x, y, z) = state.split("[")[0].removesuffix("_planks"), size
    if tree == state or tree not in TREES:
        return state
    axis = "y" if y > .5 and y > 2.2 * max(x, z) else "z" if z > .5 and z > 2.2 * x and z >= y else None
    return f"stripped_{tree}_wood[axis={axis}]" if axis else state


def put(w, state, p, left, scale, trans, light=None, right=None):
    """登记一件细件。展示实体不吃群系色，草和大多数树叶会变成刺眼的默认亮绿：要绿就用杜鹃叶、樱叶、桦叶、云杉叶、苔块、苔毯、绿陶瓦"""
    if state.split("[")[0] in TINTED:
        raise ValueError(f"细件不能用 {state}：真机里会变成刺眼的默认亮绿")
    S.canon(state)                                                           # 名字、属性写错了，当场就报，不等到出图、导出
    r = lambda v, n: [round(float(x), n) for x in v]
    w.displays.append(dict(state=grain(state, scale), pos=r(p, 4), left=left, **({} if right is None else {"right": right}), scale=r(scale, 5 if right else 4), trans=r(trans, 4),
                           light=light and list(light), part=w.parts[w.cur]))


def unbury(w):
    """全园盖完以后过一遍：锚点落进整块方块里的细件，那一格取不到光，只好当作在露天，屋里的就亮得不对。把锚点挪到离它最近的空格，细件本身不动。返回挪了几件"""
    shut = np.array([S.is_full(p) and not S.name_of(p).endswith(("leaves", "glass", "barrier")) for p in w.pal])[w.g]
    near = np.array(sorted(np.stack(np.meshgrid(*[np.arange(-5, 6) * .4] * 3), -1).reshape(-1, 3), key=lambda v: float(v @ v)))
    c = np.floor(np.array([d["pos"] for d in w.displays], float).reshape(-1, 3)).astype(int) - w.o
    on = np.flatnonzero(((c >= 0) & (c < shut.shape)).all(1))
    deep = [w.displays[i] for i in on[shut[tuple(c[on].T)]]]
    M, t = turn.affine(deep)
    n = 0
    for d, p, mid in zip(deep, t, t + M @ (.5, .5, .5)):
        q = next((q for q in np.round(mid + near, 4) if w.is_air(*(int(a) for a in np.floor(q)))), None)      # 先取整再查：贴着格子线的，取整会落进隔壁
        if q is not None:
            d["trans"], d["pos"], n = [round(float(v), 4) for v in p - q], [float(v) for v in q], n + 1
    return n


def bar(w, a, b, tall, deep, state, up=(0, 1, 0), anchor=None, ext=0.0, light=None):
    """从 a 到 b（世界连续坐标）的一根方杆。tall 是沿 up 方向的厚度，deep 是另一个方向的厚度。

    anchor 是实体所在的位置，应放在空气格里：客户端按它所在的位置决定要不要画，也按那一格的光定明暗。
    light=(天光, 灯光) 只给自己发光的东西。长边是方块自身的 x 轴：树皮、木纹要顺着杆子走，料要写成 [axis=x]
    """
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    n = float(np.linalg.norm(d))
    if n < 1e-6:
        return
    u = d / n
    v = np.array(up, float) - u * float(np.dot(up, u))
    if np.linalg.norm(v) < .44:                      # 杆子和 up 相差不到 26 度：改用固定的横向作准，几节相接的树干才不会各转各的
        v = np.array((1., 0, 0)) - u * u[0]
        if np.linalg.norm(v) < .44:
            v = np.array((0, 0, 1.)) - u * u[2]
    v /= np.linalg.norm(v)
    R = np.stack([u, v, np.cross(u, v)], 1)
    s = np.array([n + 2 * ext, tall, deep], float)
    c = (a + b) / 2
    t = c - R @ (s / 2)
    p = np.array(anchor if anchor is not None else c, float)
    put(w, state, p, _quat(R), s, t - p, light)


def affine(w, origin, ex, ey, ez, state, anchor=None, light=None):
    """把一个方块斜切、拉伸成任意平行六面体：origin 是它的一角，ex/ey/ez 是三条棱（世界坐标）。

    翼角的曲面瓦片靠它：每片只沿坡面倾斜，竖棱仍然竖直，片与片之间不露缝
    """
    A = np.stack([np.array(v, float) for v in (ex, ey, ez)], 1)
    o = np.array(origin, float)
    if np.linalg.det(A) < 0:                         # 左手系会把面翻过来：换一角起算
        o, A = o + A[:, 0], np.stack([-A[:, 0], A[:, 1], A[:, 2]], 1)
    U, sc, V = np.linalg.svd(A)
    if np.linalg.det(U) < 0:
        U[:, 2] *= -1
        V[2] *= -1
    p = np.array(anchor if anchor is not None else o + A.sum(1) / 2, float)
    put(w, state, p, _quat(U), sc, o - p, light, right=_quat(V))


def hook(w, p, state="dark_oak_planks", t=.02, reach=5.):
    """吊着的灯、旛、云板：从 p 往上接一根细绳，够着头上第一样东西为止。梁枋收尾时才换成细件，比原先占的那一格瘦一圈，所以等都做完了再往上量"""
    p, home = np.array(p, float), w.parts[w.cur].split("·")[0]

    def job():
        ds = [d for d in w.displays if d["part"].split("·")[0] == home and abs(d["pos"][0] - p[0]) < 9 and abs(d["pos"][2] - p[2]) < 9 and -2 < d["pos"][1] - p[1] < reach + 2]
        if not ds:
            return
        M, o = turn.affine(ds)
        Q = np.linalg.pinv(M)                                                 # 竖直一条线穿过每一件的哪一段：先换到那一件自己的方格里
        a, b = np.einsum("nij,nj->ni", Q, p - o), Q[:, :, 1]
        flat, b = np.abs(b) < 1e-9, np.where(np.abs(b) < 1e-9, 1., b)
        lo, hi = np.minimum(-a / b, (1 - a) / b), np.maximum(-a / b, (1 - a) / b)
        inside = (a >= 0) & (a <= 1)
        lo, hi = np.where(flat, np.where(inside, -99, 99), lo).max(1), np.where(flat, np.where(inside, 99, -99), hi).min(1)
        over = np.maximum(lo, 0)[(hi > lo) & (hi > .01)]
        if len(over) and .015 < over.min() < reach:
            h = float(over.min()) + .02
            bar(w, p - (0, .01, 0), p + (0, h, 0), t, t, state, up=(1, 0, 0), anchor=p + (0, h * .4, .25))
    w.later.append(lambda: w.later.append(job))


def slab(w, center, size, state, yaw=0.0, anchor=None, light=None):
    """一块平放的方料：center 世界坐标，size (x, y, z)，yaw 度"""
    a = math.radians(yaw)
    u = np.array([math.cos(a), 0, math.sin(a)])
    c = np.array(center, float)
    bar(w, c - u * size[0] / 2, c + u * size[0] / 2, size[1], size[2], state, anchor=anchor, light=light)


def _rot(yaw=0., pitch=0., roll=0.):
    """先绕自身 x（pitch）、z（roll）倾斜，再绕竖轴 yaw，单位度"""
    a, b, c = (math.radians(v) for v in (yaw, pitch, roll))
    Y = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    X = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Y @ X @ Z


def place(w, state, c, M, size, at, light=None):
    """一件方料摆在世界里：c 是中心，M 的三列是它的三条轴，at 是锚点。轴是左右镜像过的就翻一条：方料中心对称，翻了还是它"""
    if np.linalg.det(M) < 0:
        M = M * (-1, 1, 1)
    s = np.array(size, float)
    put(w, state, at, _quat(M), s, c - M @ (s / 2) - at, light)


def box(fr, state, c, size, yaw=0., pitch=0., roll=0., anchor=None, light=None):
    """一件方料：中心 c（局部连续坐标）、尺寸 size，可倾斜。anchor 也用局部坐标，应落在空气格里"""
    o, p = (np.array(fr.pt(*q), float) for q in ((0, 0, 0), c))
    M = np.stack([np.array(fr.pt(*e), float) - o for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], 1) @ _rot(yaw, pitch, roll)
    place(fr.w, state, p, M, size, np.array(fr.pt(*anchor), float) if anchor is not None else p, light)


def whole(ds, upto=48, one=0):
    """屋脊这样衬着天的，缺一节就断了：upto 格以内望得见的一件不少（core/seen.py 的 least）。one 是号：同号的望得见一件就件件都在（core/mount.py 的 _whole）"""
    for d in ds:
        d["least"] = upto
        if one:
            d["one"] = one


def slices(d, n=4):
    """圆拆成 n 片长方料，错着角度叠成 2n 角：[(第几片, 转几度, 窄边)]，长边都是 d，也就是对边距。叠的时候每片要高出一线，不然几张面抢着闪"""
    return [(i, 180 * i / n, d * math.tan(math.pi / 2 / n)) for i in range(n)]


def prism8(fr, state, c, w, h, **kw):
    """八角柱（或八角台面）；w 是对边距"""
    for i, q, t in slices(w):
        box(fr, state, (c[0], c[1] + .0007 * i, c[2]), (w, h, t), q, **kw)


def ring8(fr, c, ri, t, h, state, skip=(), alt=None, **kw):
    """八片栏板拼成的八角圈（井栏、缸沿）；c 是底面中心，ri 内半径"""
    wd, r = 2 * (ri + t) * math.tan(math.radians(22.5)), ri + t / 2
    for k in range(8):
        if k not in skip:
            a = math.radians(45 * k)
            box(fr, (alt or {}).get(k, state), (c[0] + r * math.cos(a), c[1] + h / 2, c[2] + r * math.sin(a)), (t, h, wd), -45 * k, **kw)


# ─────────────────────────── 叶片 ───────────────────────────

RT, EIGHTH = math.sqrt(.5), [0., math.sin(math.pi / 8), 0., math.cos(math.pi / 8)]


def unit(v):
    x, y, z = v
    return np.array((x, y, z), float) / max(1e-9, math.sqrt(x * x + y * y + z * z))


def cross(a, b):
    return np.array((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]), float)


def blade(w, p, u, n, L, W, state, t=.008, anchor=None, light=None):
    """一片菱形薄片：从 p 沿 u 长 L，当中最宽 W，n 是正面朝向。花叶、草叶、落叶、蝶翅都是它。

    就是把方片转四十五度再压扁，两个旋转都写得出来，不必像 affine 那样做奇异值分解——园里这种小叶有好几万片
    """
    u = unit(u)
    v = unit(cross(n, u))
    m = cross(u, v)
    o = np.array(p, float) - m * (t / 2)
    at = np.array(anchor if anchor is not None else o + u * (L / 2), float)
    put(w, state, at, _quat(np.stack([u, m, -v], 1)), (L * RT, t, W * RT), o - at, light, right=EIGHTH)


def spray(w, p, u, wd, ln, state, roll=0., anchor=None):
    """一枝：两片相交的花叶贴图顺着 u 摆，p 是枝根，wd 宽 ln 长。柳丝、花枝、竹梢、草叶都用它"""
    p, u = np.array(p, float), np.array(u, float)
    u = u / np.linalg.norm(u)
    a = np.cross(u, (math.cos(roll), 0, math.sin(roll)))
    if np.linalg.norm(a) < .3:
        a = np.cross(u, (-math.sin(roll), 0, math.cos(roll)))
    a = a / np.linalg.norm(a)
    b = np.cross(a, u)
    affine(w, p - (a + b) * wd / 2, a * wd, u * ln, b * wd, state, anchor=p + u * ln / 2 if anchor is None else anchor)


# ─────────────────────────── 锯花板与笔画 ───────────────────────────

_SAWN = {}


def _sawn(shape, box, px):
    """任意轮廓描成 px 见方的小格，再并成尽量大的方料：每次锯下最大的一块，锯到一格不剩"""
    key = (shape, box, px)
    if key not in _SAWN:
        a0, a1, b0, b1 = box
        n, m = max(1, round((a1 - a0) / px)), max(1, round((b1 - b0) / px))
        da, db = (a1 - a0) / n, (b1 - b0) / m
        G = [[bool(shape(a0 + (i + .5) * da, b0 + (j + .5) * db)) for i in range(n)] for j in range(m)]
        out = []
        while True:
            best, H = (0, 0, 0, 0, 0), [0] * n
            for j in range(m):
                H = [h + 1 if on else 0 for h, on in zip(H, G[j])]
                stack = []
                for i in range(n + 1):
                    h, k = H[i] if i < n else 0, i
                    while stack and stack[-1][1] >= h:
                        k, t = stack.pop()
                        best = max(best, ((i - k) * t, k, i, j + 1 - t, j + 1))
                    stack.append((k, h))
            if not best[0]:
                break
            _, i0, i1, j0, j1 = best
            for j in range(j0, j1):
                G[j][i0:i1] = [False] * (i1 - i0)
            out.append((a0 + (i0 + i1) / 2 * da, b0 + (j0 + j1) / 2 * db, (i1 - i0) * da, (j1 - j0) * db))
        _SAWN[key] = out
    return _SAWN[key]


def cut(w, shape, box, o, u, v, thick, state, px=.03, anchor=None):
    """锯花板：一片薄料锯成任意轮廓——悬鱼、惹草、云头、花牙子都是它。

    shape(a, b) 说板面上这一点有没有料，box=(a0, a1, b0, b1) 是范围；o 是 (0, 0) 在世界里的位置，u、v 是板面的两条轴（单位向量）
    """
    o, u, v = (np.array(q, float) for q in (o, u, v))
    for k, (a, b, da, db) in enumerate(_sawn(shape, box, px)):
        c = o + u * a + v * b
        bar(w, c - u * da / 2, c + u * da / 2, db + .003, thick + .0012 * (k % 3), state, up=v, anchor=anchor, ext=.0015)


def stroke(w, pts, wide, deep, state, up, anchor=None):
    """一笔：贴着面走的一串短杆，宽窄可以渐收——卷草、水纹、灰塑的线脚。

    pts 是世界坐标的点；wide 是笔宽，或 (起笔, 收笔)；deep 是凸出多少；up 是面的法向，一个向量，或每段一个
    """
    m = len(pts) - 1
    w0, w1 = wide if isinstance(wide, tuple) else (wide, wide)
    for i in range(m):
        t = w0 + (w1 - w0) * (i + .5) / m
        bar(w, pts[i], pts[i + 1], deep + .0011 * (i % 2), t, state, up=up[i] if isinstance(up, list) else up, anchor=anchor, ext=t * .22)


def spiral(cx, cy, r0, r1, a0, a1, n=10):
    """一卷：半径从 r0 收到 r1，角度从 a0 转到 a1（度，逆时针为正）"""
    at = lambda r, a: (cx + r * math.cos(a), cy + r * math.sin(a))
    return [at(r0 + (r1 - r0) * i / n, math.radians(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def fair(pts, tol=.012, most=1.6):
    """折线去掉多余的点：直的地方一根到底，弯的地方才断开。离原来的线不超过 tol，每段不长过 most"""
    p = np.array(pts, float)
    keep, i = [0], 0
    while i < len(p) - 1:
        j = i + 1
        while j + 1 < len(p):
            d = p[j + 1] - p[i]
            n = np.linalg.norm(d)
            q = p[i + 1:j + 1] - p[i]
            if n > most or np.linalg.norm(q - np.outer(q @ d, d) / n ** 2, axis=1).max() > tol:
                break
            j += 1
        keep.append(j)
        i = j
    return [pts[k] for k in keep]


# ─────────────────────────── 门框 ───────────────────────────

def ring(cx, cy, r, n):
    """圆上的 n 个点，逆时针"""
    return [(cx + r * math.cos(math.radians(360 * i / n)), cy + r * math.sin(math.radians(360 * i / n))) for i in range(n)]


def flower(cx, cy, ext, ratio=1.0, k=6):
    """海棠形：四瓣，ext 是外伸半径"""
    rho = ext / (1 + ratio)
    de = ratio * rho
    m = (de + math.sqrt(2 * rho * rho - de * de)) / 2
    h = math.degrees(math.atan2(m, m - de))
    out = []
    for q in range(4):
        th = 90 * q
        lx, ly = cx + de * math.cos(math.radians(th)), cy + de * math.sin(math.radians(th))
        for i in range(k):
            a = math.radians(th - h + 2 * h * i / k)
            out.append((lx + rho * math.cos(a), ly + rho * math.sin(a)))
    return out


def border(fr, P, t, state="polished_andesite", z=.5, deep=1.1, anchor=None, closed=True, light=None):
    """沿洞口内沿 P（墙面局部坐标，逆时针）向外贴一圈砖框，框厚 t；转角自动延长，不露缝"""
    n = len(P)
    area = sum(P[i][0] * P[(i + 1) % n][1] - P[(i + 1) % n][0] * P[i][1] for i in range(n))
    if area < 0:
        P = P[::-1]
    mid = anchor or (sum(p[0] for p in P) / n, sum(p[1] for p in P) / n, z)
    a0 = fr.pt(*mid)
    for i in range(n if closed else n - 1):
        a, b = P[i], P[(i + 1) % n]
        p, q = P[i - 1], P[(i + 2) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 1e-6:
            continue
        ux, uy = dx / L, dy / L
        nx, ny = uy, -ux

        def bend(u, v):
            c = (u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v) + 1e-12)
            return math.copysign(math.acos(max(-1, min(1, c))), u[0] * v[1] - u[1] * v[0])
        e0 = max(0, t * math.tan(max(0, bend((a[0] - p[0], a[1] - p[1]), (dx, dy))) / 2)) if closed or i else 0
        e1 = max(0, t * math.tan(max(0, bend((dx, dy), (q[0] - b[0], q[1] - b[1]))) / 2)) if closed or i < n - 2 else 0
        A = (a[0] - ux * e0 + nx * t / 2, a[1] - uy * e0 + ny * t / 2)
        B = (b[0] + ux * e1 + nx * t / 2, b[1] + uy * e1 + ny * t / 2)
        up = fr.pt(-uy, ux, .5)
        o = fr.pt(0, 0, .5)
        bar(fr.w, fr.pt(A[0], A[1], z), fr.pt(B[0], B[1], z), t, deep + .006 * (i % 3), state, up=[u - v for u, v in zip(up, o)], anchor=a0, light=light)


# ─────────────────────────── 窗棂 ───────────────────────────

def clip(seg, W, H):
    """线段落在 W × H 里的那一截；整个在外头的返回 None"""
    x1, y1, x2, y2 = seg
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0., 1.
    for p, q in ((-dx, x1), (dx, W - x1), (-dy, y1), (dy, H - y1)):
        if abs(p) < 1e-12:
            if q < -1e-9:
                return None
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
    return None if t1 - t0 < 1e-6 else (x1 + t0 * dx, y1 + t0 * dy, x1 + t1 * dx, y1 + t1 * dy)


def ice(W, H, cells=11, seed=3, tries=360, lo=42):
    """冰裂纹：每次把最大的一块切一刀；切完每块都是三到五边形，没有尖角，刀的方向尽量互相错开"""
    from core.rand import rng
    r = rng("冰裂窗", seed)
    area = lambda P: abs(sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))) / 2

    def corner(P):
        out = []
        for i in range(len(P)):
            a, b, c = P[i - 1], P[i], P[(i + 1) % len(P)]
            u, v = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
            out.append(math.degrees(math.acos(max(-1, min(1, (u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v) + 1e-12))))))
        return min(out)
    polys, segs, dirs = [[(0, 0), (W, 0), (W, H), (0, H)]], [], [0, 90]
    while len(polys) < cells:
        polys.sort(key=area, reverse=True)
        P = polys.pop(0)
        n, best = len(P), None
        A0 = area(P)
        for _ in range(tries):
            i, j = sorted(r.choice(n, 2, replace=False).tolist())
            a, b = r.uniform(.2, .8), r.uniform(.2, .8)
            A = tuple(P[i][k] + (P[(i + 1) % n][k] - P[i][k]) * a for k in (0, 1))
            B = tuple(P[j][k] + (P[(j + 1) % n][k] - P[j][k]) * b for k in (0, 1))
            P1, P2 = [A] + P[i + 1:j + 1] + [B], [B] + P[j + 1:] + P[:i + 1] + [A]
            if max(len(P1), len(P2)) > 5:
                continue
            q, m = min(area(P1), area(P2)) / A0, min(corner(P1), corner(P2))
            if q < .35 or m < lo:
                continue
            th = math.degrees(math.atan2(B[1] - A[1], B[0] - A[0])) % 180
            dd = min(min(abs(th - d), 180 - abs(th - d)) for d in dirs[-7:] + [0, 90])
            s = min(dd, 24) / 24 * 1.3 + min(m, 60) / 60 * .5 + q * .6 - .2 * math.hypot(A[0] - B[0], A[1] - B[1]) / math.sqrt(A0)
            if best is None or s > best[0]:
                best = (s, th, A, B, P1, P2)
        if best is None:                              # 这一块切不好就放宽一点再来
            lo -= 2
            polys.append(P)
            continue
        _, th, A, B, P1, P2 = best
        segs.append((*A, *B))
        dirs.append(th)
        polys += [P1, P2]
    return segs


def wan(W, H):
    """万字（从正面看是卍）"""
    u, v = W / 32, H / 32
    return [(a * u, b * v, c * u, d * v) for a, b, c, d in ((16, 6, 16, 26), (6, 16, 26, 16), (6, 26, 16, 26), (26, 16, 26, 26), (16, 6, 26, 6), (6, 6, 6, 16),
                                                          (6, 26, 6, 32), (26, 26, 32, 26), (26, 0, 26, 6), (0, 6, 6, 6))]


def begonia(W, H, nx=1, ny=1, seg=4):
    """海棠纹"""
    out = []
    cw, ch = W / nx, H / ny
    for a in range(nx):
        for b in range(ny):
            cx, cy, d = (a + .5) * cw, (b + .5) * ch, min(cw, ch) * .205
            for q in range(4):
                th = math.radians(90 * q)
                lx, ly = cx + d * math.cos(th), cy + d * math.sin(th)
                pts = [(lx + d * math.cos(th + math.radians(-90 + 180 * k / seg)), ly + d * math.sin(th + math.radians(-90 + 180 * k / seg))) for k in range(seg + 1)]
                out += [(*pts[k], *pts[k + 1]) for k in range(seg)]
                out.append((cx + 2 * d * math.cos(th), cy + 2 * d * math.sin(th), cx + cw / 2 * math.cos(th), cy + ch / 2 * math.sin(th)))
                g = (cx + d * (math.cos(th) - math.sin(th)), cy + d * (math.sin(th) + math.cos(th)))
                out.append((*g, cx + cw / 2 * (1 if g[0] > cx else -1), cy + ch / 2 * (1 if g[1] > cy else -1)))
    return out


def lozenge(W, H, p=.5):
    """菱花"""
    out, k = [], -H
    while k < W + H:
        for s in ((k, 0, k + H, H), (k, H, k + H, 0)):
            q = clip(s, W, H)
            if q and math.hypot(q[0] - q[2], q[1] - q[3]) > .06:
                out.append(q)
        k += p
    return out


def well(W, H):
    """柳條變井字：两道长棂、几道横棂分格，当中一格套一个口字，上下、两边各一根短棂接着"""
    a, b, k = W * .28, W * .72, max(1, round(H / .5))
    v, out = H / k, [(a, 0, a, H), (b, 0, b, H)] + [(0, H * j / k, W, H * j / k) for j in range(1, k)]
    for j in range(k):
        c, m, e = v * (j + .5), (b - a) * .24, v * .24
        out += [(0, c, a, c), (b, c, W, c), (W / 2, v * j, W / 2, c - e), (W / 2, c + e, W / 2, v * (j + 1))]
        out += [(a + m, c - e, b - m, c - e), (a + m, c + e, b - m, c + e), (a + m, c - e, a + m, c + e), (b - m, c - e, b - m, c + e)]
    return out


# 下面几种是厅堂门窗用的细格心：棂宽 .028，棂与棂之间净空九到十三厘米——《園冶》「如空僅闊寸許爲佳，猶闊類欄杆」。一处一样，名目都出自《園冶》。
# 返回的线段可以多带一个数：这根棂的粗细是标准的几倍。墙上的漏窗用的是上面那几种粗的，别混用

def long_hex(W, H, p=.152, a=.19, b=.086):
    """人字變六方：上下拉长的六角，一行错开半格"""
    n = max(2, round(W / p))
    p, k = W / n, max(1, round((H + b) / (a + b)))
    q = (H + b) / k
    a, out = q - b, []
    for r in range(k):
        y, off = r * q, p / 2 if r % 2 else 0
        out += [(x, y, x, y + a) for x in (off + p * i for i in range(n + 1)) if .01 < x < W - .01]
        if r < k - 1:
            for i in range(-1, n + 1):
                for s in ((off + p * i, y + a, off + p * (i + .5), y + q), (off + p * (i + .5), y + q, off + p * (i + 1), y + a)):
                    if min(s[0], s[2]) > -.01 and max(s[0], s[2]) < W + .01:
                        out.append(s)
    return out


def slats(W, H, p=.122):
    """柳條：密密的竖棂，隔六十来厘米双横棂一道"""
    n, k = max(3, round(W / p)), max(1, round(H / .8))
    return [(W * i / n, 0, W * i / n, H) for i in range(1, n)] + [(0, H * (j + .5) / k + d, W, H * (j + .5) / k + d) for j in range(k) for d in (-.062, .062)]


def wells(W, H, p=.120):
    """柳條變井字：竖棂两根一组，横棂两根一组，交成一个个井字"""
    n, k = max(2, round(W / p / 2.5)), max(1, round(H / .42))
    u, v = W / n, H / k
    return [(u * (i + .5) + d, 0, u * (i + .5) + d, H) for i in range(n) for d in (-p / 2, p / 2)] + [(0, v * (j + .5) + d, W, v * (j + .5) + d) for j in range(k) for d in (-p / 2, p / 2)]


def triple(W, H, eye=.108):
    """粗格细条三眼：「用木為粗格，中設細條三眼，眼方二寸，不可過大」（《長物志》卷一），这里眼放到三寸，隔着才看得清"""
    n, k = max(1, round(W / eye / 3)) * 3, max(1, round(H / eye / 3)) * 3
    return [(W * i / n, 0, W * i / n, H, 1.45 if i % 3 == 0 else .72) for i in range(1, n)] + [(0, H * j / k, W, H * j / k, 1.45 if j % 3 == 0 else .72) for j in range(1, k)]


def squares(W, H, p=.122):
    """方眼：「古之戶槅，多於方眼而菱花者」"""
    n, k = max(2, round(W / p)), max(2, round(H / p))
    return [(W * i / n, 0, W * i / n, H) for i in range(1, n)] + [(0, H * j / k, W, H * j / k) for j in range(1, k)]


def chevrons(W, H, p=.122):
    """柳條變人字：竖棂到底，隔一段两道横棂，当中夹一排人字"""
    n, k, h = max(2, round(W / p / 2)) * 2, max(1, round(H / .95)), .105              # 人字要瘦高，矮了两边的眼太小
    u, out = W / n, [(W * i / n, 0, W * i / n, H) for i in range(1, n)]
    for j in range(k):
        y = H * (j + .5) / k
        out += [(0, y - h - .014, W, y - h - .014), (0, y + h + .014, W, y + h + .014)]
        out += [(u * i, y - h if i % 2 == 0 else y + h, u * (i + 1), y + h if i % 2 == 0 else y - h, .8) for i in range(n)]
    return out


def bricks(W, H, p=.126, q=.34):
    """玉磚街：竖棂到底，横棂一格错半格，像立起来的砖缝"""
    n = max(2, round(W / p))
    u, k = W / n, max(1, round(H / q))
    v = H / k
    return [(u * i, 0, u * i, H) for i in range(1, n)] + [(u * i, y, u * (i + 1), y) for i in range(n) for y in (v * (j + (.5 if i % 2 else 0)) for j in range(k + 1)) if .02 < y < H - .02]


_ICE = {}


def fine_ice(W, H, seed=0, eye=.030):
    """冰裂的细料：一块约三掌见方。切一回要算一阵，算过的记着"""
    key = (round(W, 3), round(H, 3), seed)
    if key not in _ICE:
        _ICE[key] = ice(W, H, max(6, round(W * H / eye)), seed, 60, 38)
    return _ICE[key]


LATTICE = {
    "bare": lambda W, H, s: [],
    "pickets": lambda W, H, s: [(W * i / 6, 0, W * i / 6, H) for i in range(1, 6)],
    "well": lambda W, H, s: well(W, H),
    "ice": lambda W, H, s: ice(W, H, max(6, round(W * H * 2.6)), s),
    "begonia": lambda W, H, s: begonia(W, H, max(1, round(W / 2)), max(1, round(H / 2))),
    "wan": lambda W, H, s: wan(W, H),
    "lozenge": lambda W, H, s: lozenge(W, H, .6),
    "long_hex": lambda W, H, s: long_hex(W, H),
    "slats": lambda W, H, s: slats(W, H),
    "wells": lambda W, H, s: wells(W, H),
    "triple": lambda W, H, s: triple(W, H),
    "squares": lambda W, H, s: squares(W, H),
    "chevrons": lambda W, H, s: chevrons(W, H),
    "bricks": lambda W, H, s: bricks(W, H),
    "fine_ice": lambda W, H, s: fine_ice(W, H, s),
}


def lattice(fr, x0, y0, W, H, kind="ice", z=.5, thick=.075, deep=.14, state="white_concrete", frame="white_concrete", seed=0, light=None):
    """在墙面局部坐标 (x0, y0) 起、宽 W 高 H 的窗洞里装一扇花窗；frame 为 None 时不加边框"""
    c = fr.pt(x0 + W / 2, y0 + H / 2, z)
    up = [a - b for a, b in zip(fr.pt(0, 1, .5), fr.pt(0, 0, .5))]
    for i, (x1, y1, x2, y2, *_) in enumerate(LATTICE[kind](W, H, seed)):
        bar(fr.w, fr.pt(x0 + x1, y0 + y1, z), fr.pt(x0 + x2, y0 + y2, z), thick, deep + .004 * (i % 5), state, up=up, anchor=c, ext=thick * .3, light=light)
    if frame:
        f = .16
        for x1, y1, x2, y2 in ((-.08, 0, W + .08, 0), (-.08, H, W + .08, H), (0, .08, 0, H - .08), (W, .08, W, H - .08)):          # 转角只让横料伸过去，竖料顶在当中
            bar(fr.w, fr.pt(x0 + x1, y0 + y1, z), fr.pt(x0 + x2, y0 + y2, z), f, 1.07 if y1 == y2 else 1.06, frame, up=up, anchor=c, light=light)


# ─────────────────────────── 挂落与残彩 ───────────────────────────

def frieze(w, a, b, top, drop=.62, state="dark_oak_planks", t=.05, d=.06):
    """挂落：a、b 是两柱内缘的 (x, z)，top 是枋底。两横、一中横、上下错开的短竖条，两端垂脚向内勾"""
    a, b = np.array(a, float), np.array(b, float)
    W = float(np.linalg.norm(b - a))
    u = (b - a) / W
    P = lambda s, h: (a[0] + u[0] * s, top + h, a[1] + u[1] * s)
    mid = P(W / 2, -.3)
    S_ = [(0, -.03, W, -.03), (0, -.36, W, -.36), (.42, -.2, W - .42, -.2)]
    k = max(3, round(W / .42))
    for i in range(1, k):
        x = W * i / k
        S_.append((x, -.36, x, -.2) if i % 2 else (x, -.2, x, -.03))
    for s, x in ((1, 0.), (-1, W)):
        S_ += [(x + s * .03, -drop, x + s * .03, -.03), (x + s * .03, -drop + .03, x + s * .22, -drop + .03), (x + s * .22, -drop + .03, x + s * .22, -.36)]
    n = (-u[1], 0, u[0])
    for i, (x0, y0, x1, y1) in enumerate(S_):
        bar(w, P(x0, y0), P(x1, y1), t, d + .002 * (i % 4), state, up=n, anchor=mid)


FADED = ("cyan_terracotta", "light_blue_terracotta", "warped_planks", "cyan_terracotta")      # 褪了色的石青、石绿


def painted(w, a, b, y, out, face, r, keep=.55, gold=.35):
    """「畫廊金粉半零星」：廊枋上剥剩的彩画。两头箍头，往里三条退晕的藻头，当中素底露木，只剩两道断断续续的金线和几点金粉。

    a、b 是两柱中心，y 是枋这一格的底，face=1 朝外、-1 朝里；keep 是还剩几成
    """
    a, b = np.array(a, float), np.array(b, float)
    W = float(np.linalg.norm(b - a))
    u = (b - a) / W
    yaw, fr = -math.degrees(math.atan2(u[1], u[0])), _World(w)

    def dab(st, s, h, wd, ht, lift=0.):
        f = face * (.0875 + lift)
        c = (a[0] + u[0] * s + out[0] * f, y + h, a[1] + u[1] * s + out[1] * f)
        box(fr, st, c, (wd, ht, .006), yaw, anchor=(c[0] + out[0] * face * .25, y + .15, c[2] + out[1] * face * .25))

    def flaked(st, s, h, wd, ht, share):
        """一条色带，剥成几小片，边上参差"""
        n = max(1, round(ht / .08))
        for i in range(n):
            if r.random() < share:
                dab(st, s + r.normal(0, .006), h + ((i + .5) / n - .5) * ht, wd * r.uniform(.72, 1), ht / n * r.uniform(.85, 1.02))
    for end, sg in ((.17, 1), (W - .17, -1)):
        flaked(FADED[int(r.integers(4))], end + sg * .06, .18, .10, .29, keep + .25)
        for i, ht in enumerate((.29, .21, .12)):
            flaked(FADED[(i + int(r.integers(2))) % 3] if i < 2 else "brown_terracotta", end + sg * (.20 + .125 * i), .18, .115, ht, keep)
    for h in (.06, .30):
        s = .72
        while s < W - .75:
            d = r.uniform(.12, .45)
            if r.random() < keep:
                dab("raw_gold_block" if r.random() < gold else "yellow_terracotta", s + d / 2, h, d, .022, .001)
            s += d + r.uniform(.02, .12)
    for _ in range(round(14 * gold / .35)):
        dab("raw_gold_block", r.uniform(.3, W - .3), r.uniform(.05, .31), r.uniform(.018, .05), r.uniform(.015, .035), .003)


class _World:
    """世界坐标当局部坐标用"""

    def __init__(self, w):
        self.w = w

    @staticmethod
    def pt(x, y, z):
        return x, y, z
