"""导出的命令重放一遍，必须和内存里的园子一格不差"""
import json
import re

import numpy as np

from checks import tour
from config import site_plan as P
from core import export, steps
from core import states as S
from core.world import World

FILL = re.compile(r"^(fill|setblock) (-?\d+) (-?\d+) (-?\d+)(?: (-?\d+) (-?\d+) (-?\d+))? ([^\s{]+)")


def replay(cmds, w):
    ids, g = {}, np.zeros(w.g.shape, np.int32)
    for c in cmds:
        m = FILL.match(c)
        if not m:
            continue
        a = [int(v) for v in m.group(2, 3, 4)]
        b = [int(v) for v in m.group(5, 6, 7)] if m.group(5) else a
        s = ids.setdefault(S.canon(m.group(8)), len(ids))
        i, j = [v - o for v, o in zip(a, w.o)], [v - o + 1 for v, o in zip(b, w.o)]
        assert (b[0] - a[0] + 1) * (b[1] - a[1] + 1) * (b[2] - a[2] + 1) <= export.LIMIT
        g[i[0]:j[0], i[1]:j[1], i[2]:j[2]] = s
    return g, list(ids)


def test_replay_matches_memory(garden):
    w = garden.w
    g, names = replay(export.commands(w), w)
    have = np.array([S.canon(p) for p in w.pal])[w.g]
    assert (np.array(names)[g] == have).all()


def test_vines_go_in_from_the_top(garden):
    ys = [int(c.split()[2]) for c in export.commands(garden.w) if " vine[" in c]
    assert ys == sorted(ys, reverse=True)


def test_datapack_is_complete(garden, tmp_path):
    n, _ = export.to_datapack(garden.w, P, tmp_path / "pack")
    fn = tmp_path / "pack" / "data" / "peony" / "function"
    names = {f.stem for f in fn.iterdir()}
    assert {"build", "place", "biome", "done", "hello", "morning", "dusk", "rain"} <= names
    laid = [f.read_text(encoding="utf-8").splitlines() for f in sorted((tmp_path / steps.PARTS / "data/peony/function/p").iterdir())]          # 分成一份一份放，每份末尾另有几条叫下一份的
    assert n <= sum(map(len, laid)) < n + 9 * len(laid) and max(map(len, laid)) < 1_000_000                      # 一个函数最多放宽到一百万条
    start = (fn / "start.mcfunction").read_text(encoding="utf-8")
    assert "maxCommandChainLength 1000000" in start and "function peony:place" in start          # 上限要在上一个函数里放宽


def test_tour_visits_every_place(garden, dist, tmp_path):
    stops = tour.stops(garden, dist)
    assert [s[0] for s in stops] == [k for k, *_ in P.TOUR] and {s[0] for s in stops} == {*P.BY_KEY, "yuan_men"}
    export.to_datapack(garden.w, P, tmp_path / "pack", stops)
    fn = tmp_path / "pack" / "data" / "peony" / "function"
    called = re.findall(r"function peony:(\S+)", (fn / "next.mcfunction").read_text(encoding="utf-8"))
    assert len(called) == len(stops) and all((fn / f"{c}.mcfunction").exists() for c in called)


def test_the_tour_says_which_places_are_not_in_the_play():
    """借名、补建的那几处，念完题名当场说明白；原文里有的不说。走到跟前的人不会去翻文档"""
    files, *_ = export.contents(World(0, P.YMIN, 0, 15, -49, 15), P, [(*q, (0, -60, 0, 0, 0), None) for q in P.TOUR])
    said = lambda key: json.loads(files[f"data/peony/function/to/{key}.mcfunction"][-2].split(" @s ", 1)[1])["text"].strip()
    quoted = {k: bool(scene) for k, *_, scene in P.TOUR}
    assert {s.source for s in P.BY_KEY.values()} == {"原文", *export.NOTE}
    for key, s in P.BY_KEY.items():
        note = export.NOTE.get(s.source)
        assert said(key).endswith(f"（{note[not quoted[key]]}）") if note else not any(v in said(key) for q in export.NOTE.values() for v in q), key


def test_the_tour_points_to_the_next_place():
    """每一站说清第几处、下一处往哪边走几步；能往回；走完说一声"""
    at = (0, -60, 0, 0, 0)
    out = export.tour([("a", "甲", "", "", at, (35, 100.)), ("b", "乙", "句。", "驚夢", at, (101, -170.)), ("c", "丙", "", "", at, None)], P.SPAWN)
    text = {k: [json.loads(c.split(" @s ", 1)[1]) for c in out[f"to/{k}"] if c.startswith("tellraw")] for k in "abc"}
    assert [q[0]["text"] for q in text.values()] == ["一／三　甲", "二／三　乙　句。《驚夢》", "三／三　丙"]
    assert [q[1]["extra"][0]["text"].strip() for q in text.values()] == ["往下是乙，往右手邊走三十五步", "往下是丙，掉過頭走一百零一步", "遊線到此，再點就從頭走起"]
    assert [q["clickEvent"]["value"] for q in text["b"][1]["extra"][1:]] == ["/trigger peony.go set 2", "/trigger peony.go"]
    assert [export.han(n) for n in (3, 10, 14, 20, 22, 100, 110, 256)] == ["三", "十", "十四", "二十", "二十二", "一百", "一百一十", "二百五十六"]
