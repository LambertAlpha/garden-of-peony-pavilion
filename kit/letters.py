"""匾联上的字：行楷，一笔一笔用细条拼成，像刻在板上的凸字。

游戏自带的文字是印刷体，排在匾上很死板。这里把字形离线拆成转了角度的细条，存在 data/letters.json；盖园子时照着摆，用不着字体文件。
添字、改字以后要重拆（字体用 macOS 自带的行楷，只取 WORDS 里这几十个字的样子）：

    uv run python -m kit.letters
"""

import json
import math
from pathlib import Path

import numpy as np
from numba import njit

from kit import fine as F

DATA = Path(__file__).parent / "data" / "letters.json"
FONT = ("Xingkai.ttc", 1)
WORDS = "牡丹亭翠軒閨塾池館濯纓水閣遠香堂聽雨不繫舟梅花觀後園畔芍藥闌邊朝飛暮捲雲霞絲風片煙波畫船廊金粉半零星蒼苔一青芭蕉葉上難留稍頭欲收"
WORDS += "某年春上巳同遊"                                   # 竹上题名（拾畫）
WORDS += "菴杜小姐神王玉天闕東嶽夫人南斗真妃道場"               # 梅花觀的門額、牌位、神龕、榜（鬧殤、秘議、魂遊）
_strokes = {}


def strokes(ch):
    """一个字拆成的细条 [(x, y, 长, 粗, 角度)]：字框是 0..1 的方格，y 朝上"""
    if not _strokes:
        _strokes.update(json.loads(DATA.read_text(encoding="utf-8")))
    if ch not in _strokes:
        raise KeyError(f"「{ch}」还没有字形：写进 kit/letters.py 的 WORDS，再跑 python -m kit.letters")
    return _strokes[ch]


def write(w, text, at, step, across, up, size, state, lift=.016, anchor=None):
    """写一行字。at 是头一个字的中心，step 是到下一个字中心的位移；across、up 是字的右方与上方（世界坐标的单位向量）；size 是字框的边长。
    least 是望得见就一定在的最远处，照字的大小分两档。像素照平常的屏幕算（1080 线、七十度视角，见 core/seen.py 的 SCALE）：
      字高的 110 倍以内，一笔不少：到那里一个字还有七个像素高，认得出，少一笔就成了错字；
      到 200 倍，只留各字打头最粗的三笔：一个字不到七个像素，本来就认不出，留几点墨，远看才不是一块空板。
    用长焦照、拿望远镜看，字比这大，后一档就看得出缺笔。真要从那么远看清的，写匾联的那一处自己把头一档放远（sites/mu_dan.py 的联）。
    one 是这一行字的号，同号的要在一齐在、要不在一齐不在（core/mount.py 的 _whole）；各字打头的三笔记负号"""
    at, step, across, up = (np.array(v, float) for v in (at, step, across, up))
    n0, bold = len(w.displays), []
    out = np.cross(across, up)
    for i, ch in enumerate(text):
        for k, (x, y, n, t, deg) in enumerate(strokes(ch)):
            a = math.radians(deg)
            d, v = across * math.cos(a) + up * math.sin(a), up * math.cos(a) - across * math.sin(a)
            c = at + step * i + (across * (x - .5) + up * (y - .5)) * size + out * .0009 * (k % 9)          # 交叠的笔画错开一线，不闪
            F.bar(w, c - d * n * size / 2, c + d * n * size / 2, t * size, lift, state, up=v, anchor=at + out * .3 if anchor is None else anchor)
            bold.append(k < 3)
    for d, b in zip(w.displays[n0:], bold, strict=True):
        d["least"], d["one"] = round((200 if b else 110) * size, 1), -(n0 + 1) if b else n0 + 1


# ─────────────────────────── 离线拆字 ───────────────────────────

@njit(cache=True)
def _score(m, left, q, spill, paint):
    """细条 q = (x, y, 半长, 半宽, 角) 新盖住多少笔画，溢出的倒扣"""
    c, s, n = math.cos(q[4]), math.sin(q[4]), 0.0
    ex, ey = abs(q[2] * c) + abs(q[3] * s), abs(q[2] * s) + abs(q[3] * c)
    for i in range(int(q[1] - ey), int(q[1] + ey) + 2):
        for j in range(int(q[0] - ex), int(q[0] + ex) + 2):
            u, v = (j + .5 - q[0]) * c + (i + .5 - q[1]) * s, (i + .5 - q[1]) * c - (j + .5 - q[0]) * s
            if abs(u) > q[2] or abs(v) > q[3]:
                continue
            if 0 <= i < m.shape[0] and 0 <= j < m.shape[1] and m[i, j]:
                n += left[i, j]
                if paint:
                    left[i, j] = 0
            else:
                n -= spill
    return n


@njit(cache=True)
def _depth(m, r):
    """笔画里每一点离边多远，最多数到 r"""
    d = np.zeros(m.shape)
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            if m[i, j]:
                d[i, j] = r
                for a in range(max(0, i - r), min(m.shape[0], i + r + 1)):
                    for b in range(max(0, j - r), min(m.shape[1], j + r + 1)):
                        if not m[a, b]:
                            d[i, j] = min(d[i, j], math.hypot(a - i, b - j))
    return d


@njit(cache=True)
def _next(m, left, d, spill):
    """眼下最划算的一条：先粗找，再一点点挪到最贴合"""
    best, top, wide = np.zeros(5), 0.0, 0.0
    for i in range(1, m.shape[0], 3):
        for j in range(1, m.shape[1], 3):
            if d[i, j] < 1.2 or not left[i, j]:
                continue
            for k in range(18):
                a = k * math.pi / 18
                c, s, e = math.cos(a), math.sin(a), [0, 0]
                for g in (0, 1):
                    while True:
                        n = (e[g] + 1) * (1 if g else -1)
                        p, r = int(i + .5 + n * s), int(j + .5 + n * c)
                        if not (0 <= p < m.shape[0] and 0 <= r < m.shape[1]) or d[p, r] < .6 * d[i, j]:
                            break
                        e[g] += 1
                q = np.array([j + .5 + (e[1] - e[0]) / 2 * c, i + .5 + (e[1] - e[0]) / 2 * s, (e[0] + e[1] + 1) / 2, d[i, j], a])
                v = _score(m, left, q, spill, False)
                if v > top:
                    best, top, wide = q, v, 1.12 * d[i, j] + .4          # 不许比这一笔更宽，免得一条横跨几笔
    for z in (4.0, 2.0, 1.0, .5):
        moved = True
        while moved and top > 0:
            moved = False
            for n in range(5):
                for g in (-1, 1):
                    q = best.copy()
                    q[n] += g * z * (math.pi / 90 if n == 4 else 1)
                    if q[2] >= .8 and .8 <= q[3] <= wide:
                        v = _score(m, left, q, spill, False)
                        if v > top + 1e-6:
                            best, top, moved = q, v, True
    return best, top


def carve(ch, font, R=140, most=90, spill=4.0):
    """一个字拆成最多 most 条，返回（细条, 与原字形的重合度）"""
    from PIL import Image, ImageDraw
    im = Image.new("L", (2 * R, 2 * R), 0)
    ImageDraw.Draw(im).text((R, R), ch, font=font, fill=255, anchor="mm")
    m = np.asarray(im) > 127
    (ys, xs), out = np.nonzero(m), []
    y, x = (ys.min() + ys.max() + 1) // 2, (xs.min() + xs.max() + 1) // 2
    m = np.ascontiguousarray(m[y - R // 2:y + R // 2, x - R // 2:x + R // 2][::-1])
    d, left, area = _depth(m, 16), m.astype(float), m.sum()
    while len(out) < most:
        q, v = _next(m, left, d, spill)
        if v < .001 * area:
            break
        _score(m, left, q, spill, True)
        out.append([round(float(t), 4) for t in (q[0] / R, q[1] / R, 2 * q[2] / R, 2 * q[3] / R)] + [round(math.degrees(q[4]), 1)])
    ij = np.stack(np.meshgrid(np.arange(R) + .5, np.arange(R) + .5), -1) / R
    got = np.zeros((R, R), bool)
    for px, py, n, t, deg in out:
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        got |= (abs((ij[..., 0] - px) * c + (ij[..., 1] - py) * s) <= n / 2) & (abs((ij[..., 1] - py) * c - (ij[..., 0] - px) * s) <= t / 2)
    return out, (got & m).sum() / (got | m).sum()


def _one(job):
    from PIL import ImageFont
    return carve(job[0], ImageFont.truetype(job[1], 134, index=FONT[1]))


def main():
    from multiprocessing import Pool
    path = next(p for d in ("/System/Library/AssetsV2", "/System/Library/Fonts", "/Library/Fonts") for p in Path(d).glob("**/" + FONT[0]))
    text = list(dict.fromkeys(WORDS))
    with Pool(4) as pool:
        got = pool.map(_one, [(ch, str(path)) for ch in text], chunksize=4)
    DATA.write_text("{\n" + ",\n".join(f"{json.dumps(c, ensure_ascii=False)}:{json.dumps(v, separators=(',', ':'))}" for c, (v, _) in zip(text, got)) + "\n}\n", encoding="utf-8")
    fit = [k for _, k in got]
    print(f"{len(text)} 字，每字平均 {np.mean([len(v) for v, _ in got]):.0f} 条；与字形重合平均 {np.mean(fit):.1%}，最差「{text[int(np.argmin(fit))]}」{min(fit):.1%}")


if __name__ == "__main__":
    main()
