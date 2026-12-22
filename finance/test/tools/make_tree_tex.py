"""概念卡树的离线质感（硬规矩：发光环、暗纹这类质感离线做成 PNG，不在浏览器里实时画）。
tree_floor.jpg  深色地面：暖黑底 + 细斜纹 + 两圈回纹带 + 同心细圆 + 中心暗红光；平面 4800×4800 px，贴图 0.75 倍（3600×3600）
tree_disc.png   发光环里面的圆盘：近黑底 + 暗红烟雾旋涡 + 内沿暗红光
tree_ring.png   发光环：金色能量丝 + 三层光晕（透明底）
tree_spark.png  环两侧的小亮点（透明底，单独一层，好反向慢转）
三张环图都是 1800×1800，圆心 (900,900)，亮环半径 620 px；页面里按 0.589 倍贴，亮环落在平面半径 365 px。
固定随机种子，每次生成一样。用法: python3 -I make_tree_tex.py <输出目录>
"""
import sys

import cv2
import numpy as np

out = sys.argv[1]
rng = np.random.default_rng(11)


def hexf(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def blur(a, s):
    k = int(s * 3) * 2 + 1
    return cv2.GaussianBlur(a, (k, k), s)


def lownoise(h, w, cell, seed):
    r = np.random.default_rng(seed)
    small = r.random((h // cell + 2, w // cell + 2)).astype(np.float32)
    big = cv2.resize(small, (w + 2 * cell, h + 2 * cell), interpolation=cv2.INTER_CUBIC)[cell:cell + h, cell:cell + w]
    big = blur(big, cell * 0.35)
    return (big - big.min()) / (big.max() - big.min() + 1e-6)


def save_rgba(path, rgb, a):
    rgba = np.dstack([np.clip(rgb, 0, 1), np.clip(a, 0, 1)])
    bgra = (rgba[..., [2, 1, 0, 3]] * 255 + 0.5).astype(np.uint8)
    cv2.imwrite(path, bgra, [cv2.IMWRITE_PNG_COMPRESSION, 9])


# ---------------- 1) 地面 ----------------
S = 0.75                      # 贴图像素 / 平面像素
N = int(4800 * S)             # 3600
C = N / 2
yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
X, Y = (xx - C) / S, (yy - C) / S          # 平面坐标（环心为原点）
R = np.hypot(X, Y)

img = np.zeros((N, N, 3), np.float32) + hexf("#141210")     # 底色：比第一版亮一点、红少一点（对照原作暗部中位色 #1C1614）
img += (lownoise(N, N, 240, 1)[..., None] - 0.5) * 0.035             # 大块明暗
# 环下面的暗红光
img += np.exp(-(R / 900) ** 2)[..., None] * (hexf("#2a1413") - hexf("#110f0d")) * 0.45   # 原作环外一圈的红只有我们第一版的一半
# 细斜纹（编织感的小菱格），近处看得见，远处糊成一片
p = 8.0
d1 = np.abs(((xx + yy) % p) - p / 2) / (p / 2)
d2 = np.abs(((xx - yy) % p) - p / 2) / (p / 2)
hatch = np.clip(1.6 - np.minimum(d1, d2) * 3.2, 0, 1) ** 2
img += hatch[..., None] * 0.016

# 回纹带：两圈方形带，单元是“回”字螺旋，带凸起的亮边和暗边
def meander_band(canvas, half_in, half_out):
    bw = half_out - half_in            # 带宽（平面像素）
    u = bw                             # 一个单元的边长
    def spiral(x0, y0, s):
        # 单元内的方螺旋（0..1 坐标），各自独立，不和邻格相连，不会交叉
        pts = [(0.12, 0.88), (0.12, 0.12), (0.88, 0.12), (0.88, 0.88), (0.32, 0.88), (0.32, 0.32), (0.68, 0.32), (0.68, 0.68), (0.5, 0.68), (0.5, 0.5)]
        return [(x0 + px * s, y0 + py * s) for px, py in pts]
    lines = []
    for side in range(4):
        n = int(2 * half_out // u)
        for i in range(n):
            a = -half_out + i * u
            lines.append((side, spiral(a, -half_out, u)))
        # 带的内外两条边线
        lines.append((side, [(-half_out, -half_out - u * 0.06), (half_out, -half_out - u * 0.06)]))
        lines.append((side, [(-half_in, -half_in + u * 0.06), (half_in, -half_in + u * 0.06)]))
    for side, pts in lines:
        P = np.array(pts, np.float32)
        # 四条边：把上边的单元旋转 90° 的倍数
        ang = np.radians(90 * side)
        rot = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]], np.float32)
        P = P @ rot.T
        Pt = (P * S + C).astype(np.int32)
        cv2.polylines(canvas, [Pt], False, 1.0, thickness=int(bw * S * 0.075), lineType=cv2.LINE_AA)


band = np.zeros((N, N), np.float32)
meander_band(band, 1180, 1420)
meander_band(band, 1980, 2220)
band = blur(band, 1.2)
emb_hi = np.roll(np.roll(band, -3, 0), -3, 1)
emb_lo = np.roll(np.roll(band, 3, 0), 3, 1)
img += band[..., None] * (hexf("#2b2620") - hexf("#141210")) * 0.9
img += np.clip(emb_hi - band, 0, 1)[..., None] * 0.05
img -= np.clip(emb_lo - band, 0, 1)[..., None] * 0.035

# 同心细圆（暗红棕），亮度沿圆周起伏
ang = np.arctan2(Y, X)
for rad, w, k in [(455, 3.2, 1.0), (540, 2.4, 0.8), (660, 2.8, 0.85), (820, 2.2, 0.6), (1010, 2.0, 0.45)]:
    ring = np.exp(-((R - rad) / w) ** 2)
    mod = 0.55 + 0.45 * np.cos(ang * 2 + rad * 0.01) ** 2
    img += (ring * mod * k * 0.6)[..., None] * (hexf("#5a2622") - hexf("#141210"))

# 边缘淡出到舞台底色
fade = np.clip((2350 - R) / 650, 0, 1) ** 1.5
base = hexf("#0d0b0a")
img = base + (img - base) * fade[..., None]
img += rng.normal(0, 0.006, (N, N, 1)).astype(np.float32)
cv2.imwrite(f"{out}/tree_floor.jpg", (np.clip(img, 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])
del img, band, emb_hi, emb_lo, hatch, d1, d2, X, Y, R, ang, xx, yy

# ---------------- 2) 环 ----------------
M, c, RR = 1800, 900.0, 620.0
yy, xx = np.mgrid[0:M, 0:M].astype(np.float32)
dx, dy = xx - c, yy - c
r = np.hypot(dx, dy)
th = np.arctan2(dy, dx)

# 圆盘：近黑 + 暗红旋涡烟雾
disc = np.zeros((M, M, 3), np.float32) + hexf("#080204")
disc += (np.clip(r / 600, 0, 1) ** 2.2)[..., None] * (hexf("#2a070c") - hexf("#080204"))
nz = lownoise(M, M, 90, 5)
swirl_th = th + 2.6 * (1 - np.clip(r / 600, 0, 1))          # 越靠里转得越多
mapx = (c + r * np.cos(swirl_th)).astype(np.float32)
mapy = (c + r * np.sin(swirl_th)).astype(np.float32)
smoke = cv2.remap(nz, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
smoke = np.clip((smoke - 0.45) / 0.4, 0, 1) ** 1.4
smoke *= np.exp(-((r - 380) / 190) ** 2)                         # 烟雾在一圈环带里
smoke *= 0.55 + 0.45 * np.cos(th - 0.6)                          # 一侧更浓
disc += smoke[..., None] * (hexf("#8a1a2c") - hexf("#080204")) * 0.75
disc += np.exp(-((r - 596) / 9) ** 2)[..., None] * hexf("#6a1a1c") * 0.8   # 内沿暗红光
disc *= (1 - 0.35 * np.exp(-(r / 260) ** 2))[..., None]                     # 中心压暗，给字让位
disc_a = np.clip((606 - r) / 3, 0, 1)
save_rgba(f"{out}/tree_disc.png", disc, disc_a)
del disc, smoke, nz, mapx, mapy

# 能量丝：22 条，各自沿圆周起伏（振幅按原作环带宽度定：720p 下亮带约 12–20 px）
strand = np.zeros((M, M), np.float32)
tt = np.linspace(0, 2 * np.pi, 3600, endpoint=False)
for i in range(22):
    rr = np.full_like(tt, RR)
    for k, amp in [(3, 20), (5, 15), (8, 11), (13, 8), (21, 5), (34, 3.5), (55, 2.2)]:
        rr += rng.uniform(0.2, 1.0) * amp * np.sin(k * tt + rng.uniform(0, 2 * np.pi))
    rr += np.convolve(rng.normal(0, 2.4, tt.size), np.ones(3) / 3, mode="same")
    pts = np.stack([c + rr * np.cos(tt), c + rr * np.sin(tt)], 1)
    layer = np.zeros((M, M), np.uint8)
    cv2.polylines(layer, [(pts * 4).astype(np.int32)], True, 255, thickness=int(rng.choice([1, 2, 2, 3])), lineType=cv2.LINE_AA, shift=2)
    strand += layer.astype(np.float32) / 255 * rng.uniform(0.2, 0.6)
# 向外甩出的细电丝：从环上出发，随机游走 40–110 px，越远越淡（画在一张 8 位图上，亮度编码成灰度）
tend = np.zeros((M, M), np.uint8)
for i in range(70):
    out_dir = 1 if rng.random() < 0.7 else -1
    n = int(rng.uniform(14, 34))
    rad, ang = RR + rng.normal(0, 6), rng.uniform(0, 2 * np.pi)
    prev = (c + rad * np.cos(ang), c + rad * np.sin(ang))
    for j in range(n):
        rad += out_dir * rng.uniform(1.5, 4.0)
        ang += rng.normal(0, 0.006)
        cur = (c + rad * np.cos(ang), c + rad * np.sin(ang))
        cv2.line(tend, (int(prev[0] * 4), int(prev[1] * 4)), (int(cur[0] * 4), int(cur[1] * 4)), int(140 * (1 - j / n)) + 1, 1, cv2.LINE_AA, shift=2)
        prev = cur
strand += tend.astype(np.float32) / 255
core = np.exp(-((r - RR) / 9) ** 2) * 0.75
hot = np.clip(strand + core, 0, 1.6)
emis = hot[..., None] * hexf("#fff6e0") * 1.15                   # 亮带偏白（原作亮环中位色 #FCF3C7）
emis += blur(hot, 7)[..., None] * hexf("#ffdc9a") * 0.85
emis += blur(hot, 22)[..., None] * hexf("#e8a24a") * 1.1
emis += blur(hot, 60)[..., None] * hexf("#b8692e") * 0.9
a = np.clip(emis.max(2), 0, 1)
col = emis / np.maximum(a, 1e-4)[..., None]
save_rgba(f"{out}/tree_ring.png", col, a)
del strand, core, hot, emis, col

# 小亮点：环外多、环内少
sp = np.zeros((M, M), np.float32)
for i in range(480):
    if rng.random() < 0.78:
        rad = RR + 18 + abs(rng.normal(0, 70))
    else:
        rad = RR - 14 - abs(rng.normal(0, 28))
    t = rng.uniform(0, 2 * np.pi)
    x, y = c + rad * np.cos(t), c + rad * np.sin(t)
    if np.hypot(x - c, y - c) > 880:
        continue
    s = rng.choice([1.0, 1.4, 2.0, 2.8, 3.6], p=[0.35, 0.3, 0.2, 0.1, 0.05])
    cv2.circle(sp, (int(x * 4), int(y * 4)), int(s * 4), rng.uniform(0.45, 1.0), -1, cv2.LINE_AA, shift=2)
emis = sp[..., None] * hexf("#fff6e2") + blur(sp, 3)[..., None] * hexf("#ffd890") * 1.4
a = np.clip(emis.max(2), 0, 1)
save_rgba(f"{out}/tree_spark.png", emis / np.maximum(a, 1e-4)[..., None], a)
print("ok")
