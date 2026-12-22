"""试样和原片用同一套量法（对照表的数据来源）。原片和试样都用这个脚本量，口径一致。
子命令：
  palette <视频> <起秒> <止秒> [--step 0.25] [--k 7]
      每 step 秒抽一帧缩到 160x90，Lab 空间 k-means，每类取像素中位色（和 ../tools/palette.py 同一个量法）。
  motion <视频> <起秒> <止秒> [--fps 30] [--thr 10] [--min-frac 0.001]
      “画面在动”的时间占比：每 1/fps 秒比一次相邻两帧（缩到 320x180），像素最大通道差 > thr 的像素占比 > min-frac 算“在动”。
      输出在动的帧占比、最长一段静止（秒），和每 0.5 秒一格的在动像素占比曲线。
  bands <视频> <t1> <t2> [--rows 0-0.35,0.35-0.65,0.65-1] [--cols 0-1]
      视差：把画面按高度切成几条横带，每条带里用 ORB + 相似变换估 t1→t2 的缩放和平移（720p 像素，换成 1440p 要 ×2）。
      --cols 只看这几段列（画面宽的比例），用来躲开不动的字幕条。
  pop <视频> <起秒> <止秒> <x,y,w,h> [--bg #rrggbb] [--tol 40] [--fg #rrggbb]
      弹出的时间和过冲：框里和底色差 > tol 的像素算物体（给了 --fg 就改成“和这个颜色差 < tol”的像素算物体），逐帧量物体外框宽度；
      报出现那帧、最宽那帧、回到最终宽度 ±1% 那帧，主动作秒数、回弹秒数、过冲比例。
  tones <图片> <x,y,w,h> [--max-k 8] [--de 6]
      一个物体几个色阶：裁出物体（矩形里去掉和四角背景色相近的像素），k=1..max-k 做 k-means，
      取“95% 像素离自己的类中心 ΔE00 < de”的最小 k；再报每类占比（<3% 的不算一个色阶）。
  outline <图片> <x,y,w,h>
      有没有描边：在物体的颜色边界上（Canny），看边界两侧 3 px 外的亮度和边界本身的亮度；
      边界比两侧都暗 25 级以上的像素占比 = 描边占比（原作 0 附近，黑描边的插画 > 30%）。
用法：python3 -I vidstats.py <子命令> ...  结果打印 JSON。
"""
import argparse
import json
import math
import subprocess
import sys

import cv2
import numpy as np


def frames_at(path, times, size=None):
    """从头顺序解码，按帧号取最接近各时刻的帧（cv2 按毫秒跳转不准）。"""
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    want = sorted(set(round(t * fps) for t in times))
    got, k, i = {}, 0, 0
    while i < len(want):
        ok, fr = cap.read()
        if not ok:
            break
        while i < len(want) and want[i] < k:
            i += 1
        if i < len(want) and want[i] == k:
            got[k] = cv2.resize(fr, size, interpolation=cv2.INTER_AREA) if size else fr
            i += 1
        k += 1
    cap.release()
    return [(n / fps, got[n]) for n in want if n in got], fps


# ---------- 颜色 ----------
def hex_of(bgr):
    b, g, r = [int(round(v)) for v in bgr]
    return f"#{r:02x}{g:02x}{b:02x}"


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
    f = lambda h: rgb2lab([int(h[i:i + 2], 16) for i in (1, 3, 5)])
    return round(de2000(f(h1), f(h2)), 1)


def kmeans_palette(px_bgr, k):
    X = px_bgr.astype(np.float32)
    lab = cv2.cvtColor(X.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    cv2.setRNGSeed(7)
    _, lbl, _ = cv2.kmeans(lab, k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
    lbl = lbl.ravel()
    cols = []
    for c in range(k):
        m = lbl == c
        if m.any():
            cols.append({"hex": hex_of(np.median(X[m], axis=0)), "share": round(float(m.mean()), 3)})
    return sorted(cols, key=lambda c: -c["share"])


def cmd_palette(a):
    times = list(np.arange(a.t0, a.t1 + 1e-6, a.step))
    fr, _ = frames_at(a.video, times, (160, 90))
    px = np.concatenate([f.reshape(-1, 3) for _, f in fr])
    return {"frames": len(fr), "colors": kmeans_palette(px, a.k)}


# ---------- 动 ----------
def cmd_motion(a):
    cap = cv2.VideoCapture(a.video)
    vfps = cap.get(cv2.CAP_PROP_FPS) or 30
    stride = max(1, int(round(vfps / a.fps)))
    k, prev, rows = 0, None, []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        t = k / vfps
        k += 1
        if t < a.t0 - 1e-6 or (k - 1) % stride:
            continue
        if t > a.t1:
            break
        g = cv2.resize(fr, (320, 180), interpolation=cv2.INTER_AREA).astype(np.int16)
        if prev is not None:
            d = np.abs(g - prev).max(axis=2)
            rows.append((round(t, 3), float((d > a.thr).mean())))
        prev = g
    cap.release()
    mv = [f > a.min_frac for _, f in rows]
    longest, run = 0, 0
    for m in mv:
        run = 0 if m else run + 1
        longest = max(longest, run)
    curve = {}
    for t, f in rows:
        key = round(math.floor((t - a.t0) / 0.5) * 0.5 + a.t0, 2)
        curve[key] = max(curve.get(key, 0), round(100 * f, 2))
    return {"pairs": len(rows), "moving_pct": round(100 * sum(mv) / max(1, len(mv)), 1),
            "longest_still_s": round(longest / a.fps, 2), "moving_px_pct_median": round(100 * float(np.median([f for _, f in rows])), 2),
            "curve_max_moving_px_pct_per_0.5s": curve}


# ---------- 视差 ----------
def sim(g1, g2, mask):
    orb = cv2.ORB_create(3000)
    k1, d1 = orb.detectAndCompute(g1, mask)
    k2, d2 = orb.detectAndCompute(g2, mask)
    if d1 is None or d2 is None:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
    if len(m) < 12:
        return None
    p1 = np.float32([k1[x.queryIdx].pt for x in m])
    p2 = np.float32([k2[x.trainIdx].pt for x in m])
    M, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if M is None or inl is None or inl.sum() < 10:
        return None
    return {"scale": round(float(np.hypot(M[0, 0], M[0, 1])), 4), "tx": round(float(M[0, 2]), 1), "ty": round(float(M[1, 2]), 1),
            "inliers": int(inl.sum())}


def cmd_bands(a):
    fr, _ = frames_at(a.video, [a.t1, a.t2], (1280, 720))
    g1, g2 = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for _, f in fr]
    out = {}
    cm = np.zeros(1280, bool)
    for c in a.cols.split(","):
        c0, c1 = [float(v) for v in c.split("-")]
        cm[int(c0 * 1280):int(c1 * 1280)] = True
    for band in a.rows.split(","):
        y0, y1 = [float(v) for v in band.split("-")]
        mask = np.zeros_like(g1)
        mask[int(y0 * 720):int(y1 * 720)] = 255
        mask[:, ~cm] = 0
        out[band] = sim(g1, g2, mask)
    return {"t1": a.t1, "t2": a.t2, "bands": out}


# ---------- 色阶 / 描边 ----------
def crop_obj(path, box):
    im = cv2.imread(path)
    x, y, w, h = [int(v) for v in box.split(",")]
    c = im[y:y + h, x:x + w]
    corners = np.array([c[0, 0], c[0, -1], c[-1, 0], c[-1, -1]], float)
    bg = np.median(corners, axis=0)
    obj = np.linalg.norm(c.astype(float) - bg, axis=2) > 30
    return c, obj


def cmd_tones(a):
    c, obj = crop_obj(a.image, a.box)
    px = c[obj].astype(np.float32)
    lab = cv2.cvtColor(px.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    res = None
    for k in range(1, a.max_k + 1):
        cv2.setRNGSeed(7)
        _, lbl, cen = cv2.kmeans(lab, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
        lbl = lbl.ravel()
        # OpenCV 的 8 位 Lab：L*255/100、a+128、b+128，换回真 Lab 算 ΔE00
        tl = lambda v: (v[0] * 100 / 255, v[1] - 128, v[2] - 128)
        sample = np.random.RandomState(1).choice(len(lab), min(3000, len(lab)), replace=False)
        des = np.array([de2000(tl(lab[i]), tl(cen[lbl[i]])) for i in sample])
        if np.percentile(des, 95) < a.de or k == a.max_k:
            shares = np.bincount(lbl, minlength=k) / len(lbl)
            order = np.argsort(-shares)
            cols = [{"hex": hex_of(np.median(px[lbl == j], axis=0)), "share": round(float(shares[j]), 3)} for j in order]
            res = {"k": k, "tones_ge3pct": int((shares >= 0.03).sum()), "p95_dE": round(float(np.percentile(des, 95)), 1), "colors": cols}
            break
    res["obj_px"] = int(obj.sum())
    return res


def cmd_outline(a):
    c, obj = crop_obj(a.image, a.box)
    L = cv2.cvtColor(c, cv2.COLOR_BGR2LAB)[..., 0].astype(float)
    edges = cv2.Canny(cv2.GaussianBlur(c, (3, 3), 0), 40, 120) > 0
    gx = cv2.Sobel(L, cv2.CV_64F, 1, 0, ksize=3)
    gy = cv2.Sobel(L, cv2.CV_64F, 0, 1, ksize=3)
    ys, xs = np.where(edges)
    h, w = L.shape
    dark, tot = 0, 0
    for y, x in zip(ys, xs):
        n = np.hypot(gx[y, x], gy[y, x])
        if n < 1e-6:
            continue
        dx, dy = gx[y, x] / n, gy[y, x] / n
        p = (int(round(y + 4 * dy)), int(round(x + 4 * dx)))
        q = (int(round(y - 4 * dy)), int(round(x - 4 * dx)))
        if not (0 <= p[0] < h and 0 <= p[1] < w and 0 <= q[0] < h and 0 <= q[1] < w):
            continue
        tot += 1
        # 线芯取边界点附近 ±1 px 里最暗的
        core = L[max(0, y - 1):y + 2, max(0, x - 1):x + 2].min()
        if core < L[p] - 25 and core < L[q] - 25:
            dark += 1
    return {"edge_px": tot, "outline_like_pct": round(100 * dark / max(1, tot), 1)}


def cmd_pop(a):
    cap = cv2.VideoCapture(a.video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    x, y, w, h = [int(v) for v in a.box.split(",")]
    bg = np.array([int(a.bg[i:i + 2], 16) for i in (5, 3, 1)], float)
    rows, k = [], 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        t = k / fps
        k += 1
        if t < a.t0 - 1e-6:
            continue
        if t > a.t1:
            break
        c = fr[y:y + h, x:x + w].astype(float)
        if a.fg:  # 物体是“接近这个颜色”的像素（底子很花时用）
            fgc = np.array([int(a.fg[i:i + 2], 16) for i in (5, 3, 1)], float)
            m = np.linalg.norm(c - fgc, axis=2) < a.tol
        else:
            m = np.linalg.norm(c - bg, axis=2) > a.tol
        cols = np.where(m.sum(0) >= 2)[0]
        rows.append((round(t, 3), int(cols[-1] - cols[0] + 1) if len(cols) else 0))
    cap.release()
    ws = [r[1] for r in rows]
    fin = ws[-1]
    on = next(i for i, v in enumerate(ws) if v > 0)
    pk = int(np.argmax(ws))
    st = next(i for i in range(pk, len(ws)) if all(abs(v - fin) <= 0.01 * fin for v in ws[i:]))
    return {"fps": fps, "onset_t": rows[on][0], "peak_t": rows[pk][0], "settle_t": rows[st][0],
            "main_s": round((pk - on + 1) / fps, 3), "settle_s": round((st - pk) / fps, 3),
            "overshoot_pct": round(100 * (ws[pk] - fin) / max(1, fin), 1), "final_w": fin, "widths": rows}


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("palette"); p.add_argument("video"); p.add_argument("t0", type=float); p.add_argument("t1", type=float)
    p.add_argument("--step", type=float, default=0.25); p.add_argument("--k", type=int, default=7)
    p = sp.add_parser("motion"); p.add_argument("video"); p.add_argument("t0", type=float); p.add_argument("t1", type=float)
    p.add_argument("--fps", type=float, default=30); p.add_argument("--thr", type=float, default=10); p.add_argument("--min-frac", type=float, default=0.001)
    p = sp.add_parser("bands"); p.add_argument("video"); p.add_argument("t1", type=float); p.add_argument("t2", type=float)
    p.add_argument("--rows", default="0-0.35,0.35-0.65,0.65-1"); p.add_argument("--cols", default="0-1")
    p = sp.add_parser("pop"); p.add_argument("video"); p.add_argument("t0", type=float); p.add_argument("t1", type=float); p.add_argument("box")
    p.add_argument("--bg", default="#000000"); p.add_argument("--tol", type=float, default=40); p.add_argument("--fg", default="")
    p = sp.add_parser("tones"); p.add_argument("image"); p.add_argument("box"); p.add_argument("--max-k", type=int, default=8); p.add_argument("--de", type=float, default=6)
    p = sp.add_parser("outline"); p.add_argument("image"); p.add_argument("box")
    a = ap.parse_args()
    r = {"palette": cmd_palette, "motion": cmd_motion, "bands": cmd_bands, "tones": cmd_tones, "outline": cmd_outline, "pop": cmd_pop}[a.cmd](a)
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
