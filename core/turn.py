"""细件的转法与摆法：四元数 (x, y, z, w) 和旋转矩阵互换，一件细件落在世界里是哪一块。都是一次一批；盖的、查的、出图的、导出的用同一份。"""

import math

import numpy as np
from numba import njit


def matrices(q):
    """四元数，一行一个 → 旋转矩阵 (件, 3, 3)"""
    x, y, z, w = np.array(q, float).reshape(-1, 4).T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
                     2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)


@njit(cache=True)
def quats(R):
    """旋转矩阵 (件, 3, 3) → 四元数。q 和 -q 是同一个转法：转不到一百二十度的取 w 为正，再大就取最长的那一项为正"""
    out = np.empty((len(R), 4))
    for q, m in zip(out, R):
        t = m[0, 0] + m[1, 1] + m[2, 2]
        if t > 0:
            s = math.sqrt(t + 1) * 2
            q[:] = (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4
        elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
            s = math.sqrt(1 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
            q[:] = s / 4, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s
        elif m[1, 1] > m[2, 2]:
            s = math.sqrt(1 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
            q[:] = (m[0, 1] + m[1, 0]) / s, s / 4, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s
        else:
            s = math.sqrt(1 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
            q[:] = (m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, s / 4, (m[1, 0] - m[0, 1]) / s
    return out


def affine(ds):
    """每件的 (矩阵, 平移)：模型里的一点 u 落在世界的 矩阵 @ u + 平移"""
    a = np.array([(*d["pos"], *d["trans"], *d["scale"]) for d in ds], float).reshape(-1, 9)
    return np.ascontiguousarray(matrices([d["left"] for d in ds]) * a[:, None, 6:9] @ matrices([d.get("right", (0, 0, 0, 1)) for d in ds])), a[:, 0:3] + a[:, 3:6]


def corners(ds):
    """每件八个角的世界坐标，(件, 8, 3)"""
    M, t = affine(ds)
    return t[:, None] + np.array(list(np.ndindex(2, 2, 2))) @ M.transpose(0, 2, 1)


def again(d, M, t):
    """一件细件换成新的 (矩阵, 平移)，锚点不动。原来斜切过的，重新拆成两次转、一次拉伸"""
    if d.get("right"):
        U, s, V = np.linalg.svd(M)
        if np.linalg.det(U) < 0:                                                  # 翻过来的转法写不成四元数，两头各翻一根轴，还是它
            U[:, 2] *= -1
            V[2] *= -1
        left, right = quats(np.stack([U, V]))
        d["left"], d["right"] = [round(float(v), 5) for v in left], [round(float(v), 5) for v in right]
    else:
        s = np.linalg.norm(M, axis=0) * np.sign(d["scale"])
    d["scale"], d["trans"] = [round(float(v), 5) for v in s], [round(float(a - b), 4) for a, b in zip(t, d["pos"])]
