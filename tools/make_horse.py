"""馬のドット絵（32x32・8コマのギャロップ）を作って sprites.js に書き出す。

使い方:  python tools/make_horse.py            → sprites.js と tools/preview.png を作る
しくみ:  関節の位置と角度から、4倍の細かさで部品（胴・首・頭・脚・尾・騎手）を塗り、
         64x64に縮めてから、輪郭と陰影（光は左上から）を付ける。色は「役割の番号」で持ち、
         実際の色はゲーム側（index.html）で馬ごとに入れる（毛色・勝負服・帽子の色）。
脚の運び: 襲歩（ギャロップ）の順番＝左後→右後→左前→右前→4本とも浮く（脚を体の下に集めた時）。
"""
import math, json, os
import numpy as np
from PIL import Image

N, S = 32, 8          # 仕上がりの大きさ、細かく塗る倍率（形は64の物差しで決め、32に縮める）
U = 64 / N
G = N * S
FRAMES = 8
GROUND = 61.0

# 役割の番号（0は透明）
R = dict(OUT=1, HI=2, BASE=3, SH=4, PT=5, FAR=6, FARPT=7, SHI=8, SILK=9, SSH=10,
         CAP=11, CAPSH=12, PANT=13, BOOT=14, HOOF=15, CLOTH=16, EYE=17, PTHI=18)
LEG = 19  # 手前の脚の上半分（仕上げで BASE/SH に変わる）

def ease(s):
    return 0.5 - 0.5 * math.cos(math.pi * s)

class Canvas:
    def __init__(self, n=None, s=None):
        n, s = n or N, s or S
        g, u = n * s, 64 / n
        self.lab = np.zeros((g, g), np.int16)
        self.shade = np.zeros((g, g), np.float32)
        ys, xs = np.mgrid[0:g, 0:g]
        self.X = (xs + 0.5) / s * u
        self.Y = (ys + 0.5) / s * u

    def put(self, mask, label, shade):
        self.lab[mask] = label
        if np.ndim(shade):
            self.shade[mask] = shade[mask]
        else:
            self.shade[mask] = shade

    def ellipse(self, cx, cy, rx, ry, label, rot=0.0, light=True):
        c, s = math.cos(rot), math.sin(rot)
        dx, dy = self.X - cx, self.Y - cy
        u = (dx * c + dy * s) / rx
        v = (-dx * s + dy * c) / ry
        m = u * u + v * v <= 1
        # 光は左上から。楕円の表面の向きで明るさを決める
        nx = u * c - v * s
        ny = u * s + v * c
        sh = -(nx * -0.45 + ny * -0.9) if light else np.zeros_like(u)
        self.put(m, label, -sh)

    def capsule(self, x0, y0, x1, y1, r0, r1, label):
        X, Y = self.X, self.Y
        vx, vy = x1 - x0, y1 - y0
        L2 = vx * vx + vy * vy or 1e-6
        t = np.clip(((X - x0) * vx + (Y - y0) * vy) / L2, 0, 1)
        px, py = x0 + vx * t, y0 + vy * t
        r = r0 + (r1 - r0) * t
        dx, dy = X - px, Y - py
        d = np.sqrt(dx * dx + dy * dy)
        m = d <= r
        n = np.where(d > 0, dx / np.maximum(d, 1e-6), 0)
        ny = np.where(d > 0, dy / np.maximum(d, 1e-6), 0)
        sh = n * -0.45 + ny * -0.9
        self.put(m, label, sh * np.minimum(d / np.maximum(r, 1e-3), 1))

    def polygon(self, pts, label, shade=0.0):
        X, Y = self.X, self.Y
        inside = np.zeros(X.shape, bool)
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            cond = ((y1 > Y) != (y2 > Y))
            xint = (x2 - x1) * (Y - y1) / ((y2 - y1) if y2 != y1 else 1e-9) + x1
            inside ^= cond & (X < xint)
        self.put(inside, label, shade)


def ik(jx, jy, hx, hy, l1, l2, bend):
    """2つの骨で、付け根(j)から蹄(h)へ届く膝の位置。bend=+1で膝が前、-1で後ろ"""
    dx, dy = hx - jx, hy - jy
    d = math.hypot(dx, dy)
    d = min(d, l1 + l2 - 0.01)
    a = math.atan2(dy, dx)
    cosb = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    b = math.acos(max(-1, min(1, cosb)))
    ang = a - bend * b
    kx, ky = jx + l1 * math.cos(ang), jy + l1 * math.sin(ang)
    # 届かない時は蹄を引き上げる
    ex, ey = kx + l2 * math.cos(math.atan2(hy - ky, hx - kx)), ky + l2 * math.sin(math.atan2(hy - ky, hx - kx))
    return kx, ky, ex, ey


# 襲歩：各脚が着地する時期（1完歩を0〜1とする）と、地面についている長さ
LEGS = {  # name: (着地, 前脚か, 手前の脚か)
    'LH': (0.00, False, False),
    'RH': (0.11, False, True),
    'LF': (0.30, True, False),
    'RF': (0.41, True, True),
}
STANCE = 0.27


def hoof_path(t, td, fore, jx):
    s = (t - td) % 1.0
    reach_f, reach_b = (10.0, 6.5) if fore else (6.5, 10.0)
    if s < STANCE:  # 地面を後ろへ押す
        k = s / STANCE
        return jx + reach_f - (reach_f + reach_b) * k, GROUND, 0.0
    k = (s - STANCE) / (1 - STANCE)  # 前へ振り戻す
    x = jx - reach_b + (reach_f + reach_b) * ease(k)
    lift = (10.5 if fore else 7.5) * math.sin(math.pi * k) ** 0.8
    # 前脚は振り出しの途中で大きく折りたたむ
    return x, GROUND - lift, k


def frame(t, stand=False):
    """stand=True は表彰台に立つ姿（脚をそろえ、頭を上げ、騎手は降りて鞍だけ）"""
    c = Canvas()
    # 体の上下（4本とも浮く時に高く、前脚で受け止める時に低い）
    bob = 0 if stand else 2.4 * math.sin(2 * math.pi * (t - 0.62))
    by = 36.0 - bob
    pitch = 0 if stand else 0.10 * math.sin(2 * math.pi * (t - 0.2))  # 前後の傾き
    def P(x, y):  # 体の基準点を傾ける
        dx, dy = x - 30, y - by
        return 30 + dx * math.cos(pitch) - dy * math.sin(pitch), by + dx * math.sin(pitch) + dy * math.cos(pitch)

    hip = P(19.5, by + 3.0)
    sho = P(42.0, by + 3.5)

    def leg(name, near):
        td, fore, _ = LEGS[name]
        jx, jy = sho if fore else hip
        hx, hy, k = hoof_path(t, td, fore, jx)
        if stand:  # 4本とも地面に。奥の脚を少しずらして4本見せる
            hx, hy = jx + ((4.0 if fore else 3.0) if not near else (-1.5 if fore else -2.5)), GROUND
        l1, l2 = (9.0, 12.8) if fore else (10.0, 12.0)
        bend = -1 if fore else 1  # 前脚の膝は後ろへ曲がる（蹄が後ろ）、後脚の飛節は後ろへ出る
        kx, ky, ex, ey = ik(jx, jy, hx, hy, l1, l2, bend if fore else -bend)
        up = LEG if near else R['FAR']
        lo = R['PT'] if near else R['FARPT']
        r_up0, r_up1 = (3.6, 2.2) if fore else (4.4, 2.2)
        c.capsule(jx, jy, kx, ky, r_up0, r_up1, up)
        c.capsule(kx, ky, ex, ey, 1.9, 1.6, lo)
        # 蹄
        ang = math.atan2(ey - ky, ex - kx)
        c.capsule(ex, ey, ex + 1.6 * math.cos(ang + 0.9), ey + 1.6 * math.sin(ang + 0.9), 1.4, 1.2, R['HOOF'])

    # 奥の脚（暗い）
    leg('LH', False); leg('LF', False)

    # 尾（体の動きより少し遅れて揺れる）
    sw = 0 if stand else 1.8 * math.sin(2 * math.pi * (t - 0.85))
    tb = P(12.0, by - 3.0)
    if stand:  # 垂れた尾
        c.polygon([tb, (tb[0] - 3, tb[1] + 1), (tb[0] - 5, tb[1] + 9), (tb[0] - 4, tb[1] + 17), (tb[0] - 0.5, tb[1] + 16), (tb[0] - 1, tb[1] + 8), (tb[0] + 1, tb[1] + 2)], R['PT'], 0.0)
    else:
      tail = [tb, (tb[0] - 4, tb[1] - 1.5 + sw * 0.8), (tb[0] - 9.5, tb[1] + 1.5 + sw * 1.8),
            (tb[0] - 11.5, tb[1] + 5.5 + sw * 2.2), (tb[0] - 8, tb[1] + 4.5 + sw * 1.4), (tb[0] - 3.5, tb[1] + 4.0 + sw * 0.6), (tb[0] + 0.5, tb[1] + 2.5)]
      c.polygon(tail, R['PT'], 0.0)
      c.polygon([(tb[0] - 4, tb[1] - 0.6 + sw * 0.8), (tb[0] - 9, tb[1] + 1.8 + sw * 1.8), (tb[0] - 6, tb[1] + 2.0 + sw * 1.2)], R['PTHI'], 0.0)

    # 胴・尻・胸
    c.ellipse(*P(19.0, by - 0.2), 9.0, 8.6, R['BASE'], rot=pitch)
    c.ellipse(*P(30.5, by - 0.4), 13.0, 7.4, R['BASE'], rot=pitch)
    c.ellipse(*P(41.5, by + 0.8), 6.8, 7.6, R['BASE'], rot=pitch)

    # 首（前へ伸ばす）と頭
    nod = 0 if stand else 2.2 * math.sin(2 * math.pi * (t - 0.45))
    poll = P(50.5, by - 17.0) if stand else P(52.5, by - 13.0 + nod)
    neck = [P(37.0, by - 6.5), P(43.0, by - 11.0), poll, (poll[0] + 2.2, poll[1] + 4.2), P(47.0, by - 2.5), P(45.0, by + 2.5), P(39.0, by + 1.0)]
    c.polygon(neck, R['BASE'], 0.15)
    # 首の上側を明るく（光が当たる）
    ha = 1.05 if stand else 0.78 + 0.04 * nod
    hx, hy = poll[0] + 5.6 * math.cos(ha), poll[1] + 5.6 * math.sin(ha)
    c.ellipse(hx, hy, 7.2, 3.4, R['BASE'], rot=ha)
    c.ellipse(poll[0] + 1.2, poll[1] + 1.6, 2.7, 2.6, R['BASE'])
    c.ellipse(hx + 4.2 * math.cos(ha), hy + 4.2 * math.sin(ha) + 0.3, 2.3, 2.2, R['SH'], rot=ha, light=False)  # 鼻先
    # 耳（後ろへ伏せる）
    c.polygon([(poll[0] - 0.5, poll[1] - 0.5), (poll[0] - 3.5, poll[1] - 3.2), (poll[0] + 1.2, poll[1] - 1.5)], R['BASE'], -0.5)
    # たてがみ（首の上、走りで後ろへなびく）
    mw = 0 if stand else 2.0 * math.sin(2 * math.pi * (t - 0.7))
    mane = [(poll[0] - 0.5, poll[1] + 0.3), (poll[0] - 2.5, poll[1] - 1.2 + mw * 0.4), P(44.5, by - 13.0 + mw * 0.8), P(40.0, by - 10.0 + mw * 0.9), P(36.5, by - 7.0), P(37.5, by - 6.2), P(43.3, by - 10.6)]
    c.polygon(mane, R['PT'], 0.0)
    # 目
    ex_, ey_ = poll[0] + 2.6 * math.cos(ha) - 0.6, poll[1] + 2.6 * math.sin(ha) - 0.3
    c.ellipse(ex_, ey_, 0.7, 0.7, R['EYE'], light=False)

    # 手前の脚
    leg('RH', True); leg('RF', True)

    if stand:  # 騎手は降りているので、鞍の布（勝負服の色）だけ
        c.polygon([P(25.0, by - 8.0), P(35.0, by - 8.4), P(35.5, by - 1.0), P(25.5, by - 0.5)], R['SILK'], 0.0)
        return c

    # 騎手（モンキー乗り：腰を浮かせ、上体を馬の首に伏せる）。馬より少し遅れて上下する
    jb = 1.4 * math.sin(2 * math.pi * (t - 0.75))
    jy0 = by - jb
    seat = (28.5, jy0 - 11.5)
    knee = (34.5, jy0 - 9.5)
    foot = (31.5, jy0 - 6.0)
    sh_ = (37.5, jy0 - 15.0)
    head = (41.0, jy0 - 17.0)
    hand = (44.0, jy0 - 11.0)
    c.capsule(*knee, *foot, 2.0, 1.8, R['BOOT'])
    c.capsule(*seat, *knee, 2.6, 2.3, R['PANT'])
    c.capsule(*seat, *sh_, 4.0, 4.2, R['SILK'])         # 胴（勝負服）
    c.capsule(sh_[0] - 0.5, sh_[1] + 1.0, *hand, 2.2, 1.9, R['SILK'])  # 腕
    c.ellipse(*head, 3.9, 3.6, R['CAP'])                # 帽子（枠の色）
    return c


def face():
    """左の列に出す横顔（16x16）。形は64の物差しで決める"""
    c = Canvas(16, 16)
    c.polygon([(-2, 66), (0, 34), (8, 18), (24, 10), (34, 18), (28, 44), (24, 66)], R['BASE'], 0.0)   # 首
    c.ellipse(38, 34, 19, 10, R['BASE'], rot=0.85)                                                  # 頭
    c.ellipse(27, 22, 11, 11, R['BASE'])                                                            # ほお
    c.polygon([(18, 14), (16, 0), (28, 12)], R['BASE'], 0.0)                                        # 耳
    c.polygon([(-2, 44), (0, 26), (8, 12), (20, 6), (24, 12), (12, 20), (6, 34), (3, 52)], R['PT'], 0.0)  # たてがみ
    c.ellipse(48, 48, 7, 6.5, R['SH'], rot=0.85, light=False)                                         # 鼻先
    c.ellipse(30, 23, 3.4, 3.4, R['EYE'], light=False)                                              # 目
    c.ellipse(51, 46, 2.0, 2.0, R['OUT'], light=False)                                              # 鼻の穴
    return finish(*shrink(c, 16, 16), N=16)


def shrink(c, N=N, S=S):
    lab = c.lab.reshape(N, S, N, S).transpose(0, 2, 1, 3).reshape(N, N, S * S)
    sh = c.shade.reshape(N, S, N, S).transpose(0, 2, 1, 3).reshape(N, N, S * S)
    out = np.zeros((N, N), np.int16)
    shade = np.zeros((N, N), np.float32)
    for y in range(N):
        for x in range(N):
            v = lab[y, x]
            nz = v[v > 0]
            if len(nz) < S * S * 0.4:
                continue
            vals, cnt = np.unique(nz, return_counts=True)
            k = vals[np.argmax(cnt)]
            out[y, x] = k
            shade[y, x] = sh[y, x][v == k].mean()
    return out, shade


def finish(lab, shade, N=N):
    o = lab.copy()
    L = lab.tolist()
    body = (lab == R['BASE']) | (lab == R['CLOTH']) | (lab == R['SILK']) | (lab == R['PANT']) | (lab == R['CAP'])
    coatlike = (lab == R['BASE']) | (lab == LEG)
    for y in range(N):
        for x in range(N):
            k = L[y][x]
            if k == R['BASE']:
                # 体全体の上下の厚みのうち、上の2割を明るく、下の3割を暗く（光は上から）
                up = 0
                while y - up - 1 >= 0 and L[y - up - 1][x] in (R['BASE'], R['PT'], R['EYE']):
                    up += 1
                dn = 0
                while y + dn + 1 < N and L[y + dn + 1][x] in (R['BASE'], LEG):
                    dn += 1
                t = up / max(1, up + dn)
                o[y, x] = R['HI'] if (up <= 1 and L[max(0, y - up - 1)][x] == 0) else R['SH'] if (t > 0.6 and dn <= 1) else R['BASE']
            elif k == LEG:
                # 脚は右（光の反対）の縁を暗く
                o[y, x] = R['SH'] if (x + 1 < N and not coatlike[y, x + 1]) else R['BASE']
            elif k == R['SILK']:
                o[y, x] = R['SSH'] if (y + 1 < N and lab[y + 1, x] not in (R['SILK'], R['SHI'])) else R['SILK']
            elif k == R['CAP']:
                o[y, x] = R['CAPSH'] if (y + 1 < N and lab[y + 1, x] != R['CAP']) else R['CAP']
    # 輪郭：外側に接する点を暗くする（内側の輪郭なので大きさは変わらない）
    res = o.copy()
    for y in range(N):
        for x in range(N):
            if lab[y, x] == 0:
                continue
            edge = False
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                xx, yy = x + dx, y + dy
                if not (0 <= xx < N and 0 <= yy < N) or lab[yy, xx] == 0:
                    edge = True
            if edge and lab[y, x] not in (R['EYE'],):
                res[y, x] = R['OUT']
    # 輪郭の角の余計な点（L字）を減らす：上下左右のうち透明が2つ以上で、斜めに輪郭が続く点は透明に
    clean = res.copy()
    for y in range(1, N - 1):
        for x in range(1, N - 1):
            if res[y, x] != R['OUT']:
                continue
            empt = sum(lab[y + dy, x + dx] == 0 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if empt >= 3:
                clean[y, x] = 0
    return clean


CODE = "0123456789abcdefghijklmnopqrstuvwxyz"


def rle(rows):
    s = "".join(CODE[v] for row in rows for v in row)
    out, i = [], 0
    while i < len(s):
        j = i
        while j < len(s) and s[j] == s[i] and j - i < 35:
            j += 1
        n = j - i
        out.append(s[i] if n == 1 else ("~" + CODE[n] + s[i]) if n > 3 else s[i] * n)
        i = j
    return "".join(out)


PREVIEW_PAL = {0: (0, 0, 0, 0), 1: (40, 24, 20), 2: (196, 120, 72), 3: (150, 79, 49), 4: (93, 46, 31), 5: (35, 27, 27),
               6: (98, 52, 34), 7: (26, 20, 20), 8: (255, 150, 150), 9: (214, 38, 46), 10: (140, 20, 30), 11: (31, 95, 209),
               12: (18, 55, 130), 13: (236, 236, 236), 14: (30, 30, 34), 15: (60, 50, 45), 16: (245, 245, 240), 17: (10, 10, 10), 18: (70, 55, 52)}


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    frames = [finish(*shrink(frame(i / FRAMES))) for i in range(FRAMES)]
    standing = finish(*shrink(frame(0, stand=True)))
    fc = face()
    data = {"size": N, "frames": [rle(f) for f in frames], "face": rle(fc), "faceSize": 16, "stand": rle(standing), "roles": R}
    js = "/* tools/make_horse.py で作った馬のドット絵（64x64・8コマ）。手で書き換えない */\nconst HORSE_SPRITE=" + json.dumps(data, ensure_ascii=False) + ";\n"
    with open(os.path.join(here, "..", "sprites.js"), "w", encoding="utf-8") as f:
        f.write(js)
    # 確認用の画像（6倍に拡大して横に並べる）
    sc = 12
    img = Image.new("RGBA", (N * FRAMES * sc + (FRAMES - 1) * 8, N * sc), (47, 143, 78, 255))
    for i, f in enumerate(frames):
        im = Image.new("RGBA", (N, N))
        im.putdata([PREVIEW_PAL[int(v)] if v else (0, 0, 0, 0) for v in f.flatten()])
        img.alpha_composite(im.resize((N * sc, N * sc), Image.NEAREST), (i * (N * sc + 8), 0))
    fi = Image.new("RGBA", (16, 16))
    fi.putdata([PREVIEW_PAL[int(v)] if v else (0, 0, 0, 0) for v in fc.flatten()])
    img.save(os.path.join(here, "preview.png"))
    si = Image.new("RGBA", (N, N)); si.putdata([PREVIEW_PAL[int(v)] if v else (0, 0, 0, 0) for v in standing.flatten()])
    sb = Image.new("RGBA", (N * sc, N * sc), (47, 143, 78, 255)); sb.alpha_composite(si.resize((N * sc, N * sc), Image.NEAREST)); sb.save(os.path.join(here, "preview_stand.png"))
    fb = Image.new("RGBA", (16 * sc, 16 * sc), (12, 18, 14, 255)); fb.alpha_composite(fi.resize((16 * sc, 16 * sc), Image.NEAREST)); fb.save(os.path.join(here, "preview_face.png"))
    print("ok", len(js), "bytes")


if __name__ == "__main__":
    main()
