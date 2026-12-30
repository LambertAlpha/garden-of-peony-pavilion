"""一个小小的命令解释器，把 core/mount.py 的 scans() 写出来的函数真的跑起来。只认那里头用到的几种命令，别的一概报错。

照 1.21.4 的规矩：execute 每一环都替每个人把要选的全选好，才轮到下一环，末尾那一句最后才一个一个地跑；return 只出当前这个函数；
x、z 写成整数的自己挪半格；地块收起来了，里头的东西谁也选不到，记分板和仓库里的还在。
"""

import json
import math
import re
from collections import Counter
from copy import deepcopy

SNBT = re.compile(r"""'([^']*)'|"[^"]*"|(-?\d[\d.]*)[bfd]?(?=[,\]}])|(\w+)""")


def snbt(text):
    """解一段 SNBT：改写成 JSON 再读"""
    return json.loads(SNBT.sub(lambda m: json.dumps(m[1]) if m[1] is not None else m[2] or (json.dumps(m[3]) if m[3] else m[0]), text))


def place(words):
    """命令里的三个坐标 → 游戏里真正的位置"""
    return tuple(float(v) + .5 * (i != 1 and "." not in v) for i, v in enumerate(words))


def dig(d, path):
    """照 g.n8[0] 这样的写法往里找，没有就是 None"""
    for k in re.findall(r"[^.\[\]]+", path):
        d = d.get(k) if isinstance(d, dict) else d[int(k)] if isinstance(d, list) and int(k) < len(d) else None
    return d


class Thing:
    def __init__(self, kind, pos, tags=(), data=None, name=None):
        self.kind, self.pos, self.tags, self.data, self.name = kind, tuple(pos), set(tags), data or {}, name


class Return(Exception):
    pass


class Game:
    """fn 是 {函数名: 命令}，marks 是立记号的命令。players 里是人，things 里是记号和放出来的细件；born 数着带哪个标签的细件一共放过几件；
    reach 说哪一处的地块载入了，平时是有人在就都载入了"""

    def __init__(self, fn, marks):
        self.fn, self.players, self.things, self.scores, self.store, self.born = fn, [], [], {}, {}, Counter()
        self.reach = lambda at: bool(self.players)
        self.now, self.ms, self.wall = 0, 50, (59999968,) * 2 + (0, 0)                # 钟走到几毫秒；一刻要几毫秒；世界边界：(从几格宽, 到几格宽, 几时起, 用几毫秒)
        for m in marks:
            self.run(m)

    def pieces(self):
        """在场的细件：{哪一组: 几件}"""
        return Counter(t for e in self.things if e.kind == "block_display" for t in e.tags if t != "peony")

    def call(self, name, me=None, at=(0, 0, 0), args=None):
        self.now += self.ms * (name == "near/tick")
        try:
            for c in self.fn[name]:
                self.run(re.sub(r"\$\((\w+)\)", lambda m: args[m[1]], c[1:]) if c[0] == "$" else c, me, at)
        except Return:
            pass

    def run(self, line, me=None, at=(0, 0, 0)):
        """走一句，返回它的结果；没办成就是 0"""
        word, *q = line.split(" ")
        return getattr(self, "_" + word)(q, me, at) or 0

    def pick(self, sel, me, at):
        who, _, rest = sel.rstrip("]").partition("[")
        got = self.players if who == "@a" else [me] if who == "@s" else [e for e in self.things if self.reach(e.pos)]
        near, most = who == "@n", 1 if who == "@n" else None
        if rest.startswith("scores={"):                               # 只用到「某一栏不小于几」
            what, least = rest.removeprefix("scores={").rstrip(".}").split("=")
            return [e for e in got if self.scores.get((e.name, what), 0) >= int(least)]
        for k, v in (o.split("=", 1) for o in rest.split(",") if o):
            no, v = v[0] == "!", v.lstrip("!")
            if k in ("sort", "limit"):
                near, most = near or v == "nearest", int(v) if k == "limit" else most
            else:                                                     # 放进来的人都算在园里
                fits = {"type": lambda e: e.kind == v, "tag": lambda e: v in e.tags, "distance": lambda e: math.dist(e.pos, at) <= float(v[2:]), "predicate": lambda e: True}[k]
                got = [e for e in got if fits(e) != no]
        return (sorted(got, key=lambda e: math.dist(e.pos, at)) if near else list(got))[:most]

    def score(self, q, me):
        return me.name if q[0] == "@s" else q[0], q[1]

    def test(self, q, me, at):
        if q[0] == "entity":
            return len(self.pick(q[1], me, at))
        if q[0] == "data":
            return dig(self.store, q[3]) is not None
        a = self.scores.get(self.score(q[1:3], me))
        if q[3] in ("=", ">="):
            b = self.scores.get(self.score(q[4:6], me))
            return None not in (a, b) and (a == b or q[3] == ">=" and a > b)
        lo, _, hi = q[4].partition("..") if ".." in q[4] else (q[4], "", q[4])
        return a is not None and float(lo or "-inf") <= a <= float(hi or "inf")

    def _execute(self, q, me, at):
        src, into, out = [(me, at)], None, []
        while q:
            word, *q = q
            if word == "run":
                out, q = [(m, self.run(" ".join(q), m, p)) for m, p in src], []
            elif word in ("as", "at"):
                sel, *q = q
                src = [(e, p) if word == "as" else (m, e.pos) for m, p in src for e in self.pick(sel, m, p)]
            elif word == "store":                                     # store result score 谁 哪一栏
                into, q = q[2:4], q[4:]
            else:
                n = {"entity": 2, "data": 4, "score": 5 if q[3:4] == ["matches"] else 6}[q[0]]
                hit, q = [(s, self.test(q[:n], *s)) for s in src], q[n:]
                src, out = [s for s, v in hit if bool(v) == (word == "if")], [(m, v if word == "if" else not v) for (m, _), v in hit]
        for m, v in out if into else ():
            self.scores[self.score(into, m)] = int(v)
        return out[-1][1] if out else 0

    def _scoreboard(self, q, me, at):
        _, do, *q = q
        if do in ("reset", "enable"):
            for e in self.pick(q[0], me, at) if do == "reset" else ():
                self.scores.pop((e.name, q[1]), None)
            return
        k, was = self.score(q, me), self.scores.get(self.score(q, me), 0)
        other = self.scores.get(self.score(q[3:], me), 0) if do == "operation" else int(q[2])
        done = {">": max(was, other), "+=": was + other, "-=": was - other, "/=": was // (other or 1)}.get(q[2], other) if do == "operation" else 0
        self.scores[k] = {"set": other, "add": was + other, "remove": was - other, "operation": done}[do]

    def _data(self, q, me, at):
        do, q0, where, path, *q = q
        if do == "get":
            return next((int(dig({"data": e.data}, path)) for e in self.pick(where, me, at)), 0) if q0 == "entity" else int(dig(self.store, path) or 0)
        up, _, last = path.rpartition(".")
        d, (last, *i) = dig(self.store, up) if up else self.store, re.findall(r"[^\[\]]+", last)
        if do == "remove":
            d[last].pop(int(i[0])) if i else d.pop(last, None)
        elif q[1] == "value" or self.pick(q[3], me, at):              # set value 什么，或者 set from entity 谁 哪里；一个也没挑到，就什么都不改
            d[last] = q[2] if q[1] == "value" else deepcopy(dig({"data": self.pick(q[3], me, at)[0].data}, q[4]))

    def _function(self, q, me, at):
        name, *q = q
        args = None if not q else dig(self.store, q[3]) if q[1] == "storage" else next((dig({"data": e.data}, q[3]) for e in self.pick(q[2], me, at)), None)
        if args or not q:                                             # 要的参数没有，就叫不动
            self.call(name.removeprefix("peony:"), me, at, args)

    def _worldborder(self, q, me, at):
        a, b, start, long = self.wall
        size = a + (b - a) * min((self.now - start) / long, 1) if long else b
        if q[0] == "set" and float(q[1]) != size:
            self.wall = size, float(q[1]), self.now, int(q[2]) * 1000 if q[2:] else 0
        return int(size + .5)

    def _return(self, *_):
        raise Return

    def _tag(self, q, me, at):
        for e in self.pick(q[0], me, at):
            getattr(e.tags, {"add": "add", "remove": "discard"}[q[1]])(q[2])

    def _kill(self, q, me, at):
        gone = self.pick(q[0], me, at)
        self.things = [e for e in self.things if e not in gone]

    def _summon(self, q, *_):
        d = snbt(" ".join(q[4:]))
        self.things.append(Thing(q[0], place(q[1:4]), d["Tags"], d.get("data")))
        self.born.update(self.things[-1].tags if q[0] == "block_display" else ())
