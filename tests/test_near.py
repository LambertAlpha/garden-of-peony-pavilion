"""人走到哪里，细件就放到哪里：拿小解释器（game.py）把写进数据包的函数真的跑起来，一刻一刻地点数"""
import re

import numpy as np
import pytest
from conftest import PART
from game import Game, Thing
from test_mount import hall, piece

from core import mount, seen

SOON, REST = 40, mount.TURN * mount.REST                                                # 换了片、来去了人，这么多刻以内要收放妥当；什么都没变，隔这么多刻也重看一遍


class Watch(Game):
    """一座园子和里头的人。每过一刻点一遍数：一组要么整组在、要么不在，一件不重；在场的不超过上限"""

    def __init__(self, w, laid, room, fn=None):
        super().__init__(fn or mount.scans("peony", "peony"), laid.marks)
        self.w, self.o, self.laid, self.room, self.size = w, np.array(w.o), laid, room, {f"peony_g{g}": len(q) for g, q in enumerate(laid.team)}

    def enter(self, name, k):
        self.players.append(Thing("player", self.heart(k), name=name))
        return self.players[-1]

    def heart(self, k):
        """第 k 片的当中，世界坐标"""
        return tuple(self.laid.zones.heart[k] + self.o)

    def due(self, asked=()):
        """照各人站的地方，该在场的：{哪一组: 几件}。asked：{谁: 自己挑了第几张单子}"""
        who = lambda p: max(len(self.players), mount.LISTS[dict(asked).get(p.name, 1) - 1][1])
        ids = {int(i) for p in self.players for i in mount.here(self.laid, np.array(p.pos) + (0, seen.TALL, 0) - self.o, who(p))}
        return {t: n for (t, n), q in zip(self.size.items(), self.laid.team) if q[0] in ids}

    def wait(self, ticks=SOON):
        """过这么多刻。人数一变，最多 TURN 刻就看出来，从那以后上限就得守住"""
        for k in range(ticks):
            self.call("near/tick")
            there = self.pieces()
            assert all(self.size[t] == n for t, n in there.items()), "有一组放了不止一份，或者没有放齐"
            late = sum(self.size[e.data["g"]] for e in self.things if "peony_late" in e.tags)                                    # 等着收的旧的那一档不算
            assert not self.players or k < mount.TURN or there.total() - late <= self.room[mount.which(len(self.players))] * len(self.players), "超过了上限"
        return there

    def tables(self):
        """照函数里认的字母、记号上的标签数出来的，三张单子各一张表：(组, 片) 要不要"""
        zone, group = ([e for e in self.things if e.tags & t] for t in ({"peony_zone", "peony_pond", "peony_sky"}, {"peony_group"}))
        signs = [re.findall(r"\$\((\w)\)", " ".join(self.fn[f"near/{name}"])) for name, _ in mount.LISTS]
        return [np.array([[any(z.data[k] in g.tags for k in keys) for z in zone] for g in group]) for keys in signs]


@pytest.fixture(scope="module")
def small():
    """石屋里外撒几百件，院子当中一丛分远近两档；上限压得低，大半的片都要减"""
    (w, dist), r, c = hall(), np.random.default_rng(3), (20.8, 1.6, 20.8)
    for k in range(260):
        w.displays.append(piece(tuple(r.uniform(*((3.2, 1.2, 3.2), (10.6, 3.8, 10.6)) if k < 60 else ((1, 1.1, 14), (39, 4, 29)))), (.12 if k % 2 else .3,) * 3))
    w.displays += [piece(tuple(r.uniform(-1, 1, 3) + c)) | {"swap": (*c, 9)} for _ in range(12)]
    w.afar += [piece(tuple(r.uniform(-1, 1, 3) + c), (.6, .6, .6)) | {"swap": (*c, -9)} for _ in range(3)]
    with pytest.MonkeyPatch.context() as m:
        m.setattr(mount, "ROOM", (120, 70, 40))
        return w, mount.lay(w, "peony", dist), mount.ROOM


@pytest.fixture
def game(small):
    return Watch(*small)


ROOM, YARD, FAR, SKY = 0, 20, 60, -1                                                    # 屋里、院子近处、院子那一头、天上，各挑一片


def full_to_the_brim(game):
    """标签和表一格不差，件数都在上限以内；上限真的管着不少片"""
    n = np.array(list(game.size.values()))
    for got, want, most in zip(game.tables(), game.laid.sees, game.room):
        assert (got == want).all()
        assert .9 * most < (n @ got).max() <= most


def test_labels_say_what_the_table_says(game):
    full_to_the_brim(game)


def test_one_walks_everywhere(game):
    """地上天上一片一片走过去：走到哪里，在场的都正是该有的那些，放妥了就歇着"""
    me = game.enter("甲", ROOM)
    for k in range(0, len(game.laid.zones.heart), 3):
        me.pos = game.heart(k)
        assert game.wait() == game.due() and not game.scores["#todo", "peony.near"]
    for me.pos in ((38, 200, 2), (2, 200, 28)):                                         # 飞得老高，身边六格里没有片，就满园找最近的
        assert game.wait() == game.due()
    born = dict(game.born)
    game.wait(REST * 2)
    assert game.born == born                                                            # 站着不动，隔一会儿重看一遍，也不重放


def test_the_new_tier_comes_before_the_old_one_goes(game):
    """院子里那丛分远近两档：来回走，哪一刻都至少有一档在场，走定了只剩该有的那一档；从前先收后放，远处的柳和竹会闪一下"""
    pair = [f"peony_g{g}" for g, q in enumerate(game.laid.team) if "swap" in mount.pieces(game.w)[q[0]]]
    spot = np.array([20.8, 0, 20.8])
    near, far = (min(range(game.laid.zones.low), key=lambda k: abs(np.linalg.norm(game.laid.zones.heart[k] - spot) - r)) for r in (3, 14))
    me, both = game.enter("甲", near), 0
    assert set(pair) & set(game.wait())
    for k in (far, near) * 3:
        me.pos = game.heart(k)
        for _ in range(SOON):
            there = {t for t in game.wait(1) if t in pair}
            assert there
            both += len(there) > 1
        assert game.pieces() == game.due()
    assert both


def test_two_together_share_one_set(game):
    a, b = game.enter("甲", YARD), game.enter("乙", YARD)
    assert game.wait() == game.due() != {}
    assert all(game.born[t] == n for t, n in game.size.items() if game.born[t])          # 每一组只放过一回
    a.pos = b.pos = game.heart(ROOM)
    assert game.wait() == game.due()


def test_the_count_can_tell_two_from_one(small):
    """把「放过了就不再放」那一句拿掉，两个人站在一处就该放出两份：上面那条真的看得出来"""
    fn = mount.scans("peony", "peony")
    fn["near/on"] = [c for c in fn["near/on"] if "return" not in c]
    game = Watch(*small, fn=fn)
    game.enter("甲", YARD), game.enter("乙", YARD)
    with pytest.raises(AssertionError, match="不止一份"):
        game.wait()


def test_two_apart_each_have_their_own(game):
    a, b = game.enter("甲", ROOM), game.enter("乙", FAR)
    assert game.wait() == game.due()
    for k in (FAR - 1, YARD, ROOM):                                                     # 乙往甲那头走，碰到一处
        b.pos = game.heart(k)
        assert game.wait() == game.due()
    a.pos = game.heart(SKY)
    assert game.wait() == game.due()


def test_more_come_and_some_go(game):
    """人少的时候放得多，来的人多了各人少放，走剩一个又放回来"""
    seen_, alone = [], None
    for n, name in enumerate("甲乙丙丁戊己庚", 1):
        game.enter(name, YARD)
        assert game.wait() == game.due()
        alone = alone or game.pieces()
        seen_.append(game.pieces().total())
        assert seen_[-1] <= mount.ROOM[mount.which(n)] and (n not in (3, 5)) == (seen_[-1] == seen_[max(n - 2, 0)])   # 头一张用到两个人，第二张用到四个人
    for name in "乙丙丁戊己庚":
        game.players.remove(next(p for p in game.players if p.name == name))
        assert game.wait() == game.due()
    assert game.pieces() == alone and len(game.players) == 1


def test_all_go_and_come_back(game):
    """人都走了，放出来的跟着地块存起来；回到老地方不重放，回到别处就换一套"""
    game.enter("甲", YARD)
    before, born = game.wait(), dict(game.born)
    for away in (1, 7, 300):                                                            # 掉线一下就回来；走开很久才回来
        game.players.clear()
        assert game.wait(away) == before
        game.enter("甲", YARD)
        assert game.wait() == before and game.born == born
    game.players.clear()
    game.wait()
    game.enter("甲", FAR)
    assert game.wait() == game.due() != before
    game.players.clear()
    game.reach = lambda at: True                                                        # 人刚走，地块还没有收起来：都收掉
    assert game.wait() == {}
    game.enter("乙", ROOM)
    assert game.wait() == game.due()


def test_what_loads_late_is_not_forgotten(game):
    """刚进来时近处的地块先载入，远处的晚些；一个刚走、另一个回到他从前站的那一片，人数和片都没有变：隔一会儿重看一遍，都补得上"""
    game.enter("甲", YARD)
    game.reach = lambda at: at[0] < 20
    assert 0 < game.wait().total() < sum(game.due().values())
    game.reach = lambda at: True
    assert game.wait(REST + SOON) == game.due()
    game.players[:] = [Thing("player", game.heart(FAR), name="乙")]
    assert game.wait() == game.due()
    game.players[:] = [Thing("player", game.heart(YARD), name="甲")]
    assert game.wait(REST + SOON) == game.due()


def test_each_may_ask_for_less(game):
    """/trigger peony.fine：电脑吃力的自己挑短些的单子，别人照旧；人多了大家都短，挑了长的也不多放；重看多少回都记得"""
    game.enter("甲", YARD), game.enter("乙", FAR)
    all_ = game.wait()
    for n in (3, 2, 1):
        game.scores["甲", "peony.fine"] = n
        assert game.wait() == game.due({"甲": n}) and game.scores["甲", "peony.pick"] == n and ("甲", "peony.fine") not in game.scores
        assert (game.pieces() == all_) == (n == 1)
    game.scores["甲", "peony.fine"] = 2
    for name in "丙丁戊":
        game.enter(name, YARD)
        assert game.wait(REST + SOON) == game.due({"甲": 2})


def test_the_real_garden(garden, laid):
    """真园子的摆法（抽一部分）也走几处：一个人，再陆续来人，换两回单子"""
    game, n = Watch(garden.w, laid, [q * PART for q in mount.ROOM]), len(laid.zones.heart)
    full_to_the_brim(game)
    me = game.enter("甲", 0)
    for k in range(0, n, n // 6):
        me.pos = game.heart(k)
        assert game.wait(60) == game.due()
    for name in "乙丙丁戊己":
        game.enter(name, n // 3)
    assert game.wait(60) == game.due()
    for name in "己戊":
        game.players.remove(next(p for p in game.players if p.name == name))
    assert game.wait(60) == game.due()
