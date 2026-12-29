"""太湖石组：「緊靠著湖山石邊」「他倚太湖石，立著咱玉嬋娟」。

一座走得通的湖石山：南面折谷进山，中有洞室，东口出去就是梅树；西北有蹬道上山，山顶平台搭在洞顶上。西面朝芍药阑是一道石壁，好倚。
西南脚下另立一座小峰，画匣藏在石后：柳梦梅走到这里，「好一座山子哩」「待把左側一峯靠著，看是何物」（《拾畫》）。

mass() 搭一副方块骨架，carve() 照它琢出整座山的石面（刀法同 kit/stone.py 的单块石头）：先揉圆，剜大小两号涡窝，穿孔，再把人走的蹬道、平台、谷、洞照原样让出来。
石头里面填实块和屏障，撞得到、踩得住、镜头钻不进去；不让人上去的石肩也挡住。山尖另立四座琢好的峰石。
改了 mass()、峰、孔，或者改了刀法，要重算：uv run python -m sites.tai_hu
"""

import json
import math

import numpy as np

from config import site_plan as P
from core import noise
from core.rand import pick
from core.rand import rng as rand
from core.world import SOFT, Frame
from kit import bloom as B
from kit import carving as V
from kit import furniture as U
from kit import rock, stone
from kit import things as H

X, Z = P.BY_KEY["tai_hu"].rect[:2]                                        # 局部坐标的原点：占地的西北角
Y = P.BY_KEY["tai_hu"].stand
SKIN = stone.DATA.with_name("tai_hu.json")
PEAKS = (                                                                  # 局部 x、z，脚高，峰名，朝向（或从朝南往西转多少度），左右翻，大小
    (9, 4, 5, "朵云", 25, False, 1.14),                                    # 主峰：居中偏后，略转向芍药阑
    (13, 10, 5, "郭诩", -50, True, .95),                                   # 次峰：东南，挡住石后的梅树；斜着放，从坟前、水边看都有宽窄
    (1, 4, 3, "小峰", "south", False, .95),                                # 配峰：西面蹬道旁
    (1, 10, 0, "郭诩", "south", False, .92),                               # 左侧一峰：背后藏着画匣
)
KNOLLS = ((9.4, 4.4, 4.3, 2.9, 1.7, 1.5), (13.3, 4.4, 10.3, 2.1, 1.5, 1.8))      # 峰脚下的隆起，峰从山里长出来，不是搁上去的（中心与半径，局部）
# 东缘三段副峰，把大梅树挡在石后：亭、阑、石前都望不见，绕过石脚才「忽然」。中心 x、y、z，半径 x、y、z（局部）
EAST = ((13.4, 0, 2.2, 2.1, 8.9, 2.4), (13.0, 2.6, 5.0, 2.1, 4.9, 2.3), (13.6, 0, 7.9, 1.5, 4.2, 1.3), (13.3, 0, 10.6, 2.1, 5.4, 2.1), (14.6, 0, 4.4, .9, 1.7, 1.0))
EAVE = (15.0, 4.45, 10.9, 2.5, 1.7, 1.75)                                  # 东南角挑出的悬石：从南面、东面走来，梅冠压在它后头。底下三格净高，走得过人
LEG = (((17.62, .55, 11.05), (.70, 1.15, .84), (10, 0, -14)), ((17.30, 2.45, 10.80), (.62, 1.25, .74), (-8, 0, 18)), ((17.6, -.2, 11.0), (1.0, .55, .95), (0, 20, 0)),
       ((17.0, 3.4, 10.7), (.9, .7, .9), (0, 0, 20)), ((16.95, .9, 11.5), (.36, .7, .40), (0, 0, 20)))      # 悬石外头一条石腿，落在潭边，腰里一扭：悬石成了一座石门，穿过去才「忽然」见梅
AZALEA = ((16, 9, 3), (17, 9, 2), (18, 10, 2), (19, 10, 2), (20, 10, 2))   # 石脚与深潭之间的一丛杜鹃：局部 x、z，几格高
MOUTH = [(14, y, z) for z in (6, 7) for y in range(3)] + [(13, y, z) for z in (6, 7) for y in range(3)]      # 东口：出洞便到梅下
STAIR = [(3, k, k + 1) for k in range(5)]                                  # 蹬道：五级，从北脚直上平台（楼梯那格）
TERRACE = [(x, z) for z in (7, 8) for x in range(3, 12)] + [(x, 6) for x in (3, 4, 5)]                                   # 山顶平台，脚高 5
# 山脊上的石头尖：平顶叫它们打破，远看才有起伏。局部 (中心, 半径, 转)
CREST = (((13.0, 8.0, 1.7), (1.35, 1.75, .85), (24, 0, 10)), ((12.1, 7.3, 3.3), (.9, 1.1, .8), (0, 0, -12)), ((14.1, 6.4, 5.2), (.8, 1.5, 1.1), (0, 0, 10)), ((6.6, 5.2, 4.3),
    (1.25, 1.15, .6), (10, 0, -12)),
         ((4.3, 5.3, 9.9), (1.3, 1.25, .62), (-12, 0, 14)), ((1.6, 3.6, 7.4), (1.1, 1.2, 1.2), (0, 0, 14)), ((8.0, 4.9, 9.9), (1.2, .85, .55), (0, 0, -8)), ((11.2, 5.2, 10.2),
         (1.0, 1.35, .7), (0, 0, 16)),
         ((1.0, 1.7, 2.7), (.9, 1.35, 1.0), (0, 0, 16)),
         # 末三个是洞口檐下垂着的石头
         ((6.9, 3.75, 9.15), (.75, .62, .42), (0, 0, 20)), ((9.9, 3.6, 9.2), (.95, .75, .5), (0, 0, -14)), ((8.4, 3.35, 8.6), (.4, .6, .4), (0, 0, 8)))
# 透：看得穿的孔 (起, 讫, 半径)。都开在天光里的石脊和谷口的石柱上；朝坟、朝梅的一面不开
HOLES = (((6.75, 5.45, 2.8), (6.5, 5.35, 5.6), .22), ((4.55, 5.55, 8.6), (4.3, 5.45, 11.2), .25), ((13.35, 8.35, .2), (12.9, 8.2, 3.0), .27), ((11.1, 5.7, 9.0), (11.3, 5.6, 11.4), .20),
         ((-.6, 2.35, 2.9), (1.8, 2.5, 2.3), .24), ((9.6, 1.95, 7.4), (9.4, 1.8, 9.8), .42))
# 这几格一定要实心：别处望过来，梅冠、坟正好从这里漏
PLUG = ((9, 4, 9), (12, 5, 9), (13, 4, 0), (12, 5, 6), *((x, y, 10) for x in (15, 16, 17) for y in (3, 4)), (16, 5, 10), (17, 5, 10), (18, 3, 10), (16, 3, 11), (16, 4, 11),
        (13, 6, 3), (13, 6, 4), (13, 6, 5), (13, 3, 7), (13, 3, 8), (14, 1, 10), (14, 0, 10), (13, 1, 8), (12, 0, 8))      # 末四格堵的是坟：从石前的草地上，视线贴着石脚漏过去
# 刀法：西、南、顶上剜几个窝、多大；整座山两遍大小涡窝、一道竖棱，起伏；石腿自己的涡窝与起伏
PITS = 58, .26, .70
SKIN_CUTS = [V.dent((2.1, 1.75, 1.9), .50, 9), V.dent((1.05, .9, 1.0), .19, 9), V.dent((.74, 2.3, .74), .11, 4)], ((2.6, .16),)
LEG_CUTS = [V.dent((.85, .75, .8), .20, 6)], ((1.3, .08),)
ZITAN, SATIN = "nether_bricks", "smooth_sandstone"                         # 紫檀、黄绫
SOIL = (*B.EARTH, ("brown_terracotta", 4))


def mass():
    """山体的方块骨架 {(x, y, z): 形状}，局部坐标：x 向东、z 向南，y=0 是站立层"""
    q = rock.parse(json.loads((rock.DATA / "shan.json").read_text(encoding="utf-8"))["layers"])
    for c in list(q):
        x, y, z = c
        if y >= 6 or (y >= 3 and x <= 2 and 3 <= z <= 6 and y > 3) or (y >= 5 and x >= 11 and z >= 8) or (y >= 5 and 7 <= x <= 11 and z <= 5) or (x <= 3 and z >= 9):
            del q[c]                                                       # 原来的方山尖、西南小峰拆掉，换琢好的峰石
    n = (36, 22, 28)
    a, b, c = np.meshgrid(*((np.arange(k) + .5) / 2 for k in n), indexing="ij")
    wob, m = noise.grid(rand("东缘副峰", 19), n, 4., -1, (11, 8, 9)) * .5, np.zeros(n, bool)
    for cx, cy, cz, rx, ry, rz in EAST + KNOLLS:
        m |= ((a - cx) / rx) ** 2 + ((b - cy) / ry) ** 2 + ((c - cz) / rz) ** 2 < 1 + wob
    m[30:] = False                                                         # 再往东就是梅树的根
    cx, cy, cz, rx, ry, rz = EAVE
    m |= (abs((a - cx) / rx) ** 3 + abs((b - cy) / ry) ** 3 + abs((c - cz) / rz) ** 3 < 1) & (b >= 3)
    for p, t in sorted(rock.quantize(m).items(), key=lambda v: v[0][1]):
        if p not in q and p not in MOUTH and (p[1] == 0 or (p[0], p[1] - 1, p[2]) in q or (p[0], p[1] - 1, p[2]) in MOUTH or p[0] >= 13 and p[1] >= 3 and p[2] >= 8):
            q[p] = t
    return {k: t for k, t in q.items() if k not in MOUTH}


def mark(q):
    return stone.mark(sorted(q.items()), CREST, LEG, HOLES, PLUG, STAIR, TERRACE, PITS, SKIN_CUTS, LEG_CUTS)


def build(g):
    w, d = g.w, load()
    with w.part(g.site.name, polite=True):                                # 碰到墙帽就让开
        for s, cells in d["cells"].items():
            for x, y, z in cells:
                w.set(X + x, Y + y, Z + z, s)
        for x, z, y, kind, face, mirror, scale in PEAKS:
            stone.peak(w, X + x, Y + y, Z + z, kind, face, mirror, scale, sink=.35 if y else .1, seed=x)
    stone.coat(w, d, np.array((X, Y, Z), float), seed=3, moss=.28, low=Y)
    w.keep_clear(X + 9, Y, Z + 6, X + 14, Y + 2, Z + 7)
    for x in range(X, X + 15):                                            # 谷里、洞里踩的是石
        for z in range(Z, Z + 12):
            if w.is_air(x, Y, z) and (5 <= x - X <= 14 and z - Z >= 0) and w.name(x, Y - 1, z) in ("grass_block", "moss_block", "dirt"):
                w.soil(x, Y - 1, z, ("andesite", "stone", "tuff", "mossy_cobblestone")[(x * 5 + z * 3) % 4])
    pit = Frame(w, X + 2, Y - 1, Z + 8, "south")
    H.bare(w, *pit.pt(.62, 1, .72), 1.10, .86, rand("刨开的地"))
    pit.keep_clear(0, 1, 0, 1, 1, 2)                                      # 新土上不长草，低头才看得见匣子
    casket(pit)
    H.stone_table(Frame(w, X + 10, Y - 1, Z + 5, "south"), 0, 0, stools=3)
    w.set(X + 10, Y + 2, Z + 5, "light[level=7]")
    w.set(X + 6, Y + 1, Z + 3, "light[level=6]")


def plant(g):
    """石脚下一丛杜鹃：从南面、水边走来，坟碑叫它挡着，转过石脚才见（借名：「遍青山啼紅了杜鵑」，驚夢）"""
    w, name = g.w, f"{g.site.name}·杜鹃"

    def job():                                                             # 等岸石换好了再种
        with w.part(name, SOFT):
            rock.shrub(w, [(X + x, Y + k, Z + z) for x, z, h in AZALEA for k in range(h)], (("flowering_azalea_leaves", .55), ("azalea_leaves", .45)), 7)
    w.later.append(job)


def load():
    d = json.loads(SKIN.read_text(encoding="utf-8"))
    return dict(d, **{k: np.array(d[k], float) for k in ("fine", "plain", "under")})


def casket(fr):
    """「盛著紫檀匣兒，藏在太湖石底」（鬧殤）；「就裏一箇小匣兒」「作石倒介」「開匣看畫介」（拾畫）。

    小峰的东脚根翻倒了一块石头，底下的土是新的，坑里露着一只装画的小长匣：匣盖斜靠在石上，匣里衬着黄绫，画已经请到庵里挂着，
    只剩两头搁画轴的托子和一根解下来的绦带。走近小峰、低头才看见
    """
    r = rand("画匣")
    s, L, D, tall = U.Spot(fr, .40, 1.0, .50, 13, 0, -3, anchor=(.5, 1.7, .9)), .78, .215, .150
    s.box(ZITAN, (0, .012, 0), (L - .004, .024, D - .004))
    s.rim(ZITAN, (0, tall / 2, 0), L, D, .020, tall)
    s.box(SATIN, (0, .029, 0), (L - .040, .010, D - .040))
    s.rim(SATIN, (0, .082, 0), L - .038, D - .038, .005, .110)
    for a in (-1, 1):                                                       # 搁画轴的托子
        s.box(SATIN, (a * .285, .050, 0), (.040, .036, D - .050))
        for q in (-1, 1):                                                   # 铜包角
            s.box(U.BRASS, (a * (L / 2 - .021), .020, q * (D / 2 - .021)), (.046, .042, .046))
            s.box(U.BRASS, (a * (L / 2 - .016), tall - .010, q * (D / 2 - .016)), (.035, .026, .035))
    s.box(U.BRASS, (0, tall - .030, D / 2), (.060, .052, .008))
    s.box("polished_blackstone", (0, tall - .034, D / 2 + .004), (.018, .018, .006))
    c = s.on(.02, .012, -D / 2 - .155, pitch=-68)                            # 匣盖：里子朝外，斜靠在石上
    c.box(ZITAN, (0, -.012, .115), (L + .008, .024, D + .008))
    c.rim(ZITAN, (0, .016, .115), L + .012, D + .012, .020, .036)
    c.box(SATIN, (0, .004, .115), (L - .034, .010, D - .034))
    s.bend("red_terracotta", [(.10, .040, .02), (.13, .120, .070), (.14, .158, .108), (.15, .100, .124), (.17, .012, .140), (.26, .006, .200), (.33, .008, .175), (.42, .006, .230)],
           .017, .015, flat=.35, ext=.10)
    for i in range(84):                                                     # 刨出来的土堆在坑前，当中高、边上散，几粒滚进草里
        t, k = r.uniform(0, 6.28), math.sqrt(r.random()) * (1 if i < 70 else 1.9)
        d = r.uniform(.045, .095) * max(.36, 1.12 - .62 * k)
        s.box(pick(r, SOIL), (-.10 + .42 * k * math.cos(t), max(.010, .110 * (1 - k * k)) + d * .1, .275 + .155 * k * math.sin(t)), (d * 1.3, d * .8, d), *r.uniform(-38, 38, 3))
    for u, v, wide, q in ((-.52, .12, .19, 30), (.40, .33, .15, -24)):          # 掀开的草皮，背面朝上
        k = s.on(u, .045, v, q, 16, 9)
        for i in range(3):
            c, size = r.uniform(-.03, .03, 2), wide * r.uniform(.62, 1.0, 2)
            k.box("moss_block", (c[0], -.014, c[1]), (size[0] * 1.07, .022 + .001 * i, size[1] * 1.07), 34 * i)
            k.box("soul_soil", (c[0], .012, c[1]), (size[0], .034 + .001 * i, size[1]), 34 * i)
    f = s.on(.72, .20, -.02, -28, 10, -98)                                   # 「作石倒介」：压在上头的石头往外翻了个身，坐在土里的一面朝着坑，还沾着泥
    stone.clad(f.w, stone.library()["子"]["plain"], f.o, f.M * .52,
               lambda C, deep: np.where((f.o - C) @ f.M[:, 1] > .05, "soul_soil", np.where(deep > .48, "tuff", np.where(deep > .04, "stone", "andesite"))), seed=4)


STOP = (-2, 0, 13, 187, -9)                                 # 导览站在曲水南边：整座峰，谷口黑着
VIEWS = [
    (85, -58.4, 29, 180, -4, 72),                      # 曲水边正面
    (75.5, -58.4, 18, 235, -8, 80),                    # 阑石之间，倚石处
    (85.4, -58.4, 18.4, 186, -10, 78),                 # 入谷
    (95.5, -58.4, 14.8, 90, 0, 80),                    # 穿洞东口回望
]


# ─────────────────────────── 琢 ───────────────────────────
LO, HI, CELL = np.array((-2.6, -.9, -2.6)), np.array((18.4, 11.4, 15.0)), .1


def _solids(q):
    """骨架按四分之一格展开：(占不占, 下角)"""
    lo = np.array((-4, -3, -4))
    m = np.zeros((26 * 4, 17 * 4, 24 * 4), bool)
    for (x, y, z), t in q.items():
        i, j, k = ((np.array((x, y, z)) - lo) * 4).tolist()
        c = m[i:i + 4, j:j + 4, k:k + 4]
        if t.startswith("st_"):
            _, face, half = t.split("_")
            c[:, :2] |= half == "bottom"
            c[:, 2:] |= half == "top"
            c[{"west": slice(0, 2), "east": slice(2, 4)}.get(face, slice(None)), :, {"north": slice(0, 2), "south": slice(2, 4)}.get(face, slice(None))] = True
        else:
            c[:, {"full": slice(None), "slab_bottom": slice(0, 2), "slab_top": slice(2, 4)}[t]] = True
        if y == 0:
            m[i:i + 4, :j, k:k + 4] = True                                 # 石脚往地里伸，贴地的一圈才不会揉圆了翘起来
    return m, lo


def _blur(m, r):
    n = int(np.ceil(2.6 * r))
    w = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2)
    for k in range(3):
        m = np.apply_along_axis(np.convolve, k, np.pad(m, [(n, n) if i == k else (0, 0) for i in range(3)], mode="edge"), w / w.sum(), "valid")
    return m


def _box(X, a, b):
    """到一个方盒子的距离"""
    d = np.maximum(np.array(a) - X, X - np.array(b))
    return np.linalg.norm(np.maximum(d, 0), axis=-1) + np.minimum(d.max(-1), 0)


def _local(q, cells=None):
    """只放这座山的一小块天地，拿来试走"""
    from core.world import World
    w = World(-9, -3, -9, 24, 16, 22)
    w.box(-9, -3, -9, 24, -1, 22, "stone")
    for (x, y, z), t in q.items():
        w.set(x, y, z, rock._state("andesite", t))
    for s, c in (cells or {}).items():
        for p in c:
            w.set(*p, s)
    w.finish()
    return w


def _walk(w):
    """从山外的平地出发，走得到（可以跳）的脚底 {(x, z, 脚高)}"""
    from checks.walk import Walk
    return {(x, z, h / 16) for x, z, h in Walk(w).explore((-6, 15, 0))[0]}


def carve():
    """琢整座山：石面、石心、不让上去的石肩"""
    q = mass()
    m, lo = _solids(q)
    s = np.clip(_blur(m.astype(float), 1.75), .004, .996)                  # 揉圆，再还原成到石面的距离
    r = rand("湖山", 5)
    lumps = [V.lump(c, k, t, 2.1, .4) for c, k, t in CREST]
    base = V.Rock(lumps, [], [], 5, (-.4375 * np.log(s / (1 - s)) / 1.702 - .07, lo + .125, .25))
    leg = V.Rock([V.lump(c, k, t, 2.1, .3) for c, k, t in LEG], *LEG_CUTS, 7)
    on_top = {(x, z) for x, z in TERRACE} | {(x, z) for x, _, z in STAIR}
    low = {(x, z) for x, z, h in _walk(_local(q)) if h < .7 and min(base(np.array((x + .5, .6, z + .5))), leg(np.array((x + .5, .6, z + .5)))) > -.15}      # 石腿底下不留路
    # 窝：西、南、顶上三四十个，大小不一；朝坟的东面不剜
    P0 = V.stick(base, V.net(base, LO, HI, .8)[0], 6)
    N0, pits = V.normal(base, P0), []
    for i in r.permutation(len(P0)):
        p, n = P0[i], N0[i]
        if .7 < p[1] < 9.5 and p[0] < 12.6 and n[0] < .55 and n[1] > -.45 and not (p[1] > 4.2 and (int(p[0]), int(p[2])) in on_top) and all(np.linalg.norm(p - c) > 1.1 for c, *_ in pits):
            k = r.uniform(*PITS[1:])
            pits.append((p + n * k * .28, (k * r.uniform(.9, 1.35), k, k * r.uniform(.8, 1.1)), (r.uniform(0, 90), 0, r.uniform(-20, 20))))
            if len(pits) >= PITS[0]:
                break
    f = V.Rock(lumps + [V.lump(c, k, t, 2., .14, True) for c, k, t in pits] + [V.rod(a, b, k, cut=True, k=.16) for a, b, k in HOLES],
               *SKIN_CUTS, 5, (base.grid, base.go, base.gs))
    n = np.ceil((HI - LO) / CELL).astype(int) + 1
    P = np.stack(np.meshgrid(*(LO[k] + np.arange(n[k]) * CELL for k in range(3)), indexing="ij"), -1)
    G = np.minimum(np.clip(f(P), -.6, .6), np.clip(leg(P), -.6, .6))
    # 让出人走的地方：谷、洞、东口、山外的平地，都从脚到头顶上一掌；贴墙的一边留一点给石头鼓出来
    air, body = np.zeros(n, float), [(x, z, 0) for x, z in low] + [(x, z, 5) for x, z in TERRACE]
    at = lambda a, b: tuple(slice(max(int(np.ceil((u - o) / CELL - 1e-6)), 0), max(int(np.floor((v - o) / CELL + 1e-6)) + 1, 0)) for u, v, o in zip(a, b, LO))
    for x, z, h in body:
        air[at((x, h - .6, z), (x + 1, h + 2.15, z + 1))] = 1             # 往地下也让半格，洞口才没有门槛
    for x, y, z in STAIR:
        air[at((x, y + .5, z), (x + 1, y + 3.2, z + 1))] = 1
    s = _blur(air, 1.6)
    G = np.maximum(G, (s - .78) * .55)
    # 踏面：蹬道五级、平台，贴着方块的顶
    tread = np.full(tuple(n), .6)
    boxes = [((x - .05, 3.6, z - .05), (x + 1.05, 5.03, z + 1.05)) for x, z in TERRACE]
    for x, y, z in STAIR:
        boxes += [((x - .06, y - 1, z - .05), (x + 1.06, y + .53, z + 1.05)), ((x - .06, y - 1, z + .5), (x + 1.06, y + 1.03, z + 1.05))]
    for a, b in boxes:
        k = at(np.array(a) - .7, np.array(b) + .7)
        tread[k] = np.minimum(tread[k], _box(P[k], a, b))
    G = np.minimum(G, tread)
    for c in PLUG:                                                         # 一定要实心的几格：石头长厚一点，把整格包进去
        k = at(np.array(c) - .7, np.array(c) + 1.7)
        G[k] = np.minimum(G[k], _box(P[k], np.array(c) + .1, np.array(c) + .9) - .2)
    f = V.Rock([], [], [], 0, (V.whole(_blur(G, 1.35)), LO, CELL))
    cells = _heart(f, low)
    show = lambda P, N: ~((P[:, 1] < .05) & (N[:, 1] < -.4))                # 埋在土里、朝下的不铺
    skins = {k: V.cover(f, LO + .25, HI - .25, floor=-.34, keep=show, **how).tolist() for k, how in (("fine", V.FINE), ("plain", V.PLAIN), ("under", V.UNDER))}
    SKIN.write_text(json.dumps(dict(mark=mark(q), cells=cells, **V.body(f, (-2, 0, -2), (18, 11, 15)), **skins), separators=(",", ":")), encoding="utf-8")
    print("山石", {k: len(v) for k, v in cells.items()}, "石面", {k: len(v) for k, v in skins.items()}, SKIN.stat().st_size // 1000, "KB")


def _heart(f, low):
    """石心：整块都在石皮里头的格子放实块，挡得住视线，梅树不会从石缝里漏出来；别的占一多半的放屏障。露一角在外头，就是石头上贴着一块方砖。
    踏面用骨架原来的块；再把不该上去的石肩挡住"""
    out, sub, rim = {}, stone.SUB, np.array(list(np.ndindex(5, 5, 5))) / 4
    keep = {(x, y, z) for x, z in low for y in (0, 1)} | {(x, y, z) for x, z in TERRACE for y in (5, 6)} | {(x, y + k, z) for x, y, z in STAIR for k in (1, 2)}
    for c in np.ndindex(20, 11, 17):
        c = tuple(int(v) for v in np.array(c) - (2, 0, 2))
        if c in keep or c in MOUTH:
            continue
        v = f(np.array(c) + sub) < .02
        a, b = v[sub[:, 1] < .5].mean(), v[sub[:, 1] > .5].mean()
        if c in STAIR:
            out.setdefault("andesite_stairs[facing=south]", []).append(c)
        elif c in PLUG or min(a, b) > .99 and f(np.array(c) + rim).max() < .03:
            out.setdefault("tuff", []).append(c)
        elif b > .5 or a > .6 or c[1] == 4 and (c[0], c[2]) in TERRACE:
            out.setdefault("barrier", []).append(c)
    top = {(x, z) for x, z in TERRACE} | {(x, z) for x, _, z in STAIR}
    for _ in range(12):                                                    # 试走：上得去的地方只留蹬道和平台，别处加两格屏障，再走，直到上不去
        w = _local({}, out)
        more = set()
        for x, z, h in _walk(w):
            if h > .1 and (x, z) not in top and -2 <= x < 18 and -2 <= z < 15:
                more |= {(x, int(np.ceil(h - .5)) + k, z) for k in range(2)}
        more = {c for c in more if c not in keep and w.is_air(*c)}
        if not more:
            break
        out.setdefault("barrier", []).extend(sorted(more))
    else:
        print("还有上得去的石肩", sorted(more)[:8])
    grid, more = np.array([(a, b) for a in (.1, .3, .5, .7, .9) for b in (.1, .3, .5, .7, .9)]), set()
    for x, z, h in _walk(_local({}, out)):                                 # 细石柱、垂石占不满一格，人会钻进去、眼睛伸进石头里：从脚到眼整个挡上
        if (f(np.column_stack([x + grid[:, 0], np.full(25, h + 1.62), z + grid[:, 1]])) < 0).sum() > 1:
            more |= {(x, y, z) for y in range(int(np.ceil(h)), int(h + 1.62) + 1)} - keep
    out["barrier"] += sorted(c for c in more if not any(c in v for v in out.values()) and -2 <= c[0] < 18 and -2 <= c[2] < 15)
    return out


if __name__ == "__main__":
    carve()
