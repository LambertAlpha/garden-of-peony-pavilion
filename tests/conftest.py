import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
PART = 1 / 8                                          # 细件的摆法只抽八分之一来验，整园算一遍要几分钟


@pytest.fixture(scope="session")
def garden():
    """整座园子只建一次（约一分钟），各项验收共用"""
    from garden import make
    return make(quiet=True)


@pytest.fixture(scope="session")
def dist(garden):
    """走得到的格子 {(x, z, 脚底高×16): 步数}，大门外那一片也在里头"""
    from checks.report import afoot
    return afoot(garden)


@pytest.fixture(scope="session")
def laid(garden, dist):
    """细件的摆法（抽一部分）：哪几件一组，每组从哪几片望得见"""
    from core import mount
    return mount.lay(garden.w, "peony", dist, PART)
