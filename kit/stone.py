"""石头库：把太湖石做圆，做出瘦、皱、漏、透。山、峰、石矶、点石、坟前的卧石，全是这一种石、这一样手艺。

方块只能搭出一格一格的石头，孔是方的，棱是直的。所以每一块石头分两层：
  石面  离线琢好的一层石片（刀法见 kit/carving.py），顺着石纹一片挨一片，四角都贴着石面。造园时按窝深、朝向、高低上料：
        脊上浅、窝里深、檐下暗，水线一圈湿痕，背阴和石脚生苔；料成片地变，不逐片撒点；
  石心  看不见的实格，管撞得到、踩得住。眼睛会伸进石头里的地方也挡上，镜头钻不进石头肚子。

每块石头有三张石面：fine 走到跟前看的；plain 粗细居中，隔十几步换上，也给小石头；under 半米一片，压在上头两张底下替它们堵缝，三十四格外只画这一层（小石头二十格外）。

库里十三种石、四种峰、一块水口石，外加坟上的封土，存在 kit/data/stones.json。改了石形、刀法要重算（可以只点几种的名），忘了的话测试会说：
    uv run python -m kit.stone 矶 卧
"""

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np

from core import states as S
from core.mount import DEAR, SIZE
from core.rand import rng as rand
from core.turn import quats
from kit import carving as V
from kit.carving import dent, lump, rod

DATA = Path(__file__).parent / "data" / "stones.json"

# ─────────────────────────── 石形 ───────────────────────────
# y=0 是地面或水面，下头那半截是埋着的；正面（临水、临路、看得见孔的一面）朝 +z。
# 每一种：石料（几团卵形相融，cut 是剜掉的），涡窝，种子，圆角半径

def _hole(a, b, r, k=.12):
    return rod(a, b, r, cut=True, k=k)


FORMS = {
    # 矶头：顶平而厚，临水一面叫水淘空了，悬出一道檐；脚一直伸到湖底
    "矶": ([lump((0, .50, -.05), (1.75, .44, 1.12), (6, 0, 4), 3.), lump((1.05, .30, .42), (.95, .34, .80), (-24, 0, 7), 2.6),
            lump((-.80, .98, -.30), (.82, .40, .62), (18, 0, 8), 2.4), lump((-.05, -.80, -.25), (1.25, 1.2, .80), (4, 0, 0), 2.4),
            _hole((-1.5, -.02, 1.12), (.55, .04, 1.05), .32, .09), _hole((.62, .10, 1.35), (.25, .20, .1), .24, .09), _hole((-1.75, .55, .5), (-.6, .72, .75), .16, .09)],
           [dent((1.05, .5, .9), .22, 8)], 3, .15),
    # 低矶：两级石坪，一步下到水边
    "矶二": ([lump((0, .20, 0), (1.55, .27, 1.02), (-5, 0, 3), 3.4), lump((-.70, .46, -.25), (.76, .26, .62), (14, 0, 5), 2.8),
            lump((.92, .02, .45), (.86, .28, .68), (16, 0, 3), 3.), lump((-.05, -.85, -.12), (1.10, 1.10, .72), (0, 0, 0), 2.4),
            _hole((-1.3, -.10, 1.05), (.6, -.05, 1.15), .24, .08)], [dent((.9, .4, .8), .14, 5)], 11, .14),
    # 卧石：一头昂起，一头低伏
    "卧": ([lump((-.45, .42, 0), (1.08, .74, .74), (10, 0, -10), 2.2), lump((.80, .16, .12), (.98, .52, .62), (-10, 0, -8), 2.2),
            lump((-1.12, .12, .28), (.62, .5, .55), (0, 0, 0), 2.), lump((0, -.45, 0), (1.3, .6, .66), (0, 0, 0), 2.), _hole((-.30, .12, 1.0), (.28, .30, .34), .27, .12)],
           [dent((.85, .5, .74), .28, -9)], 5, .15),
    # 云头：细脚托着一片横出的云，檐下能藏蕨
    "云": ([lump((.10, .92, 0), (1.10, .40, .72), (4, 0, 7), 2.4), lump((-.72, .66, .1), (.52, .38, .5), (0, 0, 0), 2.1), lump((.62, 1.28, -.08), (.56, .36, .48), (0, 0, 10), 2.1),
            lump((-.05, .22, -.05), (.72, .66, .56), (0, 0, 4), 2.2), lump((.1, -.3, 0), (.92, .40, .7), (0, 0, 0), 2.1), _hole((.62, .42, 1.), (.72, .46, -.9), .28, .11),
            _hole((-.70, .18, .9), (-.62, .22, 0), .22), _hole((-.12, 1.36, .5), (.05, 1.2, -.7), .23)], [dent((.8, .5, .7), .19, 9)], 43, .14),
    # 蹲石：上大下小，像蹲着的兽
    "蹲": ([lump((.10, 1.00, 0), (.98, .52, .76), (8, 0, -9), 2.3), lump((-.10, .40, 0), (.72, .62, .62), (0, 0, 0), 2.2), lump((.02, -.12, .05), (.90, .46, .76), (0, 0, 0), 2.2),
            lump((.92, .78, .2), (.46, .36, .42), (0, 0, 0), 2.), lump((-.62, 1.28, -.1), (.42, .36, .40), (0, 0, 0), 2.), _hole((-.70, .56, 1.), (-.52, .62, .1), .24),
            _hole((.52, .36, 1.), (.66, .40, -.9), .27), _hole((0, 1.62, .4), (.25, 1.30, -.2), .24)], [dent((.8, .55, .7), .20, -6)], 13, .14),
    # 立石：瘦，腰里一个孔
    "立": ([lump((.02, .55, 0), (.52, 1.15, .42), (0, 0, 5), 2.4), lump((-.10, 1.85, .02), (.62, .62, .42), (14, 0, -16), 2.2),
            lump((.30, 2.42, 0), (.36, .34, .28), (0, 0, 20), 2.), lump((.38, -.1, .06), (.46, .66, .44), (0, 0, 0), 2.), lump((-.62, 1.62, .04), (.30, .24, .24), (0, 0, 0), 2.),
            lump((.40, 1.42, 0), (.24, .5, .26), (0, 0, 0), 2.), _hole((.04, 1.60, .9), (.10, 1.50, -.9), .215, .1), _hole((-.62, .92, .9), (-.52, 1.02, -.9), .24),
            _hole((.80, 1.20, .8), (.84, 1.32, -.8), .20), _hole((.12, .62, .75), (.02, .72, .25), .19, .1)], [dent((.6, .7, .5), .16, 6)], 7, .11),
    # 尖石：一路收上去，斜出一个尖，半腰带一个肩
    "尖": ([lump((-.05, -.05, 0), (1.0, .60, .66), (0, 0, 10), 2.2), lump((-.10, .52, 0), (.66, .66, .52), (6, 0, 12), 2.2, .24),
            lump((.02, 1.04, .02), (.46, .62, .40), (10, 0, -8), 2.1, .24), lump((.22, 1.52, .02), (.30, .50, .28), (0, 0, -24), 2., .2),
            lump((.44, 1.86, 0), (.18, .30, .18), (0, 0, -34), 2.), lump((.56, .40, .10), (.34, .50, .36), (0, 0, -14), 2., .2), _hole((.62, 1.18, .9), (.66, 1.10, -.9), .26, .14),
            _hole((-.62, 1.02, .8), (-.70, .92, -.8), .22, .14), _hole((.20, .92, .8), (.26, .84, -.8), .17, .10)], [dent((.62, .70, .56), .17, 12)], 23, .11),
    # 鞍石：两头高中间低，鞍下透亮
    "鞍": ([lump((-.90, .56, 0), (.66, .78, .60), (0, 0, 10), 2.1), lump((.92, .38, .06), (.64, .60, .56), (0, 0, -8), 2.1), lump((0, .88, 0), (.95, .33, .42), (6, 0, -11), 2.2),
            lump((0, -.40, 0), (1.45, .50, .66), (0, 0, 0), 2.2), _hole((.10, .36, 1.), (-.02, .40, -1.), .29, .09), _hole((-1.5, .55, .7), (-.9, .66, .3), .20),
            _hole((1.0, .92, .7), (.7, .8, -.1), .18)], [dent((.75, .6, .7), .17, -7)], 23, .13),
    # 平石：顶面平，坐得
    "平": ([lump((0, .23, 0), (.98, .27, .66), (4, 0, 1), 3.8), lump((.05, -.16, 0), (.72, .36, .46), (0, 0, 0), 2.4), _hole((-.8, .03, .66), (.5, .06, .72), .18, .07)],
           [dent((.6, .34, .55), .09, 3)], 17, .10),
    # 扁石：半没在土里、水里的一片
    "扁": ([lump((0, -.06, 0), (1.05, .27, .72), (6, 0, 2), 2.6), lump((.42, .12, -.12), (.52, .16, .42), (-16, 0, 3), 2.4)], [dent((.6, .4, .55), .07, 3)], 29, .09),
    "子": ([lump((0, .14, 0), (.52, .36, .42), (14, 0, -8), 2.3), lump((.32, .06, .14), (.34, .24, .3), (0, 0, 0), 2.)], [dent((.5, .36, .46), .11, -6)], 31, .08),
    "子二": ([lump((0, .26, 0), (.36, .46, .33), (0, 0, 12), 2.2), lump((-.2, .02, .08), (.32, .26, .3), (0, 0, 0), 2.)], [dent((.44, .46, .42), .11, 10)], 37, .08),
    "砾": ([lump((0, .05, 0), (.29, .19, .22), (10, 0, -5), 2.3)], [dent((.4, .3, .36), .03, -4)], 41, .05),
    # 水口石：两条石腿扛着一道眉，眉下是黑的，溪水从里头出来
    "水口": ([lump((0, .45, -.95), (1.75, 1.30, .70), (6, 0, 3), 2.4), lump((-1.30, .10, .10), (.62, 1.10, .78), (0, 10, -7), 2.3),
            lump((1.32, -.02, .22), (.70, 1.00, .84), (0, -8, 8), 2.3), lump((.10, 1.16, .02), (1.60, .44, .92), (12, 0, -6), 2.5),
            lump((-.62, 1.34, .42), (.74, .34, .56), (16, 0, 8), 2.2), lump((.82, 1.52, -.45), (.66, .52, .54), (0, 0, 14), 2.),
            lump((0, -1.0, -.75), (1.5, .8, .8), (0, 0, 0), 2.2), lump((.02, .02, .62), (.74, .66, 1.25), (0, 4, 0), 2.1, .10, True),
            lump((-.18, .06, -.42), (.46, .44, .62), (0, 0, 0), 2., .10, True), _hole((1.02, 1.02, 1.3), (.72, .98, -.3), .23), _hole((-1.75, .80, .8), (-1.0, .92, .1), .24)],
           [dent((.85, .6, .8), .21, 6)], 53, .15),
    # 封土：雨水冲圆的土馒头，脚边外撇，两三道冲沟，东北角塌了一块。正面（南）朝 +z
    "封土": ([lump((.02, -.16, -.04), (1.40, 1.26, 1.70), (0, 0, 2), 2.1), lump((0, -.30, 0), (1.62, .56, 1.96), (0, 0, 0), 2.2, .22),
            lump((-.34, .52, .46), (.72, .46, .80), (8, 0, 6), 2.), lump((1.38, -.08, -1.42), (.46, .24, .40), (0, 30, 0), 2., .10),
            lump((1.22, .74, -1.12), (.58, .40, .56), (0, 24, 0), 2., .14, True), rod((-.10, 1.18, .55), (-.95, .30, 1.42), .07, .13, .12, True),
            rod((-.42, 1.12, -.30), (-1.42, .26, -.55), .06, .12, .12, True), rod((.42, 1.10, .50), (1.16, .30, 1.02), .05, .11, .12, True)],
           [dent((.75, .5, .8), .10, 0), dent((.30, .24, .30), .035, 0)], 43, .09),
}
# 立峰的石骨：节点 (x, y, z, 粗)，线连成圈的地方就是孔
BONES = {
    # 上大下小，中间一串孔
    "朵云": (dict(f1=(-.75, -.5, 0, .92), f2=(.95, -.5, .1, .68), k1=(-.85, 1.1, 0, .68), k2=(.74, 1.0, .1, .48), w=(-.12, 2.15, 0, .62), b1=(-1.1, 3.05, .12, .53),
                b2=(-1.45, 4.2, 0, .58), c1=(.84, 3.0, -.1, .62), c2=(1.46, 4.0, 0, .66), x=(.28, 4.32, .1, .47), s1=(-1.0, 5.25, 0, .66), s2=(1.5, 5.2, .1, .56),
                h1=(-.15, 5.95, 0, .66), h2=(.85, 6.3, 0, .54), t=(.3, 6.95, 0, .40), p1=(2.35, 5.5, .1, .31), p2=(-2.15, 4.9, -.1, .36)),
           "f1-k1 f2-k2 k1-w k2-w w-b1 b1-b2 w-c1 c1-c2 b2-x x-c2 b2-s1 c2-s2 s1-h1 s2-h2 h1-h2 h1-t h2-t s2-p1 b2-p2",
           [_hole((-.10, 5.20, 1.5), (.16, 5.06, -1.5), .43), _hole((-1.12, 3.52, 1.4), (-.8, 3.75, -1.4), .23)], 9),
    # 瘦高，腰上一扭
    "冠云": (dict(f=(.1, -.5, 0, 1.0), g=(-.75, -.4, .2, .58), a=(.3, 1.0, 0, .68), b1=(-.62, 1.95, .1, .43), b2=(.98, 2.1, 0, .43), c=(.15, 3.1, 0, .59), d=(-.3, 4.0, .05, .59),
                e1=(-1.0, 5.0, 0, .40), e2=(.66, 4.95, 0, .41), h=(-.1, 5.85, 0, .59), i=(.45, 6.7, 0, .53), j=(.1, 7.5, 0, .42), k=(-.6, 7.2, 0, .30), p=(1.05, 6.4, .1, .30),
                q=(-1.05, 4.3, 0, .28)),
           "f-a g-a a-b1 a-b2 b1-c b2-c c-d d-e1 d-e2 e1-h e2-h h-i i-j j-k k-h i-p d-q",
           [_hole((.18, 2.05, 1.4), (.22, 2.1, -1.4), .27), _hole((-.15, 4.98, 1.4), (-.2, 4.9, -1.4), .26), _hole((-.18, 6.75, 1.3), (-.1, 6.7, -1.3), .23)], 7),
    # 束腰，一五〇三年郭诩《米芾拜石》那种
    "郭诩": (dict(f1=(-.7, -.5, 0, .82), f2=(.8, -.5, .1, .76), a=(.05, .8, 0, .69), w=(.15, 1.7, 0, .49), l1=(-.74, 2.6, 0, .47), r1=(1.0, 2.5, .05, .45),
                l2=(-1.32, 3.5, .05, .52), r2=(1.47, 3.4, 0, .48), m=(.1, 3.2, 0, .34), l3=(-.76, 4.42, 0, .49), r3=(.80, 4.37, .05, .47), t=(0, 4.88, 0, .43),
                p=(-2.0, 3.9, .1, .27)),
           "f1-a f2-a a-w w-l1 w-r1 l1-l2 r1-r2 l1-m m-r3 l2-l3 r2-r3 l3-t t-r3 l2-p",
           [_hole((-.46, 3.86, 1.4), (-.32, 3.96, -1.4), .37), _hole((.80, 2.96, 1.4), (.66, 2.9, -1.4), .27)], 5),
    "小峰": (dict(f=(0, -.4, 0, .88), g=(.75, -.4, .1, .52), a=(-.24, .85, 0, .56), b=(.92, 1.25, 0, .38), c=(-.65, 1.9, 0, .43), d=(.72, 2.2, 0, .41), e=(-.05, 3.0, 0, .47),
                t=(.3, 3.5, 0, .33), p=(-1.0, 2.35, .05, .25)),
           "f-a g-b f-g a-c b-d c-e d-e e-t c-p a-b",
           [_hole((.04, 1.95, 1.3), (.08, 2.0, -1.3), .27), _hole((.42, .72, 1.2), (.36, .8, -1.2), .21)], 3),
}
KINDS = [*FORMS, *BONES]
# 立峰：石骨相融多宽，一遍涡窝，起伏（波长、多高），磨圆多少；别的石头只有起伏是一样的
PEAK = .22, [dent((.95, 1.0, .85), .24, 9)], ((1.6, .14),), .12
RIPPLE = (1.3, .06), (.5, .018)


def mark(*shape):
    """一块石头是照什么琢的：石形、三套刀法、石心一格分几份，合成一个记号，跟琢好的数据存在一起，对不上就是忘了重算。

    数先收到六位小数：换一台机器，sin、cos 的末位不一定一样
    """
    what = json.loads(json.dumps([shape, V.FINE, V.PLAIN, V.UNDER, V.GRAIN]), parse_float=lambda v: round(float(v), 6) + 0.)
    return hashlib.sha1(repr(what).encode()).hexdigest()[:12]


def shape(name):
    """一块石头的石形，琢它要用的数全在里头"""
    return (BONES[name], PEAK) if name in BONES else (FORMS[name], RIPPLE)


def form(name):
    """石形：返回 (距离函数, 下角, 上角)"""
    if name in BONES:
        (nodes, edges, cut, seed), (melt, dents, wave, worn) = shape(name)
        parts = V.bones({k: (x, y, z * 1.5, r) for k, (x, y, z, r) in nodes.items()}, edges, melt) + cut
        f = V.Rock(parts, dents, wave, seed)
    else:
        (parts, dents, seed, worn), wave = shape(name)
        f = V.Rock(parts, dents, wave, seed)
    lo, hi = V.bounds(f)
    lo[1] = max(lo[1], -2.05 if name in ("矶", "矶二", "水口") else -.55 if name in BONES else -.8)
    return V.worn(f, lo, hi, worn, min(.08, worn)), lo, hi


# ─────────────────────────── 上料 ───────────────────────────
# 由浅到深几色，界线按「窝深」分；wet 贴水的一圈，damp 水下，lichen 薄苔，moss 厚苔
# 窝里深一档的用磨制凝灰岩：毛的那种黑白斑驳，隔几步看，石头上像打了一块块补丁
# 灰青：假山、石矶、点石
GREY = dict(tone=(("andesite", .04), ("stone", .58), ("polished_tuff", .82), ("cyan_terracotta", 9)), wet="cobbled_deepslate", damp="tuff", lichen="pale_moss_block", moss="moss_block")
# 灰白：粉墙前的单峰
PALE = dict(tone=(("light_gray_concrete_powder", .20), ("andesite", .46), ("stone", .66), ("polished_tuff", 9)), wet="tuff", damp="stone", lichen="pale_moss_block", moss="moss_block")
TURN = {"south": 0, "west": 90, "north": 180, "east": 270}
SMALL = {"子", "子二", "砾", "扁"}                                              # 小石头：片本来就小，用不着两层皮
PX = .027                                                                      # 贴图一个像素多大（米）：石纹粗细处处一致，才像一整块石头
SLAB = {"andesite", "tuff", "polished_tuff", "cobbled_deepslate", "mossy_cobblestone", "cobblestone", "stone", "diorite", "granite"}
WALL = SLAB - {"stone"}


@lru_cache(None)
def library():
    """{名: {fine, plain, under 三张石面, body 石心, lo 石心的下角}}"""
    return {k: dict({n: np.array(d[n], float) for n in ("fine", "plain", "under", "lo")}, body=V.solid(d)) for k, d in json.loads(DATA.read_text(encoding="utf-8")).items()}


@lru_cache(None)
def extent(kind):
    """这块石头露在地面以上的一截，从原点量到最远：半宽、高、半深（米）。量的是细皮：石心缩在皮里头，量出来小一成"""
    skin = library()[kind]["fine"] / 1000
    P = np.concatenate([skin[:, :3] + a * skin[:, 3:6] + b * skin[:, 6:9] for a in (-.5, .5) for b in (-.5, .5)])
    return tuple(np.abs(P[P[:, 1] >= 0]).max(0).tolist())


def spread(kind, size=1.):
    """这块石头从原点往四周占多远（格）"""
    skin = library()[kind]["plain"]
    return float(np.hypot(skin[:, 0], skin[:, 2]).max() / 1000 * np.max(size))


def frame(yaw=0., size=1., mirror=False):
    """转 yaw 度（从朝南往朝西）、缩放、左右翻，合成一个矩阵"""
    a = math.radians(yaw)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]) @ np.diag(np.broadcast_to(np.asarray(size, float), 3) * (-1 if mirror else 1, 1, 1))


def paint(C, N, deep, mix=GREY, seed=0, wet=None, moss=.3, low=0.):
    """每一片用什么料。C 中心、N 朝外、deep 窝深（0..1）、wet 水面高度、low 地面高度；moss 是苔生到几成"""
    f, ph = V.Rock([], [], [], 1), 40 + 7.31 * (seed % 97)
    wave = lambda cell, k: V.ripple(C + ph, cell, f.table, k)
    up, under = np.maximum(N[:, 1], 0), np.maximum(-N[:, 1], 0)
    # 深浅跟着窝走：窝里、檐下深；再叠上很轻的一层成片的起伏和顺着石面淌下来的雨痕
    tone = 1.35 * deep + .07 * wave((1.6, .8, 1.6), 1) + .08 * wave((.32, 2.0, .32), 5) + .04 * wave(.5, 2) + .11 - .10 * up + .22 * under
    foot = np.exp(-np.maximum(C[:, 1] - low, 0) / .35)
    green = .50 * wave((1.1, .7, 1.1), 3) + .16 * wave(.4, 4) + .42 * up - .26 * N[:, 2] + .50 * foot - .6 * under
    if len(C) > 8:
        green = V.even_out(C, N, green, .30)                                       # 跟左邻右舍匀一匀：苔要连成片，零零星星一两片绿的，看着像石头破了个洞
    thin, thick = np.quantile(green, (1 - .42 * moss, 1 - .24 * moss)) if len(C) > 8 else (9, 9)
    soft = (green > thin) & (N[:, 1] > -.25)
    if len(C) > 99:
        soft &= V.even_out(C, N, soft * 1., .30) > .62                             # 大石头上孤零零一两片苔，方方正正，像贴上去的
    out, top = [], None if wet is None else ring(C, wet) + .01
    for q, b, y, ny, on in zip(tone, green, C[:, 1], N[:, 1], soft):
        m = next(m for m, most in mix["tone"] if q < most)
        if wet is not None and y < top:                                         # 贴水一圈湿痕，水下发暗
            m = mix["wet"] if y > wet - .12 or q > .5 else mix["damp"]
        elif on:
            m = mix["moss"] if b > thick and ny > .3 else mix["lichen"]
        out.append(m)
    return out


def clad(w, skin, o, A=None, mix=GREY, seed=0, wet=None, moss=.3, low=None, sink=0., upto=None, reach=0):
    """把一张石面贴到世界里：o 是石头原点的世界坐标，A 是 frame() 给的矩阵。

    mix 是配料表，也可以是 f(中心, 窝深) → 每片的料。埋在实块里的不贴；sink 是往石头里沉多少。返回贴了几片。
    reach：正的是几格以内才用；负的是几格以外换上的那一档，另放在 w.afar 里（kit/afar.py）。upto：过了这么多格就不画。
    一片石面就是一个斜切过的方块，朝外那一面按大小挑整块、半砖侧面或墙柱的面来贴，不把贴图抻长。几千片一起算
    """
    A = np.eye(3) if A is None else A
    C, U, W = (skin[:, k:k + 3] @ A.T / 1000 for k in (0, 3, 6))
    C, W = C + o, -W if np.linalg.det(A) < 0 else W
    N = np.cross(U, W)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
    deep, thick = skin[:, 10] / 100, skin[:, 9] / 1000 * abs(np.linalg.det(A)) ** (1 / 3)
    if wet is not None:
        C, U, W, N, deep, thick = waterline(C, U, W, N, deep, thick, wet)
    ok = ~np.all([dark(w, C + N * .03 + a * U + b * W) for a, b in ((0, 0), (-.38, -.38), (-.38, .38), (.38, -.38), (.38, .38))], axis=0)
    C, U, W, N, deep, thick = (v[ok] for v in (C, U, W, N, deep, thick))
    if not len(C):
        return 0
    m = np.array(mix(C, deep) if callable(mix) else paint(C, N, deep, mix, seed, wet, moss, o[1] if low is None else low))
    soft = np.isin(m, ("moss_block", "pale_moss_block"))[:, None]             # 苔是长在石头上的一层：高出石面一指，边也宽出一圈，旁边的石片才不会在苔上露出一道道棱
    C, U, W = C + N * (.022 * soft - sink), U * (1 + .12 * soft), W * (1 + .12 * soft)
    turn = np.abs(W[:, 1]) < np.abs(U[:, 1])                                   # 石纹横着走
    U, W = np.where(turn[:, None], W, U), np.where(turn[:, None], -U, W)
    flip = np.where(rand("上料", seed).random(len(C)) < .5, -1., 1.)[:, None]
    U, W = U * flip, W * flip
    at = C + N * .35                                                       # 实体挂在石面外头的空格里：客户端按那一格的光画它
    for q in (C + (0, .9, 0), C + N * .9, C + N * .35 + (0, .5, 0), C + N * .6, C + N * .35):
        at = np.where(dark(w, q)[:, None], at, q)
    lu, lv = (np.log2(np.linalg.norm(v, axis=1) / PX) for v in (U, W))
    slab, wall = np.isin(m, list(SLAB)), np.isin(m, list(WALL))
    # 整块、半砖侧面、墙柱顶、墙柱侧面：各多少像素（取 2 的对数）
    cost = np.stack([np.where(can, abs(lu - a) + abs(lv - b), 99) for a, b, can in ((4, 4, True), (4, 3, slab), (3, 3, wall), (3, 4, wall))])
    kind, D = cost.argmin(0), N * thick[:, None]
    O = C - U / 2 - W / 2 - D
    pick = lambda *q: np.choose(kind[:, None], q)
    O = pick(O, O, O + W * 1.5 - U / 2, O - U / 2 - D / 2)
    M = np.stack([pick(U, U, U * 2, U * 2), pick(W, W * 2, D, W), pick(D, D, W * -2, D * 2)], -1)
    state = [k + ("", "_slab", "_wall", "_wall")[i] for k, i in zip(m.tolist(), kind.tolist())]
    left = np.linalg.det(M) < 0                                            # 左手系会把面翻过来：换一角起算
    O[left] += M[left, :, 0]
    M[left, :, 0] *= -1
    L, S3, R = np.linalg.svd(M)
    back = np.linalg.det(L) < 0
    L[back, :, 2] *= -1
    R[back, 2] *= -1
    num = lambda v, n: np.round(v, n).tolist()
    mine, more = w.afar if reach < 0 else w.displays, {"dear": DEAR, **({"upto": upto} if upto else {})}
    for row, c in zip(zip(state, num(at, 4), num(quats(L), 5), num(quats(R), 5), num(S3, 5), num(O - at, 4)), num((np.floor(C / SIZE) + .5) * SIZE, 1)):
        mine.append(dict(zip(("state", "pos", "left", "right", "scale", "trans"), row), light=None, part=w.parts[w.cur], **more, **({"swap": (*c, reach)} if reach else {})))
    return len(state)


def waterline(C, U, W, N, deep, thick, wet):
    """跨着水线的片从水线上头一点切成两截，湿痕才齐齐绕石一圈；沉得深的不要，隔着水看不见"""
    top = ring(C, wet)
    A = np.where((np.abs(W[:, 1]) > np.abs(U[:, 1]))[:, None], W, U)           # 竖着的那条边
    t = (top - C[:, 1]) / np.where(np.abs(A[:, 1]) > 1e-6, A[:, 1], 1e-6)
    cut = (np.abs(t) < .5) & (np.minimum(.5 - np.abs(t), 1) * np.linalg.norm(A, axis=1) > .09)
    tall = np.abs(W[:, 1]) > np.abs(U[:, 1])
    out = [[v[~cut] for v in (C, U, W, N, deep, thick)]]
    for sg in (1, -1):
        k = (.5 - sg * t[cut])[:, None]                                        # 这一截占整片的几成
        c, u, v = C[cut] + A[cut] * sg * (.5 - k / 2), np.where(tall[cut][:, None], U[cut], U[cut] * k), np.where(tall[cut][:, None], W[cut] * k, W[cut])
        out.append([c, u, v, N[cut], deep[cut], thick[cut]])
    C, U, W, N, deep, thick = (np.concatenate(v) for v in zip(*out))
    ok = C[:, 1] + (np.abs(U[:, 1]) + np.abs(W[:, 1])) / 2 > wet - .5
    return tuple(v[ok] for v in (C, U, W, N, deep, thick))


def ring(C, wet):
    """湿痕的上沿：贴水一圈有多宽。矮石头窄些，免得整块发黑"""
    return wet + min(.16, .30 * max(C[:, 1].max() - wet, 0))


def dark(w, P):
    """这些点落在不透光的整块里"""
    q = np.floor(P).astype(int) - w.o
    ok = ((q >= 0) & (q < w.g.shape)).all(1)
    q = np.where(ok[:, None], q, 0)
    full = np.array([S.is_full(p) and S.name_of(p) != "barrier" and not S.has_tag(S.name_of(p), "leaves") for p in w.pal])
    return ok & full[w.g[q[:, 0], q[:, 1], q[:, 2]]]


# ─────────────────────────── 摆放 ───────────────────────────
SUB = (np.array(list(np.ndindex(4, 4, 4))) + .5) / 4
NEAR, MID, LITTLE = 12, 34, 20                                                 # 细皮用到几格以内；再远换粗细居中的一张；过了 MID 只看垫底的粗皮，片数是细皮的三成。
                                                                               # 粗皮一片有大半格宽，二十几格外看还是一块块硬纸：从秋千望太湖石二十八格，得留在居中那一档。
                                                                               # 小石头只分两档，过了 LITTLE 换粗的
                                                                               # 从前细皮一直用到二十五格：站在开阔的地方，石头一样就要上万件，位子不够，减剩一堆翘着的碎板
SINK = .075                                                                    # 垫底的一层沉在细皮底下多少


def coat(w, skins, o, A=None, **how):
    """大石头的皮：走到跟前看的一张，远几步换上的一张，底下再垫一层粗的，替上头两张堵缝，更远就只看它"""
    clad(w, skins["fine"], o, A, reach=NEAR, **how)
    clad(w, skins["plain"], o, A, reach=-NEAR, upto=MID, **how)
    clad(w, skins["under"], o, A, sink=SINK, **how)


class Placed:
    """摆定了的一块石头：问得出世界里哪一点在石头肚子里"""

    def __init__(self, kind, o, A):
        self.stone = library()[kind]
        self.body, self.lo = self.stone["body"], self.stone["lo"]
        self.o, self.A, self.I = np.array(o, float), A, np.linalg.inv(A)
        q = np.array(list(np.ndindex(2, 2, 2))) * np.array(self.body.shape) / V.GRAIN + self.lo
        q = q @ A.T + self.o
        self.a, self.b = np.floor(q.min(0)).astype(int), np.floor(q.max(0)).astype(int)

    def has(self, P):
        q = np.floor(((P - self.o) @ self.I.T - self.lo) * V.GRAIN).astype(int)
        ok = ((q >= 0) & (q < self.body.shape)).all(-1)
        q = np.where(ok[..., None], q, 0)
        return ok & self.body[q[..., 0], q[..., 1], q[..., 2]]

    def cells(self):
        """{格: (下半截占几成, 上半截占几成)}"""
        g = np.stack(np.meshgrid(*(np.arange(self.a[k], self.b[k] + 1) for k in range(3)), indexing="ij"), -1).reshape(-1, 3)
        v = self.has(g[:, None] + SUB[None])
        lo, hi = v[:, SUB[:, 1] < .5].mean(1), v[:, SUB[:, 1] > .5].mean(1)
        return {tuple(int(k) for k in c): (float(a), float(b)) for c, a, b in zip(g, lo, hi) if a or b}


def bulk(w, st, floor=None, heart="tuff"):
    """石心：石头占满的格子放实块（挡得住视线），占一多半的放看不见的屏障（撞得到），顶上只到半格高的放半砖。只要跟石脚连着的"""
    core = {}
    for c, (a, b) in st.cells().items():
        if not w.inside(*c) or floor is not None and c[1] < floor or w.kind[w.own[w.at_idx(c[0], min(c[1] + 1, w.end[1]), c[2])]] == "花木":      # 草已经长在上头的那格土不换
            continue
        if b > .5 or b > .1 and a + b > .7:                               # 高过半格的都撞得到；再矮的跨得过去
            core[c] = heart if a + b > 1.97 else "barrier"
        elif a > .97:
            core[c] = f"{heart}_slab"
    todo, keep = [q for q in core if q[1] == min(p[1] for p in core)], set()
    while todo:
        q = todo.pop()
        if q in core and q not in keep:
            keep.add(q)
            todo += [(q[0] + a, q[1] + b, q[2] + c) for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    for q in sorted(keep, key=lambda q: (q[1], q)):
        s, old = core[q], w.get(*q)
        if s != heart and S.is_full(old) and S.name_of(old) != "barrier":     # 半边伸进土里的，土照旧
            continue
        if s != heart and (w.name(*q) == "water" or S.props_of(w.get(*q)).get("waterlogged") == "true"):
            s += "[waterlogged=true]"
        if w.is_air(*q) or w.name(*q) in ("water", "seagrass") or w.kind[w.own[w.at_idx(*q)]] in ("地形", "水"):
            w.set(*q, s)
    if keep and not any(touches(w, q, keep) for q in keep):                   # 整块漂在水里的，往下接到湖底
        x, y, z = min(keep, key=lambda q: q[1])
        while w.name(x, y - 1, z) in ("water", "seagrass", "tall_seagrass"):
            y -= 1
            w.set(x, y, z, "barrier[waterlogged=true]")
    return keep


LOOSE = {"air", "cave_air", "water", "lily_pad", "light", "seagrass", "tall_seagrass", "kelp"}


def touches(w, q, but=()):
    """这一格挨着（面或棱）别的实在东西"""
    x, y, z = q
    return any((x + a, y + b, z + c) not in but and w.name(x + a, y + b, z + c) not in LOOSE
               for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if 0 < abs(a) + abs(b) + abs(c) < 3)


HEAD = np.array([(a, h, b) for h in (.62, .50, .12) for a in (.1, .3, .5, .7, .9) for b in (.1, .3, .5, .7, .9)])      # 脚踩整块、泥、半砖时，眼睛在那一格里多高


def fence(w, st):
    """人站得进去、眼睛却会伸进石头里的格子，在齐眼那一格放屏障。预留的净空（路、桥、廊）不动，只有自家院子里留的不算"""
    here = w.cur
    home = w.parts[here].split("·")[0]

    def job():
        keep, w.cur, w.polite = (w.cur, w.polite), here, True
        g = np.stack(np.meshgrid(*(np.arange(st.a[k] - 1, st.b[k] + 2) for k in range(3)), indexing="ij"), -1).reshape(-1, 3)
        v = st.has(g[:, None] + HEAD[None]).reshape(-1, 3, 25).sum(2)
        for (x, y, z), (hi, mid, lo) in list(zip(g.tolist(), v)) * 2:           # 走两遍：有的要靠着先放好的那一格才立得住
            if max(hi, mid, lo) < 2 or not (w.inside(x, y, z) and w.inside(x, y - 2, z)) or not w.is_air(x, y, z):
                continue
            wade = w.name(x, y - 2, z) == "mud" and w.name(x, y - 1, z) in ("water", "seagrass")                     # 踩着湖泥蹚一格深的水
            if (mid > 1 if wade else (lo > 1 or hi > 1 and stops(w, x, y - 2, z)) and thin(w, x, y - 1, z)) and touches(w, (x, y, z)):
                shut = int(w.clear_by[w.at_idx(x, y, z)])
                w.cur = shut if shut and w.parts[shut].split("·")[0] == home else here
                w.set(x, y, z, "barrier")
        w.cur, w.polite = keep
    w.later.append(lambda: w.later.append(job))                                # 排到收尾那一队的最后：岸坡、水边的活也做完了，才知道人站得到哪里


def thin(w, x, y, z):
    """人穿得过去的格子：空的，或者只长着花草"""
    return w.is_air(x, y, z) or w.kind[w.own[w.at_idx(x, y, z)]] == "花木" and not S.is_full(w.get(x, y, z))


def stops(w, x, y, z):
    """站得住人的格子"""
    n = w.name(x, y, z)
    return n == "barrier" or S.is_full(w.get(x, y, z)) or any(S.has_tag(n, t) for t in ("slabs", "stairs", "walls", "fences"))


def lay(w, kind, x, y, z, yaw=0., size=1., mirror=False, mix=GREY, seed=0, wet=None, moss=.3, low=None, core=True, floor=None):
    """摆一块石头：原点落在世界坐标 (x, y, z)，yaw 是从朝南往西转多少度，size 可以给三个数（横、高、深）。floor 是石心从哪一层放起。

    大石头见 coat。小石头、缩小了的石头片本来就小，只贴一层，远了换成粗的；缩到三分之二以下的，拿粗的那张来贴正好"""
    st, k = Placed(kind, (x, y, z), frame(yaw, size, mirror)), float(np.mean(size))
    how = dict(mix=mix, seed=seed, wet=wet, moss=moss, low=low)
    if kind not in SMALL and k > .75:
        coat(w, st.stone, st.o, st.A, **how)
    elif kind in SMALL or kind in BONES or k > .66:
        clad(w, st.stone["plain"], st.o, st.A, reach=LITTLE, **how)
        clad(w, st.stone["under"], st.o, st.A, reach=-LITTLE, **how)
    else:
        clad(w, st.stone["under"], st.o, st.A, **how)
    if core:
        bulk(w, st, floor)
        fence(w, st)
    return st


def peak(w, x, y, z, kind="小峰", face="south", mirror=False, scale=1., sink=0., mix=GREY, seed=0, moss=.22):
    """独立峰石，立在 (x, z)，脚落在 y；face 是看得见孔的那一面朝哪边，也可以给度数（从朝南往西转多少）"""
    return lay(w, kind, x + .5, y - sink, z + .5, TURN.get(face, face), scale, mirror, mix, seed or x * 31 + z, None, moss, y, floor=y)


# ─────────────────────────── 琢 ───────────────────────────

def carve(name):
    """琢一块，三张石面：fine 走到跟前看的，plain 粗一档，under 垫在底下、远了单独看的。石头越细巧（磨圆得越少），片也越小"""
    f, lo, hi = form(name)
    k = shape(name)[0 if name in FORMS else 1][-1] / .15
    skin = lambda how, k: V.cover(f, lo, hi, floor=-.35 if name in BONES else -.8, **dict(how, **{q: how[q] * min(1., k) for q in ("rho", "up", "low")})).tolist()
    return dict(V.body(f, lo, hi), fine=skin(V.FINE, 1.5 * k), plain=skin(V.PLAIN, k), under=skin(V.UNDER, k))


def save(data):
    DATA.write_text("{" + ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(data[k], separators=(',', ':'))}" for k in KINDS if k in data) + "}\n", encoding="utf-8")


if __name__ == "__main__":
    import sys
    stock = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() and sys.argv[1:] else {}
    for k in sys.argv[1:] or KINDS:
        print(k)
        stock[k] = dict(mark=mark(*shape(k)), **carve(k))
    save(stock)
    print({k: tuple(len(v[n]) for n in ("fine", "plain", "under")) for k, v in stock.items()}, DATA.stat().st_size // 1000, "KB")
