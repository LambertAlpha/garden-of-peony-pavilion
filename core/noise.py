"""平滑噪声：格点上各抽一个数，格点之间顺着 3t² − 2t³ 过渡。料色成片、坡有起伏、墙头参差，都靠它。

grid 一次铺满一张网；point 给出一个函数，走到哪儿取到哪儿。两样的随机数抽法不同，样子由抽法定，不能互换。
琢石头要逐点算几百万回，另有编译着跑的一份（kit/carving.py 的 _wave），算法相同。
"""

import math

import numpy as np

from core.rand import rng as rand


def grid(r, shape, cell, low=0., knots=None):
    """铺满一张网，一到三维都行；值从 low 到 1。r 是随机数发生器，cell 是格点隔多远。

    knots 是各边备几个格点，缺省够用：备得多一个少一个，抽出来就是另一张
    """
    shape = np.atleast_1d(shape)
    g = r.random(knots or [int(n / cell) + 3 for n in shape]) * (1 - low) + low
    at = [np.arange(n) / cell for n in shape]
    i = [a.astype(int) for a in at]
    f = [(a - b) ** 2 * (3 - 2 * (a - b)) for a, b in zip(at, i)]
    out = 0.
    for side in np.ndindex(*(2,) * len(shape)):
        side = side[::-1]
        part = g[np.ix_(*(a + s for a, s in zip(i, side)))]
        for k, (t, s) in enumerate(zip(f, side)):
            part = part * (t if s else 1 - t).reshape([-1 if j == k else 1 for j in range(len(shape))])
        out = out + part
    return out


def point(seed, cell=3.):
    """逐点取：返回 f(x, z) → 0..1。每个格点各有自己的种子，要用到才抽，范围不必先说"""
    known = {}

    def g(i, k):
        if (i, k) not in known:
            known[(i, k)] = rand("片", seed, i, k).random()
        return known[(i, k)]

    def f(x, z):
        u, v = x / cell, z / cell
        i, k = math.floor(u), math.floor(v)
        a, b = u - i, v - k
        a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
        return (g(i, k) * (1 - a) + g(i + 1, k) * a) * (1 - b) + (g(i, k + 1) * (1 - a) + g(i + 1, k + 1) * a) * b
    return f
