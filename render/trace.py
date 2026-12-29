"""体素路径追踪（numba）：太阳 + 天光 + 灯笼 + 水面反射，若干次漫反射，最后做一次保边降噪。"""

import math

import numpy as np
from numba import njit, prange

AIR, FULL, MODEL = 0, 1, 2
INF = 1e30


@njit(fastmath=True, inline="always", cache=True)
def _hash(x, y, z):
    h = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    return (h ^ (h >> 16)) & 0x7FFFFFFF


@njit(fastmath=True, cache=True)
def _element(ox, oy, oz, dx, dy, dz, lo, hi, tmin, tmax):
    """射线与盒子：返回进入点 t 和进入的面（0下 1上 2北 3南 4西 5东），没打中返回 face=-1"""
    t0, t1, face = -INF, INF, -1
    for a in range(3):
        o = ox if a == 0 else oy if a == 1 else oz
        d = dx if a == 0 else dy if a == 1 else dz
        l, h = lo[a], hi[a]
        if abs(d) < 1e-9:
            if o < l - 1e-6 or o > h + 1e-6:
                return INF, -1
            continue
        i = 1.0 / d
        ta, tb = (l - o) * i, (h - o) * i
        if a == 0:
            f = 4 if d > 0 else 5
        elif a == 1:
            f = 0 if d > 0 else 1
        else:
            f = 2 if d > 0 else 3
        if ta > tb:
            ta, tb = tb, ta
        if ta > t0:
            t0, face = ta, f
        if tb < t1:
            t1 = tb
    if t0 > t1 + 1e-6 or t0 < tmin or t0 > tmax:
        return INF, -1
    return t0, face


@njit(fastmath=True, cache=True)
def trace(ox, oy, oz, dx, dy, dz, tlim, inwater, shadow, S):
    """沿射线找最近的面。返回 t, 法线, 反照率, 编号(0空 1实体 2水面 3无明暗的花草), 亮度, 格子"""
    (grid, vstart, vcount, wet, lum, tint, var_kind, var_e0, var_en, lo, hi, etex, euv, etintf, emat, eflag, mats, tex, dhead, dlist) = S
    X, Y, Z = grid.shape
    # 进入包围盒
    t0, t1 = 0.0, tlim
    for a in range(3):
        o = ox if a == 0 else oy if a == 1 else oz
        d = dx if a == 0 else dy if a == 1 else dz
        n = X if a == 0 else Y if a == 1 else Z
        if abs(d) < 1e-9:
            if o < 0 or o >= n:
                return INF, 0., 0., 0., 0., 0., 0., 0, 0., 0, 0, 0
            continue
        ta, tb = (0 - o) / d, (n - o) / d
        if ta > tb:
            ta, tb = tb, ta
        t0, t1 = max(t0, ta), min(t1, tb)
    if t0 >= t1:
        return INF, 0., 0., 0., 0., 0., 0., 0, 0., 0, 0, 0
    px, py, pz = ox + dx * (t0 + 1e-5), oy + dy * (t0 + 1e-5), oz + dz * (t0 + 1e-5)
    ix, iy, iz = min(max(int(math.floor(px)), 0), X - 1), min(max(int(math.floor(py)), 0), Y - 1), min(max(int(math.floor(pz)), 0), Z - 1)
    sx, sy, sz = (1 if dx > 0 else -1), (1 if dy > 0 else -1), (1 if dz > 0 else -1)
    idx, idy, idz = (abs(1 / dx) if abs(dx) > 1e-9 else INF), (abs(1 / dy) if abs(dy) > 1e-9 else INF), (abs(1 / dz) if abs(dz) > 1e-9 else INF)
    tx = ((ix + (sx > 0)) - ox) / dx if abs(dx) > 1e-9 else INF
    ty = ((iy + (sy > 0)) - oy) / dy if abs(dy) > 1e-9 else INF
    tz = ((iz + (sz > 0)) - oz) / dz if abs(dz) > 1e-9 else INF
    t = t0
    face = -1
    if t0 > 0:
        # 从盒外射入，确定入射面
        ex, ey, ez = abs(px - round(px)), abs(py - round(py)), abs(pz - round(pz))
        face = (4 if dx > 0 else 5) if ex <= ey and ex <= ez else (0 if dy > 0 else 1) if ey <= ez else (2 if dz > 0 else 3)
    while True:
        v = grid[ix, iy, iz]
        dq = dhead[ix, iy, iz]
        tnext = min(tx, ty, tz)
        if v != 0 or dq > 0:
            best, bf, be, bd = INF, -1, -1, False
            n = vcount[v]
            if n > 0:
                k = vstart[v] + (_hash(ix, iy, iz) % n if n > 1 else 0)
                if var_kind[k] == FULL:
                    if face >= 0:
                        best, bf, be = t, face, var_e0[k]
                else:
                    lx, ly, lz = ox - ix, oy - iy, oz - iz
                    for e in range(var_e0[k], var_e0[k] + var_en[k]):
                        m = emat[e]
                        if m >= 0:
                            M = mats[m]
                            qx = M[0, 0] * lx + M[0, 1] * ly + M[0, 2] * lz + M[0, 3]
                            qy = M[1, 0] * lx + M[1, 1] * ly + M[1, 2] * lz + M[1, 3]
                            qz = M[2, 0] * lx + M[2, 1] * ly + M[2, 2] * lz + M[2, 3]
                            ex = M[0, 0] * dx + M[0, 1] * dy + M[0, 2] * dz
                            ey = M[1, 0] * dx + M[1, 1] * dy + M[1, 2] * dz
                            ez = M[2, 0] * dx + M[2, 1] * dy + M[2, 2] * dz
                        else:
                            qx, qy, qz, ex, ey, ez = lx, ly, lz, dx, dy, dz
                        te, f = _element(qx, qy, qz, ex, ey, ez, lo[e], hi[e], 1e-5, best)
                        if f < 0 or te >= best:
                            continue
                        ti = etex[e, f]
                        if ti < 0:
                            continue
                        hx, hy, hz = qx + ex * te, qy + ey * te, qz + ez * te
                        c = euv[e, f]
                        u = c[0, 0] * hx + c[0, 1] * hy + c[0, 2] * hz + c[0, 3]
                        w = c[1, 0] * hx + c[1, 1] * hy + c[1, 2] * hz + c[1, 3]
                        a = tex[ti, min(max(int(w), 0), 15), min(max(int(u), 0), 15), 3]
                        if a < 0.3:
                            continue
                        best, bf, be = te, f, e
            if dq > 0:
                # 展示实体：盒子可能跨好几格，只认落在本格之内的交点，其余留给后面的格子
                while dlist[dq] >= 0:
                    e = dlist[dq]
                    dq += 1
                    M = mats[emat[e]]
                    qx = M[0, 0] * ox + M[0, 1] * oy + M[0, 2] * oz + M[0, 3]
                    qy = M[1, 0] * ox + M[1, 1] * oy + M[1, 2] * oz + M[1, 3]
                    qz = M[2, 0] * ox + M[2, 1] * oy + M[2, 2] * oz + M[2, 3]
                    ex = M[0, 0] * dx + M[0, 1] * dy + M[0, 2] * dz
                    ey = M[1, 0] * dx + M[1, 1] * dy + M[1, 2] * dz
                    ez = M[2, 0] * dx + M[2, 1] * dy + M[2, 2] * dz
                    te, f = _element(qx, qy, qz, ex, ey, ez, lo[e], hi[e], 1e-5, min(best, tnext + 1e-4))
                    if f < 0 or te >= best or etex[e, f] < 0:
                        continue
                    c = euv[e, f]
                    hx, hy, hz = qx + ex * te, qy + ey * te, qz + ez * te
                    u = c[0, 0] * hx + c[0, 1] * hy + c[0, 2] * hz + c[0, 3]
                    w = c[1, 0] * hx + c[1, 1] * hy + c[1, 2] * hz + c[1, 3]
                    if tex[etex[e, f], min(max(int(w), 0), 15), min(max(int(u), 0), 15), 3] < 0.3:
                        continue
                    best, bf, be, bd = te, f, e, True
            if wet[v] and not inwater and not shadow:
                top = 1.0 if (iy + 1 < Y and wet[grid[ix, iy + 1, iz]]) else 0.875
                tw, fw = INF, -1
                yin = oy + dy * max(t, 1e-5) - iy
                if yin <= top and face >= 0:
                    tw, fw = max(t, 1e-5), face
                elif dy < 0:
                    th = (iy + top - oy) / dy
                    if th <= tnext + 1e-6 and th > 1e-5:
                        tw, fw = th, 1
                if fw >= 0 and tw < best:
                    nx = -1. if fw == 4 else 1. if fw == 5 else 0.
                    ny = -1. if fw == 0 else 1. if fw == 1 else 0.
                    nz = -1. if fw == 2 else 1. if fw == 3 else 0.
                    return tw, nx, ny, nz, 0., 0., 0., 2, 0., ix, iy, iz
            if be >= 0 and best < tlim:
                if shadow:
                    return best, 0., 0., 0., 0., 0., 0., 1, 0., ix, iy, iz
                m = emat[be]
                lx, ly, lz = ox - ix, oy - iy, oz - iz
                if bd:
                    lx, ly, lz = ox, oy, oz
                nx = -1. if bf == 4 else 1. if bf == 5 else 0.
                ny = -1. if bf == 0 else 1. if bf == 1 else 0.
                nz = -1. if bf == 2 else 1. if bf == 3 else 0.
                hx, hy, hz = lx + dx * best, ly + dy * best, lz + dz * best
                if m >= 0:
                    M = mats[m]
                    qx = M[0, 0] * hx + M[0, 1] * hy + M[0, 2] * hz + M[0, 3]
                    qy = M[1, 0] * hx + M[1, 1] * hy + M[1, 2] * hz + M[1, 3]
                    qz = M[2, 0] * hx + M[2, 1] * hy + M[2, 2] * hz + M[2, 3]
                    ax = M[0, 0] * nx + M[1, 0] * ny + M[2, 0] * nz
                    ay = M[0, 1] * nx + M[1, 1] * ny + M[2, 1] * nz
                    az = M[0, 2] * nx + M[1, 2] * ny + M[2, 2] * nz
                    l = math.sqrt(ax * ax + ay * ay + az * az) + 1e-9
                    nx, ny, nz = ax / l, ay / l, az / l
                    hx, hy, hz = qx, qy, qz
                c = euv[be, bf]
                ti = etex[be, bf]
                u = c[0, 0] * hx + c[0, 1] * hy + c[0, 2] * hz + c[0, 3]
                w = c[1, 0] * hx + c[1, 1] * hy + c[1, 2] * hz + c[1, 3]
                px4 = tex[ti, min(max(int(w), 0), 15), min(max(int(u), 0), 15)]
                r, g, b = px4[0], px4[1], px4[2]
                if etintf[be, bf]:                                             # 1 跟着这一格的方块走；2 起是颜色写死的叶子，排在表的末尾
                    q = v if etintf[be, bf] == 1 else len(tint) - 4 + etintf[be, bf]
                    r, g, b = r * tint[q, 0], g * tint[q, 1], b * tint[q, 2]
                code = 3 if eflag[be] else 1
                return best, nx, ny, nz, r, g, b, code, (0. if bd else lum[v]), ix, iy, iz
        t = tnext
        if t > tlim or t >= INF:
            break
        if tx <= ty and tx <= tz:
            ix += sx; tx += idx; face = 4 if sx > 0 else 5
            if ix < 0 or ix >= X: break
        elif ty <= tz:
            iy += sy; ty += idy; face = 0 if sy > 0 else 1
            if iy < 0 or iy >= Y: break
        else:
            iz += sz; tz += idz; face = 2 if sz > 0 else 3
            if iz < 0 or iz >= Z: break
    return INF, 0., 0., 0., 0., 0., 0., 0, 0., 0, 0, 0


@njit(fastmath=True, cache=True)
def _sky(dx, dy, dz, L):
    """L: 太阳方向3 太阳色3 天顶色3 地平色3 光晕强度1 灯笼强度1 水色3 …"""
    h = max(dy, 0.0)
    k = 1 - (1 - h) ** 3
    r = L[9] + (L[6] - L[9]) * k
    g = L[10] + (L[7] - L[10]) * k
    b = L[11] + (L[8] - L[11]) * k
    c = dx * L[0] + dy * L[1] + dz * L[2]
    if c > 0:
        glow = L[12] * (0.35 * c ** 8 + 0.8 * c ** 64)
        r += L[3] * glow * .12; g += L[4] * glow * .12; b += L[5] * glow * .12
    if dy < 0:
        f = max(0.35, 1 + dy * 1.2)
        r *= f; g *= f; b *= f
    return r, g, b


@njit(parallel=True, fastmath=True, cache=True)
def render(orig, dirs, dux, duy, spp, bounces, L, blight, slight, S, seed, fog):
    H, W = dirs.shape[:2]
    col = np.zeros((H, W, 3), np.float32)
    alb = np.zeros((H, W, 3), np.float32)
    nor = np.zeros((H, W, 3), np.float32)
    dep = np.zeros((H, W), np.float32)
    grid = S[0]
    X, Y, Z = grid.shape
    for y in prange(H):
        np.random.seed(seed + y * 7919)
        for x in range(W):
            for s in range(spp):
                j1, j2 = np.random.random() - .5, np.random.random() - .5
                dx = dirs[y, x, 0] + dux[0] * j1 + duy[0] * j2
                dy = dirs[y, x, 1] + dux[1] * j1 + duy[1] * j2
                dz = dirs[y, x, 2] + dux[2] * j1 + duy[2] * j2
                l = 1 / math.sqrt(dx * dx + dy * dy + dz * dz)
                dx, dy, dz = dx * l, dy * l, dz * l
                ox, oy, oz = orig[y, x, 0], orig[y, x, 1], orig[y, x, 2]
                tr, tg, tb = 1., 1., 1.
                rr, rg, rb = 0., 0., 0.
                a0, a1, a2 = 1., 1., 1.
                water = False
                first = True
                diffuse = 0
                for _ in range(bounces + 4):
                    t, nx, ny, nz, r, g, b, code, em, cx, cy, cz = trace(ox, oy, oz, dx, dy, dz, INF, water, False, S)
                    if first and not water:
                        dep[y, x] += min(t, 400.) / spp
                        nor[y, x, 0] += nx / spp; nor[y, x, 1] += ny / spp; nor[y, x, 2] += nz / spp
                    if code == 0:
                        sr, sg, sb = _sky(dx, dy, dz, L)
                        rr += tr * sr; rg += tg * sg; rb += tb * sb
                        break
                    if fog > 0 and first and not water:
                        f = 1 - math.exp(-t * fog)
                        sr, sg, sb = _sky(dx, max(dy, 0.02), dz, L)
                        rr += tr * sr * f; rg += tg * sg * f; rb += tb * sb * f
                        tr *= 1 - f; tg *= 1 - f; tb *= 1 - f
                    hx, hy, hz = ox + dx * t, oy + dy * t, oz + dz * t
                    if code == 2:
                        # 水面：微波扰动 + 菲涅耳
                        wx = 0.018 * math.sin(hx * 2.1 + hz * 0.9) + 0.012 * math.sin(hx * 0.7 - hz * 2.7)
                        wz = 0.018 * math.sin(hz * 1.9 - hx * 1.1) + 0.012 * math.sin(hx * 2.9 + hz * 0.5)
                        if ny > 0.5:
                            nx, nz = wx, wz
                        cosi = -(dx * nx + dy * ny + dz * nz)
                        F = 0.03 + 0.97 * (1 - min(max(cosi, 0.), 1.)) ** 5
                        if np.random.random() < F:
                            dx, dy, dz = dx + 2 * cosi * nx, dy + 2 * cosi * ny, dz + 2 * cosi * nz
                            if dy <= 0 and ny > .5: dy = 0.01
                            ox, oy, oz = hx + dx * 1e-4, hy + 1e-4, hz + dz * 1e-4
                            if first:
                                a0, a1, a2 = 1., 1., 1.
                                first = False
                            continue
                        water = True
                        ox, oy, oz = hx + dx * 1e-4, hy + dy * 1e-4, hz + dz * 1e-4
                        continue
                    if water:
                        # 春水：水面先罩一层色（L[19] 是透过去的份额），再往下慢慢暗。照真机光影包量的：一格深透四成，十格深还透两成半
                        T = L[19] * math.exp(-t * L[17])
                        amb = 0.55 * (L[6] + L[7] + L[8]) / 3 + 0.10 * (L[3] + L[4] + L[5]) / 3 * max(L[1], 0.)
                        rr += tr * (1 - T) * L[14] * amb; rg += tg * (1 - T) * L[15] * amb; rb += tb * (1 - T) * L[16] * amb
                        tr *= T; tg *= T; tb *= T
                        water = False
                        if first:
                            a0, a1, a2 = 1., 1., 1.
                            first = False
                    if code == 3:
                        nx, ny, nz = 0., 1., 0.
                    elif nx * dx + ny * dy + nz * dz > 0:
                        nx, ny, nz = -nx, -ny, -nz
                    if em > 0:
                        e = em * L[13]
                        rr += tr * r * e; rg += tg * g * e; rb += tb * b * e * .8
                    if first:
                        a0, a1, a2 = r, g, b
                        first = False
                    tr *= r; tg *= g; tb *= b
                    ex, ey, ez = hx + nx * 2e-4 - dx * 2e-4, hy + ny * 2e-4 - dy * 2e-4, hz + nz * 2e-4 - dz * 2e-4
                    # 太阳直射
                    ja, jb, jc = (np.random.random() - .5) * .03, (np.random.random() - .5) * .03, (np.random.random() - .5) * .03
                    lx, ly, lz = L[0] + ja, L[1] + jb, L[2] + jc
                    q = 1 / math.sqrt(lx * lx + ly * ly + lz * lz)
                    lx, ly, lz = lx * q, ly * q, lz * q
                    cs = nx * lx + ny * ly + nz * lz
                    if code == 3:
                        cs = 0.8
                    if cs > 0 and L[3] + L[4] + L[5] > 0:
                        th = trace(ex, ey, ez, lx, ly, lz, INF, False, True, S)[0]
                        if th >= INF:
                            rr += tr * L[3] * cs; rg += tg * L[4] * cs; rb += tb * L[5] * cs
                    # 灯笼照明（按原版光照扩散，随机插值取样）
                    if L[13] > 0:
                        bx = int(math.floor(hx + nx * .5 + np.random.random() - .5))
                        by = int(math.floor(hy + ny * .5 + np.random.random() - .5))
                        bz = int(math.floor(hz + nz * .5 + np.random.random() - .5))
                        if 0 <= bx < X and 0 <= by < Y and 0 <= bz < Z:
                            q = blight[bx, by, bz] / 15.
                            q = q * q * L[13] * .55
                            rr += tr * q; rg += tg * q * .72; rb += tb * q * .40
                    if diffuse == 0:
                        # 廊下屋里：按原版天光逐格衰减补一层，光线追踪两次反射到不了的深处才不至于全黑
                        bx, by, bz = int(math.floor(hx + nx * .5)), int(math.floor(hy + ny * .5)), int(math.floor(hz + nz * .5))
                        if 0 <= bx < X and 0 <= by < Y and 0 <= bz < Z:
                            q = slight[bx, by, bz] * L[18]
                            rr += tr * L[6] * q; rg += tg * L[7] * q; rb += tb * L[8] * q
                    diffuse += 1
                    if diffuse > bounces:
                        # 余下的多次反射用一点环境光补上
                        amb = .42
                        rr += tr * L[6] * amb; rg += tg * L[7] * amb; rb += tb * L[8] * amb
                        break
                    # 余弦采样下一方向
                    u1, u2 = np.random.random(), np.random.random() * 2 * math.pi
                    rad, zz = math.sqrt(u1), math.sqrt(1 - u1)
                    if abs(ny) < .9:
                        ax_, ay_, az_ = nz, 0., -nx
                    else:
                        ax_, ay_, az_ = 0., -nz, ny
                    q = 1 / math.sqrt(ax_ * ax_ + ay_ * ay_ + az_ * az_)
                    ax_, ay_, az_ = ax_ * q, ay_ * q, az_ * q
                    bx_, by_, bz_ = ny * az_ - nz * ay_, nz * ax_ - nx * az_, nx * ay_ - ny * ax_
                    cu, su = math.cos(u2) * rad, math.sin(u2) * rad
                    dx = ax_ * cu + bx_ * su + nx * zz
                    dy = ay_ * cu + by_ * su + ny * zz
                    dz = az_ * cu + bz_ * su + nz * zz
                    ox, oy, oz = ex, ey, ez
                m = 40.
                col[y, x, 0] += min(rr, m) / spp; col[y, x, 1] += min(rg, m) / spp; col[y, x, 2] += min(rb, m) / spp
                alb[y, x, 0] += a0 / spp; alb[y, x, 1] += a1 / spp; alb[y, x, 2] += a2 / spp
    return col, alb, nor, dep


@njit(parallel=True, fastmath=True, cache=True)
def denoise(col, alb, nor, dep, rounds):
    """à-trous 小波：先除掉贴图颜色只滤光照，再乘回来，贴图细节不糊"""
    H, W = dep.shape
    a = np.maximum(alb, 0.02)
    cur = col / a
    k = np.array([1 / 16, 1 / 4, 3 / 8, 1 / 4, 1 / 16], np.float32)
    for it in range(rounds):
        step = 1 << it
        out = np.zeros_like(cur)
        sigma = 1.6 / (1 << it)
        for y in prange(H):
            for x in range(W):
                sw = 0.
                r = g = b = 0.
                c0, c1, c2 = cur[y, x, 0], cur[y, x, 1], cur[y, x, 2]
                l0 = .3 * c0 + .6 * c1 + .1 * c2
                for j in range(-2, 3):
                    yy = y + j * step
                    if yy < 0 or yy >= H: continue
                    for i in range(-2, 3):
                        xx = x + i * step
                        if xx < 0 or xx >= W: continue
                        dn = (nor[y, x, 0] - nor[yy, xx, 0]) ** 2 + (nor[y, x, 1] - nor[yy, xx, 1]) ** 2 + (nor[y, x, 2] - nor[yy, xx, 2]) ** 2
                        dd = abs(dep[y, x] - dep[yy, xx]) / (0.05 + 0.02 * dep[y, x] * (abs(i) + abs(j)) * step * .15 + 1e-3)
                        l1 = .3 * cur[yy, xx, 0] + .6 * cur[yy, xx, 1] + .1 * cur[yy, xx, 2]
                        dc = (l0 - l1) / (sigma * (0.25 + l0))
                        w = k[i + 2] * k[j + 2] * math.exp(-dn * 24 - min(dd, 30.) - dc * dc)
                        sw += w
                        r += w * cur[yy, xx, 0]; g += w * cur[yy, xx, 1]; b += w * cur[yy, xx, 2]
                out[y, x, 0], out[y, x, 1], out[y, x, 2] = r / sw, g / sw, b / sw
        cur = out
    return cur * a
