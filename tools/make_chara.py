"""馬の代わりのキャラクター案（20x20・4コマ）を作って design/characters.js に書き出す。

使い方:  python tools/make_chara.py   → design/characters.js と tools/preview_chara.png
しくみ:  make_horse.py と同じく、丸・楕円・棒で部品を塗ってから縮め、輪郭と陰を付ける。
         頭を大きく・脚を短くしたデフォルメ（小さくても何の動物か分かるように）。
"""
import math, json, os
import numpy as np
from PIL import Image

import make_horse as mh  # 塗る道具（Canvas）と縮める処理を使い回す

N, S = 20, 8
FR = 4
GROUND = 62.0

# 役割：0透明 1輪郭 2明るい所 3地の色 4影 5白い所 6差し色（くちばし・鼻・脚など） 7目・鼻の黒 8勝負服の色 9勝負服の影
OUT, HI, BASE, SH, WHITE, ACC, DARK, SILK, SSH = 1, 2, 3, 4, 5, 6, 7, 8, 9


def finish(lab):
    n = lab.shape[0]
    L = lab.tolist()
    o = [row[:] for row in L]
    for y in range(n):
        for x in range(n):
            k = L[y][x]
            if k == BASE:
                above = L[y - 1][x] if y > 0 else 0
                below = L[y + 1][x] if y + 1 < n else 0
                if above == 0:
                    o[y][x] = HI
                elif below in (0, ACC):
                    o[y][x] = SH
            elif k == SILK:
                below = L[y + 1][x] if y + 1 < n else 0
                if below != SILK:
                    o[y][x] = SSH
    res = [row[:] for row in o]
    for y in range(n):
        for x in range(n):
            if L[y][x] in (0, DARK):
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + dx, y + dy
                if not (0 <= xx < n and 0 <= yy < n) or L[yy][xx] == 0:
                    res[y][x] = OUT
                    break
    return np.array(res)


def legs4(c, t, hips, shoulders, length, r, col, bound=True, far_col=None):
    """4本脚。bound=True はうさぎ跳びのように前2本・後2本がそろう走り（犬）"""
    out = []
    for i, (jx, jy, ph) in enumerate([(hips[0], hips[1], 0.0), (hips[0] - 2, hips[1], 0.12 if bound else 0.5),
                                       (shoulders[0], shoulders[1], 0.5), (shoulders[0] - 2, shoulders[1], 0.62 if bound else 0.0)]):
        a = 2 * math.pi * (t + ph)
        fx = jx + 7 * math.cos(a)
        fy = min(GROUND, jy + length - 4 * max(0, math.sin(a)))
        out.append((i % 2 == 1, jx, jy, fx, fy))
    for far, jx, jy, fx, fy in sorted(out, key=lambda v: not v[0]):
        c.capsule(jx, jy, fx, fy, r, r * 0.9, (far_col or col) if far else col)


def legs2(c, t, hip, length, r, col, stride=8, lift=5):
    for ph in (0.5, 0.0):
        a = 2 * math.pi * (t + ph)
        fx = hip[0] + stride * math.cos(a)
        fy = min(GROUND, hip[1] + length - lift * max(0, math.sin(a)))
        kx = (hip[0] + fx) / 2 + 2.5
        ky = (hip[1] + fy) / 2
        c.capsule(hip[0], hip[1], kx, ky, r, r, col)
        c.capsule(kx, ky, fx, fy, r, r, col)
        c.capsule(fx, fy, fx + 3.5, fy, r * 0.8, r * 0.8, col)


def dog(t):
    c = mh.Canvas(N, S)
    b = 2.0 * math.sin(2 * math.pi * t)
    st = 1.5 * math.cos(2 * math.pi * t)  # 伸び縮み
    legs4(c, t, (20 - st, 44 + b), (38 + st, 44 + b), 16, 3.2, BASE, far_col=SH)
    tw = 3 * math.sin(2 * math.pi * t * 2)
    c.ellipse(11 - st, 28 + b + tw * 0.3, 5.5, 5.5, BASE)           # 巻いたしっぽ
    c.ellipse(11 - st, 28 + b + tw * 0.3, 2.2, 2.2, WHITE, light=False)
    c.ellipse(29, 39 + b, 15 + st, 9, BASE)                         # 胴
    c.ellipse(31, 44 + b, 10, 4, WHITE, light=False)                 # おなか
    c.polygon([(40, 33 + b), (47, 32 + b), (46, 40 + b), (39, 40 + b)], SILK)  # 首輪（勝負服の色）
    hy = 26 + b * 1.2
    c.ellipse(48, hy, 11, 10, BASE)                                 # 頭
    c.polygon([(40, hy - 6), (42, hy - 17), (48, hy - 8)], BASE)     # 耳
    c.polygon([(50, hy - 8), (55, hy - 17), (57, hy - 5)], BASE)
    c.ellipse(57, hy + 4, 6.5, 4.5, WHITE, light=False)              # 口のまわり
    c.ellipse(62, hy + 2, 2.2, 2.0, DARK, light=False)               # 鼻
    c.ellipse(51, hy - 1, 1.8, 2.2, DARK, light=False)               # 目
    return c


def pig(t):
    c = mh.Canvas(N, S)
    b = 1.6 * abs(math.sin(2 * math.pi * t))
    legs4(c, t, (20, 46 - b), (40, 46 - b), 13, 3.6, BASE, bound=False, far_col=SH)
    c.ellipse(29, 38 - b, 18, 13, BASE)                              # 胴
    c.ellipse(9, 33 - b, 3, 3, BASE)                                 # しっぽ
    c.polygon([(18, 27 - b), (30, 26 - b), (31, 50 - b), (19, 50 - b)], SILK)  # 腹巻き
    hy = 32 - b
    c.ellipse(48, hy, 11, 10, BASE)                                  # 頭
    c.polygon([(41, hy - 7), (40, hy - 15), (48, hy - 9)], BASE)      # 耳
    c.ellipse(59, hy + 2, 4.5, 5.5, ACC, light=False)                # 鼻
    c.ellipse(58, hy + 0.5, 1, 1.4, DARK, light=False)
    c.ellipse(60.5, hy + 3.5, 1, 1.4, DARK, light=False)
    c.ellipse(50, hy - 3, 1.8, 2.0, DARK, light=False)               # 目
    return c


def ostrich(t):
    c = mh.Canvas(N, S)
    b = 2.0 * abs(math.sin(2 * math.pi * t))
    legs2(c, t, (30, 36 - b), 26, 2.7, ACC, stride=11, lift=7)
    c.ellipse(28, 30 - b, 14, 10, BASE)                               # 胴（黒い羽）
    c.polygon([(14, 26 - b), (4, 20 - b), (6, 30 - b), (14, 34 - b)], WHITE)  # しっぽの白い羽
    c.polygon([(24, 22 - b), (36, 22 - b), (37, 30 - b), (25, 31 - b)], SILK)  # 背中の布
    sway = 1.5 * math.sin(2 * math.pi * t)
    c.capsule(38, 26 - b, 46 + sway, 10 - b, 3.6, 3.2, ACC)              # 首
    c.ellipse(48 + sway, 8 - b, 6.5, 5.5, ACC)                             # 頭
    c.polygon([(52 + sway, 6 - b), (60 + sway, 8 - b), (52 + sway, 10 - b)], DARK)  # くちばし
    c.ellipse(49 + sway, 5.5 - b, 1.6, 1.8, DARK, light=False)
    return c


def penguin(t):
    c = mh.Canvas(N, S)
    tilt = 0.18 * math.sin(2 * math.pi * t)
    b = 1.5 * abs(math.sin(2 * math.pi * t))
    for ph, col in ((0.5, SH), (0.0, ACC)):  # 小さな足でぺたぺた
        a = 2 * math.pi * (t + ph)
        c.ellipse(32 + 5 * math.cos(a), GROUND - 1.5 - 2 * max(0, math.sin(a)), 5, 2.2, ACC, light=False)
    c.ellipse(32, 36 - b, 13, 21, BASE, rot=tilt)                        # 体
    c.ellipse(36, 40 - b, 8, 15, WHITE, rot=tilt, light=False)           # おなか
    c.polygon([(22, 24 - b), (42, 24 - b), (42, 29 - b), (22, 29 - b)], SILK)  # マフラー
    c.polygon([(24, 29 - b), (28, 29 - b), (26, 40 - b), (22, 38 - b)], SILK)
    fl = 4 * math.sin(2 * math.pi * t)
    c.capsule(22, 32 - b, 15, 42 - b + fl, 3, 2, BASE)                   # 羽
    c.polygon([(40, 15 - b), (51, 18.5 - b), (40, 21 - b)], ACC)             # くちばし
    c.ellipse(36, 13 - b, 2.4, 2.6, WHITE, light=False)
    c.ellipse(37, 13 - b, 1.3, 1.5, DARK, light=False)
    return c


def chick(t):
    c = mh.Canvas(N, S)
    b = 2.5 * abs(math.sin(2 * math.pi * t))
    legs2(c, t, (32, 48 - b), 13, 2.4, ACC, stride=7, lift=4)
    c.ellipse(31, 38 - b, 17, 15, BASE)                                  # 体
    c.polygon([(26, 22 - b), (30, 14 - b), (32, 23 - b)], BASE)           # 頭の毛
    c.polygon([(18, 24 - b), (44, 24 - b), (45, 28 - b), (17, 28 - b)], SILK)  # はちまき
    c.polygon([(17, 24 - b), (9, 22 - b + 3 * math.sin(2 * math.pi * t)), (10, 29 - b), (17, 28 - b)], SILK)
    c.polygon([(46, 32 - b), (55, 35 - b), (46, 38 - b)], ACC)              # くちばし
    c.ellipse(41, 31 - b, 1.8, 2.2, DARK, light=False)                    # 目
    w = 4 * math.sin(2 * math.pi * t * 2)
    c.ellipse(24, 40 - b + w * 0.3, 8, 5, SH, rot=-0.3 + w * 0.05, light=False)  # 羽
    return c


CHARAS = [
    # 名前, 作る関数, 色（輪郭, 明るい所, 地の色, 影, 白, 差し色, 黒）
    ("犬（柴）", dog, ["#3a2210", "#f2b36a", "#d9873a", "#a8601f", "#fbf3e2", "#2b2b2b", "#1a1210"]),
    ("ブタ", pig, ["#6a2e3a", "#ffd0d8", "#f5a3b2", "#d77a8c", "#ffffff", "#e7849a", "#2a1a1e"]),
    ("ダチョウ", ostrich, ["#1a1416", "#5a5058", "#3a3238", "#231d22", "#f4f2ee", "#e9b9a5", "#1a1416"]),
    ("ペンギン", penguin, ["#121826", "#4a5878", "#2a3450", "#1a2236", "#f6f8fb", "#f2a630", "#0a0e18"]),
    ("ヒヨコ", chick, ["#7a5410", "#fff3a0", "#ffd93a", "#e8b420", "#ffffff", "#f28a1c", "#2a1e08"]),
]

CODE = "0123456789"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = []
    sheet = Image.new("RGBA", (N * FR * 8 + 40, N * 8 * len(CHARAS)), (47, 143, 78, 255))
    for ci, (name, fn, pal) in enumerate(CHARAS):
        frames = []
        for f in range(FR):
            lab, _ = mh.shrink(fn(f / FR), N, S)
            frames.append(finish(lab))
        out.append({"name": name, "colors": pal, "frames": ["".join(CODE[v] for v in fr.flatten()) for fr in frames]})
        rgb = {i + 1: tuple(int(pal[i][k:k + 2], 16) for k in (1, 3, 5)) for i in range(7)}
        rgb[8], rgb[9] = (214, 38, 46), (140, 20, 30)
        for f, fr in enumerate(frames):
            im = Image.new("RGBA", (N, N))
            im.putdata([rgb[int(v)] + (255,) if v else (0, 0, 0, 0) for v in fr.flatten()])
            sheet.alpha_composite(im.resize((N * 8, N * 8), Image.NEAREST), (f * (N * 8 + 10), ci * N * 8))
    os.makedirs(os.path.join(here, "..", "design"), exist_ok=True)
    with open(os.path.join(here, "..", "design", "characters.js"), "w", encoding="utf-8") as fp:
        fp.write("/* tools/make_chara.py で作ったキャラクター案（20x20・4コマ）。手で書き換えない */\nconst CHARAS=" + json.dumps({"size": N, "list": out}, ensure_ascii=False) + ";\n")
    sheet.save(os.path.join(here, "preview_chara.png"))
    print("ok")


if __name__ == "__main__":
    main()
