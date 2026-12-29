"""几处都要用的小工具：转法换来换去不走样，噪声不出格，按份额挑料"""
import numpy as np
import pytest

from core import noise, rand, turn


def test_a_turn_comes_back_the_same():
    """旋转矩阵换成四元数再换回来还是它，绕哪根轴、转多少度都一样"""
    q = np.concatenate([[(*np.eye(3)[i] * np.sin(a / 2), np.cos(a / 2)) for i in range(3) for a in np.radians((0, 90, 120, 180, 270))], rand.rng("转").normal(size=(3000, 4))])
    R = turn.matrices(q / np.linalg.norm(q, axis=1)[:, None])
    assert np.abs(turn.matrices(turn.quats(R)) - R).max() < 1e-12


@pytest.mark.parametrize("shape", [(90,), (40, 30), (20, 12, 16)])
def test_noise_is_smooth_and_stays_in_range(shape):
    """一到三维同一个算法：不越界，隔一格差不了多少"""
    v = noise.grid(rand.rng("噪", shape), shape, 4., -1)
    assert v.shape == shape and v.min() >= -1 and v.max() <= 1
    assert max(np.abs(np.diff(v, axis=k)).max() for k in range(v.ndim)) <= 2 * 1.5 / 4


def test_noise_by_the_point_does_not_depend_on_the_order():
    """逐点取的噪声：先走到哪儿都一样，格点上不断开"""
    f, g, at = noise.point("片", 2.5), noise.point("片", 2.5), [(x * .37 - 8, x * .61 - 11) for x in range(60)]
    assert [f(*p) for p in at] == [g(*p) for p in reversed(at)][::-1]
    assert all(0 <= f(*p) <= 1 and abs(f(2.5 * k - 1e-6, 1.3) - f(2.5 * k + 1e-6, 1.3)) < 1e-6 for k, p in enumerate(at))


def test_picking_follows_the_shares():
    """多少份就挑中多少成；挑一回只抽一个数，改了份额，后头的布置不跟着跑位"""
    r, mix = rand.rng("挑"), (("石", 5), ("苔", 3), (None, 2))
    got = [rand.pick(r, mix) for _ in range(20000)]
    assert all(abs(got.count(k) / len(got) - v / 10) < .015 for k, v in mix)
    a, b = rand.rng("挑"), rand.rng("挑")
    rand.pick(a, mix)
    b.random()
    assert a.random() == b.random()
