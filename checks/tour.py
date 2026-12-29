"""导览的站位：各处文件里的 STOP 写着人站在哪里、朝哪里看。

写进数据包就是游戏里的 /trigger peony.go，依次走过二十二处；也拿来当拍照的机位。
写法是 (往东几格, 往上几格, 往南几格, yaw, pitch)，从这一处中心那一格的当中、站立的那一层量起；要站到别处去看它，末尾添上那一处的键名，改从那里量。
机位（VIEWS）是给相机挑的，隔着湖、悬在半空都行；站位要人走得到、离得近、正朝着那一处。有一样不成就报错，说是哪一处，不悄悄换个地方：换了，游人就给送到别处去了。
"""

import importlib
import math

from checks import walk
from checks.report import afoot, ring
from config import site_plan as P

SLACK = 20                                              # STOP 写的高度和脚下实际差这么多（十六分之几格）以内都认：地面改动常会升降一格
AHEAD = 6                                               # 往下一处去起头朝哪边，看走出几步以后到了哪里
NEAR, ASIDE = 24, 45                                    # 站位离那一处的中心不出几格，脸朝的那边和它不差几度。量过：最远的是站在画船头隔水看翠轩，二十一格六；最偏的是在水阁里望湖，二十度


def stops(g, dist=None):
    """[(键名, 题名, 唱词, 齣名, (x, 脚底 y, z, yaw, pitch), 往下一处怎么走)]。dist 是人走得到的地方（report.afoot），算过了就递进来"""
    dist, out, at, bad = dist or afoot(g), [], [], []
    for key, name, line, scene in P.TOUR:
        x, y, z, yaw, pitch = where(key)
        n = _stands(dist, x, y, z)
        if n is None:
            bad.append(f"{name} ({x:g}, {y:g}, {z:g}) 站不住：走不到，或者脚下是空的")
        else:
            at.append(n)
            out.append((key, name, line, scene, (x, n[2] / 16, z, yaw, pitch)))
        a, b = (v + .5 for v in (P.BY_KEY[key].c if key in P.BY_KEY else P.GATE))
        if (far := math.hypot(a - x, b - z)) > NEAR:
            bad.append(f"{name} 站得太远：离它的中心 {far:.0f} 格")
        if (aside := abs(_turn(x, z, yaw, a, b))) > ASIDE:
            bad.append(f"{name} 没有朝着它看：偏了 {aside:.0f} 度")
    if bad:
        raise ValueError("导览的站位不对：" + "；".join(bad) + "。请改那一处文件里的 STOP（園門的是总平面里的 GATE_STOP）")
    W = walk.Walk(g.w)
    return [(*q, _way(W, n, m, q[4][3]) if m else None) for q, n, m in zip(out, at, [*at[1:], None])]


def _way(W, n, m, yaw):
    """从 n 往 m 走：(几步, 起头要往右转几度，往左是负的)。人这时脸朝 yaw。先找不出园、不用跳的路；太湖石那一站要跳上一步，门厅那一站本来就在大门外，
    找不着再各放宽一样。都走不到的返回空"""
    for how in ({"block": ring(), "jumps": False}, {"block": ring()}, {"jumps": False}):
        dist, prev, _ = W.explore((n[0], n[1], math.ceil(n[2] / 16)), **how)
        if m in dist:
            p = walk.path(prev, m)
            return len(p) - 1, _turn(*n[:2], yaw, *p[min(AHEAD, len(p) - 1)][:2])
    return None


def _turn(x, z, yaw, a, b):
    """人在 (x, z) 脸朝 yaw，往右转几度才正对着 (a, b)；往左是负的"""
    return (math.degrees(math.atan2(x - a, b - z)) - yaw + 180) % 360 - 180


def where(key):
    """这一处的 STOP 写的是哪里：(x, 脚底 y, z, yaw, pitch)"""
    east, up, south, yaw, pitch, *at = P.GATE_STOP if key == "yuan_men" else importlib.import_module(f"sites.{key}").STOP
    s = P.BY_KEY.get(*at or (key,))
    (x, z), y = (s.c, s.stand) if s else (P.GATE, P.GRASS + 1)
    return x + .5 + east, y + up, z + .5 + south, yaw, pitch


def _stands(dist, x, y, z):
    """脚下正好是走得到的一格"""
    a, b, h = math.floor(x), math.floor(z), math.floor(y * 16)
    near = [n for n in ((a, b, k) for k in range(h - SLACK, h + SLACK + 1)) if n in dist]
    return min(near, key=lambda n: abs(n[2] / 16 - y)) if near else None
