"""室内地面：底下是整块的石头或木头，管走路和承重；上面贴薄片画砖缝、色差、地衣和落叶。

厅堂用磨过的方砖，「惟廳堂廣廈中鋪，一概磨磚」（《園冶·鋪地》），半米见方，斜铺或正铺；小轩、水阁用条砖错缝、席纹；闺塾是木地板，
《長物志》海論说地屏「南方卑濕，空鋪最宜，略多費耳」，又说「或用氍毹為地衣亦可，然總不如細磚之雅」——绣房床前那一块地衣从这里来。
方砖底下铺 light_gray_concrete_powder：颜色浅、麻点细，看得出是磨过的砖，屋里也亮。
它悬空会掉，下面一定要有实心的一层。薄片离地三五毫米，贴着地面取光；缝是一根通长的细条，所以铺满一间屋也只要几十件。
"""

import math

from core.rand import pick
from core.rand import rng as rand
from kit import bloom
from kit import fine as F
from kit.timber import spans

SEAM = "gray_concrete_powder"


def _fill(mix, rest=None):
    """料单补足到一：剩下的都归 rest；None 是不另铺，露着底下的素砖"""
    return (*mix, (rest, 1 - sum(v for _, v in mix)))


def tiles(fr, x0, z0, x1, z1, y=1., size=.5, diag=False, seam=SEAM, w=.012, tones=(("andesite", .08), ("stone", .03)), seed=0):
    """方砖：x0…x1、z0…z1 是铺的范围，y 是地面高。正铺从边上起整砖；diag 斜铺四十五度，砖角对着屋子正中。tones 是（颜色，占几成）：砖有深浅，不是一张皮"""
    r, mix, W, H = rand("方砖", x0, z0, seed), _fill(tones), x1 - x0, z1 - z0
    if diag:
        q, cx, cz = math.sqrt(.5), (x0 + x1) / 2, (z0 + z1) / 2
        n = int(math.hypot(W, H) / 2 / size) + 2
        A, B, U, V, k = (q, q), (-q, q), range(-n, n + 1), range(-n, n + 1), size * .7072
    else:
        cx, cz, A, B, k = x0, z0, (1., 0.), (0., 1.), size / 2
        U, V = range(round(W / size) + 1), range(round(H / size) + 1)
    for (dx, dz), (nx, nz), lines, lift in ((A, B, V, .0050), (B, A, U, .0046)):
        for i in lines:
            u, v, e = cx + nx * i * size - x0, cz + nz * i * size - z0, W + H                          # 先拉得比屋子长，再裁到墙边
            p = F.clip((u - dx * e, v - dz * e, u + dx * e, v + dz * e), W, H)
            if p and math.hypot(p[2] - p[0], p[3] - p[1]) >= .12:
                ax, az, bx, bz = p[0] + x0, p[1] + z0, p[2] + x0, p[3] + z0
                mx, mz = (ax + bx) / 2, (az + bz) / 2                        # 贴着墙根的一根，取光点往屋里挪一点，免得落进墙里
                m = (min(max(mx, x0 + .02), x1 - .02), y + .4, min(max(mz, z0 + .02), z1 - .02))
                F.box(fr, seam, (mx, y + lift / 2, mz), (math.hypot(bx - ax, bz - az), lift, w), -math.degrees(math.atan2(bz - az, bx - ax)), anchor=m)
    for i in U:
        for j in V:
            u, v = (i + .5) * size, (j + .5) * size
            px, pz, st = cx + A[0] * u + B[0] * v, cz + A[1] * u + B[1] * v, pick(r, mix)
            if st and x0 + k <= px + 1e-6 and px - 1e-6 <= x1 - k and z0 + k <= pz + 1e-6 and pz - 1e-6 <= z1 - k:
                F.box(fr, st, (px, y + .0015, pz), (size, .003, size), 45 if diag else 0, anchor=(px, y + .4, pz))


def border(fr, x0, z0, x1, z1, out=.5, y=1., size=.5, seam=SEAM):
    """斜铺的一圈边砖：沿 x0…x1、z0…z1 压一道牙子，外面一排正铺的，宽 out。不收这一圈，斜缝就断在半路上"""
    into = lambda v, lo, hi: min(max(v, lo + .3), hi - .3)

    def line(ax, az, bx, bz, w, lift):
        m = ((ax + bx) / 2, (az + bz) / 2)
        F.box(fr, seam, (m[0], y + lift / 2, m[1]), (max(bx - ax, w), lift, max(bz - az, w)), anchor=(into(m[0], x0, x1), y + .4, into(m[1], z0, z1)))
    for x in (x0, x1):
        line(x, z0 - out, x, z1 + out, .034, .0060)
    for z in (z0, z1):
        line(x0 - out, z, x1 + out, z, .034, .0056)
    for lo, hi, a, b, turn in ((x0, x1, z0, z1, 0), (z0, z1, x0, x1, 1)):
        n = round((hi - lo) / size)
        for i in range(1, n):
            s = lo + (hi - lo) * i / n
            for u, v in ((a - out, a), (b, b + out)):
                line(*((u, s, v, s) if turn else (s, u, s, v)), .012, .0050)


def laid(fr, cells, y=1., size=.5, base="light_gray_concrete_powder", seam=SEAM, w=.012, tones=(("andesite", .08), ("stone", .04)), seed=0):
    """方砖正铺在一组零散的格子上（局部 x, z），砖缝到格子边就停。底下是水、是苔石、不能换料的地方用它：砖面也是薄片，一格一片"""
    r, mix, cells, k = rand("零砖", seed), _fill(tones), set(cells), round(1 / size)
    for a, b in sorted(cells):
        F.box(fr, base, (a + .5, y + .0015, b + .5), (1., .003, 1.), anchor=(a + .5, y + .4, b + .5))
        for i in range(k * k):
            c, st = (a + (i % k + .5) * size, y + .0030, b + (i // k + .5) * size), pick(r, mix)
            if st:
                F.box(fr, st, c, (size, .003, size), anchor=(c[0], y + .4, c[2]))
    for turn, lift in ((0, .0070), (1, .0066)):                              # 缝：同一行连着的格子并成一根；取光点往格子里挪一点，免得落进旁边的墙
        rows = {}
        for a, b in cells:
            u, v = (b, a) if turn else (a, b)
            for q in range(k + 1):
                rows.setdefault(round(v + q * size, 3), {})[u] = -.02 if q == k else .02
        for v, us in sorted(rows.items()):
            for a, b in spans(us):
                m, ln, e = (a + b + 1) / 2, b - a + 1, a + (b - a + 1) // 2
                c, s, p = (m, y + lift / 2, v), (ln, lift, w), (e + .5, y + .4, v + us[e])
                if turn:
                    c, s, p = c[::-1], s[::-1], p[::-1]
                F.box(fr, seam, c, s, anchor=p)


def bricks(fr, cells, y=1., weave=False, state="stone_bricks", old=(), seed=0):
    """条砖：一块 .5 × .25，错缝；weave 是席纹，一方横一方竖。cells 是格子（局部 x, z）。old 是（换用的料，占几成）：碎了的、长苔的"""
    r, mix = rand("条砖", seed), _fill(old, state)
    for x, z in cells:
        for a in (0, 1):
            for b in (0, 1):
                c = (x + .25 + .5 * a, y + .0025, z + .25 + .5 * b)
                F.box(fr, pick(r, mix), c, (.5, .005, .5), 90 if weave and (a + b) % 2 else 0, anchor=(c[0], y + .4, c[2]))


def rug(fr, cx, cz, w, d, y=1., field="red_terracotta", edge="brown_terracotta", line="terracotta", motif="light_gray_terracotta", turn=0.):
    """地衣：一方旧毡毯（氍毹），颜色都褪了。两道边，当中一朵八瓣团花，四角各半朵；两头有穗"""
    a = (cx, y + .5, cz)
    M = F._rot(turn)

    def B(st, u, v, su, sv, h, q=0.):
        p = M @ (u, 0, v)
        F.box(fr, st, (cx + p[0], y + h / 2, cz + p[2]), (su, h, sv), turn + q, anchor=a)

    def flower(u, v, k, angles, h):
        for i, q in enumerate(angles):
            e = math.radians(q)
            for r, ln, wd in ((.62, .62, .20), (.66, .36, .30)):                                       # 一瓣两片：长的窄，短的宽，叠成一个瓣形
                B(motif, u + k * r * math.sin(e), v + k * r * math.cos(e), k * wd, k * ln, h + .0004 * (i % 4) + .0002 * (wd > .25), q)
    B(edge, 0, 0, w, d, .008)
    B(line, 0, 0, w - .10, d - .10, .0095)
    B(edge, 0, 0, w - .13, d - .13, .0110)
    B(line, 0, 0, w - .30, d - .30, .0125)
    B(field, 0, 0, w - .33, d - .33, .0140)
    k = min(w, d) * .24
    flower(0, 0, k, range(0, 360, 45), .0156)
    B(line, 0, 0, k * .40, k * .40, .0180)
    B(line, 0, 0, k * .40, k * .40, .0184, 45)
    for s in (-1, 1):
        for t in (-1, 1):
            flower(s * (w / 2 - .175), t * (d / 2 - .175), k * .62, (-s * 90, -s * 45 if t > 0 else -s * 135, 180 if t > 0 else 0), .0156)
        for i in range(int((w - .30) / .16)):                                                          # 边上一排小方胜
            B(line, -w / 2 + .23 + .16 * i, s * (d / 2 - .107), .040, .040, .0125, 45)
        for i in range(int(d / .07)):
            B("bone_block[axis=x]", s * (w / 2 + .022), -d / 2 + .04 + .07 * i, .044, .010, .005)


def litter(fr, spots, seed=0):
    """风吹进来的落叶，和院里落的是同一样叶子。spots 是一堆堆的（x, z, 摊开多大, 几片）"""
    r, at = rand("落叶", seed), []
    for x, z, d, n in spots:
        for _ in range(n):
            a, k = r.uniform(0, 6.28), d * math.sqrt(r.random())
            at.append(fr.pt(x + k * math.cos(a), 1., z + k * math.sin(a)))
    bloom.litter(fr.w, at, r, bloom.DEAD, (.06, .10), .5)
