"""离线做好片子要用的素材，全部写进 assets/。用法：python3 -I tools/make_assets.py（在 test/ 下跑）
来源见 SOURCES.md：法条页 govinfo（公有领域）、女招待照片 LOC FSA/OWI（无已知限制）、古地图 LOC gm71000834（公有领域）。
手绘线、虚线、音效都是这里用代码画/合成的，不用生成式模型。"""
import json
import math
import os
import re
import subprocess
import wave

import cv2
import numpy as np
from fontTools import subset
from PIL import Image, ImageDraw, ImageFont

A = "assets"
os.makedirs(f"{A}/fonts", exist_ok=True)
os.makedirs(f"{A}/img", exist_ok=True)
os.makedirs(f"{A}/hand", exist_ok=True)
os.makedirs(f"{A}/map", exist_ok=True)
L = json.load(open("work/layout.json"))

SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
PINGFANG = "/System/Library/AssetsV2/com_apple_MobileAsset_Font7/3419f2a427639ad8c8e139149a287865a90fa17e.asset/AssetData/PingFang.ttc"
CHARTER = "/System/Library/Fonts/Supplemental/Charter.ttc"
HANNOTATE = "/System/Library/AssetsV2/com_apple_MobileAsset_Font7/8dc7805506cc9f233dcc19aabf593196842a47ae.asset/AssetData/Hannotate.ttc"


# ---------- 1. 字体子集 ----------
def sub(src, idx, text, out):
    subset.main([src, f"--font-number={idx}", f"--text={text}", f"--output-file={out}", "--layout-features=*", "--no-hinting"])


caps = "".join(c["text"] for c in L["captions"])
ascii_ = "0123456789$.,:：AI "
sub(SONGTI, 0, L["title"][0] + L["title"][1], f"{A}/fonts/SongtiSC-Black-sub.ttf")
sub(SONGTI, 1, "".join(L["labels"]) + ascii_, f"{A}/fonts/SongtiSC-Bold-sub.ttf")
sub(PINGFANG, 7, caps + L["ai_label"] + ascii_, f"{A}/fonts/PingFangSC-Medium-sub.ttf")
sub(CHARTER, 3, "0123456789$.,", f"{A}/fonts/Charter-Bold-sub.ttf")
sub(HANNOTATE, 2, L["map_label"], f"{A}/fonts/HannotateSC-Bold-sub.ttf")

# ---------- 2. 法条页（govinfo PDF 第 1 页 = 80 Stat. 830），432 dpi = 每 pt 6 px ----------
K = 6.0
if not os.path.exists("work/p830-1.png"):
    subprocess.run(["pdftoppm", "-r", "432", "-png", "-gray", "-f", "1", "-l", "1", "dl/STATUTE-80-Pg830.pdf", "work/p830"], check=True)
pg = cv2.imread([f"work/{f}" for f in os.listdir("work") if re.match(r"p830-0*1\.png", f)][0], cv2.IMREAD_GRAYSCALE).astype(np.float32)
t = np.clip((pg - 70) / (205 - 70), 0, 1)
pg = (18 + (253 - 18) * t).astype(np.uint8)  # 纸 253、墨 18，和原片文件页实测一致
print("page px", pg.shape)

def crop_pt(x0, y0, x1, y1, pad=24):
    a = pg[int(y0 * K):int(y1 * K), int(x0 * K):int(x1 * K)]
    return cv2.copyMakeBorder(a, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=253)

def ink_png(gray):
    """剪报：只留墨色（透明底），贴在米白纸上不出白框。"""
    a = np.clip((253.0 - gray.astype(np.float32)) / (253.0 - 18.0), 0, 1)
    rgba = np.zeros(gray.shape + (4,), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = 0x0F, 0x12, 0x15  # BGR of #15120F
    rgba[..., 3] = (a * 255).astype(np.uint8)
    return rgba


cv2.imwrite(f"{A}/img/clip_header.png", ink_png(crop_pt(20, 189, 190, 214.95)))
cv2.imwrite(f"{A}/img/clip_act.png", ink_png(crop_pt(92, 204.5, 414, 237.5)))

D = L["doc"]
x0, y0 = D["crop_x0"], D["crop_y0"]
W, H = 2560, D["crop_h"]
canvas = np.full((H, W), 253, np.uint8)
src = pg[y0:y0 + H, x0:x0 + W]
canvas[:src.shape[0], :src.shape[1]] = src
cv2.imwrite(f"{A}/img/doc830.jpg", canvas, [cv2.IMWRITE_JPEG_QUALITY, 90])

# ---------- 3. 照片卡、定位针 ----------
card = cv2.imread("work/sue_card_src.png", cv2.IMREAD_GRAYSCALE).astype(np.float32)
lo, hi = np.percentile(card, 1.5), np.percentile(card, 99.5)
card = np.clip((card - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8)
cw, ch = L["photo"]["w"], L["photo"]["h"]
cv2.imwrite(f"{A}/img/photo_sue.jpg", cv2.resize(card, (cw, ch), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 90])

cut = cv2.imread("work/sue_head2_cut.png", cv2.IMREAD_UNCHANGED)
al = cut[..., 3].astype(np.float32)
# 只留女招待本人：头发、脸、上身的多边形（身后军人的帽子和袖子、托盘上的啤酒杯不要）
poly = np.array([(158, 95), (185, 40), (245, 18), (330, 22), (385, 70), (398, 150), (385, 225), (420, 245), (500, 255),
                 (500, 600), (205, 600), (212, 470), (232, 340), (238, 290), (215, 262), (190, 225), (160, 170)], np.int32)
keep = np.zeros(al.shape, np.float32)
cv2.fillPoly(keep, [poly], 1.0)
keep = cv2.GaussianBlur(keep, (0, 0), 2)
al = (al * keep).astype(np.uint8)
g = cv2.cvtColor(cut[..., :3], cv2.COLOR_BGR2GRAY)
top, face_cx = 20, 275
P = L["pin"]
D_ = P["d"]
S = 2  # 先 2 倍画再缩
C = 640 * S
cx = cy = 320 * S
sc = P["head_scale"] * S
gw = int(cut.shape[1] * sc)
gh = int(cut.shape[0] * sc)
g2 = cv2.resize(g, (gw, gh), interpolation=cv2.INTER_AREA)
a2 = cv2.resize(al, (gw, gh), interpolation=cv2.INTER_AREA)
ox = int(cx - face_cx * sc)
oy = int(cy - D_ * S / 2 + P["head_top_margin"] * S - top * sc)
disc = np.zeros((C, C), np.float32)
cv2.circle(disc, (cx, cy), int(D_ * S / 2), 1.0, -1, lineType=cv2.LINE_AA)
red = np.array([0x2F, 0x49, 0xE8], np.float32)  # BGR of #E8492F
rgb = np.zeros((C, C, 3), np.float32)
rgb[:] = red
head_a = np.zeros((C, C), np.float32)
head_g = np.zeros((C, C), np.float32)
ys0, xs0 = max(0, oy), max(0, ox)
ys1, xs1 = min(C, oy + gh), min(C, ox + gw)
head_a[ys0:ys1, xs0:xs1] = a2[ys0 - oy:ys1 - oy, xs0 - ox:xs1 - ox] / 255.0
head_g[ys0:ys1, xs0:xs1] = g2[ys0 - oy:ys1 - oy, xs0 - ox:xs1 - ox]
head_a *= disc
gg = np.clip((head_g - 20) * 1.08, 0, 255)
rgb = rgb * (1 - head_a[..., None]) + gg[..., None] * head_a[..., None]
# 软投影：往左下偏（原片 clipC 目测），烤进图里
sh = np.zeros((C, C), np.float32)
cv2.circle(sh, (cx + P["shadow_dx"] * S, cy + P["shadow_dy"] * S), int(D_ * S / 2), 1.0, -1, lineType=cv2.LINE_AA)
sh = cv2.GaussianBlur(sh, (0, 0), P["shadow_sigma"] * S) * P["shadow_opacity"]
alpha = disc + sh * (1 - disc)
out_rgb = np.where(disc[..., None] > 0, rgb, 0)
rgba = np.dstack([out_rgb, alpha * 255]).astype(np.float32)
# 预乘后缩小，避免黑边
pm = rgba.copy()
pm[..., :3] *= alpha[..., None]
pm = cv2.resize(pm, (640, 640), interpolation=cv2.INTER_AREA)
a_s = pm[..., 3:4] / 255.0
col = np.where(a_s > 1e-4, pm[..., :3] / np.maximum(a_s, 1e-4), 0)
cv2.imwrite(f"{A}/img/pin_sue.png", np.dstack([np.clip(col, 0, 255), pm[..., 3]]).astype(np.uint8))

# ---------- 4. 古地图条（Colton 1862，LOC gm71000834），调成原片 clipC 的米色，切 4 块 + 方向模糊版 ----------
M = L["map"]
band_img = np.hstack([cv2.imread("dl/band_left.jpg")] + [cv2.imread(f"dl/band_{i}.jpg") for i in range(3)])  # 全图 x 0–10600, y 1900–3650
hsv = cv2.cvtColor(band_img, cv2.COLOR_BGR2HSV).astype(np.float32)
hsv[..., 1] *= 0.45  # 州界的粉、绿底色压淡，接近原片 clipC 那种单色米黄古地图
band_img = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)
q = (band_img[::4, ::4].reshape(-1, 3) // 4).astype(np.int32)
key = q[:, 0] * 4096 + q[:, 1] * 64 + q[:, 2]
v, cnt = np.unique(key, return_counts=True)
m = v[np.argmax(cnt)]
mode = np.array([(m // 4096) * 4 + 2, ((m // 64) % 64) * 4 + 2, (m % 64) * 4 + 2], np.float32)
target = np.array([0xD1, 0xEE, 0xF6], np.float32)  # BGR of #F6EED1
gain = target / mode
graded = np.clip(band_img.astype(np.float32) * gain, 0, 255).astype(np.uint8)
print("map paper mode (BGR)", mode, "gain", gain)
for i, (a, b) in enumerate(M["tiles"]):
    tile = graded[:, max(0, a - 2):min(graded.shape[1], b + 2)]  # 左右各多 2 px，拼缝不露白
    cv2.imwrite(f"{A}/map/t{i}.jpg", tile, [cv2.IMWRITE_JPEG_QUALITY, 86])
    kb = np.ones((1, M["blur_px"]), np.float32) / M["blur_px"]
    bl = cv2.filter2D(tile, -1, kb, borderType=cv2.BORDER_REPLICATE)
    cv2.imwrite(f"{A}/map/t{i}_b.jpg", bl, [cv2.IMWRITE_JPEG_QUALITY, 86])


# ---------- 5. 手绘线：画出过程按 12 fps 一张，画完 3 张略不同的轮播 ----------
def smooth_noise(rng, n, amp, cycles=3):
    t = np.linspace(0, 1, n)
    out = np.zeros(n)
    for c in range(1, cycles + 1):
        out += rng.uniform(-1, 1) * np.sin(2 * np.pi * (c * t + rng.uniform(0, 1))) / c
    return out * amp


def render_stroke(polys, size, width, frac=1.0, seed=0, ss=3):
    """polys: 每笔一串点（画布坐标）；frac: 总长度里画到多少。返回 RGBA 墨色线。"""
    rng = np.random.default_rng(seed)
    w, h = size
    im = Image.new("L", (w * ss, h * ss), 0)
    dr = ImageDraw.Draw(im)
    lens = [np.sum(np.hypot(*np.diff(p, axis=0).T)) for p in polys]
    total = sum(lens)
    budget = frac * total
    for p, ln in zip(polys, lens):
        if budget <= 0:
            break
        seg = np.hypot(*np.diff(p, axis=0).T)
        cum = np.concatenate([[0], np.cumsum(seg)])
        keep = cum <= budget
        pts = p[keep]
        if len(pts) < 2:
            break
        wv = width * (1 + smooth_noise(rng, len(p), 0.12, 2))[keep]
        for k in range(len(pts) - 1):
            r = wv[k] * ss / 2
            x0, y0 = pts[k] * ss
            x1, y1 = pts[k + 1] * ss
            dr.line([(x0, y0), (x1, y1)], fill=255, width=int(round(2 * r)))
            dr.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=255)
        budget -= ln
    im = im.resize((w, h), Image.LANCZOS)
    a = np.array(im)
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = 0x15, 0x12, 0x0F
    rgba[..., 3] = a
    return Image.fromarray(rgba, "RGBA")


def bez(p0, c, p1, n=200):
    t = np.linspace(0, 1, n)[:, None]
    return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * c + t ** 2 * p1


def arrow_polys(v):
    Ar = L["arrow"]
    rng = np.random.default_rng(100 + v)
    o = np.array(Ar["origin"], float)
    s = np.array(Ar["start"], float) - o + rng.uniform(-3, 3, 2)
    c = np.array(Ar["ctrl"], float) - o + rng.uniform(-8, 8, 2)
    e = np.array(Ar["end"], float) - o + rng.uniform(-3, 3, 2)
    shaft = bez(s, c, e)
    nrm = np.stack([-(np.gradient(shaft[:, 1])), np.gradient(shaft[:, 0])], 1)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
    shaft = shaft + nrm * smooth_noise(rng, len(shaft), 2.5, 3)[:, None]
    d = (e - c) / np.linalg.norm(e - c)
    heads = []
    for sgn in (1, -1):
        ang = math.radians(28 + rng.uniform(-3, 3)) * sgn
        R = np.array([[math.cos(ang), -math.sin(ang)], [math.sin(ang), math.cos(ang)]])
        tip = e + rng.uniform(-2, 2, 2)
        back = tip - (R @ d) * (Ar["head_len"] + rng.uniform(-6, 6))
        heads.append(np.linspace(back, tip, 30))
    return [shaft, heads[0][::-1][::-1], heads[1]]


def circle_polys(v):
    Ci = L["circle"]
    rng = np.random.default_rng(200 + v)
    o = np.array(Ci["origin"], float)
    cx, cy = np.array(Ci["center"], float) - o
    rx, ry = Ci["rx"], Ci["ry"]
    a0 = math.radians(Ci["start_deg"] + rng.uniform(-4, 4))
    sweep = math.radians(Ci["sweep_deg"] + rng.uniform(-5, 5))
    t = np.linspace(0, 1, 400)
    ang = a0 + sweep * t
    grow = 1 + Ci["spiral"] * t + smooth_noise(rng, len(t), 0.018, 3)
    pts = np.stack([cx + rx * grow * np.cos(ang), cy + ry * grow * np.sin(ang)], 1)
    return [pts]


for name, fn, spec in (("arrow", arrow_polys, L["arrow"]), ("circle", circle_polys, L["circle"])):
    size = tuple(spec["size"])
    n = spec["draw_steps"]
    for k in range(n):
        render_stroke(fn(k % 3), size, spec["width"], frac=(k + 1) / n, seed=k % 3).save(f"{A}/hand/{name}_d{k}.png")
    for v in range(3):
        render_stroke(fn(v), size, spec["width"], frac=1.0, seed=v).save(f"{A}/hand/{name}_b{v}.png")


# ---------- 6. 音效（合成）：打字机按键、纸张轻拍、甩镜风声、荧光笔、记号笔 ----------
SR = 48000
dur = L["duration"]
mix = np.zeros(int(SR * dur) + SR)
rng = np.random.default_rng(7)


def place(sig, t, gain):
    i = int(t * SR)
    mix[i:i + len(sig)] += sig * gain


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def bandpass(x, lo, hi):
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    f[(fr < lo) | (fr > hi)] = 0
    return np.fft.irfft(f, len(x))


def key_click(seed):
    r = np.random.default_rng(seed)
    n = int(0.06 * SR)
    noise = bandpass(r.standard_normal(n), 1500, 7000) * env(n, 0.0008, 0.008)
    thump = np.sin(2 * np.pi * r.uniform(180, 240) * np.arange(n) / SR) * env(n, 0.001, 0.012) * 0.6
    s = noise + thump
    return s / np.abs(s).max()


def paper_tap():
    n = int(0.25 * SR)
    s = bandpass(rng.standard_normal(n), 200, 3500) * env(n, 0.002, 0.04)
    return s / np.abs(s).max()


def whoosh(d=0.38):
    n = int(d * SR)
    x = rng.standard_normal(n)
    out = np.zeros(n)
    seg = 1024
    for i in range(0, n, seg):
        c = 600 + 2200 * math.sin(math.pi * min(1, i / n))
        out[i:i + seg] = bandpass(x[i:i + seg], c * 0.6, c * 1.6)[: len(out[i:i + seg])]
    t = np.arange(n) / n
    s = out * np.sin(np.pi * t) ** 1.5
    return s / np.abs(s).max()


def scribble(d, lo, hi, rate):
    n = int(d * SR)
    x = bandpass(rng.standard_normal(n), lo, hi)
    t = np.arange(n) / SR
    am = 0.55 + 0.45 * np.abs(np.sin(2 * np.pi * rate * t))
    e = np.minimum(1, t / 0.03) * np.minimum(1, (d - t) / 0.06)
    s = x * am * e
    return s / np.abs(s).max()


for k, t in enumerate(L["sfx"]["keys"]):
    place(key_click(k), t, 0.12)
for t in L["sfx"]["taps"]:
    place(paper_tap(), t, 0.10)
for t in L["sfx"]["whoosh"]:
    place(whoosh(), t, 0.07)
for t, d in L["sfx"]["marker"]:
    place(scribble(d, 2500, 9000, 7), t, 0.035)
for t, d in L["sfx"]["pen"]:
    place(scribble(d, 1200, 6000, 11), t, 0.04)
mix = mix[: int(SR * dur)]
pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
with wave.open(f"{A}/sfx.wav", "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("ok")
