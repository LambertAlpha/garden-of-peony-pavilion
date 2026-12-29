"""验收：把各项检查跑一遍，打印成人能读的清单。返回 0 全过，1 有不过的。"""

import math
import time

from checks import life, named, quotes, roofs, sight, support, walk
from config import site_plan as P
from config.named import LETTERS
from core import apart
from core import states as S
from kit.path import deck_cells

FRONT = 20                                              # 大门外看得仔细的那一片，离进游戏的地方几格以内


def ring():
    """园墙外一圈格子：找路的时候拦住，不许绕到园外去"""
    x0, z0, x1, z1 = P.GARDEN
    return {(x, z) for x in range(x0 - 1, x1 + 2) for z in (z0 - 1, z1 + 1)} | {(x, z) for z in range(z0 - 1, z1 + 2) for x in (x0 - 1, x1 + 1)}


def route(g, jumps=True, W=None):
    """从门厅出发，返回 (Walk, dist, prev, hop)。同一座园子再走一遍，把上回的 Walk 递进来，哪里站得住就不用重认"""
    W, s = W or walk.Walk(g.w), P.BY_KEY["men_ting"]
    return W, *W.explore((*s.at, s.stand), block=ring(), jumps=jumps)


def afoot(g, W=None):
    """人走得到的地方 {站位: 步数}：细件照着站在那里望不望得见来摆，镜头、导览也照它查。
    园里从门厅走起；大门外那块空地园里走不到，从进游戏的地方另走一遍，只算门前 FRONT 格：贴着外墙能一直绕到后山去，那些不算"""
    W, dist, *_ = route(g, W=W)
    x, y, z, _ = P.SPAWN
    out = W.explore((x, z, y))[0]
    return {**{n: d for n, d in out.items() if max(abs(n[0] - x), abs(n[1] - z)) <= FRONT}, **dist}


def reach(g):
    """{名字: [(格子, 步数或 None, 跳几次)]}；有不用跳的路就算不用跳，别为省几步去翻窗台"""
    W, *flat = route(g, jumps=False)
    ways, out = (flat, route(g, W=W)[1:]), {}
    for s in P.SITES + P.EXTRAS:
        rows = []
        for x, z in (s.at, *s.also):
            for dist, prev, hop in ways:
                n = walk.near(dist, x, s.stand, z, 1)
                p = walk.path(prev, n) if n else []
                if n:
                    break
            rows.append(((x, z), len(p) - 1 if n else None, sum(1 for q in p if hop.get(q))))
        out[s.name] = rows
    return out


def legs(g):
    """照游线一处接一处走，不跳：[(从哪一处, 到哪一处, 路上的格子)]，走不到的那一段是空的，下一段仍从前一处接着走。
    从门厅走得到每一处还不够：往下迈三格也算走，迈下去未必上得来"""
    W, out, here = walk.Walk(g.w), [], None
    for k, *_ in P.TOUR:
        s = P.BY_KEY.get(k)                                 # 园门是墙上的门，不是单独一处
        name, (x, z), y = (s.name, s.at, s.stand) if s else ("园门", P.GATE, P.GRASS + 1)
        if here:
            dist, prev, _ = W.explore(here[1], block=ring(), jumps=False)
            n = walk.near(dist, x, y, z, 1)
            out.append((here[0], name, walk.path(prev, n) if n else []))
            if n is None:
                continue
            x, z, y = n[0], n[1], math.ceil(n[2] / 16)
        here = name, (x, z, y)
    return out


def paths(g):
    """路、廊、桥面的格子：人照着走的地方"""
    decks = set().union(*(deck_cells(pts, r)[0] for pts, r, *_ in P.BRIDGES.values()))
    return decks.union(P.WEST_GALLERY, *g.routes.values(), *(c.floor for c in g.walks.values()))


def run(g, partial=False):
    """partial：只建了几处。走不到的、关系不成立的多半因为别处没建，照样印出来，不算不过"""
    from checks import must, tour  # 这两样要用上面的 route、afoot
    t = time.time()
    fails = 0

    def line(ok, name, text="", whole=False):
        """whole：整座园子都在才算得准"""
        nonlocal fails
        skip = whole and partial and not ok
        fails += not (ok or skip)
        print(f"  {'✓' if ok else '·' if skip else '✗'} {name}" + ("　" + text if text else "") + ("（没全建，不计）" if skip else ""))
    w = g.w
    print("部件咬合")
    line(not w.clashes, "没有部件互相覆盖", "" if not w.clashes else str({k: (len(v), v[:3]) for k, v in w.clashes.items()}))
    line(not w.blocked, "没有东西堵住门洞与通道", "" if not w.blocked else str({k: (len(v), v[:4]) for k, v in w.blocked.items()}))
    eaves = roofs.near(w)
    line(not eaves, "屋檐互不相碰", "；".join(f"{a}和{b}在 {at} " + (f"穿进去 {-n:.2f} 格" if n < 0 else f"只隔 {n:.2f} 格") for n, a, b, at in eaves))
    bare = roofs.bald(w)
    line(not bare, "瓦面上处处有瓦垄", "" if not bare else f"{len(bare)} 格露着底板，如 " + "; ".join(f"{part} {(x, z)}" for x, z, part in bare[:6]))
    for part, name, n in w.barren():                                       # 只提醒，不算不过
        print(f"  · {part}的 {name} 一格也没种上，{n} 格都让开了")
    print("站得住")
    bad = support.check(w)
    for k, v in sorted(bad.items(), key=lambda q: -len(q[1])):
        line(False, k, f"{len(v)} 处，如 " + "; ".join(f"{q[:3]} {q[3]}" for q in v[:4]))
    if not bad:
        line(True, "依附物都有靠山，水不漏、底下只见泥苔石，沙石不掉，灯不占实心的格子")
    fl = [f for f in support.floating(w) if f[0] > 0]
    line(not fl, "没有悬空的零件", "" if not fl else f"{len(fl)} 块，如 {fl[:5]}")
    ds, twin = w.displays + w.afar, apart.clash(w)
    name = lambda i: "方块" if i < 0 else f"{ds[i]['part']}的 {S.name_of(ds[i]['state'])}"
    line(not twin, "没有两张面叠在一个平面上抢着闪", "" if not twin else f"{len(twin)} 对，如 " + "; ".join(f"{name(i)} 和 {name(j)} {ds[i]['pos']}" for i, j, *_ in twin[:4]))
    if not partial:
        gone = life.check(g)
        line(not gone, "总平面上要种要放的都有地方，莺、蝶、远树、山上的杜鹃都够数", "；".join(gone))
    print("走得到")
    for name, rows in reach(g).items():
        for (x, z), n, hops in rows:
            line(n is not None and hops == 0, name, f"{(x, z)} " + ("走不到" if n is None else f"{n} 步" + (f"，要跳 {hops} 次" if hops else "")), whole=n is None)
    way = legs(g)
    lost = [f"{a} → {b}" for a, b, cells in way if not cells]
    line(not lost, "游线一处接一处", f"不跳走不通：{'、'.join(lost)}" if lost else f"{len(way)} 段，不跳，一共 {sum(len(cells) - 1 for *_, cells in way)} 步", whole=True)
    W = walk.Walk(w)
    dist, flat, on = afoot(g, W), route(g, jumps=False, W=W)[1], paths(g)
    try:
        line(True, "导览的每一站都站得住，离得近，朝着它看", f"{len(tour.stops(g, dist))} 站")
    except ValueError as e:
        line(False, "导览的每一站都站得住，离得近，朝着它看", str(e), whole=True)
    for hit, name, why, whole in (                                                 # 前两样靠 garden.guard 补屏障，只建几处的时候没有补
            (sight.bumps(w, dist), "镜头不钻进东西里", "眼睛正落在细件里", True),
            (sight.snags(w, [q for q in flat if q[:2] in on]), "路上不绊腿", "有石头木头挡过膝盖", True),
            (sight.ghosts(w, flat), "家具挡得住人", "身子能从大件当中穿过去", False)):
        line(not hit, name, "" if not hit else f"{len(hit)} 处站位{why}：" + "; ".join(f"{(x, z)} {part} {state} 高到脚底以上 {y}" for (x, z, _), state, part, y in hit[:12]), whole)
    soft = sight.rocks(w, dist)
    line(not soft, "石头挡得住人", "" if not soft else f"{len(soft)} 格石头当中走得过去：" + "; ".join(f"{(x, z)} 占了 {s:.0%}" for (x, z, _), s in soft[:12]), whole=True)
    tiled = walk.roofs(w, dist)
    line(not tiled, "跳不上屋顶", "" if not tiled else f"{len(tiled)} 格瓦面上得去，最近的一格 {tiled[0]}")
    dry, wet = walk.stuck(W, route(g, W=W)[1], P.rect(*P.GARDEN))
    line(not dry and not wet, "掉进去都出得来", "" if not dry and not wet else f"{len(dry)} 处走得进走不出，如 {dry[:5]}；{len(wet)} 格水面游不上岸，如 {wet[:5]}", whole=True)
    void = sight.glass(w, flat)
    line(not void, "没有看不见的墙", "" if not void else f"{len(void)} 处眼前空着却走不过去，如 {void[:5]}")
    pit = sight.pits(g)
    line(not pit, "平地路边没有深坑", "" if not pit else f"{len(pit)} 处，如 " + "；".join(f"({x}, {z}) 低 {n} 米" for x, z, n in pit[:5]))
    if not partial:
        print("戏里点了名的陈设")
        lost, dim, odd = named.missing(g), named.hidden(g, dist), quotes.engraved(text for make, _, text, _ in g.made if make in LETTERS)
        line(not lost, f"名物表上的 {len(named.NAMED)} 样都在", "；".join(lost))
        line(not dim, "人走得到的地方都望得见", "；".join(dim))
        line(not odd, "匾、联、牌位、竹子上刻的字都在剧本里，借名的另有一张短表", f"剧本里没有：{'、'.join(odd)}" if odd else "")
    print("原文里的关系与园林的法度")
    for ok, name, text in must.check(g):
        line(ok, name, text, whole=True)
    print(f"展示实体 {len(w.displays)}　检查用时 {time.time() - t:.1f}s　不过 {fails} 项")
    return int(fails > 0)
