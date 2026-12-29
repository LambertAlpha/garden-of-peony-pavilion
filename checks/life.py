"""总平面上写了要种、要放的，都有地方落脚没有；莺、蝶、远山上的树和杜鹃够不够数。

花木碰上水、路和别的东西会自己让开，鸟与蝶也要挑得到落脚处才放。让到一株不剩，园子照样建得完，图上也看不出来，只有数一数才知道。
戏里点了名的垂柳、梧桐、芭蕉这些还在不在，不归这里查，见 checks/named.py。
"""

from collections import Counter

import numpy as np

from core import states as S

LEAST = {"莺": 4, "蝶": 6, "远树": 300, "山上的杜鹃": 1400}     # 远山上的树平时四百多株，杜鹃两千三百多格：「遍青山啼紅了杜鵑」（驚夢），见 landscape/hills.py
RED = ("rose_bush", "flowering_azalea", "flowering_azalea_leaves")      # 山上的杜鹃用这几种方块；园里的都拆成了细件，不在这个数里


def check(g):
    """返回缺了什么，空的就是都在"""
    red = np.isin(g.w.g, [i for i, p in enumerate(g.w.pal) if S.name_of(p) in RED])
    n = Counter(kind for kind, *_ in g.friends) + Counter({"远树": len(g.far_trees), "山上的杜鹃": int(red.sum())})
    return [f"没有地方放：{what}" for what in g.unsown] + [f"{k}只有 {n[k]}，至少要 {least}" for k, least in LEAST.items() if n[k] < least]
