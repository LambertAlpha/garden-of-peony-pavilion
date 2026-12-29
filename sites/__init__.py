"""一处一个文件。每个模块提供：

    build(g)    盖房子、叠石、摆陈设（在路、廊、花木之前进场）
    plant(g)    可选：这一处贴身的花木（最后进场，碰到建筑自动让开）
    VIEWS       几个机位 (x, y, z, yaw, pitch[, fov[, 光线]])，`rebuild.py render <键名>` 用它出图；光线有 noon / morning / dusk / overcast / night
    STOP        导览走到的（总平面的 TOUR 里有它）必写：游戏里人站在哪、朝哪看 (往东几格, 往上几格, 往南几格, yaw, pitch)，不是世界坐标，从这一处中心那一格的当中、站立的那一层量起；
                站到别处去看它的，末尾添上那一处的键名，改从那里量。走不到、离得远、没有朝着它看的，验收会报（checks/tour.py）

g 是 garden.Garden：g.w 世界，g.land 地形，g.site 本处在总平面里的条目，g.frame() 本处的局部坐标系（正面朝 +z，y=0 是地面那层方块）。
"""

ORDER = ("men_ting", "xiao_ting", "gui_shu", "tu_mi", "duan_jing", "cui_xuan", "hua_chuan", "chi_guan", "mu_dan", "shao_yao", "qiu_qian", "tai_hu",
         "da_mei", "huang_fen", "an_guan", "zhuo_ying", "qu_lang", "ban_ting", "shi_fang", "yuan_xiang", "ting_yu")
