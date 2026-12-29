"""离线出图：斜着放的细件登记在它真经过的格子里，光线换到它自己的坐标里也对得上。贴图和模型用当场捏的一个小 jar，不用装游戏"""
import io
import json
import zipfile

import numpy as np
import pytest
from PIL import Image

from core.turn import affine
from core.world import World
from kit import fine as F
from render.scene import Scene
from render.trace import trace

FACES = ("down", "up", "north", "south", "west", "east")


@pytest.fixture
def jar(tmp_path, monkeypatch):
    """只有石头和一种薄片的客户端 jar"""
    png = io.BytesIO()
    Image.new("RGBA", (16, 16), (120, 120, 120, 255)).save(png, "PNG")
    with zipfile.ZipFile(tmp_path / "client.jar", "w") as z:
        for name, lo, hi in (("stone", (0, 0, 0), (16, 16, 16)), ("oak_pressure_plate", (1, 0, 1), (15, 1, 15)), ("spruce_leaves", (0, 0, 0), (16, 16, 16))):
            z.writestr(f"assets/minecraft/blockstates/{name}.json", json.dumps({"variants": {"": {"model": f"minecraft:block/{name}"}}}))
            box = {"from": lo, "to": hi, "faces": {f: {"texture": "#all", **({"tintindex": 0} if "leaves" in name else {})} for f in FACES}}
            z.writestr(f"assets/minecraft/models/block/{name}.json", json.dumps({"textures": {"all": "block/stone"}, "elements": [box]}))
        z.writestr("assets/minecraft/textures/block/stone.png", png.getvalue())
    monkeypatch.setenv("MC_CLIENT_JAR", str(tmp_path / "client.jar"))


def test_slanted_pieces_are_listed_in_the_cells_they_cross(jar):
    w = World(-3, -62, 5, 8, -52, 16)
    w.box(-3, -62, 5, 8, -62, 16, "stone")
    F.bar(w, (-1.3, -60.2, 7.1), (4.6, -57.4, 12.9), .3, .2, "stone")                                            # 斜撑，穿过好几格
    F.affine(w, (1.2, -59.7, 9.3), (2.1, .6, .3), (0, .4, 0), (-.5, .2, 1.7), "stone")                           # 斜切的瓦片
    F.slab(w, (6.5, -56.6, 14.4), (1.2, .8, 1.1), "oak_pressure_plate", yaw=33)                                  # 模型只占盒子底下一层
    s = Scene.of(w)
    lo, hi, emat, mats, head, names = (s.S[i] for i in (9, 10, 14, 16, 18, 19))
    listed = {}                                                                                                  # {元素: 登记在哪几格}
    for c in map(tuple, np.argwhere(head)):
        k = head[c]
        while names[k] >= 0:
            listed.setdefault(int(names[k]), set()).add(c)
            k += 1
    M, t = affine(w.displays)
    first = len(lo) - len(w.displays)                                                                            # 方块的元素在前，细件的接在后头，这几样都是一件一个
    assert set(listed) == set(range(first, len(lo)))
    u = np.random.default_rng(1).random((4000, 3))
    for i, e in enumerate(range(first, len(lo))):
        p = u @ M[i].T + t[i] - s.o                                                                              # 盒子里随手撒的点，数到格子里
        assert {tuple(c) for c in np.unique(np.floor(p).astype(int), axis=0).tolist()} <= listed[e]
        assert max(np.linalg.norm(p - np.add(c, .5), axis=1).min() for c in listed[e]) < .95                     # 多登记的也得挨着：格心到盒子不过半条对角线
        own = np.concatenate([p, np.ones((len(p), 1))], 1) @ mats[emat[e]].T
        assert np.abs(own - u).max() < 1e-4
    assert lo[-1].tolist() == [.0625, 0, .0625] and hi[-1].tolist() == [.9375, .0625, .9375]


def test_leaves_with_a_colour_of_their_own_keep_it_as_pieces(jar):
    """云杉叶、桦叶的绿是写死的，做成细件真机里也是绿的；离线图照样要上色，不然满墙灰叶子"""
    w = World(0, 0, 0, 6, 6, 6)
    F.slab(w, (3.5, 3.5, 3.5), (1, 1, 1), "spruce_leaves")
    F.slab(w, (3.5, 1.5, 3.5), (1, 1, 1), "stone")
    s = Scene.of(w)
    look = lambda y: trace(.5, y, 3.5, 1., 0., 0., 99., False, False, s.S)[4:7]
    r, g, b = look(3.5)
    assert g > 2 * r and g > 2 * b
    assert len({round(float(v), 4) for v in look(1.5)}) == 1


def test_the_picture_uses_the_light_of_the_game(jar):
    """屋里靠门口漫进来的天光和灯，和 core/light.py 算的是同一张表"""
    w = World(0, 0, 0, 6, 6, 6)
    w.box(0, 0, 0, 6, 0, 6, "stone")
    w.box(1, 1, 1, 5, 4, 5, "stone")
    w.box(2, 1, 2, 4, 3, 4, "air")
    w.box(3, 1, 5, 3, 2, 5, "air")
    w.set(2, 1, 2, "light[level=9]")
    s = Scene.of(w)
    assert s.slight[0, 1, 0] == 1 and s.slight[3, 1, 4] == pytest.approx(.8 ** 2) and s.slight[2, 3, 2] < .8 ** 5 and s.slight[1, 1, 1] == 0
    assert s.blight[2, 1, 2] == 9 and s.blight[3, 1, 3] == 7
