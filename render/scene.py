"""把内存世界变成一张图。

    from render.scene import Scene
    Scene.of(g.w).shot("out.png", pos=(58, -50, 40), yaw=180, pitch=10)
视角约定与游戏里的 /tp 相同：yaw 0 朝南、90 朝西、180 朝北、-90 朝东；pitch 正数朝下。
"""

import math
import time
from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image

from core import states as S
from core.export import BIOME
from core.light import glows, levels
from core.turn import affine
from render import trace as T
from render.assets import FIXED, Assets, srgb_to_linear

# 光照预设：太阳方位（yaw 同游戏）、高度角、太阳色、天顶、地平、光晕、灯笼
LIGHTS = {
    "noon": dict(yaw=-38, elev=50, sun=(2.55, 2.38, 2.05), zenith=(.50, .66, .96), horizon=(.92, .96, 1.0), glow=1., lamp=0.),
    "morning": dict(yaw=-62, elev=27, sun=(3.2, 2.65, 2.0), zenith=(.34, .50, .82), horizon=(.95, .90, .84), glow=1.4, lamp=.6),
    "dusk": dict(yaw=75, elev=13, sun=(2.9, 1.75, .95), zenith=(.22, .30, .52), horizon=(1.0, .68, .46), glow=2.2, lamp=3.0),
    "overcast": dict(yaw=-38, elev=50, sun=(.55, .55, .55), zenith=(.72, .78, .84), horizon=(.92, .94, .95), glow=.2, lamp=.8),
    "night": dict(yaw=120, elev=40, sun=(.10, .13, .22), zenith=(.012, .018, .045), horizon=(.03, .04, .075), glow=.4, lamp=3.4),
}
BUILTIN = {"water", "air", "cave_air", "void_air", "barrier", "light", "structure_void"}


class Scene:
    # 草、叶的颜色就是数据包里「春」群系的那两种；没装数据包时是平原色，相差很小。水色照真机开着光影拍的折算过，和群系的 water_color 数不一样，要改一起改
    def __init__(self, grid, palette, origin, water_rgb=(88, 136, 112), displays=()):
        self.o = np.array(origin, float)
        self.g = np.ascontiguousarray(grid.astype(np.uint16))
        self.pal = [S.canon(p) for p in palette]
        self.A = Assets()
        self.displays = list(displays)
        self.water_rgb = water_rgb
        self.grass, self.foliage = (tuple(float(v) for v in self._lin(tuple(BIOME["effects"][k].to_bytes(3)))) for k in ("grass_color", "foliage_color"))
        self._build()

    @staticmethod
    def _lin(c):
        return srgb_to_linear(np.array(c, np.float32) / 255)

    @classmethod
    def of(cls, world, **kw):
        return cls(world.g, world.pal, world.o, displays=world.displays, **kw)

    def _tint(self, name):
        if name in ("birch_leaves",): return self._lin((128, 167, 85))
        if name in ("spruce_leaves",): return self._lin((97, 153, 97))
        if name == "lily_pad": return self._lin((32, 128, 48))
        if name in ("oak_leaves", "jungle_leaves", "acacia_leaves", "dark_oak_leaves", "mangrove_leaves", "vine"): return self.foliage
        if name in ("grass_block", "short_grass", "tall_grass", "fern", "large_fern", "potted_fern", "sugar_cane", "pink_petals"): return self.grass
        return (1., 1., 1.)

    def _build(self):
        n = len(self.pal)
        used = np.zeros(n, bool)
        used[np.unique(self.g)] = True
        vstart, vcount = np.zeros(n, np.int32), np.zeros(n, np.int32)
        wet, lum, tint = np.zeros(n, np.bool_), np.zeros(n, np.float32), np.ones((n, 3), np.float32)
        kinds, e0, en = [], [], []
        for i, st in enumerate(self.pal):
            name, props = S.parse(st)
            wet[i] = name == "water" or props.get("waterlogged") == "true" or name in ("seagrass", "tall_seagrass", "kelp", "kelp_plant", "bubble_column")
            lum[i] = glows(st)
            tint[i] = self._tint(name)
            if not used[i] or name in BUILTIN:
                continue
            vstart[i] = len(kinds)
            for a, c in self.A.variants(st):
                if c == 0:
                    continue
                full = False
                if S.is_full(st) and c == 1:
                    full = all(self.A.etex[a][f] >= 0 and self.A.tex[self.A.etex[a][f]][..., 3].min() > .9 for f in range(6))
                kinds.append(T.FULL if full else T.MODEL)
                e0.append(a)
                en.append(c)
            vcount[i] = len(kinds) - vstart[i]
        A = self.A
        dhead, dlist, more = self._register()
        more = iter(more)

        def z(a, t, shape):                                    # 方块的元素在前，展示实体的接在后头
            a = np.concatenate([np.array(q, t).reshape(shape) for q in (a, next(more, ()))])
            return a if len(a) else np.zeros((1, *shape[1:]), t)
        tint = np.concatenate([tint, [self._tint(k) for k in FIXED]]).astype(np.float32)
        self.S = (self.g, vstart, vcount, wet, lum, tint, np.array(kinds, np.uint8), np.array(e0, np.int32), np.array(en, np.int32),
                  z(A.lo, np.float32, (-1, 3)), z(A.hi, np.float32, (-1, 3)), z(A.etex, np.int32, (-1, 6)),
                  z(A.euv, np.float32, (-1, 6, 2, 4)), z(A.etint, np.uint8, (-1, 6)), z(A.emat, np.int32, (-1,)),
                  z(A.eflag, np.uint8, (-1,)), z(A.mats, np.float32, (-1, 3, 4)), np.array(A.tex, np.float32), dhead, dlist)
        self.blight, sky = levels(self)                                            # 和游戏里同一套规矩：半砖楼梯按面挡光，天光每穿一层树叶减一级
        self.slight = np.where(sky, .8 ** (15. - sky), 0).astype(np.float32)

    def _register(self):
        """把展示实体登记到它们经过的格子里：(每格的名单从哪里起, 名单（一格一段，-1 收尾）, 它们的元素各列)"""
        head = np.zeros(self.g.shape, np.int32)
        if not self.displays:
            return head, np.array([-1], np.int32), ()
        M, t = affine(self.displays)
        t = t - self.o
        first, count, more = self.A.displays([d["state"] for d in self.displays], M, t)
        cell, who = _touch(M, t, self.g.shape)
        order = np.argsort(cell, kind="stable")
        cell, who = cell[order], who[order]
        n, new = count[who], np.diff(cell, prepend=-1) > 0                         # 每行几个元素；哪几行是一格的头一行
        at = np.cumsum(n) - n + np.cumsum(new)                                     # 每行写在名单的哪里：前头每格多占一个 -1
        flat = np.full(n.sum() + new.sum() + 1, -1, np.int32)
        row = np.repeat(np.arange(len(n)), n)
        k = np.arange(len(row)) - (np.cumsum(n) - n)[row]
        flat[at[row] + k] = first[who[row]] + k
        head.reshape(-1)[cell[new]] = at[new]
        return head, flat, more

    def light(self, name="noon", **over):
        p = {**LIGHTS[name], **over}
        y, e = math.radians(p["yaw"]), math.radians(p["elev"])
        sun = np.array([-math.sin(y) * math.cos(e), math.sin(e), math.cos(y) * math.cos(e)])
        water = (*self._lin(self.water_rgb), p.get("murk", .055), p.get("lift", .55), p.get("veil", .42))
        return np.array([*sun, *p["sun"], *p["zenith"], *p["horizon"], p["glow"], p["lamp"], *water], np.float64)

    def shot(self, out, pos, yaw=0., pitch=0., fov=70., size=(1280, 800), spp=16, bounces=2, light="noon", fog=0., exposure=1., seed=1, rounds=4, **lk):
        W, H = size
        y, p = math.radians(yaw), math.radians(pitch)
        f = np.array([-math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p)])
        r = np.array([-math.cos(y), 0., -math.sin(y)])
        u = np.cross(r, f)
        h = 2 * math.tan(math.radians(fov) / 2)
        px = h / H
        xs, ys = (np.arange(W) + .5 - W / 2) * px, (H / 2 - np.arange(H) - .5) * px
        D = f + xs[None, :, None] * r + ys[:, None, None] * u
        O = np.broadcast_to(np.array(pos, float) - self.o, D.shape).copy()
        return self._run(out, O, D, r * px, u * px, spp, bounces, self.light(light, **lk), fog, exposure, seed, rounds)

    def plan(self, out, box, scale=8, spp=8):
        """正上方俯视图。box = (x0, z0, x1, z1)"""
        x0, z0, x1, z1 = box
        W, H = int((x1 - x0 + 1) * scale), int((z1 - z0 + 1) * scale)
        xs, zs = x0 + (np.arange(W) + .5) / scale, z0 + (np.arange(H) + .5) / scale
        O = np.stack(np.broadcast_arrays(xs[None, :], self.o[1] + self.g.shape[1] - .01, zs[:, None]), -1) - self.o
        return self._run(out, O, np.broadcast_to([0., -1., 0.], O.shape), np.zeros(3), np.zeros(3), spp, 2, self.light(), 0., 1., 1, 3)

    def _run(self, out, O, D, du, dv, spp, bounces, L, fog, exposure, seed, rounds):
        t = time.time()
        O, D = np.ascontiguousarray(O), np.ascontiguousarray(D)
        col, alb, nor, dep = T.render(O, D, np.asarray(du, float), np.asarray(dv, float), spp, bounces, L, self.blight, self.slight, self.S, seed, fog)
        if rounds:
            col = T.denoise(col, alb, nor, dep, rounds)
        im = Image.fromarray(tonemap(col * exposure))
        if out:
            im.save(out, quality=92)
        self.seconds = time.time() - t
        return im


def tonemap(c):
    """ACES 近似 + sRGB；先压一点饱和度，否则大片草地会比游戏里艳得多"""
    c = np.maximum(c, 0) * .62
    luma = (c @ np.array([.2126, .7152, .0722]))[..., None]
    c = luma + (c - luma) * .84
    c = (c * (2.51 * c + .03)) / (c * (2.43 * c + .59) + .14)
    c = np.clip(c, 0, 1)
    c = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
    return (c * 255 + .5).astype(np.uint8)


@njit(cache=True)
def _touch(M, t, shape):
    """每件斜放的盒子碰到哪些格子（分离轴粗判：只用格子轴与盒子轴）：(格子的平铺下标, 件号)，照件号排"""
    cell, who = [0], [0]
    cell.pop()
    who.pop()
    lo, hi, c, half, n = np.empty(3, np.int64), np.empty(3, np.int64), np.empty(3), np.empty(3), np.empty((3, 3))
    for d in range(len(M)):
        A = M[d]
        for k in range(3):
            a = b = c[k] = t[d, k]
            for j in range(3):
                a, b, c[k] = a + min(A[k, j], 0.), b + max(A[k, j], 0.), c[k] + A[k, j] / 2
            lo[k], hi[k] = max(math.floor(a - 1e-6), 0), min(math.floor(b + 1e-6), shape[k] - 1)
        for q in range(3):                                     # 斜切过的盒子要用面法线，不能用棱
            i, j = q, (q + 1) % 3
            v = np.array((A[1, i] * A[2, j] - A[2, i] * A[1, j], A[2, i] * A[0, j] - A[0, i] * A[2, j], A[0, i] * A[1, j] - A[1, i] * A[0, j]))
            n[q] = v / max(math.sqrt((v * v).sum()), 1e-12)
            half[q] = np.abs(n[q]).sum() / 2 + 1e-6
            for j in range(3):
                half[q] += abs(n[q, 0] * A[0, j] + n[q, 1] * A[1, j] + n[q, 2] * A[2, j]) / 2
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    for q in range(3):
                        if abs(n[q, 0] * (x + .5 - c[0]) + n[q, 1] * (y + .5 - c[1]) + n[q, 2] * (z + .5 - c[2])) > half[q]:
                            break
                    else:
                        cell.append((x * shape[1] + y) * shape[2] + z)
                        who.append(d)
    return np.array(cell), np.array(who)


def sheet(scene, views, out, spp=12, columns=2, size=(1100, 690), width=2000):
    """几个机位拼成一张。view = (x, y, z, yaw, pitch[, fov[, 光线]])"""
    ims = []
    for v in views:
        v = list(v) + [72, "noon"][len(v) - 5:]
        ims.append(scene.shot(None, tuple(v[:3]), v[3], v[4], fov=v[5], size=size if len(views) > 1 else (1400, 880), spp=spp, light=v[6]))
    c = 1 if len(ims) == 1 else columns
    W, H = ims[0].size
    im = Image.new("RGB", (W * c + 6 * (c - 1), (H + 6) * ((len(ims) + c - 1) // c) - 6), "white")
    for i, a in enumerate(ims):
        im.paste(a, ((i % c) * (W + 6), (i // c) * (H + 6)))
    if im.width > width:
        im = im.resize((width, im.height * width // im.width))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    im.save(out, quality=90)
