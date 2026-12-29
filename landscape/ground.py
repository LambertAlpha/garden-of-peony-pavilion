"""按总平面把山水铺好：园内的山、湖、溪、潭、曲水，和园外一圈青山。"""

from config import site_plan as P
from landscape import hills
from landscape.terrain import Land


def land(roads=()):
    """roads: 园路的格子，必须是陆地"""
    x0, z0, x1, z1 = P.EXTENT
    L = Land(x0, z0, x1, z1)
    for cx, cz, rx, rz, top, seed, turn in P.HILLS:
        L.hill(cx, cz, rx, rz, top, seed=seed, turn=turn)
    gx0, gz0, gx1, gz1 = P.GARDEN
    m = (L.X >= gx0) & (L.X <= gx1) & (L.Z >= gz0) & (L.Z <= gz1)
    L.h[~m] = 0
    hills.rise(L)                                     # 园外青山
    edge = (L.X == gx0) | (L.X == gx1) | (L.Z == gz0) | (L.Z == gz1)
    L.h[m & edge] = L.h[m & edge].clip(max=0)         # 墙脚一律落在平地
    L.lake(P.LAKE, rough=.6, seed=2)
    L.island(P.CAUSEWAY, rough=.3, seed=5)
    for pts, (a, b) in P.STREAMS:
        L.stream(pts, lambda t, a=a, b=b: a + (b - a) * t)
    for cells, up in P.FLATS:
        L.flat(cells, up)
    for cells in (*P.DRY, *roads):
        L.dry(cells)
    L.stream(P.RILL_LOW, None)                        # 曲水横过两条路，要在路格收干之后再挖
    L.wets([*P.STREAM_HEADS, *P.NOTCH, *((P.WATER_GATE[0] + a, P.WATER_GATE[1]) for a in (-1, 0, 1))])
    L.rill(P.RILL, pools=[*P.RILL_POOLS, *P.POOL])
    L.sill |= {(x + a, z) for x, z in P.RILL_LIP for a in (-1, 0, 1)}
    for c in P.RILL_LIP:
        L.brook.pop(c, None)
    L.verge(set().union(*roads))
    return L
