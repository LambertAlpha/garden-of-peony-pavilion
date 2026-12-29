"""秋千：「捱過雕闌，轉過鞦韆」（尋夢）「冷鞦韆尚挂下裙拖」（拾畫）。两柱一梁的朱漆高架立在亭与阑之间的草地上，前后不种灌木。"""

from core.rand import rng as rand
from kit import bloom as B
from kit import plant as G
from kit import things as H


def build(g):
    (x, z), w = g.site.c, g.w
    H.swing(g.frame())
    H.bare(w, x + .5, g.site.stand, z + .7, .74, 1.36, rand("秋千地"))      # 蹬秃的一块地，顺着荡的方向一长条


def plant(g):
    x, z = g.site.c
    G.petals(g.w, x, z, g.ground, n=26, wind=(1, 2), seed=1)
    r = rand("秋千草")
    for _ in range(34):                                                     # 蹬秃的那块地三年没人踩，草从边上往里长；架脚的草最高
        a, b = x + .5 + r.normal(0, 1.5), z + .5 + r.normal(0, 1.1)
        if g.ground(int(a), int(b)) == g.site.floor:
            B.sedge(g.w, a, g.site.stand, b, r, h=r.uniform(.12, .26))
    for s in (-1.9, 1.9):
        for _ in range(5):
            B.sedge(g.w, x + .5 + s + r.normal(0, .26), g.site.stand, z + .5 + r.normal(0, .26), r, h=r.uniform(.24, .42))
    B.litter(g.w, [(x + .5 + r.normal(0, 1.4), g.site.stand, z + .9 + r.normal(0, 1.2)) for _ in range(40)], r)


STOP = (-4.5, 0, 5.5, 215, -5)                              # 导览站在北岸低径上，斜看秋千
VIEWS = [(63, -58.4, 31, 215, -5, 72)]
