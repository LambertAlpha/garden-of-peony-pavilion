"""随机数：每一棵树、每一段墙各用自己的种子。

旧版全园共用一个 RNG(42)，挪动任何一棵树，后面所有花木都会跟着变。现在改一处只影响一处。
"""

import zlib

import numpy as np


def rng(*key):
    """由名字和坐标得到独立且可重复的随机数发生器"""
    return np.random.default_rng(zlib.crc32(repr(key).encode()))


def share(q, mix):
    """q（0 到 1）落在哪一份里就是哪一样。mix 是 [(东西, 份额)]，份额凑不凑成一都行；要留「哪样也不是」的一份，就添一项 None"""
    q *= sum(v for _, v in mix)
    for m, v in mix:
        q -= v
        if q < 0:
            return m
    return mix[-1][0]


def pick(r, mix):
    """按份额挑一样，每挑一回只抽一个数"""
    return share(r.random(), mix)
