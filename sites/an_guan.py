"""梅花庵观：「割取後園，起座『梅花菴觀』」（《鬧殤》）。

丽娘死后才从后园割出来的一座小庵，石道姑和陈最良守着，三年后香火还在——所以满园荒了，只有这里扫得干净。
殿：1617 年刻本《旁疑》《欢挠》《骇变》把庵房画成歇山，脊端立兽，台口一圈低栏，望柱头作莲蕾，照此。
平面三间，进深与面阔相近，前一间敞作檐廊；台基高两格（《長物志·佛堂》「築基高五尺餘」，折小了用）。
色：寺观不在宋明禁朱之列（《宋史》卷一百五十三），园里的屋宇，朱柱碧栏只有这里（「碧雕闌映帶銀塘」）；枋上施彩另有画廊。
院：「牆直上綉旛飄」「弄風鈴臺殿冬丁」「敲彈翠竹窗櫳下」「明窗新絳紗」——旛、铃、竹、红纱窗都在；另补白梨一株。
东房：「東頭房兒，有箇嶺南柳相公養病」（《魂遊》），占院子东南角，四格宽、三格深；西房只做门脸，在西廊里（landscape/ways.py）。
山门：1617 年刻本《道觋》《骇变》把庵门画成骑在墙上的一间小歇山门楼；旛立在门外（「早已門外豎立招旛」），不在院里。
"""

import math

import numpy as np

from config import site_plan as P
from core import states as S
from core.rand import rng as rand
from core.world import Frame
from kit import afar, stone
from kit import bloom as B
from kit import fine as F
from kit import floor as FL
from kit import furniture as U
from kit import path as K
from kit import plant as G
from kit import roof as R
from kit import shrine as Y
from kit import things as H
from kit import timber as T

WOOD, TILES = T.JADE, R.Tiles(wear=.05)
POSTS = [(a, 4) for a in (-4, -2, 2, 4)] + [(-2, 2), (2, 2)]                # 前檐柱四根，明间门柱两根；其余的砌在墙里
MID = (-1, 0, 1)
DARK = "dark_oak_planks"


def build(g):
    fr = g.frame()
    hall(g, fr)
    altar(fr)
    furnish(fr)
    east_room(g)
    out = court(g.w)
    mountain_gate(out)
    yard(out)


def court(w):
    """院子与山门的局部坐标：原点在山门当中，骑在院墙上；x 朝东，z 朝外，往院里走是负的。y=0 是地面那层"""
    return Frame(w, P.SHAN_MEN, P.GRASS, P.AN_QIANG[0], "south")


# ─────────────────────────── 殿 ───────────────────────────

def hall(g, fr):
    w, r = g.w, rand("庵台", 1)
    T.base(fr, -4, 4, -5, 5, up=2)
    for a in range(-4, 5):                                                  # 台帮：虎皮石，压一圈条石
        for b in range(-5, 6):
            if abs(a) == 4 or abs(b) == 5:
                fr.set(a, -1, b, ("cobblestone", "andesite", "stone")[int(r.choice(3, p=(.5, .32, .18)))])
    H.steps(fr, 0, 6, w=3, h=2, y=0)
    x, y, z = fr.xyz(0, 0, 0)
    K.pave(w, K.rect(x - 3, z - 4, x + 3, z + 4), y, "square")
    fr.box(-3, 0, -3, 3, 0, 4, "light_gray_concrete_powder")                # 前廊方砖正铺；殿里斜铺，四边一圈正铺的边
    FL.tiles(fr, -3, 2, 4, 5, tones=(("stone", .05),))
    FL.tiles(fr, -2.5, -2.5, 3.5, 1.5, diag=True, tones=(("stone", .05),))
    FL.border(fr, -2.5, -2.5, 3.5, 1.5)
    # 三面粉墙，砌在墙里的朱柱只露一条面；后墙明间的两根里外都露
    fr.box(-4, 1, -4, 4, 4, -4, "smooth_quartz")
    for s in (-4, 4):
        fr.box(s, 1, -3, s, 4, 2, "smooth_quartz")
    T.posts(fr, POSTS, 1, 4, WOOD)
    for x, z in ((-3.86, -3.86), (4.86, -3.86), (-3.86, 2.86), (4.86, 2.86)):
        F.box(fr, f"{WOOD.pillar}[axis=y]", (x, 3.35, z), (.34, 4.7, .34), anchor=(x + (.7 if x > 4 else -.7), 3.4, z + (.4 if z > 0 else -.7)))
    for x in (-1.5, 2.5):
        F.box(fr, f"{WOOD.pillar}[axis=y]", (x, 3.21, -3.48), (.34, 4.42, 1.14), anchor=(x, 3.4, -2.5))      # 顶住大梁的底
    for s in (-1, 1):                                                       # 明间柱与长窗之间的抱框
        F.box(fr, DARK, (.5 + s * 2.31, 3.0, 2.12), (.38, 4.0, .12), anchor=(.5 + s * 2.3, 3.4, 3.2))
    # 前檐：次间长窗，明间敞开，上留横披；东西各开一窗
    T.long_window(fr, [(-3, 2), (3, 2)], 1, 4, "south", kind="lozenge")
    T.long_window(fr, [(a, 2) for a in MID], 4, 4, "south", kind="lozenge")
    for s, side in ((4, "east"), (-4, "west")):                             # 殿窗用素纱，绛纱留给东房
        T.long_window(fr, [(s, b) for b in (-2, -1, 0)], 2, 3, side, kind="lozenge", paper="white_wool")
    # 枋
    T.beams(fr, 4, 4, 5)
    T.beam(fr, -3, 2, 3, 2, 5)
    for a in (-2, 2):
        T.beam(fr, a, -3, a, 1, 5)
    R.xieshan(fr, 6, 6, 6, code="S=FSFT", tiles=TILES, corner="shui", ends="zhu", c=3, style="yun").frame((-3, 4, -3, 4.5), cols=(-1.5, 2.5))
    for a, b in ((-3.5, -1.5), (-1.5, 2.5), (2.5, 4.5)):                    # 前檐的彩画年年有人描，比画廊的整齐
        p, q = fr.pt(a, 0, 4.5), fr.pt(b, 0, 4.5)
        F.painted(w, (p[0], p[2]), (q[0], q[2]), fr.y + 5, S.DIRS[fr.side("south")], 1, r, .92, .8)
    T.plaque(fr, "梅花觀", .5, 4.74, 4.62, scale=2.2, style="朱边")
    rails(fr)
    bells(fr, 6, 6, 6)
    for a in (-3, 3):
        H.lamp4(fr, a, 4, 4)
    for x, y, z in ((0, 4, -1), (0, 3, -2), (-3, 3, -2), (3, 3, -2), (0, 4, 1), (-3, 3, 0), (3, 3, 0), (-2, 4, 1), (2, 4, 1)):
        fr.set(x, y, z, "light[level=14]")
    fr.keep_clear(-1, 1, 5, 1, 3, 9)


def rails(fr):
    """台口低栏：碧色三道横木、细棂，望柱头是一枚莲蕾；正中留出踏步"""
    for s in (-1, 1):
        q = .5 + s * 4.34
        rail(fr, (.5 + s * 2.0, 5.84), (q, 5.84), posts=(0, 1), k=4)
        rail(fr, (q, 5.84), (q, 3.0), posts=(), k=2)
        for a, b in ((s * 2, 5), (s * 3, 5), (s * 4, 5), (s * 4, 3)):
            fr.set(a, 1, b, "barrier")


def rail(fr, a, b, y=1.0, high=.86, posts=(0, 1), k=5, bar="warped_planks"):
    """一段碧栏，a、b 是局部连续坐标 (x, z)"""
    w, mid = fr.w, fr.pt((a[0] + b[0]) / 2, y + high + .4, (a[1] + b[1]) / 2)
    p = lambda t, h: fr.pt(a[0] + (b[0] - a[0]) * t, y + h, a[1] + (b[1] - a[1]) * t)
    up = (1, 0, 0) if abs(a[0] - b[0]) < .01 else (0, 0, 1)
    for h, t in ((high, .10), (high - .26, .06), (.12, .08)):
        F.bar(w, p(0, h), p(1, h), t, t + .02, bar, anchor=mid)
    for i in range(1, k):
        F.bar(w, p(i / k, .12), p(i / k, high - .26), .05, .05, bar, up=up, anchor=mid)
    for i in posts:
        F.bar(w, p(i, 0), p(i, high + .1), .16, .16, bar, up=up, anchor=mid)
        F.slab(w, p(i, high + .2), (.17, .2, .17), bar, yaw=45, anchor=mid)


def bells(fr, a, b, y):
    """四角檐下的风铃：「弄風鈴臺殿冬丁」（魂遊）。挂在角梁梢底下：一只钩，铃身往下撇，铃舌垂出口外，底下一片招风的薄叶。a、b、y 是屋顶的半宽、半深、檐口高"""
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z, low = .5 + sx * (a + .35), .5 + sz * (b + .35), y - .43
            s = U.Spot(fr, x, low, z, 24 * sx + 17 * sz, anchor=(x, low - .5, z))
            for st, v, w, h, n in ((U.BRONZE, -.145, .075, .05, 3), (U.BRONZE, -.215, .13, .09, 4), (U.BRONZE, -.300, .165, .08, 4), (U.BRASS, -.355, .20, .03, 4)):
                s.round(st, (0, v, 0), w, h, n)
            s.box("gray_concrete", (0, -.06, 0), (.024, .13, .024))
            s.box("gray_concrete", (0, -.44, 0), (.014, .15, .014))
            s.box(U.BRASS, (0, -.575, 0), (.13, .13, .012))


# ─────────────────────────── 殿内 ───────────────────────────

def altar(fr):
    """正中：下层挂东岳夫人、南斗真妃两幅画像，上层玉天金阙供三清；龛前翘头案，当中香炉，两边烛台、供果、经卷、青词。

    「高處玉天金闕，下面東嶽夫人，南斗真妃」（秘議）「我則見香煙隱隱，燈火熒熒。呀，鋪了些雲霞㡠」「再看這青詞上」（魂遊）
    """
    s = U.Spot(fr, .5, 1, -3.0, anchor=(.5, 3.4, -1.4))
    Y.niche(s, d=.42)
    t = s.on(0, 0, .71)
    U.scroll_table(t, 2.9, .54, 1.0, wood=Y.DARK)
    Y.frontal(t.on(0, .955, .285), 1.95, .86)
    top = t.on(0, 1.0, 0)
    Y.ding(top.on(0, 0, .03), .92)
    for a in (-1, 1):
        Y.candlestick(top.on(a * .47, 0, .06))
        Y.plate(top.on(a * .25, 0, -.14))
    Y.sutra(top.on(-.90, 0, .06, 4), w=.115, d=.32)
    Y.green_memorial(top.on(.86, 0, .02, -7))
    Y.petals(top.on(-.05, .002, .02), 2.5, .44, 30, 1, skip=((-1.35, -.15, -.40, .30), (.62, -.30, 1.12, .30), (-.18, -.14, .18, .22)))
    Y.petals(top.on(-.90, .030, .06, 4), .74, .26, 7, 5, size=(.026, .040))                                      # 「你看經臺之上，亂糝梅花」（魂遊）
    for a in (-1, 0, 1):
        U.teacup(top.on(a * .10, 0, .21))
    fr.box(-1, 1, -3, 1, 2, -3, "barrier")
    Y.ever(U.Spot(fr, .5, 6.45, -2.02, anchor=(.5, 4.2, -.9)), 3.42)                                        # 「閃搖搖春殿燈」（魂遊）


def furnish(fr):
    A = lambda x, z: dict(anchor=(x, 3.3, z))
    # 西次间：丽娘的牌位。柳梦梅给引进殿，拜完抬头说「怎生左邊這牌位上寫著「杜小姐神王」」，照他自己的左手；「是沒人題主哩」（秘議）——王字少一点，点主的笔就搁在前头
    Y.drapes(U.Spot(fr, -2.33, 1, -3.0, **A(-2.3, -1.4)), 1.26, 2.86, tie="clay", seed=3)
    e = U.Spot(fr, -2.33, 1, -2.62, **A(-2.3, -1.4))
    U.square_table(e, 1.06, .62, .88, wood=Y.DARK)
    top = e.on(0, .88, 0)
    Y.tablet(top.on(-.10, 0, -.10), "杜小姐神王")
    v = top.on(.37, 0, .04)                                                 # 「殘梅半枝紅蠟裝」：净瓶是一只旧磁胆瓶
    U.vase(v, "white_concrete", .34, "胆")
    Y.plum(v, .34)
    Y.magpie(top.on(-.22, 0, .19, -6), .82)                                 # 「南枝外有鵲鑪香」（魂遊）
    U.brush_rest(top.on(-.42, 0, .15, 80))
    U.inkstone(top.on(-.42, 0, -.06, 6), .09, .13)
    Y.petals(top.on(.05, .002, .05), .92, .46, 9, 3, skip=((-.30, -.30, .10, .30),))
    # 东次间：经藏一架；西窗下一张条案放磬，挨着牌位。「歸天磬響」「細展度人經藏」（魂遊）
    Y.classics(U.Spot(fr, 3.36, 1, -2.74, **A(3.4, -1.4)), w=1.14, h=2.10, seed=2)
    q = U.Spot(fr, -2.68, 1, -.52, 90, **A(-1.9, -.5))
    U.square_table(q, .98, .50, .84, wood=Y.DARK)
    Y.qing(q.on(-.20, .84, 0))
    U.books(q.on(.30, .84, -.04, 8), .20, .28, 3, rand("经案", 1), "yellow_terracotta")
    # 前头两角：左钟右鼓。《長物志》说「鐘磬尤不可並列」，所以磬在西、钟在东；钟在神位的左手，合「左鐘右鼓」
    Y.bell(U.Spot(fr, 3.42, 1, 1.02, -90, **A(2.5, 1.0)), w=.98, h=1.86)
    Y.drum(U.Spot(fr, -2.42, 1, 1.20, 90, **A(-1.6, 1.0)))
    for x, z, h in ((-3, -3, 1), (-2, -3, 1), (3, -3, 2), (2, -3, 2), (-3, -1, 1), (3, 0, 2), (3, 1, 2), (-3, 0, 1), (-3, 1, 2)):
        fr.box(x, 1, z, x, h, z, "barrier")
    # 旛与幢，挂在两道梁下：「香靄繡旛幢」「一弄兒繡旛飄迥」（魂遊）
    for a in (-1, 1):
        x = .5 + a * 2.0
        for i, z in enumerate((-1.75, .55)):
            Y.pennant(U.Spot(fr, x, 5.0, z, -a * 38, anchor=(x - a * .9, 3.8, z)), 1.95, seed=i + a)
        Y.chuang(U.Spot(fr, x, 5.0, -.60, anchor=(x - a * .9, 3.8, -.6)), 1.60, .36)
    # 拜毯一方，蒲团三只
    FL.rug(fr, .5, -.78, 2.30, 1.30, field="red_terracotta", edge="brown_terracotta", line="yellow_terracotta", motif="terracotta")
    for a in (-1, 0, 1):
        Y.pouf(U.Spot(fr, .5 + a * .76, 1.018, -.78, 15 * a, **A(.5, .4)))


# ─────────────────────────── 东房 ───────────────────────────

def east_room(g):
    """东房：柳梦梅养病、丽娘夜里来会的那一间。一面坡的小房，靠着院墙的东南角；朝院子一门一窗，窗糊绛纱，窗外几竿细竹、一段碧栏。

    「明窗新絳紗」「敲彈翠竹窗櫳下」（幽媾）「此處留人戶半斜」「紙帳書生」（冥誓）「俺攜酒一壺，花果二色，在楯欄之上，取來消遣」（懽撓）。
    局部坐标：正面朝院子（西），z=0 贴外墙，z=3 是门窗那道墙，z=4 是檐口；x 往南数，-2 是北墙，1 是门，2 靠院墙
    """
    w = g.w
    with w.part("梅花庵东房", joins=("庵院墙", "外墙")):
        fr = Frame(w, P.GARDEN[2] - 1, P.GRASS, P.AN_QIANG[0] - 3, "west")
        R.lean(fr, -2, 2, 0, 5, 4, code="SFSF=", tiles=TILES)
        wall = "smooth_quartz"
        fr.box(-2, 1, 0, -2, 4, 2, wall)
        fr.box(-2, 1, 3, 2, 3, 3, wall)
        fr.box(1, 1, 3, 1, 3, 3, "air")                                     # 门
        T.long_window(fr, [(-1, 3), (0, 3)], 2, 3, "south", kind="lozenge", paper="red_terracotta")
        fr.box(-1, 0, 0, 2, 0, 2, "light_gray_concrete_powder")
        fr.set(1, 0, 3, "polished_andesite")
        fr.set(1, 0, 4, "polished_andesite")
        FL.tiles(fr, -1, 0, 3, 3, tones=(("stone", .06),))
        lodging(fr)
        front(fr)
        for x, y, z in ((0, 3, 1), (1, 3, 2), (2, 3, 1)):
            fr.set(x, y, z, "light[level=14]")
        fr.keep_clear(1, 1, 1, 1, 2, 5)


def front(fr):
    """朝院子的一面：角柱、门框、半掩的门、澀道、碧栏和竹"""
    out = dict(anchor=(1.0, 2.6, 4.7))
    B = lambda st, c, size, *r: F.box(fr, st, c, size, *r, **out)
    for x in (-1.90, .94, 2.06, 2.92):                                      # 柱与门框
        B(f"{WOOD.pillar}[axis=y]", (x, 2.36, 4.02), (.15, 2.72, .12))
    B("stripped_mangrove_wood[axis=x]", (.5, 3.60, 4.03), (4.96, .22, .12))      # 枋面贴着椽底，不嵌进望砖
    for x in (.94, 2.06):
        B(DARK, (x, 2.42, 3.5), (.11, 2.84, .92))
    B(DARK, (1.5, 3.78, 3.5), (1.1, .16, .92))
    B("stone_bricks", (-.48, 1.34, 4.02), (2.70, .68, .04))                 # 槛墙：青砖
    B("smooth_stone", (-.48, 1.70, 4.03), (2.74, .07, .09))
    B("stone_bricks", (2.50, 1.34, 4.02), (.76, .68, .04))
    B("polished_andesite", (1.5, 1.05, 3.5), (1.0, .10, .30))               # 门槛
    for a, turn in ((-1, 84), (1, 38)):                                     # 两扇朝里开，一扇敞着，一扇半掩：「此處留人戶半斜」（冥誓）
        s = U.Spot(fr, 1.5 + a * .47, 1.10, 3.06, a * (180 - turn) if a > 0 else turn, anchor=(1.5, 2.6, 2.4))
        Y.pane(s.on(.235, 0, 0), .46, 2.56, "lozenge", skirt=.72)
    for i in range(5):                                                      # 「沒揣的澀道邊兒，閃人一跌」（冥誓）：门前一小段锯齿面的坡道
        F.box(fr, ("polished_andesite", "stone")[i % 2], (1.5, 1.012 + .009 * (4 - i), 4.10 + .16 * i), (.98, .024 + .018 * (4 - i), .15), 0, 5, 0, anchor=(1.5, 2.4, 4.7))
    # 楯栏：栏面放得下酒壶果碟
    a, b, z = -1.85, .86, 4.84
    for y, tall, deep in ((.80, .055, .26), (.58, .045, .045), (.14, .06, .05)):
        F.bar(fr.w, fr.pt(a, 1 + y, z), fr.pt(b, 1 + y, z), tall, deep, "warped_planks", anchor=fr.pt(-.5, 2.4, 5.0))
    for i in range(4):
        x = a + (b - a) * i / 3
        F.box(fr, "warped_planks", (x, 1.40, z), (.075, .80, .075), anchor=(x, 2.4, 5.0))
        if i < 3:                                                           # 每档里一个亚字
            c, k = a + (b - a) * (i + .5) / 3, (b - a) / 3
            for q in (-1, 1):
                F.box(fr, "warped_planks", (c + q * k * .20, 1.36, z), (.030, .44, .030), anchor=(c, 2.4, 5.0))
                F.box(fr, "warped_planks", (c + q * k * .35, 1.36, z), (k * .30, .030, .030), anchor=(c, 2.4, 5.0))
    t = U.Spot(fr, -.55, 1.83, z, anchor=(-.5, 2.6, 5.0))            # 「青梅數粒」「美人蕉」（懽撓），连酒壶一起摆在栏上
    Y.jug(t.on(-.34, 0, 0, 30))
    for u in (-.14, -.03):
        U.teacup(t.on(u, 0, .03))
    t.on(.18, 0, 0).round("white_concrete", (0, .012, 0), .20, .020, 4)
    for u, v, k in ((-.035, .040, .02), (.040, .040, .025), (.0, .040, -.040), (.004, .078, .002)):
        t.on(.18, 0, 0).round(("green_terracotta", "moss_block")[k > 0], (u, v, k), .052, .044, 3)
    canna(t.on(.62, 0, 0))
    fr.box(-2, 1, 4, 0, 1, 4, "barrier")
    for x in (-2, -1, 0):
        fr.w.soil(*fr.xyz(x, 0, 4), "moss_block")
    X = lambda x, z: fr.pt(x, 1.0, z)
    Y.bamboo(fr.w, [X(-1.72, 4.42), X(-1.50, 4.60), X(-1.18, 4.46), X(-.96, 4.62)], (2.0, 2.5), (-.34, -.16), seed=2)      # 高不过檐口：斜出去就挡着院门口望白梨、望殿门


def canna(s):
    """「美人蕉」一枝，插在小罐里（懽撓）"""
    U._pot(s, ((0, .012, .07), (.012, .070, .10), (.070, .095, .075)), "gray_terracotta")
    s.bend("green_terracotta", [(0, .08, 0), (.01, .24, 0), (-.01, .40, .01)], .016, .010, up=(0, 0, 1))
    for a, y, k in ((20, .12, .20), (150, .16, .18), (265, .20, .15)):
        q = s.on(0, y, 0, a, 0, 34)
        q.box("green_terracotta", (k * .5, .01, 0), (k, .006, .070))
        q.box("moss_block", (k * .5, .014, 0), (k * .9, .004, .012))
    for i, (u, v, t) in enumerate(((0, .43, 0), (.035, .40, .02), (-.035, .405, -.01), (.01, .47, .0), (-.01, .385, .03))):
        s.on(u, v, t, 70 * i, 40).box(("red_terracotta", "red_concrete")[i % 2], (0, 0, 0), (.060, .010, .042))


def lodging(fr):
    """屋里：梅花纸帐靠南墙，书案在窗下，对着门的墙上高挂春容，底下一只小香几；北墙脚是书箱、包袱、雨伞、药炉"""
    A = dict(anchor=(1.2, 3.2, 1.6))
    for i in range(4):                                                      # 院墙朝屋里的两面重新粉过：粉皮比墙根的毛石脚（鼓出来三厘半）还厚半厘，盖得住
        for j in range(3):
            F.box(fr, "smooth_quartz", (-.5 + i, 1.67 + 1.333 * j, .020), (1.0, 1.333, .040), anchor=(-.5 + i, 1.67 + 1.333 * j, .6))
        if i < 3:
            for j in range(3):
                F.box(fr, "smooth_quartz", (2.980, 1.67 + 1.333 * j, .5 + i), (.040, 1.333, 1.0), anchor=(2.4, 1.67 + 1.333 * j, .5 + i))
    Y.paper_bed(U.Spot(fr, 2.47, 1, 1.05, -90, **A), 1.98, .92, 2.10)
    # 「高掛起一軸小畫」（幽媾）：春容
    Y.hang(U.Spot(fr, .42, 3.92, .042, **A), Y.chunrong(), .60, 1.86, .84)
    U.incense_stand(U.Spot(fr, .42, 1, .26, **A), .38, .80)
    U.censer(U.Spot(fr, .42, 1.80, .26, 0, **A))
    # 书案在窗下：「讀書窗」（幽媾）「剔燈花這喒望郎爺」（冥誓）
    d = U.Spot(fr, -.06, 1, 2.66, 180, **A)
    U.painting_table(d, 1.62, .60, .81, wood=U.WARM)
    top = d.on(0, .81, 0)
    U.candle(top.on(-.62, 0, .12))
    Y.flame(top, -.605, .318, .12, 1.4)
    U.inkstone(top.on(.24, 0, .02))
    U.brush_rest(top.on(.40, 0, .04, 10))
    U.papers(top.on(-.08, 0, .06, 3), .40, .27)
    U.open_book(top.on(-.40, 0, -.10, -8), .34, .22)
    U.brush_pot(top.on(.62, 0, .14))
    U.books(top.on(.60, 0, -.12, 5), .20, .27, 4, rand("东房书", 1), "blue_terracotta")
    U.teapot(top.on(.40, 0, -.18, 30))                                      # 「老姑姑送茶來」（幽媾）
    U.teacup(top.on(.24, 0, -.19))
    U.stool(U.Spot(fr, .02, 1, 1.86, 8, **A))
    # 北墙脚
    Y.trunk(U.Spot(fr, -.76, 1, .98, 90, **A))
    Y.bundle(U.Spot(fr, -.77, 1.42, .95, 70, **A))
    Y.umbrella(U.Spot(fr, -.80, 1, .30, 90, **A))
    Y.stove(U.Spot(fr, -.66, 1, 1.72, 60, **A))
    for x, z in ((2, 0), (2, 1), (-1, 2), (0, 2), (-1, 0), (-1, 1), (0, 0)):
        fr.set(x, 1, z, "barrier")


# ─────────────────────────── 山门 ───────────────────────────

def mountain_gate(fr):
    """山门：骑墙一间小歇山门楼，朱柱；门额「梅花菴觀」是原文的写法（鬧殤）。门外立招旛、贴榜（魂遊）"""
    w = fr.w
    with w.part("梅花庵山门", joins=("庵院墙", "梅花庵东房")):                   # 里头东边那根柱子贴着东房的檐角
        for a in range(-2, 3):                                              # 门楼罩着的一段墙不要瓦帽，墙身接到梁下
            x, _, z = fr.xyz(a, 0, 0)
            del w.caps[x, z, False]
        fr.box(-2, 6, 0, 2, 6, 0, "smooth_quartz")
        T.posts(fr, [(a, b) for a in (-2, 2) for b in (-1, 1)], 1, 5, WOOD, d=.36)
        for b in (-1, 1):
            T.beam(fr, -2, b, 2, b, 6)
            for a in (-2, 2):
                w.soil(*fr.xyz(a, 0, b), "polished_andesite")
        R.xieshan(fr, 3, 2, 7, code="SF=", tiles=TILES, corner="shui", ends="zhu", c=1)
        bells(fr, 3, 2, 7)
        r = rand("山门彩画", 1)
        for z, side in ((1.5, "south"), (-.5, "north")):                    # 画在前后两根枋上，z 是枋的中线
            a, b = fr.pt(-1.5, 0, z), fr.pt(2.5, 0, z)
            F.painted(w, (a[0], a[2]), (b[0], b[2]), fr.y + 6, S.DIRS[side], 1, r, .92, .8)
        T.plaque(fr, "梅花菴觀", .5, 4.50, 1.03, scale=2.1, style="朱边", lean=6)
        for x in (-1.07, 2.07):
            H.lamp4(fr, x - .5, 4.96, 1, glow=False)
        for x in (-2, 2):
            fr.set(x, 5, 2, "light[level=12]")
        leaves(fr)
        Y.notice(U.Spot(fr, -2.72, 2.12, 1.0, anchor=(-2.7, 2.8, 1.8)))
        # 招旛：竖在门外东南，让开檐角，从篱门、西廊口一路走过来都看得见整面旛，高出墙帽四格
        fr.set(5, 1, 4, "barrier")
        Y.flag(U.Spot(fr, 5.5, 1, 4.5, -68, anchor=(4.4, 6.0, 5.2)), h=9.4, w=.78)


def leaves(fr):
    """两扇朱漆门，朝里敞着：门钉、铺首、寿山福海的铁叶一道；门轴贴着门框，上头插在连楹里"""
    F.box(fr, "red_terracotta", (.5, 3.83, -.10), (2.96, .12, .14), anchor=(.5, 3.4, -1.0))
    for a in (-1, 1):
        F.box(fr, "red_terracotta", (.5 + a * 1.36, 2.39, -.055), (.074, 2.78, .074), anchor=(.5, 2.6, -1.0))
        s = U.Spot(fr, .5 + a * 1.36, 1.04, -.075, -90 if a < 0 else 90, anchor=(.5, 2.6, -1.0))
        k = s.on(a * .60, 0, 0)                                             # 门扇从墙边往院里伸
        k.box("red_terracotta", (0, 1.36, 0), (1.18, 2.70, .070))
        for y in (.10, 2.62):
            k.box("gray_concrete", (0, y, 0), (1.19, .080, .078))
        for i in range(4):
            for j in range(4):
                k.box("yellow_terracotta", (-.42 + .28 * i, .56 + .52 * j, -.040), (.052, .052, .022), roll=45)
        q = k.on(a * .40, 1.30, -.038, pitch=-90)
        q.round("yellow_terracotta", (0, 0, 0), .15, .022, 4)
        q.round("gray_terracotta", (0, .016, .02), .11, .018, 4)


# ─────────────────────────── 院 ───────────────────────────

# 局部坐标见 court：院里的 z 都是负的，-1 是南墙根，-14 是殿前头一行，-27 是北墙根；x 从 -6 到 6
HERBS = P.rect(-3, -4, -2, -2)                                               # 药圃：三畦
BURNER = (0, -4)
PEAR = (4, -8)


def yard(fr):
    """院子是全园最整洁的一处：墙脚重砌过青砖，粉墙重粉过，石子地扫得干净。墙外荒了三年，墙里有人住"""
    w = fr.w
    soil = lambda a, b, s: w.soil(*fr.xyz(a, 0, b), s)
    for a, b in P.rect(-3, -14, 6, -1):                                      # 「以石子砌地」；只换地皮，石径随后铺在上面
        if (a, b) in HERBS or not fr.is_air(a, 1, b):
            continue
        d = max(abs(a - PEAR[0]), abs(b - PEAR[1]))
        soil(a, b, "moss_block" if d < 2 else "polished_andesite" if abs(a) == 2 or b == -14 or d < 3 else "andesite" if (a + b) % 2 else "gravel")
    for a, b in P.rect(-6, -27, -5, -16) + P.rect(5, -27, 6, -16):           # 殿两旁的窄条：东边是竹，西边是廊子尽头的竹石，底下一片净苔
        soil(a, b, "moss_block")
    for a in range(-6, 7):
        soil(a, -15, "polished_andesite")
    w.later.append(lambda: swept(fr))
    clean_walls(w)
    censer(fr, *BURNER)
    pond(fr)
    herbs(fr)
    # 「今日晴和，晒衾單兀自有殘雲涴」（拾畫）
    A = lambda x, z: dict(anchor=(x, 2.8, z))
    Y.laundry(U.Spot(fr, 4.55, 1, -12.7, -6, **A(4.5, -11.7)), w=2.10)
    for a in (3, 5):
        fr.set(a, 1, -13, "barrier")
    Y.jar(U.Spot(fr, -2.48, 1, -14.48, 20, **A(-2.5, -13.5)))                # 「日逐添香換水」（秘議）
    fr.box(-3, 1, -15, -3, 2, -15, "barrier")                              # 两格高：站到缸沿上，头顶就擦着廊檐枋
    Y.broom(U.Spot(fr, -3.38, 1, -14.74, 0, **A(-3.4, -13.6)))               # 靠在殿台下


def swept(fr):
    """全园花木都种完以后再扫一遍：墙里头的野草野花拔掉，石径缝里的青苔、裂砖换过"""
    w, wild = fr.w, {"short_grass", "fern", "tall_grass", "large_fern", "azure_bluet", "poppy", "allium", "pink_tulip", "oxeye_daisy", "cornflower", "dandelion"}
    with w.part("梅花庵观"):
        for a, b in P.rect(-6, -27, 6, -1):
            for y in (2, 1):
                if w.name(*fr.xyz(a, y, b)) in wild:
                    fr.set(a, y, b, "air")
    for a, b in P.rect(-1, -14, 1, -1):
        c = fr.xyz(a, 0, b)
        if "moss" in w.name(*c) or "cracked" in w.name(*c):
            w.repaint(*c, "stone_bricks")


def clean_walls(w):
    """院墙朝里的几面：粉壁重粉，墙脚砌一道青砖勒脚，压一条石线"""
    gy, north, south = P.GRASS, P.GARDEN[1] + 1, P.AN_QIANG[0]
    deep = south - north                                                     # 院子南北多深
    for fr, x0, x1, tall in ((Frame(w, P.HUA_QIANG[0], gy, south - 1, "east"), 0, deep, 5.0),        # 画墙的背面
                             (Frame(w, P.GARDEN[2], gy, north, "west"), 0, deep - 5, 5.5),            # 东墙，从北头到东房
                             (Frame(w, P.SHAN_MEN + 3, gy, south, "north"), 5, 8, 5.5)):              # 南墙，山门与西廊口之间
        for x in range(x0, x1):                                              # 局部 z=0 是墙，墙面在 z=1；x 顺着墙走
            a = (x + .5, 2.2, 1.6)
            F.box(fr, "stone_bricks", (x + .5, 1.44, 1.020), (1.0, .88, .024), anchor=a)
            F.box(fr, "smooth_stone", (x + .5, 1.90, 1.030), (1.0, .060, .060), anchor=a)
        for x in range(x0, x1, 2):
            n = min(2, x1 - x)
            for j in range(3):
                h = (tall - .93) / 3
                c = 1.93 + h * (j + .5)
                F.box(fr, "smooth_quartz", (x + n / 2, c, 1.018), (n, h, .012), anchor=(x + n / 2, min(c, 3.2) if fr.facing == "north" else c, 1.6))


def pond(fr):
    """「碧雕闌映帶銀塘」：院里一口小池，三面碧栏，朝廊子的一面敞着；水面几片浮叶（「池畔藕花深處」，秘議）"""
    fr.box(-3, -2, -11, -2, -2, -7, "stone_bricks")
    fr.box(-3, -1, -11, -2, 0, -7, "water")
    for x, z in P.rect(-3, -12, -1, -12) + P.rect(-1, -11, -1, -7) + P.rect(-3, -6, -1, -6):
        fr.set(x, 0, z, "polished_andesite")
        fr.set(x, 1, z, "barrier")
    for a, b in (((-2.5, -11.5), (-.5, -11.5)), ((-.5, -11.5), (-.5, -5.5)), ((-.5, -5.5), (-2.5, -5.5))):
        rail(fr, a, b, posts=(0, 1), k=4 if a[1] == b[1] else 11)
    r = rand("庵池浮叶", 1)
    for i, (x, z, d) in enumerate(((-1.65, -7.10, .44), (-1.38, -7.58, .30), (-2.05, -6.65, .34), (-1.45, -9.90, .36), (-1.80, -10.38, .26))):
        s = U.Spot(fr, x, .895 + .004 * (i % 2), z, r.uniform(0, 360), anchor=(x, 1.6, z))
        s.round("green_terracotta", (0, 0, 0), d, .012, 4)
        s.round("weathered_copper", (0, .007, 0), d * .90, .006, 4)
        for q in range(4):                                                  # 叶脉与缺口
            s.on(0, .012, 0, 45 * q + 12).box("pale_moss_block", (0, 0, 0), (d * .78, .003, .010))
        s.box("green_terracotta", (d * .36, .012, 0), (d * .26, .004, .050))
    b = U.Spot(fr, -1.78, .88, -7.50, anchor=(-1.8, 1.8, -7.5))      # 一枝才出水的花苞
    b.bar("green_terracotta", (0, 0, 0), (.02, .34, 0), .018, up=(1, 0, 0))
    b.round("cherry_planks", (.022, .385, 0), .070, .075, 3)
    b.round("pink_terracotta", (.024, .440, 0), .042, .055, 3)


def herbs(fr):
    """药圃三畦，一畦一样，石条镶边：「喜得陳友知醫，調理痊可」（拾畫）。种的什么原文没有说，补的是麦冬、薄荷、地黄。草药只到脚踝，不设屏障"""
    r, y = rand("药圃", 2), 1.0
    for x, z in HERBS:
        fr.w.soil(*fr.xyz(x, 0, z), "packed_mud")
        fr.keep_clear(x, 1, z, x, 2, z)
    A = dict(anchor=(-2, 2.2, -2.5))
    for z in (-3.95, -1.05):
        F.box(fr, "polished_andesite", (-2, 1.05, z), (2.0, .13, .10), **A)
    for x in (-2.95, -1.05):
        F.box(fr, "polished_andesite", (x, 1.05, -2.5), (.10, .128, 2.80), **A)
    for j, z in enumerate((-3.48, -2.50, -1.52)):
        F.box(fr, "brown_concrete_powder", (-2, 1.035, z), (1.74, .10, .66), **A)
        F.box(fr, "brown_concrete_powder", (-2, 1.085, z), (1.64, .07, .44), **A)
        F.box(fr, "stripped_bamboo_block[axis=x]", (-1.16, 1.22, z), (.030, .34, .010), 0, 0, 0, **A)               # 插一片竹签
        for i in range(12):
            s = U.Spot(fr, -2.70 + .135 * i + r.normal(0, .015), y + .115, z + (.10 if i % 2 else -.10) + r.normal(0, .02), r.uniform(0, 360), anchor=(-2, 2.0, z))
            if j == 0:                                                      # 麦冬：一丛细长叶
                for q in range(8):
                    g, k = 45 * q + r.uniform(-12, 12), r.uniform(.9, 1.3)
                    e, st = s.on(0, 0, 0, g), ("green_terracotta", "moss_block")[q % 2]
                    e.bar(st, (0, 0, 0), (.050 * k, .15 * k, 0), .018, .006, up=(0, 0, 1))
                    e.bar(st, (.050 * k, .15 * k, 0), (.145 * k, .150 * k, 0), .015, .006, up=(0, 0, 1))
            elif j == 1:                                                    # 薄荷：直茎，叶子一对一对
                for q in range(2):
                    u, t, h = r.normal(0, .035), r.normal(0, .035), r.uniform(.26, .40)
                    s.bar("green_terracotta", (u, 0, t), (u * 1.4, h, t * 1.4), .014, up=(1, 0, 0))
                    for m in range(4):
                        e = s.on(u * 1.2, h * (.30 + .23 * m), t * 1.2, 90 * m + 20 * q)
                        for d in (-1, 1):
                            e.box(("moss_block", "azalea_leaves[persistent=true]")[(q + m) % 2], (d * .046, 0, 0), (.082 - .010 * m, .008, .052), roll=d * 16)
            elif i % 2 == 0:                                                # 地黄：贴地一圈阔叶，当中抽一枝紫花
                for q in range(6):
                    e = s.on(0, .010, 0, 60 * q + 10)
                    e.box(("green_terracotta", "moss_block")[q % 2], (.080, .016, 0), (.140, .008, .078), roll=12)
                s.bar("green_terracotta", (0, 0, 0), (0, .24, 0), .014, up=(1, 0, 0))
                for q in range(5):
                    s.on(0, .13 + .028 * q, 0, 95 * q, 35).box("magenta_terracotta", (0, 0, .028), (.030, .030, .060))


def censer(fr, x, z):
    """铁香炉，立在石座上，正对殿门：「南枝外有鵲鑪香」「香靄繡旛幢」（魂遊）。

    石座上是一只铸铁大炉：十二片斜板围一圈，一圈一圈接上去，腹鼓、颈收、口沿外撇；腹上一圈回纹，左右立耳是闭着的环，三足。灰积得拱出炉口，插着几根烧剩的香
    """
    A = dict(anchor=(x + .5, 3.2, z + .5))
    s = U.Spot(fr, x + .5, 1, z + .5, 0, **A)
    s.box("smooth_stone", (0, .05, 0), (.96, .10, .96))
    s.round("polished_andesite", (0, .14, 0), .84, .09, 4, 22.5)
    s.round("smooth_stone", (0, .23, 0), .60, .10, 4, 22.5)
    for i in range(8):                                                      # 一圈覆莲瓣
        s.on(0, .235, 0, 45 * i).box("calcite", (0, 0, .315), (.19, .060, .045), pitch=-24)
    s.round("polished_andesite", (0, .43, 0), .50, .30, 4, 22.5)
    s.round("smooth_stone", (0, .62, 0), .78, .09, 4, 22.5)
    p, iron, worn, n = s.on(0, .665, 0), "polished_blackstone", "gray_concrete_powder", 12
    wall = (.150, .105), (.250, .165), (.312, .255), (.318, .335), (.262, .440), (.214, .515), (.222, .560), (.285, .615)                      # 炉壁的侧影：(半径, 高)
    for k in range(n):
        e = p.on(0, 0, 0, 360 / n * k)
        for (r0, h0), (r1, h1) in zip(wall, wall[1:]):
            e.bar(iron, (0, h0, r0 - .012), (0, h1, r1 - .012), .024, 2 * max(r0, r1) * math.tan(math.pi / n), ext=.004, up=(0, 0, 1))
        e.box(iron, (0, .624, .288), (.166, .030, .050))
        for a0, b0, a1, b1 in ((0, 0, 0, 1), (0, 1, 1, 1), (1, 1, 1, .22), (1, .22, .40, .22), (.40, .22, .40, .62), (-.12, 0, .06, 0)):        # 一面一个回纹
            c, d = ((a - .5) * .118 for a in (a0, a1)), (.262 + b * .066 for b in (b0, b1))
            (u0, u1), (v0, v1) = c, d
            e.bar(worn, (u0, v0, .316), (u1, v1, .316), .012, .014, ext=.006, up=(0, 0, 1))
    for k in range(3):
        e = p.on(0, 0, 0, 120 * k)
        e.bend(iron, [(0, .215, .235), (0, .135, .290), (0, .060, .262), (0, .020, .262)], .100, .066, ext=.2, up=(1, 0, 0))
        e.box(iron, (0, .018, .278), (.078, .036, .096))
    ear = (.262, .620), (.290, .690), (.322, .775), (.312, .835), (.272, .852), (.238, .815), (.236, .730), (.262, .640)
    for a in (-1, 1):
        p.bend(iron, [(a * u, v, 0) for u, v in ear], .036, .036, flat=.9, ext=.25, up=(0, 0, 1))
    for v, d in ((.606, .52), (.630, .41), (.650, .29), (.664, .16)):       # 香灰拱起
        p.round("light_gray_concrete_powder", (0, v, 0), d, .028, 4, 11)
    for u, t, h, du, dt in ((-.075, .02, .135, -.02, .01), (-.03, -.045, .06, .012, -.01), (.012, .03, .19, .016, .006), (.05, -.015, .085, .03, .014), (.095, .035, .048, .014, .02)):
        p.bar("red_terracotta", (u, .640, t), (u + du, .660 + h, t + dt), .010, up=(0, 0, 1))
        p.bar("light_gray_concrete", (u + du, .660 + h, t + dt), (u + du * 1.2, .660 + h + .022, t + dt * 1.2), .011, up=(0, 0, 1))
    fr.box(x, 1, z, x, 2, z, "barrier")


def plant(g):
    w, fr = g.w, court(g.w)
    pear(w, *fr.xyz(PEAR[0], 1, PEAR[1]))
    for b, seed in ((-24, 122), (-21, 125)):                                # 殿东两窠竹，矮过檐口
        G.clump(w, *fr.xyz(6, 1, b), n=4, lo=5, hi=6, seed=seed)
    bamboo_stone(w, *fr.xyz(-6, 1, -19))


def bamboo_stone(w, x, y, z):
    """西廊走到头，迎面一块石、几竿细竹、几丛书带草，衬着白墙。原文没有，补的是廊尽头的对景。(x, z) 是石头占的靠墙那一格"""
    stone.peak(w, x + .5, y, z, "小峰", 0, False, .66, mix=stone.PALE, seed=5)
    for a in (x, x + 1):
        w.set(a, y, z, "barrier")
    Y.bamboo(w, [(x + 1.35, y, z - .3), (x + .45, y, z - 1.1), (x + 1.60, y, z + .3)], (3.4, 4.8), (.18, .25), seed=6)
    fr, r = F._World(w), rand("书带草", 1)
    for a, b, k in ((.35, 1.55, 1.2), (1.15, 1.35, 1.0), (.80, 1.95, .8), (1.62, .90, .9)):
        s = U.Spot(fr, x + a, y, z + b, r.uniform(0, 360), anchor=(x + a, y + 1.2, z + b + .8))
        for i in range(16):
            e, h, d = s.on(0, 0, 0, 22.5 * i + r.uniform(-9, 9)), k * r.uniform(.20, .30), k * r.uniform(.10, .16)
            st = ("green_terracotta", "moss_block", "dark_prismarine")[i % 3]
            e.bar(st, (0, 0, 0), (d, h, 0), .018, .006, up=(0, 0, 1))
            e.bar(st, (d, h, 0), (d * 2.6, h * .72, 0), .014, .005, up=(0, 0, 1))


PEAR_WHITE = ("bone_block[axis=x]", "white_wool", "smooth_quartz")


def pear(w, x, y, z, h=8, R=2.7, seed=1):
    """白梨一株：「冷冥冥，梨花春影」（魂遊），是丽娘夜里走来的一路，种在庵院里是补的。冠高出院墙两格，墙外也望得见；花比叶多，嫩叶只透出两三成。

    干和枝用细件一节节收细，花六七朵一簇，伞一样撑在短枝头上，白瓣、暗红的蕊；人抬手够得着的逐瓣拼，高处的一朵两片。树池一圈石条，池里落着花瓣
    """
    r, bark = rand("梨花", x, z, seed), "acacia_wood[axis=x]"
    fr, c = F._World(w), np.array((x + .5, y - .1, z + .5))
    unit = lambda v: v / np.linalg.norm(v)

    def branch(pts, t0, t1):
        pts = [np.array(p, float) for p in pts]
        at = [pts[0]]
        for a, b in zip(pts, pts[1:]):                                      # 一截一截接，粗细慢慢收
            k = max(1, int(np.linalg.norm(b - a) / .5))
            at += [a + (b - a) * (i + 1) / k for i in range(k)]
        n = len(at) - 1
        for i, (a, b) in enumerate(zip(at, at[1:])):
            t = t0 + (t1 - t0) * i / max(n - 1, 1)
            for k in range(2 if t > .2 else 1):
                q = math.radians(20 + 45 * k)
                F.bar(w, a, b, t, t, bark, up=(math.cos(q), .02, math.sin(q)), anchor=(a + b) / 2 + (.5, .1, .5), ext=t * .2)
        return lambda q: at[int(q * n)] + (at[min(int(q * n) + 1, n)] - at[int(q * n)]) * (q * n - int(q * n))
    top = c + (.15, h - .9, -.12)
    trunk = branch([c, c + (.10, h * .24, .06), c + (-.10, h * .46, .12), c + (.12, h * .68, -.04), top], .44, .11)
    for i in range(5):                                                      # 露根
        a = 1.2566 * i + r.normal(0, .2)
        g = np.array((math.cos(a), 0, math.sin(a)))
        F.bar(w, c + g * .10 + (0, .22, 0), c + g * .50 + (0, .02, 0), .20, .16, bark, anchor=c + g * .8 + (0, 1., 0))
    for k in range(4):
        w.set(x, y + k, z, "barrier")
    a0, spurs = r.random() * 6.28, []
    for i in range(11):                                                     # 一层层往上收，最上头一枝接着干梢
        q = min(.98, .34 + .060 * i)
        s, a = trunk(q), a0 + i * 2.4 + r.normal(0, .18)
        g, ln = np.array((math.cos(a), 0, math.sin(a))), R * (1.08 - .70 * (q - .34)) * r.uniform(.86, 1.08) * (.62 if i == 10 else 1)
        f = branch([s, s + g * ln * .35 + (0, ln * .30, 0), s + g * ln * .75 + (0, ln * .56, 0), s + g * ln + (0, ln * (.44 + .024 * i), 0)], .17 if i < 10 else .10, .04)
        spurs += [f(v) for v in np.arange(.42, 1., .15)]
        for k, v in enumerate((.30, .44, .58, .70, .82, .94)):              # 小枝：左一条右一条，往上翘
            p, e = f(v), a + (1 if k % 2 else -1) * r.uniform(.7, 1.3)
            t = np.array((math.cos(e), r.uniform(.15, .75), math.sin(e)))
            m = ln * r.uniform(.24, .40)
            tw = branch([p, p + t * m * .55, p + t * m + (0, m * .18, 0)], .040, .016)
            spurs += [tw(u) for u in (.30, .55, .78, .999)]
    spurs = [p for p in spurs if p[0] < P.GARDEN[2] - .35 or p[1] > y + 5.4]                      # 不许长进外墙里
    low, n0 = set(sorted(range(len(spurs)), key=lambda i: spurs[i][1])[:40]), len(w.displays)
    face = [unit(r.normal(0, .55, 3) + (0, .8, 0)) for _ in spurs]
    buds = [q for i, (p, v) in enumerate(zip(spurs, face)) for q in corymb(w, r, p, v, i in low)]
    afar.trade(w, n0, 6, 60, lambda one: B.dots(one, buds, r))
    for i in range(4):                                                      # 树池：三尺见方，四面石条，里头养着苔
        q = U.Spot(fr, x + .5, y, z + .5, 90 * i, anchor=(x + .5 + 1.2 * (i == 1) - 1.2 * (i == 3), y + 1.2, z + .5 + 1.2 * (i == 0) - 1.2 * (i == 2)))
        for a in (-.75, .75):
            q.box("polished_andesite", (a, .050, 1.50), (1.38, .12, .14))
        q.box("smooth_stone", (1.50, .058, 1.50), (.17, .15, .17))
    for _ in range(46):                                                     # 落花
        a, k = r.uniform(0, 6.28), r.uniform(.35, 2.6)
        p = (x + .5 + k * math.cos(a), y + .008, z + .5 + k * math.sin(a))
        F.box(fr, "white_concrete_powder", p, (.060, .006, .040), float(r.uniform(0, 180)), anchor=(p[0], y + .5, p[2]))


def corymb(w, r, p, v, near):
    """梨花一簇：几根细梗从短枝头上散开，一梗一朵，拢成半个球；底下衬两三片嫩叶。near 是人凑得近的。返回各朵，隔几步看的替身（B.dots）照着画"""
    a0, e, out = r.uniform(0, 360), B.unit(B.cross(v, (.3, .1, 1))), []
    B.sprout(w, p, r, 2, .07, ("moss_block", "green_concrete_powder", "brown_terracotta"))
    for k in range(6 if near else 4):
        d = B.unit(v * (.35 if k else 1.2) + B.turn(e, v, a0 + (72 if near else 120) * k) * (1 if k else .1))
        c = p + d * r.uniform(.10, .16)
        out.append((c, B.unit(d + v * .4), r.uniform(.105, .130), PEAR_WHITE[k % 3]))
        if near:
            F.bar(w, p, c, .007, .007, "green_terracotta", anchor=tuple(c))
            B.floret(w, c, B.unit(d + v * .4), r.uniform(.050, .062), PEAR_WHITE, r, cup=r.uniform(14, 34), heart="red_terracotta", anchor=tuple(c + d * .1))
        else:
            B.disc(w, c, B.unit(d + v * .4), r.uniform(.092, .118), PEAR_WHITE[k % 3], r, anchor=tuple(c + d * .1))
    return out


STOP = (0, -2, 19, 180, -8)                                 # 导览站在院里，隔着香炉正对殿门
VIEWS = [
    (107.2, -58.4, 32.4, 248, -10, 80),                # 从西廊口走过来：山门、门额、榜、招旛
    (112.5, -58.4, 27.2, 180, -9, 78),                 # 进门正面，隔着香炉
    (108.6, -58.4, 26.6, 222, -8, 80),                 # 斜看：东房、梨花、小池
    (112.5, -56.4, 13.2, 180, 1, 80, "dusk"),          # 殿门口望神龛
    (112.5, -56.4, 7.6, 180, -4, 78, "overcast"),      # 龛前：两位女仙，左手边是丽娘的牌位
    (116.6, -58.4, 26.5, 288, 2, 90, "night"),         # 东房门里：春容、梅花纸帐
    (118.2, -58.4, 26.6, 120, -3, 90, "night"),        # 东房里回头：绛纱窗、书案、半掩的门
    (107.4, -58.4, 27.0, 172, -4, 78, "morning"),      # 西廊：两幅壁画，里头一间是西房的门
    (98, -46, 32, 235, 32, 70),                        # 俯看：荒坟、西廊、庵与院
]
