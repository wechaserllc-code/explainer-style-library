"""试样对照测量：在我们渲出来的试样上，尽量用和原作一样的量法逐项量，输出 JSON（对照表的数据来源）。
量法对应 ../tools 里量原作的脚本：
  字幕      = subsize.py：缩到 720p，底部 y540-715、x200-1080 找近白像素(RGB>=232)，最长连续行=字高
  色板      = frames.py：每秒 2 帧缩到 160x90，Lab k-means k=10；强调色只取 S>90 且 V>60 的像素再聚 k=6
  切点      = scenes.py：ffmpeg scene 分数（320 宽），阈值 0.3，0.4 秒内的切点合并
  版式      = 在 1440p 帧上按颜色找元素的外框和字的上下沿（原作是在 720p 关键帧上读像素）
色差用 CIEDE2000。
用法: python3 -I measure_test.py <test.mp4> <out_json> [--ref-frames <ref目录>]
"""
import json
import math
import os
import re
import subprocess
import sys
import tempfile

import cv2
import numpy as np

VIDEO, OUT = sys.argv[1], sys.argv[2]
REF_DIR = sys.argv[sys.argv.index("--ref-frames") + 1] if "--ref-frames" in sys.argv else None
W, H = 2560, 1440

# 字幕时间轴（和 compositions/caps.html 一致）
CAPS = [(1.2, 3.33, "你可能以为它靠卖货赚钱"), (3.33, 6.53, "可它一年卖掉将近2700亿美元的货"),
        (6.53, 8.33, "会员费只有53亿"), (8.33, 10.73, "却相当于全年净利润的三分之二"),
        (10.73, 12.75, "它真正卖的 是那张卡"), (13.0, 14.89, "会员费是怎么涨起来的"), (14.89, 15.6, "看这张图")]
COUNT = re.compile(r"[\u4e00-\u9fff]|[A-Za-z0-9]+|[，。！？、“”\"~]")
HOOK_END = 12.75

# 说明书第 4 节色板
STYLE_MAIN = {"舞台底": "#0D0C10", "暗纹": "#292228", "次要文字": "#605852"}
STYLE_ACCENT = {"强调色亮部": "#D6C66E", "强调色暗部": "#9B7748"}


# ---------- 颜色 ----------
def hex2rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float)


def rgb2lab(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
    xyz = m @ c / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def de2000(lab1, lab2):
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dhp = 0 if C1p * C2p == 0 else (h2p - h1p if abs(h2p - h1p) <= 180 else h2p - h1p - 360 if h2p > h1p else h2p - h1p + 360)
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hbp = h1p + h2p if C1p * C2p == 0 else ((h1p + h2p) / 2 if abs(h1p - h2p) <= 180 else ((h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2))
    T = 1 - 0.17 * math.cos(math.radians(hbp - 30)) + 0.24 * math.cos(math.radians(2 * hbp)) + 0.32 * math.cos(math.radians(3 * hbp + 6)) - 0.20 * math.cos(math.radians(4 * hbp - 63))
    dth = 30 * math.exp(-(((hbp - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * dth)) * Rc
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def de_hex(h1, h2):
    return round(de2000(rgb2lab(hex2rgb(h1)), rgb2lab(hex2rgb(h2))), 1)


# ---------- 抽帧 ----------
def frame_at(t):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "f.png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", VIDEO, "-frames:v", "1", p], check=True)
        return cv2.imread(p)


def runs(on):
    """布尔序列里所有连续为真的段 (起, 止)。"""
    out, s = [], None
    for i, v in enumerate(list(on) + [False]):
        if v and s is None:
            s = i
        if not v and s is not None:
            out.append((s, i - 1))
            s = None
    return out


def bands(mask, min_px=3, gap=2):
    """按行统计掩码，返回文字带（行段），相隔不超过 gap 行的合并。"""
    r = runs(mask.sum(1) >= min_px)
    merged = []
    for a, b in r:
        if merged and a - merged[-1][1] <= gap:
            merged[-1] = (merged[-1][0], b)
        else:
            merged.append((a, b))
    return merged


def bbox(mask):
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())


def pct_box(b, w=W, h=H):
    x0, x1, y0, y1 = b
    return {"x%": [round(100 * x0 / w, 1), round(100 * (x1 + 1) / w, 1)], "y%": [round(100 * y0 / h, 1), round(100 * (y1 + 1) / h, 1)],
            "w%W": round(100 * (x1 - x0 + 1) / w, 1), "h%H": round(100 * (y1 - y0 + 1) / h, 1)}


def largest_component(mask):
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    if n <= 1:
        return None
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    return lab == k


res = {"video": os.path.basename(VIDEO)}

# ---------- 1 字幕 ----------
cap = cv2.VideoCapture(VIDEO)
fps = cap.get(cv2.CAP_PROP_FPS) or 30
rows, i = [], 0
while True:
    ok = cap.grab()
    if not ok:
        break
    t = i / fps
    if i % int(round(fps / 2)) == 0:  # 每 0.5 秒一帧（原作每 1 秒；我们的片子只有 16 秒，取密一点）
        cue = next((c for c in CAPS if c[0] + 0.1 <= t <= c[1] - 0.05), None)
        if cue:
            ok, fr = cap.retrieve()
            fr = cv2.resize(fr, (1280, 720), interpolation=cv2.INTER_AREA)
            n = len(COUNT.findall(cue[2]))
            band = fr[540:715, 200:1080]
            m = (band >= 232).all(axis=2)
            on = m.sum(1) > 4
            best = max(runs(on), key=lambda r: r[1] - r[0], default=None)
            if best:
                y0, y1 = best
                h = y1 - y0 + 1
                cols = np.where(m[y0:y1 + 1].any(0))[0]
                rows.append({"t": round(t, 2), "text": cue[2], "glyph_h_px720": int(h), "y_center_px720": round(540 + (y0 + y1) / 2, 1),
                             "width_px720": int(cols[-1] - cols[0] + 1), "chars": n, "em_px720": round((cols[-1] - cols[0] + 1) / n, 1),
                             "kept": bool(18 <= h <= 60 and n >= 4)})
    i += 1
cap.release()
kept = [r for r in rows if r["kept"]]
res["字幕"] = {
    "frames_used": len(kept), "frames_dropped": len(rows) - len(kept),
    "glyph_h_px720_median": float(np.median([r["glyph_h_px720"] for r in kept])) if kept else None,
    "glyph_h_pctH": round(100 * float(np.median([r["glyph_h_px720"] for r in kept])) / 720, 2) if kept else None,
    "y_center_pctH": round(100 * float(np.median([r["y_center_px720"] for r in kept])) / 720, 1) if kept else None,
    "em_pctH": round(100 * float(np.median([r["em_px720"] for r in kept])) / 720, 2) if kept else None,
    "chars_per_line_max": max(len(COUNT.findall(c[2])) for c in CAPS),
    "rows": rows,
}

# ---------- 2 色板、亮度、高饱和像素 ----------
cap = cv2.VideoCapture(VIDEO)
pool, lumas, i = [], [], 0
step = int(round(fps / 2))
while True:
    ok = cap.grab()
    if not ok:
        break
    if i % step == 0:
        ok, fr = cap.retrieve()
        lumas.append(float(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).mean()))
        pool.append(cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA).reshape(-1, 3))
    i += 1
cap.release()
data = np.concatenate(pool).astype(np.float32)
lab = cv2.cvtColor(data.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
cv2.setRNGSeed(7)
_, labels, centers = cv2.kmeans(lab, 10, None, crit, 3, cv2.KMEANS_PP_CENTERS)
counts = np.bincount(labels.ravel(), minlength=10)
cent = cv2.cvtColor(centers.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2BGR).reshape(-1, 3)
palette = [{"hex": "#%02X%02X%02X" % (int(cent[k][2]), int(cent[k][1]), int(cent[k][0])), "share_pct": round(100 * counts[k] / counts.sum(), 1)}
           for k in np.argsort(-counts)]
hsv = cv2.cvtColor(data.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2HSV).reshape(-1, 3)
mask = (hsv[:, 1] > 90) & (hsv[:, 2] > 60)
accents = []
if mask.sum() > 200:
    _, l2, c2 = cv2.kmeans(lab[mask], 6, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    n2 = np.bincount(l2.ravel(), minlength=6)
    c2b = cv2.cvtColor(c2.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2BGR).reshape(-1, 3)
    accents = [{"hex": "#%02X%02X%02X" % (int(c2b[k][2]), int(c2b[k][1]), int(c2b[k][0])), "share_of_saturated_pct": round(100 * n2[k] / n2.sum(), 1)}
               for k in np.argsort(-n2)]


def nearest(target, cands, key="hex"):
    best = min(cands, key=lambda c: de_hex(target, c[key]))
    return {"说明书": target, "最近的簇": best[key], "色差ΔE00": de_hex(target, best[key]), "簇占比": best.get("share_pct", best.get("share_of_saturated_pct"))}


res["色板"] = {"palette": palette, "accents": accents, "saturated_pixel_pct": round(100 * float(mask.mean()), 1),
             "luma_mean": round(float(np.mean(lumas)), 1),
             "主色对照": {k: nearest(v, palette) for k, v in STYLE_MAIN.items()},
             "强调色对照": {k: nearest(v, accents) for k, v in STYLE_ACCENT.items()} if accents else None}

# ---------- 3 切点 ----------
with tempfile.TemporaryDirectory() as td:
    meta = os.path.join(td, "m.txt")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", VIDEO, "-an", "-vf",
                    f"scale=320:-2,select='gte(scene\\,0)',metadata=print:file={meta}", "-f", "null", "-"], check=True)
    sc, t = [], None
    for line in open(meta):
        m = re.search(r"pts_time:([0-9.]+)", line)
        if m:
            t = float(m.group(1))
        m = re.search(r"lavfi.scene_score=([0-9.]+)", line)
        if m and t is not None:
            sc.append((t, float(m.group(1))))
cuts = []
for t, s in sc:
    if s >= 0.3 and not (cuts and t - cuts[-1] < 0.4):
        cuts.append(round(t, 3))
hook_cuts = [c for c in cuts if c < HOOK_END - 0.05]
edges = [0.0] + hook_cuts + [HOOK_END]
shots = [round(b - a, 2) for a, b in zip(edges, edges[1:])]
res["切点"] = {"all_cuts": cuts, "hook_cuts": hook_cuts, "hook_cuts_per_min": round(len(hook_cuts) / HOOK_END * 60, 1),
             "hook_cuts_in_first_12s": len([c for c in hook_cuts if c < 12]), "hook_shots_s": shots,
             "hook_shot_median_s": float(np.median(shots)),
             "scores_at_cuts": [[round(t, 2), round(s, 3)] for t, s in sc if s >= 0.15]}

# ---------- 4 版式（1440p 帧） ----------
L = {}

# 4a 钩子第一镜：AI 标识、关键词立体字、剪影的头和脸框
f = frame_at(0.6)
b, g, r = [f[..., k].astype(int) for k in range(3)]
white = (b >= 235) & (g >= 235) & (r >= 235)
roi = np.zeros_like(white)
roi[0:220, 0:800] = True
bd = bands(white & roi)
L["AI标识"] = {"glyph_h_px": (bd[0][1] - bd[0][0] + 1) if bd else None, "要求": "≥72 px（短边 5%）"}
sat = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)[..., 1].astype(int)
silver = (sat < 40) & (r >= 120)  # 银色渐变中段约 #8B9099，阈值放到 120；剪影 #4D4549 不会进来
roi = np.zeros_like(silver)
roi[int(0.74 * H):int(0.95 * H), int(0.25 * W):int(0.75 * W)] = True
bd = bands(silver & roi, min_px=6)
if bd:
    a, z = max(bd, key=lambda x: x[1] - x[0])
    L["关键词立体字"] = {"glyph_h_pctH": round(100 * (z - a + 1) / H, 1), "y%": [round(100 * a / H, 1), round(100 * (z + 1) / H, 1)]}
# 头顶：沿中线 x=50%W 从上往下找第一个头部颜色的像素（棚景调亮后整块找色会混进背景）
colc = f[:, W // 2].astype(int)
hit = np.where((abs(colc[:, 2] - 110) <= 5) & (abs(colc[:, 1] - 102) <= 5) & (abs(colc[:, 0] - 106) <= 5))[0]
head_top = int(hit.min()) if len(hit) else None
rowc = f[330].astype(int)
hx = np.where((abs(rowc[:, 2] - 110) <= 5) & (abs(rowc[:, 1] - 102) <= 5) & (abs(rowc[:, 0] - 106) <= 5))[0]
hb = (int(hx.min()), int(hx.max()), head_top, head_top)
gold = (r > 150) & (g > 140) & (b < 150) & (r - b > 50)
roi = np.zeros_like(gold)
roi[0:int(0.45 * H), int(0.35 * W):int(0.65 * W)] = True
fb = bbox(gold & roi)
L["主持人中近景"] = {"头顶_pctH": round(100 * hb[2] / H, 1), "头中心x_pctW": round(100 * (hb[0] + hb[1]) / 2 / W, 1),
                 "脸框高_pctH": round(100 * (fb[3] - fb[2] + 1) / H, 1) if fb else None,
                 "脸框中心x_pctW": round(100 * (fb[0] + fb[1]) / 2 / W, 1) if fb else None}

# 4b 大数字卡：数字是金色渐变，按亮度找；数字字高取最高的两个连通块（“5”“3”）
f = frame_at(7.9)
luma = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(int)
bright = luma >= 110
roi = np.zeros_like(bright)
roi[int(0.15 * H):int(0.75 * H), int(0.25 * W):int(0.75 * W)] = True
n, lab_, st, _ = cv2.connectedComponentsWithStats((bright & roi).astype(np.uint8), 8)
hs = sorted((st[k, cv2.CC_STAT_HEIGHT], st[k, cv2.CC_STAT_TOP]) for k in range(1, n) if st[k, cv2.CC_STAT_AREA] > 2000)
digits = hs[-2:]
L["大数字卡"] = {"数字字高_pctH": round(100 * float(np.mean([d[0] for d in digits])) / H, 1),
              "数字上沿_pctH": round(100 * min(d[1] for d in digits) / H, 1)}
roi2 = np.zeros_like(bright)
roi2[int(0.53 * H):int(0.70 * H), int(0.25 * W):int(0.75 * W)] = True
bd2 = bands(bright & roi2, min_px=4, gap=6)
L["大数字卡"]["换算行_bands_pctH"] = [[round(100 * a / H, 1), round(100 * (z + 1) / H, 1), round(100 * (z - a + 1) / H, 1)] for a, z in bd2]

# 4c 换算白卡（不出镜的全屏白卡）
f = frame_at(10.2)
b, g, r = [f[..., k].astype(int) for k in range(3)]
wc = largest_component((b >= 245) & (g >= 245) & (r >= 245))
L["全屏白卡"] = pct_box(bbox(wc))

# 4d 图表段
f = frame_at(15.3)
b, g, r = [f[..., k].astype(int) for k in range(3)]
hsvf = cv2.cvtColor(f, cv2.COLOR_BGR2HSV).astype(int)
wc = largest_component((b >= 245) & (g >= 245) & (r >= 245))
cb = bbox(wc)
x0, x1 = cb[0], cb[1]
# 卡的右上角被标题牌盖住，直接量右边会偏短；改用上下两条边在可见处的直线外推到左右两端
def edge_y(x, top=True):
    col = np.where(wc[:, x])[0]
    return col.min() if top else col.max()
xa, xb = x0 + 40, x0 + int(0.55 * (x1 - x0))
ta, tb_ = edge_y(xa), edge_y(xb)
ba, bb_ = edge_y(xa, False), edge_y(x1 - 40, False)
top_at = lambda x: ta + (tb_ - ta) * (x - xa) / (xb - xa)
bot_at = lambda x: ba + (bb_ - ba) * (x - xa) / (x1 - 40 - xa)
lh, rh = bot_at(x0) - top_at(x0), bot_at(x1) - top_at(x1)
L["斜放白卡"] = dict(pct_box(cb), 左边高_pctH=round(100 * lh / H, 1), 右边高_pctH=round(100 * rh / H, 1), 左右边高比=f"1:{rh / lh:.2f}")
plate = (hsvf[..., 1] > 70) & (hsvf[..., 2] > 90) & (hsvf[..., 0] >= 85) & (hsvf[..., 0] <= 145)
roi = np.zeros_like(plate)
roi[0:int(0.25 * H), int(0.70 * W):] = True
pb = bbox(largest_component(plate & roi))
L["标题牌"] = pct_box(pb)
white = (b >= 230) & (g >= 230) & (r >= 230)
sub = np.zeros_like(white)
sub[pb[2] + 6:pb[3] - 6, pb[0] + 6:pb[1] - 6] = True
bd = bands(white & sub, min_px=3, gap=3)
L["标题牌"]["字带_pctH"] = [round(100 * (z - a + 1) / H, 2) for a, z in bd]
band = (r >= 240) & (g >= 240) & (b >= 140) & (b <= 200)
bb = bbox(largest_component(band))
L["高亮带"] = dict(pct_box(bb), 取色="#%02X%02X%02X" % tuple(int(np.median(c[band])) for c in (r, g, b)))
dark = (r < 120) & (g < 120) & (b < 120)
sub = np.zeros_like(dark)
sub[bb[2]:bb[3], bb[0]:bb[1]] = True
bd = bands(dark & sub, min_px=4, gap=4)
L["卡内数字标签"] = {"bands_pctH": [[round(100 * a / H, 1), round(100 * (z - a + 1) / H, 2)] for a, z in bd]}
goldb = (r > 180) & (g > 160) & (b > 70) & (b < 150) & (r - b > 60)
roi = np.zeros_like(goldb)
roi[0:int(0.65 * H), 0:int(0.25 * W)] = True
wb = bbox(largest_component(goldb & roi))
L["主持人小窗"] = pct_box(wb)
navy = (b > r + 25) & (b > 70) & (r < 90) & (hsvf[..., 2] < 150)
roi = np.zeros_like(navy)
roi[int(0.74 * H):int(0.93 * H), 0:int(0.25 * W)] = True
nb = largest_component(navy & roi)
tb = bbox(nb)
ys = np.where(nb.any(1))[0]
L["章节签主框"] = dict(pct_box(tb), 上沿右端_pctW=round(100 * (np.where(nb[ys[3]])[0].max() + 1) / W, 1),
                     下沿右端_pctW=round(100 * (np.where(nb[ys[-4]])[0].max() + 1) / W, 1))
white = (b >= 200) & (g >= 200) & (r >= 200)
sub = np.zeros_like(white)
sub[tb[2] + 4:tb[3] - 4, 0:tb[1]] = True
bd = bands(white & sub, min_px=3, gap=3)
L["章节签主框"]["字带_pctH"] = [[round(100 * a / H, 1), round(100 * (z - a + 1) / H, 2)] for a, z in bd]
res["版式"] = L

# ---------- 5 进场时间（逐帧） ----------
cap = cv2.VideoCapture(VIDEO)
cap.set(cv2.CAP_PROP_POS_FRAMES, int(12.6 * fps))
seq = []
for k in range(int(12.6 * fps), int(13.8 * fps)):
    ok, fr = cap.read()
    if not ok:
        break
    b, g, r = [fr[..., c].astype(int) for c in range(3)]
    yel = int(((r >= 240) & (g >= 240) & (b >= 140) & (b <= 200)).sum())
    nv = (b > r + 25) & (b > 70) & (r < 90)
    nv[:int(0.74 * H)] = False
    nv[:, int(0.25 * W):] = False
    xs = np.where(nv.any(0))[0]
    seq.append({"t": round(k / fps, 3), "高亮带像素": yel, "章节签右沿_pctW": round(100 * (xs.max() + 1) / W, 1) if len(xs) else 0})
cap.release()
first_band = next((s["t"] for s in seq if s["高亮带像素"] > 500), None)
res["进场"] = {"切到图表": 12.75, "高亮带首次出现": first_band, "高亮带延迟_s": round(first_band - 12.75, 2) if first_band else None,
             "章节签逐帧右沿": [(s["t"], s["章节签右沿_pctW"]) for s in seq if 12.7 <= s["t"] <= 13.4]}

# ---------- 6 原作关键帧上的章节签字高（复核说明书 3.8%H） ----------
if REF_DIR:
    rr = {}
    for name in sorted(os.listdir(REF_DIR)):
        if not name.startswith(("K04", "K07", "K12")):
            continue
        fr = cv2.imread(os.path.join(REF_DIR, name))
        h, w = fr.shape[:2]
        b, g, r = [fr[..., c].astype(int) for c in range(3)]
        white = (b >= 200) & (g >= 200) & (r >= 200)
        sub = np.zeros_like(white)
        sub[int(0.79 * h):int(0.90 * h), 0:int(0.16 * w)] = True
        bd = bands(white & sub, min_px=2, gap=2)
        rr[name[:3]] = [[round(100 * a / h, 1), round(100 * (z - a + 1) / h, 2)] for a, z in bd]
    res["原作章节签字带_pctH"] = rr

json.dump(res, open(OUT, "w"), ensure_ascii=False, indent=1)
short = {k: v for k, v in res.items() if k not in ("字幕",)}
short["字幕"] = {k: v for k, v in res["字幕"].items() if k != "rows"}
print(json.dumps(short, ensure_ascii=False, indent=1)[:6000])
