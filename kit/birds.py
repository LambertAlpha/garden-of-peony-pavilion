"""花间四友：莺、燕、蜂、蝶。「那花間四友你差排，叫鶯窺燕猜，倩蜂媒蝶採」（冥判）。

比真的放大一倍多，十步外才认得出：黄莺从喙到尾梢约一尺八寸，通身黄，眼上一道黑；燕子剪刀尾。蝴蝶两对薄翅，停着时竖成「V」形；蜜蜂只有指头大。
都停在东西上，没有悬在半空的：落脚点由 landscape/fauna.py 从长好的枝子、开着的花上找。坐标是世界连续坐标，p 是落脚的那一点；
yaw 是喙朝哪边（0 朝南、90 朝东）。细件没有碰撞，也不会动。
"""

import numpy as np

from kit import fine as F


def _figure(w, p, yaw, parts, k=1., pitch=0., roll=0., anchor=None):
    """一只：parts 里每件是（料, 中心, 尺寸[, 转, 俯, 侧]），+x 右、+y 上、+z 朝喙；k 是大小"""
    p, M = np.array(p, float), F._rot(yaw, pitch, roll)
    at = np.array(anchor if anchor is not None else p + (0, .32 * k, 0), float)
    for state, c, size, *turn in parts:
        F.place(w, state, p + M @ (np.array(c, float) * k), M @ F._rot(*turn), np.array(size, float) * k, at)


YELLOW, GOLD, BLACK = "yellow_wool", "yellow_concrete", "black_concrete"


def oriole(w, p, yaw, sing=False, turn=0., k=1.15, **kw):
    """黄莺（黑枕黄鹂）：通身黄，一道黑从嘴角过眼、绕到枕后，翅和尾黑，喙粉红。sing 是仰着头张嘴叫；turn 是头偏过去几度

    「生生燕語明如翦，嚦嚦鶯歌溜的圓」（驚夢）
    """
    up = 20 if sing else -4
    c, H = np.array((0, .222, .060)), F._rot(turn, -up)
    head = lambda *q: tuple(c + H @ q)
    parts = [
        (YELLOW, (0, .112, .012), (.128, .120, .175), 0, -52), (GOLD, (0, .070, -.052), (.104, .092, .150), 0, -58), (YELLOW, (0, .176, .046), (.100, .085, .092), 0, -60),       # 胸、腰、颈
        (GOLD, head(0, 0, 0), (.098, .092, .108), turn, -up), (BLACK, head(0, .012, -.003), (.102, .029, .124), turn, -up),                                                    # 头、过眼纹
        *((BLACK, (s * .066, .104, -.040), (.018, .078, .200), s * -4, -57) for s in (-1, 1)),                                                                                # 翅
        *((GOLD, (s * .068, .138, .020), (.019, .030, .064), s * -4, -57) for s in (-1, 1)),                                                                                  # 翅上的黄斑
        (BLACK, (0, -.062, -.118), (.062, .014, .185), 0, -66), (GOLD, (0, -.138, -.150), (.068, .0155, .030), 0, -66),                                                       # 尾、尾梢的黄边
    ]
    if sing:
        parts += [("pink_terracotta", head(0, .006, .080), (.026, .014, .064), turn, -up - 14), ("pink_terracotta", head(0, -.022, .074), (.022, .011, .052), turn, -up + 16)]
    else:
        parts += [("pink_terracotta", head(0, -.008, .084), (.028, .026, .068), turn, -up + 6)]
    _figure(w, p, yaw, parts, k, **kw)


def swallow(w, p, yaw, mud=False, turn=0., k=1.1, **kw):
    """燕子：背黑里透蓝，白腹，赤颏，剪刀尾。mud 是衔着一粒泥。「畫廊前，深深驀見銜泥燕」（尋夢）"""
    c, H = np.array((0, .150, .078)), F._rot(turn, 2)
    head = lambda *q: tuple(c + H @ q)
    parts = [
        ("gray_concrete", (0, .092, -.012), (.092, .076, .190), 0, -30), ("white_wool", (0, .066, .016), (.076, .056, .165), 0, -32),                                             # 背、腹
        ("black_concrete", head(0, .006, 0), (.076, .064, .084), turn, 2), ("red_terracotta", head(0, -.022, .018), (.062, .032, .056), turn, 2),                                # 头、赤颏
        ("mud", head(0, -.012, .062), (.040, .036, .038), turn, 2) if mud else ("black_concrete", head(0, -.006, .050), (.024, .012, .030), turn, 2),
        *(("black_concrete", (s * .050, .076, -.078), (.018, .052, .240), s * 5, -24) for s in (-1, 1)),                                                                       # 翅尖交叠过腰
        *(("black_concrete", (s * .030, -.012, -.205), (.018, .008, .190), s * -10, -26) for s in (-1, 1)),                                                                    # 剪刀尾
    ]
    _figure(w, p, yaw, parts, k, **kw)


#          前翅              后翅                 翅尖、翅上的一道
WINGS = {"粉": ("smooth_quartz", "bone_block", "gray_concrete"), "黄": ("yellow_concrete", "yellow_wool", "brown_terracotta"), "黑": ("black_concrete", "black_concrete", "bone_block"),
         "褐": ("orange_terracotta", "yellow_terracotta", "brown_concrete")}


def butterfly(w, p, yaw, kind="粉", lift=48, k=1., pitch=0., roll=0., anchor=None):
    """蝴蝶停在花上：前后两对薄翅，根窄梢宽，竖成「V」形；lift 是翅抬起几度"""
    fore, hind, mark = WINGS[kind]
    p, M = np.array(p, float), F._rot(yaw, pitch, roll)
    at = np.array(anchor if anchor is not None else p + (0, .25, 0), float)
    _figure(w, p, yaw, [("black_concrete" if kind == "黑" else "brown_terracotta", (0, .012, -.004), (.011, .011, .070))], k, pitch, roll, anchor=at)
    for s in (-1, 1):
        R = M @ F._rot(0, 0, s * lift)                                              # 翅面：x 往外，z 朝头

        def wing(state, root, turn, L, W, up=0., off=.004):
            t = np.radians(turn)
            u, n = R @ (s * np.cos(t), 0, np.sin(t)), R @ (0, 1., 0)
            F.blade(w, p + M @ (np.array((0, .014, root)) * k) + u * off * k + n * up, u, n, L * k, W * k, state, t=.003, anchor=at)
        wing(fore, .010, 28, .100, .066)
        wing(hind, -.010, -34, .080, .070, -.0012)
        if kind == "黑":                                                            # 玉带凤蝶：后翅横着一道白
            wing(mark, -.022, -24, .066, .018, .0008)
        else:
            wing(mark, .010, 28, .030, .030, .0008, .074)


def bee(w, p, yaw, k=.85, pitch=0., roll=0., **kw):
    """蜜蜂：毛胸、一节黑一节黄的肚子、一对半透的翅收在背上。「蜂穿窗眼咂瓶花」（閨塾）"""
    parts = [("yellow_terracotta", (0, .014, -.016), (.020, .019, .034), 0, -8), ("black_concrete", (0, .0145, -.020), (.0205, .0195, .009), 0, -8),
             ("brown_terracotta", (0, .017, .010), (.019, .018, .018)), ("black_concrete", (0, .015, .023), (.013, .013, .010)),
             *(("light_gray_concrete", (s * .011, .028, -.012), (.013, .0015, .034), s * -24, 10) for s in (-1, 1))]
    _figure(w, p, yaw, parts, k, pitch, roll, **kw)
