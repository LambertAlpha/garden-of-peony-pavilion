"""全园的墙：外墙、叠落的园墙、庵院的画墙、半亭旁的断垣与篱、宅院里的隔墙，以及墙上的门与漏窗。

先砌墙，再开门窗，最后上旧迹——薄片才不会悬在洞口里。
"""

from config import site_plan as P
from core.world import Frame
from kit import fine as F
from kit import roof as R
from kit import things as H
from kit import timber as T
from kit import wall as W

X0, Z0, X1, Z1 = P.GARDEN
FOOT = P.WALL_FOOT


def build(w, land):
    high = lambda x, z: P.GRASS if (y := land.ground(x, z)) is None else y
    up = lambda x, z: max(high(x, z), high(min(max(x, X0 + 1), X1 - 1), min(max(z, Z0 + 1), Z1 - 1))) + 1      # 墙脚随坡升降；照园里那一侧的土量，石脚才不会埋在坡里
    with w.part("外墙"):
        gate = P.BY_KEY["men_ting"].rect
        outer = [(W.run(w, *seg, up, top=10, wear=.35, seed=k), sides) for k, (seg, sides) in enumerate((
            ((X0, Z0, X1, Z0), "south"), ((X0, Z0 + 1, X0, Z1), "east"), ((X1, Z0 + 1, X1, Z1), "west"),
            ((X0 + 1, Z1, gate[0] - 1, Z1), ("north", "south")), ((gate[2] + 1, Z1, X1 - 1, Z1), ("north", "south"))))]
        for x, z in (c for r, _ in outer for c in r):                     # 园里比墙根高的地方，底下接着砌到墙根
            if up(x, z) > high(x, z) + 1:
                w.box(x, high(x, z) + 1, z, x, up(x, z) - 1, z, "cobblestone")
    with w.part("园墙", joins=("外墙",)):
        garden = W.run(w, X0 + 1, P.GATE[1], P.EAST_WALL, P.GATE[1], FOOT, top=W.steps(P.GARDEN_WALL), wear=.3, seed=11)
        east = W.run(w, P.EAST_WALL, P.GATE[1] + 1, P.EAST_WALL, Z1 - 1, FOOT, top=10, wear=.2, seed=12)
        a, b, z = P.SIDE_DOOR
        w.box(a, FOOT, z, b, FOOT + 2, z, "air")                          # 闺塾便门：一方素洞，脚下一条石槛
        w.box(a, FOOT - 1, z, b, FOOT - 1, z, W.FRAME)
        fr = Frame(w, a, FOOT, z, "south")
        W.surround(fr, [(1.96, -.2), (1.96, 2.96), (.04, 2.96), (.04, -.2)], .15, (1, 1.5))
        fr.keep_clear(0, 0, -2, 1, 2, 2)
        garden_gate(w)
    with w.part("宅院隔墙", joins=("外墙", "园墙")):
        ins = [W.run(w, x, P.GATE[1] + 1, x, Z1 - 1, FOOT, top=10, wear=.15, seed=20 + x) for x, *_ in P.INNER_WALLS]
        for x, z, kind in P.INNER_WALLS:
            W.gate(w, x, FOOT, z, kind, "east")
        z, x0, x1 = P.SCREEN_WALL                                         # 照壁：进门先挡一道，只从漏窗漏一丛竹
        zhao = W.run(w, x0, z, x1, z, FOOT, top=10, wear=.1, seed=31)
        W.window(w, (x0 + x1) // 2 - 1, FOOT + 1, z, 3, 2, "ice", "south", seed=4)
    with w.part("花墙", joins=("园墙",)):
        x, z, door = P.WINDOW_WALL
        flower = W.run(w, x, z, x, P.GATE[1] - 1, FOOT, top=9, wear=.2, seed=41)
        W.gate(w, x, FOOT, door, "slim", "east", clear=1)
        W.bare(w, x, FOOT + 1, P.GATE[1] - 2, 2, 2, "east")                # 海棠形的空窗：从厅后窄院西头望进去，正框着听雨轩背后的蕉石
    with w.part("庵院墙", joins=("外墙",)):
        x, z0, z1 = P.HUA_QIANG                                           # 画墙：不开漏窗，开了就提前看见梅
        west = W.run(w, x, z0, x, z1, FOOT, top=W.steps([(0, 10), (9, 9), (19, 10)]), wear=.45, seed=51, heavy=True)
        z, x0, x1 = P.AN_QIANG
        south = W.run(w, x0, z, x1, z, FOOT, top=10, wear=.3, seed=52, heavy=True)
        w.box(x0, FOOT, z, x0 + 1, FOOT + 2, z, "air")                    # 西廊口：一方素洞
        fr = Frame(w, x0, FOOT, z, "south")
        W.surround(fr, [(1.96, -.2), (1.96, 2.96), (.04, 2.96), (.04, -.2)], .15, (1, 1.5))
        fr.keep_clear(0, 0, -2, 1, 2, 2)
        W.gate(w, P.SHAN_MEN, FOOT, z, "plain", "south")    # 山门
    with w.part("断垣"):
        x, z, tall = P.DUAN
        ruin = W.run(w, x, z, x, z + len(tall) - 1, FOOT, top=8, wear=.8, seed=53, broken={i: h for i, h in enumerate(tall) if h < max(tall)})
        butterfly_door(w, x, z + 3, "east")
        W.crumble(w, ruin)
        gap = {z + i for i, h in enumerate(tall) if h == 0}
        W.rubble(w, [(a, b) for a in (x - 2, x - 1, x + 1, x + 2) for b in range(z, z + len(tall)) if b not in gap], land.ground, seed=5, n=13)
    with w.part("篱"):
        x, z0, z1, mid = P.LI
        fr = Frame(w, x, P.GRASS, mid, "west")                             # 局部 +x 朝南
        for k, (a, b) in enumerate(((z0 - mid, -2), (2, z1 - mid))):       # 门两边各一段竹篱，藤叶爬满——「好箇蔥翠的籬門」（《拾畫》）
            H.hurdle(fr, a, b, seed=k)
            H.creeper(fr, a, b, h=1.75, seed=k)
        H.wicket(fr)
    # 旧迹：只贴在游线近处看得见的墙面
    with w.part("旧迹"):
        x, z = P.GATE
        outer[2] = outer[2][0].rest(P.AN_QIANG[0] - Z0 - 1), "west"        # 庵院里头的墙重粉过，另砌了青砖勒脚：再压骑石，就从粉壁里戳出来
        for r, sides in (*outer, (ins[0], "west"), (zhao, "north"), *((r, ("east", "west")) for r in (east, flower)), (south, "south"),      # 只压一溜骑石的
                         *((W.Run.pier(x + a, z + b, FOOT, a * 3 + b), ("north", "south", "east", "west")) for a in (-2, 2) for b in (-1, 1)),      # 园门的四个垛头
                         *((W.Run.pier(a, Z1, FOOT, 60 + a), ("south", side)) for a, side in ((X0, "west"), (X1, "east"))),      # 大门外东西两只墙角
                         *((W.Run.pier(x, z, FOOT, 60 + z), side) for x, z, side in ((P.HUA_QIANG[0], P.HUA_QIANG[2], "south"), (*P.WINDOW_WALL[:2], "north")))):   # 画墙、花墙的一头
            W.footing(w, r, sides)
        W.age(w, garden, ("south", "north"), .28)
        W.age(w, west, "west", .35)                                        # 庵墙有人年年粉刷，只有画墙朝荒园的一面留旧迹
        W.age(w, ruin, ("east", "west"), .8)
        W.butts(w, ruin)
        for r, side in zip(ins, ("east", ("west", "east"), ("west", "east"))):
            W.age(w, r, side, .18)
        W.age(w, zhao, "south", .12)


def garden_gate(w):
    """园门：「喜的園門洞開，守花的都不在」（《尋夢》）——黑漆双扇都敞着，墙上出一座小门头，匾朝外，进园的人抬头看得见"""
    x, z = P.GATE
    fr = Frame(w, x, P.GRASS, z, "north")                                  # 正面朝园内
    for s in (-1, 1):                                                       # 两侧垛头，前后各出一格
        for c in (-1, 1):
            fr.box(s * 2, 1, c, s * 2, 1, c, "cobblestone")
            fr.box(s * 2, 2, c, s * 2, 7, c, W.WHITE)
        fr.box(s * 2, 5, 0, s * 2, 7, 0, W.WHITE)                              # 垛头砌到瓦底，山尖接着用粉壁封上：出际底下不露瓦块
    fr.box(-1, 1, 0, 1, 3, 0, "air")
    fr.box(-1, 4, 0, 1, 6, 0, W.WHITE)
    for c in (-1, 1):
        fr.box(-1, 6, c, 1, 6, c, "stripped_dark_oak_log[axis=x]")
        fr.box(-1, 5, c, 1, 5, c, "air")
    H.double_door(fr, 0, 1, 0, open=(90, 88))
    for a in (-1, 0, 1):
        fr.set(a, 0, 0, "polished_andesite")
        fr.set(a, 0, 1, "polished_andesite")
        fr.set(a, 0, -1, "polished_andesite")
    R.gable(fr, 3, 2, 8, code="SF", ends="ganzhe", over=1, wall=1)
    out = Frame(w, x, P.GRASS, z, "south")
    W.head(out, -1, 2, 4.0, 1.0, sign=(-.46, 1.46))
    W.head(fr, -1, 2, 4.0, 1.0)
    T.plaque(out, "後花園", .5, 4.22, 1.02, scale=2.2, style="砖额", lean=0)
    fr.keep_clear(-1, 1, -3, 1, 3, 3)


def butterfly_door(w, x, z, facing="south"):
    """「倚逗著斷垣低垜，因何蝴蝶門兒落合」（《拾畫》）：一对关着的旧门，旁边的墙反倒塌了"""
    fr = Frame(w, x, P.GRASS, z, facing)
    fr.box(-1, 1, 0, 0, 2, 0, "air")
    F.box(fr, "dark_oak_planks", (0, 3.10, .5), (2.5, .22, 1.05), anchor=(0, 1.8, 1.5))                 # 过梁，梁头伸进墙里
    for k in (-1, 1):
        F.box(fr, "stripped_dark_oak_wood[axis=y]", (k * .96, 2, .5), (.08, 2, 1.03), anchor=(0, 1.8, 1.5))
    for y, half in ((1, "lower"), (2, "upper")):
        fr.set(-1, y, 0, f"dark_oak_door[facing=north,half={half},hinge=left,open=false]")
        fr.set(0, y, 0, f"dark_oak_door[facing=north,half={half},hinge=right,open=false]")
    fr.box(-1, 0, 0, 0, 0, 0, "mossy_cobblestone")
    fr.keep_clear(-1, 1, 1, 0, 2, 1)
