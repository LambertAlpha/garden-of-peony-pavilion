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

    def __init__(self, w, laid, room, fn=None, clock=False):
        """clock：照真的来，跟得上才一档一档往上添；平时不看钟，一来人就算跟得上，只看放得对不对"""
        fn = dict(fn or mount.scans("peony", "peony"))
        if not clock:
            fn["near/clock"] = [f"scoreboard players set #{k} peony.near {v}" for k, v in (("level", 1), ("rest", mount.REST), ("beat", -100000))]
        super().__init__(fn, laid.marks)
        self.call("near/still")                                                         # 载入数据包时叫的
        self.w, self.o, self.laid, self.room, self.size = w, np.array(w.o), laid, room, {f"peony_g{g}": len(q) for g, q in enumerate(laid.team)}

    def enter(self, name, k):
        self.players.append(Thing("player", self.heart(k), name=name))
        return self.players[-1]

    def heart(self, k):
        """第 k 片的当中，世界坐标"""
        return tuple(self.laid.zones.heart[k] + self.o)

    def due(self, asked=()):
        """照各人站的地方，该在场的：{哪一组: 几件}。asked：{谁: 自己挑了第几张单子}"""
        least = lambda p: max(dict(asked).get(p.name, 1), self.scores["#level", "peony.near"]) - 1
        ids = {int(i) for p in self.players for i in mount.here(self.laid, np.array(p.pos) + (0, seen.TALL, 0) - self.o, len(self.players), least(p))}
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
        """照函数里认的字母、记号上的标签数出来的，几张单子各一张表：(组, 片) 要不要"""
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
        m.setattr(mount, "ROOM", (120, 90, 70, 40, 25))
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
    """把「放过了就贴个标签」那一句拿掉，同一组会一刻一刻地重放：上面那条真的看得出来"""
    fn = mount.scans("peony", "peony")
    fn["near/on"] = [c for c in fn["near/on"] if "tag @s add" not in c]
    game = Watch(*small, fn=fn)
    game.enter("甲", YARD), game.enter("乙", YARD)
    with pytest.raises(AssertionError, match="不止一份"):
        game.wait()


def test_no_tick_puts_out_too_much(small, monkeypatch):
    """一刻只放这么多件，多出来的留到下一刻：换到一处新地方，也不会有哪一刻特别长。最后那一组可以超出一点，不拆开放"""
    monkeypatch.setattr(mount, "PACE", 15)
    monkeypatch.setattr(mount, "ROOM", small[2])
    game, there = Watch(*small), [0]
    game.enter("甲", YARD)
    for _ in range(SOON):
        there.append(game.wait(1).total())
    steps = np.diff(there)
    assert game.pieces() == game.due() and 15 <= steps.max() < 15 + max(game.size.values()) and (steps > 0).sum() > 3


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
        assert seen_[-1] <= game.room[mount.which(n)] and (n not in (2, 3, 5)) == (seen_[-1] == seen_[max(n - 2, 0)])   # 两个人、三个人、五个人的时候各短一截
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
    for n in (5, 4, 3, 2, 1):
        game.scores["甲", "peony.fine"] = n
        assert game.wait() == game.due({"甲": n}) and game.scores["甲", "peony.pick"] == n and ("甲", "peony.fine") not in game.scores
        assert (game.pieces() == all_) == (n <= 3)                                          # 两个人本来就用第三张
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


@pytest.fixture
def clocked(small):
    return Watch(*small, clock=True)


def level(game):
    return game.scores["#level", "peony.near"]


def climb(game, most=600):
    """走到放齐为止，返回一路上经过的单子"""
    seen_ = []
    for _ in range(most):
        game.wait(1)
        seen_ += [level(game)] * (not seen_ or level(game) != seen_[-1])
    return seen_


def test_fills_up_step_by_step_while_the_server_keeps_up(clocked):
    """刚进来只放最要紧的，跟得上才一档一档添，添满为止；每一档都不超过那一档的上限"""
    clocked.enter("甲", YARD)
    n = len(mount.LISTS)
    for k in range(n, 0, -1):
        for _ in range(200):
            there = clocked.wait(1)
            if level(clocked) < k:
                break
            assert there.total() <= clocked.room[k - 1] or k == n
        assert level(clocked) == max(k - 1, 1)
    assert clocked.wait() == clocked.due()


def test_a_slow_server_is_never_given_more(clocked):
    """一刻要一百五十毫秒：一直只放最要紧的那些，走到哪里都是"""
    clocked.ms = 150
    me = clocked.enter("甲", ROOM)
    assert climb(clocked) == [len(mount.LISTS)]
    me.pos = clocked.heart(YARD)
    assert 0 < clocked.wait().total() <= clocked.room[-1]


def test_steps_back_when_it_falls_behind(clocked):
    """放满以后慢下来：退到跟得上为止；好了先等一阵再试，试了又慢，等得更久"""
    clocked.enter("甲", YARD)
    climb(clocked)
    assert level(clocked) == 1
    clocked.ms = 150
    assert climb(clocked, 20 * mount.TURN) == [1, 2, 3, 4, 5]
    clocked.ms, wait = 50, clocked.scores["#wait", "peony.near"]
    assert climb(clocked, wait * mount.LOOK * mount.TURN - 40) == [5]
    assert climb(clocked, 80) == [5, 4]
    clocked.ms = 150
    climb(clocked, 6 * mount.TURN)
    assert level(clocked) == 5 and clocked.scores["#wait", "peony.near"] > wait


def test_a_pause_is_not_slowness(clocked):
    """单人游戏按了暂停，刻不走，钟照走：只当这一回没看准，不收东西"""
    clocked.enter("甲", YARD)
    climb(clocked)
    clocked.now += 30000
    assert climb(clocked, 40) == [1]


def test_the_border_is_put_back(clocked):
    """拿世界边界当钟：园里有人才走，走到头重新上，人走光了复原，下回来人从最短的单子放起"""
    clocked.enter("甲", YARD)
    wide = clocked.run("worldborder get")
    for _ in range(3 * mount.SPAN // 50):
        clocked.wait(1)
        assert wide - mount.SPAN <= clocked.run("worldborder get") <= wide
    assert level(clocked) == 1
    clocked.players.clear()
    clocked.wait()
    assert clocked.run("worldborder get") == wide and level(clocked) == len(mount.LISTS)


def test_a_border_in_use_is_left_alone(clocked):
    """别人划了边界：一格也不动它，也就没有钟可看，照第二张单子放"""
    clocked.wall = (5000,) * 2 + (0, 0)
    clocked.enter("甲", YARD)
    assert climb(clocked)[-1] == 2 and clocked.wall == (5000, 5000, 0, 0)
