"""把方块状态变成可以求交的几何：读客户端 jar 里的 blockstates / models / textures。

只在本机读取，不复制进仓库。jar 的位置可用环境变量 MC_CLIENT_JAR 指定。
"""

import io
import json
import math
import os
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

from core import states as S

FIXED = ("birch_leaves", "spruce_leaves")                # 这两种叶子的颜色是写死的，不看群系，做成细件也是绿的
FACES = ["down", "up", "north", "south", "west", "east"]
NORMAL = {"down": (0, -1, 0), "up": (0, 1, 0), "north": (0, 0, -1), "south": (0, 0, 1), "west": (-1, 0, 0), "east": (1, 0, 0)}


def find_jar():
    env = os.environ.get("MC_CLIENT_JAR")
    if env:
        return Path(env)
    home = Path.home()
    for root in (home / "Library/Application Support/minecraft", home / ".minecraft", home / "AppData/Roaming/.minecraft"):
        p = root / "versions/1.21.4/1.21.4.jar"
        if p.exists():
            return p
    raise FileNotFoundError("找不到 1.21.4 客户端 jar，请用环境变量 MC_CLIENT_JAR 指定")


def srgb_to_linear(a):
    a = np.asarray(a, np.float32)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def _verts(face, lo, hi):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    return {
        "down": [(x0, y0, z1), (x0, y0, z0), (x1, y0, z0), (x1, y0, z1)],
        "up": [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)],
        "north": [(x1, y1, z0), (x1, y0, z0), (x0, y0, z0), (x0, y1, z0)],
        "south": [(x0, y1, z1), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1)],
        "west": [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)],
        "east": [(x1, y1, z1), (x1, y0, z1), (x1, y0, z0), (x1, y1, z0)],
    }[face]


def _default_uv(face, p):
    x, y, z = p
    return {"down": (x, 16 - z), "up": (x, z), "north": (16 - x, 16 - y), "south": (x, 16 - y),
            "west": (z, 16 - y), "east": (16 - z, 16 - y)}[face]


def _rot90(p, rx, ry):
    """方块状态的整块旋转：先绕 x 再绕 y（角度为 90 的倍数，绕方块中心）"""
    x, y, z = (c - 8 for c in p)
    for _ in range((rx // 90) % 4):
        y, z = z, -y          # 原版 x=90：上 → 北
    for _ in range((ry // 90) % 4):
        x, z = -z, x          # 原版 y=90：北 → 东
    return (x + 8, y + 8, z + 8)


def _dir90(n, rx, ry):
    p = _rot90(tuple(8 + c for c in n), rx, ry)
    v = tuple(int(round(c - 8)) for c in p)
    return next(f for f, m in NORMAL.items() if m == v)


class Assets:
    def __init__(self, jar=None):
        self.zip = zipfile.ZipFile(jar or find_jar())
        self.names = set(self.zip.namelist())
        self.tex, self.tex_idx = [], {}
        self.lo, self.hi, self.etex, self.euv, self.etint, self.emat, self.eflag = [], [], [], [], [], [], []
        self.mats = []

    def _json(self, path):
        return json.loads(self.zip.read("assets/minecraft/" + path))

    @lru_cache(None)  # noqa: B019
    def model(self, ref):
        ref = ref.replace("minecraft:", "")
        d = self._json(f"models/{ref}.json")
        tex, elements = {}, None
        if "parent" in d and not d["parent"].startswith("builtin"):
            tex, elements = self.model(d["parent"])
            tex = dict(tex)
        tex.update(d.get("textures", {}))
        return tex, d.get("elements", elements)

    def texture(self, ref):
        ref = ref.replace("minecraft:", "")
        if ref not in self.tex_idx:
            path = f"assets/minecraft/textures/{ref}.png"
            im = Image.open(io.BytesIO(self.zip.read(path))).convert("RGBA")
            im = im.crop((0, 0, im.width, im.width))
            if im.width != 16:
                im = im.resize((16, 16), Image.BOX)
            a = np.asarray(im, np.float32) / 255
            rgba = np.concatenate([srgb_to_linear(a[..., :3]), a[..., 3:]], -1).astype(np.float32)
            self.tex_idx[ref] = len(self.tex)
            self.tex.append(rgba)
        return self.tex_idx[ref]

    def variants(self, state):
        """一个状态可能有多个随机外观；返回 [[元素下标起点, 个数], ...]"""
        name, props = S.parse(state)
        path = f"assets/minecraft/blockstates/{name}.json"
        if path not in self.names:
            return []
        d = json.loads(self.zip.read(path))
        if "variants" in d:
            for key, val in d["variants"].items():
                want = dict(p.split("=") for p in key.split(",") if p)
                if all(props.get(k) == v for k, v in want.items()):
                    opts = val if isinstance(val, list) else [val]
                    return [self._emit([o]) for o in opts[:8]]
            return []
        picked = []
        for part in d["multipart"]:
            if self._when(part.get("when"), props):
                a = part["apply"]
                picked.append(a[0] if isinstance(a, list) else a)
        return [self._emit(picked)] if picked else []

    def _when(self, w, props):
        if not w:
            return True
        if "OR" in w:
            return any(self._when(x, props) for x in w["OR"])
        if "AND" in w:
            return all(self._when(x, props) for x in w["AND"])
        return all(props.get(k) in str(v).split("|") for k, v in w.items())

    def _emit(self, applies):
        start = len(self.lo)
        for a in applies:
            tex, elements = self.model(a["model"])
            for e in elements or []:
                self._element(e, tex, a.get("x", 0), a.get("y", 0), a.get("uvlock", False))
        return [start, len(self.lo) - start]

    def displays(self, states, M, t):
        """展示实体：每件把自己那种方块的模型整个照 p' = M p + t 摆好（世界格坐标）。
        返回 (每件头一个元素的下标, 各有几个元素, 接在现有元素后头的各列：lo hi etex euv etint emat eflag mats)"""
        kind = {s: (self.variants(S.canon(s)) or [[0, 0]])[0] for s in dict.fromkeys(states)}
        a, n = np.array([kind[s] for s in states], int).reshape(-1, 2).T
        own, first = np.repeat(np.arange(len(n)), n), np.cumsum(n) - n             # 每个新元素归哪一件
        hue = np.array([FIXED.index(k) + 2 if (k := S.name_of(s)) in FIXED else 0 for s in states], np.uint8)
        src = a[own] + np.arange(len(own)) - first[own]                            # 照着模型里的哪个元素
        pick = lambda col: np.array(col)[src]
        turn = np.array([*self.mats, np.eye(4)[:3]])[pick(self.emat)]              # 模型元素自带的斜转；没有的（-1）取末尾那张单位阵
        inv = np.linalg.inv(M)
        back = -(inv @ t[:, :, None])
        mats = np.concatenate([turn[:, :, :3] @ inv[own], turn[:, :, :3] @ back[own] + turn[:, :, 3:]], 2)
        return len(self.lo) + first, n, (pick(self.lo), pick(self.hi), pick(self.etex), pick(self.euv), pick(self.etint).astype(np.uint8) * hue[own][:, None],
                                         len(self.mats) + np.arange(len(own)), pick(self.eflag), mats)

    def _element(self, e, tex, rx, ry, uvlock):
        lo, hi = e["from"], e["to"]
        rot = e.get("rotation")
        if rot and rot["angle"] == 0:
            rot = None
        etex, euv, etint = [-1] * 6, np.zeros((6, 2, 4), np.float32), [0] * 6
        if rot is None:
            a, b = _rot90(lo, rx, ry), _rot90(hi, rx, ry)
            blo, bhi = [min(p, q) for p, q in zip(a, b)], [max(p, q) for p, q in zip(a, b)]
            mat = -1
        else:
            blo, bhi = lo, hi
            mat = self._matrix(rot, rx, ry)
        for f, spec in e["faces"].items():
            ref = spec["texture"]
            while ref.startswith("#") or ref in tex:          # 少数模型（重质核心）引用时不写 #
                ref = tex.get(ref.lstrip("#"), "block/stone")
            v = _verts(f, lo, hi)
            uv = spec.get("uv") or [*_minmax(f, lo, hi)]
            turn = spec.get("rotation", 0) // 90
            corner = [(uv[0], uv[1]), (uv[0], uv[3]), (uv[2], uv[3]), (uv[2], uv[1])]
            uvs = [corner[(i + turn) % 4] for i in range(4)]
            if rot is None:
                wf = _dir90(NORMAL[f], rx, ry)
                pts = [_rot90(p, rx, ry) for p in v]
                if uvlock:
                    uvs = [_default_uv(wf, p) for p in pts]
            else:
                wf, pts = f, v
            i = FACES.index(wf)
            etex[i] = self.texture(ref)
            euv[i] = _affine(pts, uvs)
            etint[i] = 1 if "tintindex" in spec else 0
        self.lo.append([c / 16 for c in blo])
        self.hi.append([c / 16 for c in bhi])
        self.etex.append(etex)
        self.euv.append(euv)
        self.etint.append(etint)
        self.emat.append(mat)
        self.eflag.append(0 if e.get("shade", True) else 1)

    def _matrix(self, rot, rx, ry):
        """方块空间 → 元素本地空间 的仿射矩阵（元素自带的 22.5/45 度旋转）"""
        ang = math.radians(rot["angle"])
        ax = "xyz".index(rot["axis"])
        c, s = math.cos(ang), math.sin(ang)
        R = np.eye(3)
        i, j = [(1, 2), (2, 0), (0, 1)][ax]
        R[i, i], R[i, j], R[j, i], R[j, j] = c, -s, s, c
        if rot.get("rescale"):
            k = 1 / max(abs(c), abs(s)) if abs(rot["angle"]) != 22.5 else 1 / c
            D = np.diag([1 if a == ax else k for a in range(3)])
            R = R @ D
        o = np.array(rot["origin"], float) / 16
        Q = np.array([_rot90(tuple(8 + 8 * (a == b) for b in range(3)), rx, ry) for a in range(3)], float).T / 8 - 1
        # 正变换：p = Q (R (q - o) + o - .5) + .5
        A = Q @ R
        t = Q @ (o - R @ o - 0.5) + 0.5
        Ai = np.linalg.inv(A)
        self.mats.append(np.concatenate([Ai, (-Ai @ t)[:, None]], 1))
        return len(self.mats) - 1


def _minmax(face, lo, hi):
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    return {"down": (x0, 16 - z1, x1, 16 - z0), "up": (x0, z0, x1, z1), "north": (16 - x1, 16 - y1, 16 - x0, 16 - y0),
            "south": (x0, 16 - y1, x1, 16 - y0), "west": (z0, 16 - y1, z1, 16 - y0), "east": (16 - z1, 16 - y1, 16 - z0, 16 - y0)}[face]


def _affine(pts, uvs):
    """由四个角点解出 u,v 关于方块内坐标（0..1）的线性式"""
    P = np.array(pts, float) / 16
    U = np.array(uvs, float)
    A = np.concatenate([P, np.ones((4, 1))], 1)
    sol, *_ = np.linalg.lstsq(A, U, rcond=None)
    return sol.T.astype(np.float32)


