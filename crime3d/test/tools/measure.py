"""3D 罪案重现试样的统一量法（底子是 brand3d/test/tools/measure.py，后面加了地图、标签、人名、红线等量法）：
原片片段（1280×544 / 1280×640）和我们的成片（2560×1440）用同一套函数量。
长度统一换算成“占画面高的百分比”（%H）和 1440p 像素；颜色在 sRGB 里取，色差用 CIEDE2000。
用法: python3 -I measure.py <配置.json> <输出.json> [只量这些 id,逗号分隔]
配置: {"items": [{"id": 名字, "kind": 量法, "video": 路径, "t0": 起秒, "t1": 止秒, ...}]}
量法(kind):
  look      每 0.25 秒一帧缩到 320 宽：平均亮度、亮度<40 占比、高饱和像素占比(HSV S>90 且 V>90，和第 10 节同口径)、
            暗部底色(亮度 4–40 的像素中位色)、非高饱和像素的饱和度中位数、颗粒(1280 宽灰度减 3px 高斯模糊的残差，
            只取平坦暗区的标准差)。
  vignette  给几个时间点(平坦画面)：四角(各 12%×12%)和中心(20%×20%)的亮度中位数比 → 四角压暗百分比。
  cuts      ffmpeg scene>=0.15(640 宽)找硬切；另用 160 宽亮度直方图差补暗场切暗场(场景分不到 0.15 的)。
  motion    按切点分镜头，每个镜头 5fps、320 宽，LK 光流 + RANSAC 相似变换 → 每秒缩放%、每秒平移%W，分推/拉/横移/升降/静止。
  parallax  一个镜头里给远、近几个区域：各区域光流位移中位数(px/秒，1440p) → 层间速度比。
  track     区域里按颜色/亮度掩膜取最大连通块质心，逐帧位移曲线 → 走完 10%→90% 的时长、走到一半在第几成、速度峰在第几成。
            "axis": "y" 时只算竖直位移（爆炸图镜头在环绕，横移不算部件自己的位移）。
  textline  某一帧某区域里的文字行：亮(或暗)像素行投影找每行上下沿 → 行高 px(1440p) 和 %H。
  linewidth 某一帧某区域里的细线：横截面连续像素数的中位数 → 线宽 px(1440p)。
  caption   字幕可读性：几个时间点的白字行高、中心位置、描边圈亮度、字后底色亮度和杂乱度、WCAG 对比度。
  parallax 另给每个区域自己的缩放速度(%/秒)和缩放速度比：推镜里的层间速度比用这个，不受区域离中心远近影响。
"""
import json
import math
import subprocess
import sys

import cv2
import numpy as np


# ---------- 基础 ----------
def frames(path, t0, t1, step=None):
    """从头顺序解码，返回 [(t, bgr)]（t0<=t<t1）；step 给秒数时按步长取最近帧。"""
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    out, k = [], 0
    nxt = t0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        t = k / fps
        if t >= t1 - 1e-6:
            break
        if t >= t0 - 0.5 / fps:
            if step is None:
                out.append((t, fr))
            elif t >= nxt - 0.5 / fps:
                out.append((t, fr))
                nxt += step
        k += 1
    cap.release()
    return out, fps


def frame_at(path, t):
    fr, fps = frames(path, t, t + 0.5)
    return fr[0][1]


def roi_px(fr, roi):
    h, w = fr.shape[:2]
    x0, y0, x1, y1 = roi
    return int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)


def crop(fr, roi):
    x0, y0, x1, y1 = roi_px(fr, roi)
    return fr[y0:y1, x0:x1]


def hexc(rgb):
    r, g, b = [int(round(float(v))) for v in rgb]
    return f"#{r:02X}{g:02X}{b:02X}"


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


def small(fr, w=320):
    h = int(round(fr.shape[0] * w / fr.shape[1]))
    return cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)


# ---------- look ----------
def m_look(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"], step=it.get("step", 0.25))
    lum, dark, hs, sat_rest, grain, dark_px = [], [], [], [], [], []
    for t, f in fr:
        s = small(f)
        hsv = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
        y = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).astype(float)
        lum.append(y.mean())
        dark.append((y < 40).mean())
        m = (hsv[..., 1] > 90) & (hsv[..., 2] > 90)
        hs.append(m.mean())
        sat_rest.append(np.median(hsv[..., 1][~m]) if (~m).any() else 0)
        sel = (y >= 4) & (y < 40)
        if sel.any():
            rgb = s[..., ::-1][sel]
            dark_px.append(rgb[:: max(1, len(rgb) // 400)])
        g = cv2.cvtColor(small(f, 1280), cv2.COLOR_BGR2GRAY).astype(float)
        b = cv2.GaussianBlur(g, (0, 0), 3)
        r = g - b
        gx = cv2.Sobel(b, cv2.CV_64F, 1, 0, ksize=3)
        gy = cv2.Sobel(b, cv2.CV_64F, 0, 1, ksize=3)
        flat = (b > 8) & (b < 60) & (np.hypot(gx, gy) < 2.0)
        if flat.sum() > 2000:
            grain.append(float(r[flat].std()))
    dp = np.vstack(dark_px) if dark_px else np.zeros((1, 3))
    base = np.median(dp, axis=0)
    return {"frames": len(fr), "luma_mean": round(float(np.mean(lum)), 1), "share_luma_lt_40": round(float(np.mean(dark)), 3),
            "share_high_sat": round(float(np.mean(hs)), 4), "high_sat_p90_frame": round(float(np.percentile(hs, 90)), 4),
            "dark_base_hex": hexc(base), "sat_median_rest": round(float(np.median(sat_rest)), 1),
            "grain_std_flat_dark_1280": round(float(np.median(grain)), 2) if grain else None, "grain_frames": len(grain)}


# ---------- vignette ----------
def m_vignette(it):
    out = []
    for t in it["times"]:
        f = frame_at(it["video"], t)
        y = cv2.cvtColor(small(f, 640), cv2.COLOR_BGR2GRAY).astype(float)
        h, w = y.shape
        cw, ch = int(0.12 * w), int(0.12 * h)
        corners = [y[:ch, :cw], y[:ch, -cw:], y[-ch:, :cw], y[-ch:, -cw:]]
        corners = [corners[i] for i in it.get("corners", [0, 1, 2, 3])]  # 只取和中心同一种底的角（0 左上 1 右上 2 左下 3 右下）
        c = crop(y, it.get("center_roi", [0.4, 0.4, 0.6, 0.6]))
        cm = float(np.mean([np.median(k) for k in corners]))
        out.append({"t": t, "corner": round(cm, 1), "center": round(float(np.median(c)), 1),
                    "corner_darkening_pct": round(100 * (1 - cm / max(1e-6, float(np.median(c)))), 1)})
    return {"samples": out, "median_darkening_pct": round(float(np.median([o["corner_darkening_pct"] for o in out])), 1)}


# ---------- cuts ----------
def scene_cuts(path, t0, t1, th=0.15):
    cmd = ["ffmpeg", "-v", "error", "-ss", str(t0), "-to", str(t1), "-i", path, "-vf",
           "scale=640:-2,select='gte(scene,0)',metadata=print:file=-", "-an", "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    fr, t = [], None
    for line in out.splitlines():
        if line.startswith("frame:"):
            t = float(line.split("pts_time:")[1].split()[0])
        elif "scene_score" in line and t is not None:
            fr.append((t0 + t, float(line.strip().split("=")[1])))
    ev = []
    for t, s in fr:
        if t < t0 + 0.08 or s < th:
            continue
        if ev and t - ev[-1][1] <= 0.1:
            ev[-1][1] = t
            ev[-1][2] = max(ev[-1][2], s)
            ev[-1][3] += 1
        else:
            ev.append([t, t, s, 1])
    return [round(a, 3) for a, b, s, n in ev if n <= 2], [[round(a, 3), round(b, 3), round(s, 3), n] for a, b, s, n in ev if n > 2]


def dark_cuts(path, t0, t1, known):
    """暗场切暗场：160 宽亮度直方图(32 档)巴氏距离 > 0.25，且前后相邻帧的变化都不到它的一半(单帧突变)。"""
    fr, fps = frames(path, t0, t1)
    hs = []
    for t, f in fr:
        y = cv2.cvtColor(small(f, 160), cv2.COLOR_BGR2GRAY)
        h = cv2.calcHist([y], [0], None, [32], [0, 256])
        hs.append((t, cv2.normalize(h, h).flatten()))
    extra = []
    for i in range(2, len(hs) - 1):
        d = cv2.compareHist(hs[i - 1][1], hs[i][1], cv2.HISTCMP_BHATTACHARYYA)
        d0 = cv2.compareHist(hs[i - 2][1], hs[i - 1][1], cv2.HISTCMP_BHATTACHARYYA)
        d1 = cv2.compareHist(hs[i][1], hs[i + 1][1], cv2.HISTCMP_BHATTACHARYYA)
        t = hs[i][0]
        if d > 0.25 and d0 < 0.5 * d and d1 < 0.5 * d and all(abs(t - k) > 0.2 for k in known):
            extra.append(round(t, 3))
    return extra


def m_cuts(it):
    c, mv = scene_cuts(it["video"], it["t0"], it["t1"], it.get("th", 0.15))
    extra = dark_cuts(it["video"], it["t0"], it["t1"], c) if it.get("dark", True) else []
    allc = sorted(c + extra)
    dur = it["t1"] - it["t0"]
    seg = [it["t0"]] + allc + [it["t1"]]
    shots = [round(b - a, 2) for a, b in zip(seg[:-1], seg[1:])]
    return {"cuts_scene": c, "cuts_dark_extra": extra, "cuts": allc, "cuts_per_min": round(len(allc) / dur * 60, 1),
            "shots_s": shots, "shot_median_s": round(float(np.median(shots)), 2), "motion_events": mv}


# ---------- motion ----------
def sim_flow(a, b):
    p0 = cv2.goodFeaturesToTrack(a, 300, 0.01, 6)
    if p0 is None or len(p0) < 12:
        return None
    p1, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p0, None, winSize=(21, 21), maxLevel=3)
    ok = st.flatten() == 1
    if ok.sum() < 12:
        return None
    M, inl = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5)
    if M is None or inl.sum() < 10:
        return None
    s = float(np.sqrt(M[0, 0] ** 2 + M[1, 0] ** 2))
    h, w = a.shape
    cx, cy = w / 2, h / 2
    tx = M[0, 0] * cx + M[0, 1] * cy + M[0, 2] - cx  # 以画面中心为参考点的平移
    ty = M[1, 0] * cx + M[1, 1] * cy + M[1, 2] - cy
    return tx, ty, s


def classify(z, px, py):
    if abs(z) < 0.8 and math.hypot(px, py) < 1.0:
        return "static_or_micro"
    if abs(z) >= max(abs(px), abs(py)) * 0.8:
        return "push_in" if z > 0 else "pull_out"
    return "pan_truck_orbit" if abs(px) >= abs(py) else "tilt_crane"


def m_motion(it):
    t0, t1 = it["t0"], it["t1"]
    bounds = [t0] + [c for c in it.get("cuts", []) if t0 < c < t1] + [t1]
    fr, fps = frames(it["video"], t0, t1, step=0.2)
    g = [(t, cv2.cvtColor(small(f, 320), cv2.COLOR_BGR2GRAY)) for t, f in fr]
    W, H = g[0][1].shape[1], g[0][1].shape[0]
    shots = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        seq = [(t, x) for t, x in g if a + 0.05 <= t < b - 0.05]
        if len(seq) < 3:
            shots.append({"start": round(a, 2), "dur": round(b - a, 2), "class": "too_short"})
            continue
        zs, pxs, pys = [], [], []
        for (ta, xa), (tb, xb) in zip(seq[:-1], seq[1:]):
            r = sim_flow(xa, xb)
            if r is None:
                continue
            dt = tb - ta
            zs.append(math.log(r[2]) / dt * 100)
            pxs.append(r[0] / W / dt * 100)
            pys.append(r[1] / H / dt * 100)
        if not zs:
            shots.append({"start": round(a, 2), "dur": round(b - a, 2), "class": "no_features"})
            continue
        z, px, py = float(np.median(zs)), float(np.median(pxs)), float(np.median(pys))
        shots.append({"start": round(a, 2), "dur": round(b - a, 2), "zoom_pct_per_s": round(z, 2),
                      "pan_pctW_per_s": round(px, 2), "tilt_pctH_per_s": round(py, 2), "class": classify(z, px, py)})
    valid = [s for s in shots if s["class"] not in ("too_short", "no_features")]
    moving = [s for s in valid if s["class"] != "static_or_micro"]
    return {"shots": shots, "moving_share": round(len(moving) / max(1, len(valid)), 2),
            "push_speeds": [s["zoom_pct_per_s"] for s in valid if s["class"] == "push_in"]}


# ---------- parallax ----------
def m_parallax(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"], step=it.get("step", 0.2))
    g = [(t, cv2.cvtColor(small(f, 640), cv2.COLOR_BGR2GRAY)) for t, f in fr]
    k = 1440 / g[0][1].shape[0]
    res = {}
    for name, roi in it["rois"].items():
        mags = []
        for (ta, a), (tb, b) in zip(g[:-1], g[1:]):
            x0, y0, x1, y1 = roi_px(a, roi)
            mask = np.zeros_like(a)
            mask[y0:y1, x0:x1] = 255
            p0 = cv2.goodFeaturesToTrack(a, 200, 0.005, 5, mask=mask)
            if p0 is None or len(p0) < 6:
                continue
            p1, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p0, None, winSize=(21, 21), maxLevel=3)
            ok = st.flatten() == 1
            if ok.sum() < 6:
                continue
            d = (p1[ok] - p0[ok]).reshape(-1, 2)
            mags.append(float(np.median(np.hypot(d[:, 0], d[:, 1]))) * k / (tb - ta))
        res[name] = round(float(np.median(mags)), 1) if mags else None
        # 区域自己的缩放速度（推镜时各层的放大速度之比 = 层间速度比，不受区域离画面中心远近影响）
        sc = []
        for (ta, a), (tb, b) in zip(g[:-1], g[1:]):
            x0, y0, x1, y1 = roi_px(a, roi)
            mask = np.zeros_like(a)
            mask[y0:y1, x0:x1] = 255
            p0 = cv2.goodFeaturesToTrack(a, 300, 0.003, 4, mask=mask)
            if p0 is None or len(p0) < 10:
                continue
            p1, st, _ = cv2.calcOpticalFlowPyrLK(a, b, p0, None, winSize=(21, 21), maxLevel=3)
            ok = st.flatten() == 1
            if ok.sum() < 10:
                continue
            M, inl = cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.0)
            if M is None:
                continue
            sc.append((math.hypot(M[0, 0], M[1, 0]) - 1) * 100 / (tb - ta))
        res[name + "_scale_pct_s"] = round(float(np.median(sc)), 2) if sc else None
    names = list(it["rois"])
    ref = res[names[-1]]
    res["ratio_to_" + names[-1]] = {n: (round(res[n] / ref, 2) if res[n] and ref else None) for n in names}
    rs = res[names[-1] + "_scale_pct_s"]
    res["scale_ratio_to_" + names[-1]] = {n: (round(res[n + "_scale_pct_s"] / rs, 2) if res[n + "_scale_pct_s"] is not None and rs else None) for n in names}
    return res


# ---------- track ----------
def mask_of(f, spec):
    if spec["mode"] == "bright":
        return (cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) > spec["thr"]).astype(np.uint8)
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
    return (cv2.inRange(hsv, np.array(spec["lo"]), np.array(spec["hi"])) // 255).astype(np.uint8)


def m_track(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    k = 1440 / fr[0][1].shape[0]
    pts = []
    for t, f in fr:
        c = crop(f, it["roi"])
        m = mask_of(c, it["mask"])
        n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
        if n <= 1:
            continue
        i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
        if st[i, cv2.CC_STAT_AREA] < it.get("min_area", 30):
            continue
        x0, y0, _, _ = roi_px(f, it["roi"])
        pts.append((t, (cen[i][0] + x0) * k, (cen[i][1] + y0) * k))
    P = np.array(pts)
    if len(P) < 4:
        return {"n": len(P)}
    if it.get("axis") == "y":  # 只算竖直位移（镜头在横向环绕时用，去掉环绕带来的横移）
        d = np.abs(P[:, 2] - P[0, 2])
    else:
        d = np.hypot(P[:, 1] - P[0, 1], P[:, 2] - P[0, 2])
    D = d[-1]
    if D < 3:
        return {"n": len(P), "travel_px_1440": round(float(D), 1)}

    def tcross(q):
        idx = np.where(d >= q * D)[0]
        return float(P[idx[0], 0]) if len(idx) else None

    t10, t50, t90 = tcross(0.1), tcross(0.5), tcross(0.9)
    v = np.abs(np.diff(d)) / np.diff(P[:, 0])
    tp = float(P[1 + int(np.argmax(v)), 0])
    span = (t90 - t10) if (t10 is not None and t90 is not None and t90 > t10) else None
    return {"n": len(P), "travel_px_1440": round(float(D), 1), "t10": t10 and round(t10, 3), "t50": t50 and round(t50, 3),
            "t90": t90 and round(t90, 3), "dur_10_90_s": round(span, 3) if span else None,
            "half_at_fraction": round((t50 - t10) / span, 2) if span else None,
            "peak_speed_at_fraction": round((tp - t10) / span, 2) if span else None,
            "curve": [[round(float(a), 3), round(float(b), 1)] for a, b in zip(P[:, 0], d)]}


# ---------- textline / linewidth ----------
def m_textline(it):
    f = frame_at(it["video"], it["t"])
    k = 1440 / f.shape[0]
    c = cv2.cvtColor(crop(f, it["roi"]), cv2.COLOR_BGR2GRAY).astype(float)
    m = (c > it["thr"]) if it.get("light", True) else (c < it["thr"])
    rows = m.sum(1) > it.get("min_px", 2)
    lines, start = [], None
    for i, r in enumerate(list(rows) + [False]):
        if r and start is None:
            start = i
        if not r and start is not None:
            if i - start >= 2:
                lines.append((start, i))
            start = None
    y0 = roi_px(f, it["roi"])[1]
    out = [{"top_px_1440": round((a + y0) * k, 1), "height_px_1440": round((b - a) * k, 1),
            "pct_H": round((b - a) / f.shape[0] * 100, 2)} for a, b in lines]
    cols = np.where(m.any(0))[0]
    return {"lines": out, "width_px_1440": round(float(cols[-1] - cols[0] + 1) * k, 1) if len(cols) else 0}


def m_linewidth(it):
    f = frame_at(it["video"], it["t"])
    k = 1440 / f.shape[0]
    c = cv2.cvtColor(crop(f, it["roi"]), cv2.COLOR_BGR2GRAY)
    m = (c > it["thr"]) if it.get("light", True) else (c < it["thr"])
    arr = m.T if it.get("orient", "h") == "h" else m  # 水平线：逐列量竖直方向的连续像素数
    prof = []
    for col in arr:
        n = 0
        for p in list(col) + [False]:
            if p:
                n += 1
            elif n:
                if n <= it.get("max_run", 12):
                    prof.append(n)
                n = 0
    return {"run_width_px_1440": round(float(np.median(prof)) * k, 2) if prof else None, "runs": len(prof),
            "run_width_px_native": float(np.median(prof)) if prof else None}


# ---------- caption ----------
def m_caption(it):
    """字幕可读性：给几个时间点和字幕区域，白字(>thr)的行高/中心位置，字外 2–6 px 一圈(描边+阴影)的亮度，
    字后面 40 px 外的底色亮度和杂乱度，WCAG 对比度(白字 vs 描边圈)。"""
    out = []
    for t in it["times"]:
        f = frame_at(it["video"], t)
        k = 1440 / f.shape[0]
        x0, y0, x1, y1 = roi_px(f, it["roi"])
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)[y0:y1, x0:x1].astype(float)
        fill = (g > it.get("thr", 215)).astype(np.uint8)
        if fill.sum() < 50:
            out.append({"t": t, "found": False})
            continue
        rows = np.where(fill.sum(1) > 2)[0]
        ker = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        ring = (cv2.dilate(fill, ker(int(round(6 / k)))) > 0) & ~(cv2.dilate(fill, ker(max(1, int(round(2 / k))))) > 0)
        far = (cv2.dilate(fill, ker(int(round(60 / k)))) > 0) & ~(cv2.dilate(fill, ker(int(round(40 / k)))) > 0)
        lum = lambda v: ((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10.3 else v / 255 / 12.92
        Lf, Lr = lum(float(np.median(g[fill > 0]))), lum(float(np.median(g[ring])))
        out.append({"t": t, "found": True, "ink_height_px_1440": round((rows[-1] - rows[0] + 1) * k, 1),
                    "center_pct_H": round(100 * (y0 + (rows[0] + rows[-1]) / 2) / f.shape[0], 1),
                    "fill_luma": round(float(np.median(g[fill > 0])), 1), "ring_luma": round(float(np.median(g[ring])), 1),
                    "bg_luma": round(float(np.median(g[far])), 1), "bg_std": round(float(g[far].std()), 1),
                    "contrast_wcag": round((Lf + 0.05) / (Lr + 0.05), 1)})
    ok = [o for o in out if o.get("found")]
    return {"samples": out, "min_contrast": min(o["contrast_wcag"] for o in ok) if ok else None,
            "bg_luma_range": [min(o["bg_luma"] for o in ok), max(o["bg_luma"] for o in ok)] if ok else None}


KINDS = {"caption": m_caption, "look": m_look, "vignette": m_vignette, "cuts": m_cuts, "motion": m_motion, "parallax": m_parallax,
         "track": m_track, "textline": m_textline, "linewidth": m_linewidth}


# ================= crime3d 新加的量法 =================
def red_mask(f, smin=90, vmin=90):
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    return ((h <= 8) | (h >= 172)) & (s > smin) & (v > vmin)


def m_redshare(it):
    """红色像素占比：色相红(OpenCV H<=8 或 >=172)、饱和度和亮度都 >90/255（和高饱和同口径，只取红）。"""
    fr, fps = frames(it["video"], it["t0"], it["t1"], step=it.get("step", 0.25))
    rs, hs = [], []
    for t, f in fr:
        s = small(f)
        rs.append(red_mask(s).mean())
        hsv = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
        hs.append(((hsv[..., 1] > 90) & (hsv[..., 2] > 90)).mean())
    return {"red_share": round(float(np.mean(rs)), 4), "red_share_p90_frame": round(float(np.percentile(rs, 90)), 4),
            "high_sat_share": round(float(np.mean(hs)), 4), "red_of_high_sat": round(float(np.mean(rs) / max(1e-6, np.mean(hs))), 2)}


def m_mapcolor(it):
    """地图海、陆颜色：陆=亮(灰度>110)且饱和度<90 的奶油色；海=色相青(OpenCV 78–105)、饱和度>50、亮度 25–120。取中位色。"""
    fr, fps = frames(it["video"], it["t0"], it["t1"], step=it.get("step", 0.25))
    land, sea, ls, ss = [], [], [], []
    for t, f in fr:
        s = crop(small(f, 640), it.get("roi", [0, 0, 1, 1]))
        hsv = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
        g = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY)
        lm = (g > 110) & (hsv[..., 1] < 90)
        sm = (hsv[..., 0] >= 78) & (hsv[..., 0] <= 105) & (hsv[..., 1] > 50) & (hsv[..., 2] >= 25) & (hsv[..., 2] <= 120)
        rgb = s[..., ::-1]
        if lm.sum() > 50:
            land.append(rgb[lm][:: max(1, lm.sum() // 500)])
        if sm.sum() > 50:
            sea.append(rgb[sm][:: max(1, sm.sum() // 500)])
        ls.append(lm.mean()); ss.append(sm.mean())
    L = np.median(np.vstack(land), axis=0) if land else [0, 0, 0]
    S = np.median(np.vstack(sea), axis=0) if sea else [0, 0, 0]
    return {"land_hex": hexc(L), "sea_hex": hexc(S), "land_share": round(float(np.mean(ls)), 3), "sea_share": round(float(np.mean(ss)), 3)}


def m_xfade(it):
    """交叉淡化：A=过渡前一帧(ta)、B=过渡后一帧(tb)，窗口里每帧 f≈(1-a)A+aB 最小二乘求 a；a 从 0.1 到 0.9 的时长。"""
    fa, fb = frame_at(it["video"], it["ta"]), frame_at(it["video"], it["tb"])
    prep = lambda f: cv2.GaussianBlur(cv2.cvtColor(small(f, 320), cv2.COLOR_BGR2GRAY).astype(float), (0, 0), 2)
    A, B = prep(fa), prep(fb)
    D = B - A
    fr, fps = frames(it["video"], it["ta"], it["tb"] + 1e-3)
    cur = []
    for t, f in fr:
        F = prep(f)
        a = float(((F - A) * D).sum() / max(1e-6, (D * D).sum()))
        resid = float(np.sqrt(((F - (A + a * D)) ** 2).mean()))
        cur.append((round(t, 3), round(a, 3), round(resid, 1)))
    ts = [c[0] for c in cur]; al = [c[1] for c in cur]
    def cross(q):
        for t, a in zip(ts, al):
            if a >= q:
                return t
        return None
    t10, t90 = cross(0.1), cross(0.9)
    return {"t10": t10, "t90": t90, "dur_10_90_s": round(t90 - t10, 3) if (t10 is not None and t90 is not None) else None,
            "frames_between": sum(1 for a in al if 0.05 < a < 0.95), "curve": cur}


def m_routedraw(it):
    """红线画出：区域里红色像素(色相红、S>110、V>110)离起点最远的距离(1440p px)逐帧曲线；10%→90% 的时长。"""
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    k = 1440 / fr[0][1].shape[0]
    x0, y0, x1, y1 = roi_px(fr[0][1], it["roi"])
    sx, sy = it["start"]  # 起点（整帧比例）
    h, w = fr[0][1].shape[:2]
    pts = []
    for t, f in fr:
        m = red_mask(f[y0:y1, x0:x1], 110, 110).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        ys, xs = np.nonzero(m)
        if len(xs) < it.get("min_px", 15):
            pts.append((t, 0.0, 0)); continue
        d = np.hypot(xs + x0 - sx * w, ys + y0 - sy * h)
        pts.append((t, float(np.percentile(d, 99)) * k, int(len(xs))))
    P = np.array(pts)
    D = P[:, 1].max()
    def tcross(q):
        idx = np.where(P[:, 1] >= q * D)[0]
        return float(P[idx[0], 0]) if len(idx) else None
    t10, t90 = tcross(0.1), tcross(0.9)
    return {"length_px_1440": round(float(D), 1), "t10": t10, "t90": t90,
            "dur_10_90_s": round(t90 - t10, 3) if (t10 and t90) else None,
            "speed_px_1440_per_s": round(0.8 * D / (t90 - t10), 1) if (t10 and t90 and t90 > t10) else None,
            "curve": [[round(float(a), 3), round(float(b), 1), int(c)] for a, b, c in P]}


def m_glow(it):
    """红线发光：区域里红度 E=R-max(G,B)；E 最强的 3% 像素当线芯，按到线芯的距离分档求 E 的均值（减去区域背景），
    给出线芯宽度（E 掉到芯值 50% 处 ×2）、发光半径（掉到 25%、10% 处），单位 1440p 像素。"""
    f = frame_at(it["video"], it["t"])
    k = 1440 / f.shape[0]
    c = crop(f, it["roi"]).astype(float)
    E = np.clip(c[..., 2] - np.maximum(c[..., 1], c[..., 0]), 0, None)
    E = cv2.GaussianBlur(E, (0, 0), 0.7)
    thr = np.percentile(E, 100 - it.get("core_pct", 3))
    core = (E >= thr).astype(np.uint8)
    dist = cv2.distanceTransform(1 - core, cv2.DIST_L2, 5)
    prof = []
    for d in range(0, int(it.get("max_d", 40)) + 1):
        sel = (dist >= d - 0.5) & (dist < d + 0.5)
        prof.append(float(E[sel].mean()) if sel.any() else 0.0)
    bg = float(np.median(E[dist > it.get("max_d", 40)])) if (dist > it.get("max_d", 40)).any() else 0.0
    p = np.array(prof) - bg
    peak = p[0]
    def reach(q):
        idx = np.where(p < q * peak)[0]
        return float(idx[0]) if len(idx) else None
    r50, r25, r10 = reach(0.5), reach(0.25), reach(0.1)
    cmask = core > 0
    core_rgb = np.median(c[cmask][:, ::-1], axis=0)
    return {"core_hex": hexc(core_rgb), "core_E": round(float(peak), 1),
            "core_width_px_1440": round(2 * r50 * k, 1) if r50 is not None else None,
            "glow_r25_px_1440": round(r25 * k, 1) if r25 is not None else None,
            "glow_r10_px_1440": round(r10 * k, 1) if r10 is not None else None,
            "profile_native": [round(v, 1) for v in p[:30]]}


def m_typing(it):
    """打字标签：区域里亮字像素(灰度>thr)最右一列 = 打到哪；等宽字体按位置折算字数 → 每秒几个字；另给出字出现、打完、开始淡出的时间。"""
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    k = 1440 / fr[0][1].shape[0]
    rows = []
    for t, f in fr:
        g = cv2.cvtColor(crop(f, it["roi"]), cv2.COLOR_BGR2GRAY)
        m = g > it.get("thr", 170)
        cols = np.where(m.sum(0) >= it.get("min_px", 2))[0]
        rows.append((t, int(cols[0]) if len(cols) else -1, int(cols[-1]) if len(cols) else -1, int(m.sum()), float(np.percentile(g[m], 90)) if m.any() else 0.0))
    R = np.array(rows, float)
    vis = R[R[:, 2] >= 0]
    xl = np.median(vis[:, 1]); xr_full = np.percentile(vis[:, 2], 95)
    n = it["chars"]
    first = float(vis[0, 0])
    full_t = float(vis[np.where(vis[:, 2] >= xl + 0.97 * (xr_full - xl))[0][0], 0])
    prog = [(round(t, 3), round(n * max(0, (xr - xl)) / max(1, (xr_full - xl)), 1)) for t, _, xr, _, _ in rows if xr >= 0]
    inks = R[:, 3]
    peak = np.percentile(inks, 95)
    fade0 = None
    for t, _, xr, ink, _ in rows:
        if t > full_t + 0.3 and ink < 0.8 * peak and fade0 is None:
            fade0 = float(t)
    return {"first_visible": round(first, 3), "full_at": round(full_t, 3), "type_dur_s": round(full_t - first, 3),
            "chars_per_s": round(n / max(1e-6, full_t - first + 1 / fps), 1), "fade_start": fade0,
            "text_width_px_1440": round((xr_full - xl) * k, 1), "progress": prog}


def m_reveal(it):
    """人名标题出现：区域里字像素(灰度>thr)左右范围占最终宽度的比例、字像素数、锐度(拉普拉斯方差)逐帧曲线 → 各自 10%→90% 的时长。"""
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    rows = []
    for t, f in fr:
        g = cv2.cvtColor(crop(f, it["roi"]), cv2.COLOR_BGR2GRAY)
        m = g > it.get("thr", 150)
        cols = np.where(m.sum(0) >= 2)[0]
        width = float(cols[-1] - cols[0] + 1) if len(cols) else 0.0
        lap = float(cv2.Laplacian(g.astype(float), cv2.CV_64F).var())
        rows.append((t, width, float(m.sum()), lap))
    R = np.array(rows)
    out = {}
    for j, name in ((1, "width"), (2, "ink"), (3, "sharp")):
        fin = np.median(R[-max(3, len(R) // 6):, j])
        base = R[0, j]
        span = fin - base
        def cross(q):
            idx = np.where(R[:, j] >= base + q * span)[0]
            return float(R[idx[0], 0]) if len(idx) else None
        a, b = cross(0.1), cross(0.9)
        out[name] = {"t10": a, "t90": b, "dur_10_90_s": round(b - a, 3) if (a is not None and b is not None) else None}
    out["curve"] = [[round(float(x), 3) for x in r] for r in R]
    return out


def m_rgbsplit(it):
    """色差：区域里 R、B 两个通道的横向梯度做相位相关，得 R 相对 B 的错位（1440p 像素）；再给出字外缘的红、青边是否存在。"""
    f = frame_at(it["video"], it["t"])
    k = 1440 / f.shape[0]
    c = crop(f, it["roi"]).astype(np.float32)
    gx = lambda ch: cv2.Sobel(cv2.GaussianBlur(ch, (0, 0), 0.6), cv2.CV_32F, 1, 0, ksize=3)
    up = it.get("up", 4)
    R = cv2.resize(gx(c[..., 2]), None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC)
    B = cv2.resize(gx(c[..., 0]), None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC)
    G = cv2.resize(gx(c[..., 1]), None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC)
    win = cv2.createHanningWindow(R.shape[::-1], cv2.CV_32F)
    (dxrb, dyrb), resp = cv2.phaseCorrelate(B, R, win)
    (dxrg, dyrg), resp2 = cv2.phaseCorrelate(G, R, win)
    return {"r_vs_b_dx_px_1440": round(dxrb / up * k, 2), "r_vs_b_dy_px_1440": round(dyrb / up * k, 2), "resp": round(float(resp), 3),
            "r_vs_g_dx_px_1440": round(dxrg / up * k, 2), "native_r_vs_b_dx": round(dxrb / up, 2)}



def m_carad(it):
    """径向色差：画面左、中、右三条竖带里分别量 R 相对 B 的横向错位（高通后整块互相关，横向 8 倍插值），1440p 像素。
    镜头式色差左右符号相反、中间≈0；整体平移的色差三处同号。"""
    f = frame_at(it["video"], it["t"])
    k = 1440 / f.shape[0]
    y0, y1 = it.get("y", [0.15, 0.85])
    out = {}
    for name, (x0, x1) in {"left": (0.12, 0.26), "center": (0.43, 0.57), "right": (0.74, 0.88)}.items():
        c = crop(f, [x0, y0, x1, y1]).astype(np.float32)
        hp = lambda ch: cv2.GaussianBlur(ch, (0, 0), 0.7) - cv2.GaussianBlur(ch, (0, 0), 4)
        up = 8
        R = cv2.resize(hp(c[..., 2]), None, fx=up, fy=1, interpolation=cv2.INTER_CUBIC)
        B = cv2.resize(hp(c[..., 0]), None, fx=up, fy=1, interpolation=cv2.INTER_CUBIC)
        best = None
        for s in range(-4 * up, 4 * up + 1):
            a, b = (R[:, s:], B[:, :R.shape[1] - s]) if s >= 0 else (R[:, :s], B[:, -s:])
            v = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9))
            if best is None or v > best[0]:
                best = (v, s)
        out[name] = round(best[1] / up * k, 2)
    out["corr"] = round(best[0], 3)
    return out

def m_string(it):
    """证据板红线：区域里红线(色相红、S>80、V>60)的颜色中位数、宽度（横截面连续像素中位数，1440p）、像素数逐帧是否变化（有没有拉线动画）。
    smin：饱和度下限，默认 80。修补（12-18）：我们的软木是饱和的红褐色，S>80 会把整块软木当成红线（r3 量到的 #4B332D 其实是软木），
    红线要用 smin=130 量；原片 c4 的软木是浅粉、饱和度低，两种下限都只量到红线。"""
    smin = it.get("smin", 80)
    fr, fps = frames(it["video"], it["t0"], it["t1"], step=it.get("step", 0.08))
    k = 1440 / fr[0][1].shape[0]
    counts, cols = [], []
    for t, f in fr:
        c = crop(f, it["roi"])
        m = red_mask(c, smin, 60)
        counts.append((round(t, 3), int(m.sum())))
        if m.any():
            cols.append(c[m][:, ::-1][:: max(1, m.sum() // 300)])
    f = frame_at(it["video"], it["t_width"])
    c = crop(f, it["roi"])
    m = red_mask(c, smin, 60)
    runs = []
    for col in m.T:
        n = 0
        for p in list(col) + [False]:
            if p:
                n += 1
            elif n:
                if n <= 15:
                    runs.append(n)
                n = 0
    cnt = np.array([x[1] for x in counts], float)
    return {"string_hex": hexc(np.median(np.vstack(cols), axis=0)) if cols else None,
            "width_px_1440": round(float(np.median(runs)) * k, 2) if runs else None,
            "count_min_max": [int(cnt.min()), int(cnt.max())], "count_cv": round(float(cnt.std() / max(1, cnt.mean())), 3),
            "counts": counts}


def m_stringw(it):
    """红线横截面（修补 12-18 加的，m_string 的宽度在软木饱和时不可靠）：高饱和红像素(S>smin)上找直线段（HoughLinesP），
    沿线段每隔 8px 取一条垂直剖面，红度 E=R-max(G,B) 减去两侧 ±(12..18)px 的底，量半高全宽（FWHM），1440p。
    返回宽度中位数、线芯颜色（剖面峰值像素的中位数）、剖面数。"""
    f = frame_at(it["video"], it["t"])
    k = 1440 / f.shape[0]
    c = crop(f, it["roi"]).astype(np.float32)
    m = red_mask(c.astype(np.uint8), it.get("smin", 130), 60).astype(np.uint8) * 255
    E = c[..., 2] - np.maximum(c[..., 1], c[..., 0])
    E = cv2.GaussianBlur(E, (0, 0), 0.6)
    segs = cv2.HoughLinesP(m, 1, np.pi / 180, 40, minLineLength=int(60 / k), maxLineGap=4)
    if segs is None:
        return {"width_fwhm_px_1440": None, "n": 0}
    widths, cores = [], []
    h, w = E.shape
    R = int(18 / k) + 2
    for x0, y0, x1, y1 in segs[:, 0]:
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux
        for d in np.arange(4, L - 4, 8 / k):
            px, py = x0 + ux * d, y0 + uy * d
            ts = np.arange(-R, R + 0.01, 0.25)
            xs, ys = px + nx * ts, py + ny * ts
            if xs.min() < 0 or ys.min() < 0 or xs.max() > w - 2 or ys.max() > h - 2:
                continue
            prof = cv2.remap(E, xs.astype(np.float32)[None, :], ys.astype(np.float32)[None, :], cv2.INTER_LINEAR)[0]
            side = np.abs(ts) >= 12 / k
            base = float(np.median(prof[side]))
            pk = int(np.argmax(prof))
            amp = prof[pk] - base
            if amp < 25 or abs(ts[pk]) > 3:
                continue
            half = base + amp / 2
            l = pk
            while l > 0 and prof[l] > half:
                l -= 1
            r = pk
            while r < len(prof) - 1 and prof[r] > half:
                r += 1
            if l == 0 or r == len(prof) - 1:
                continue
            widths.append((ts[r] - ts[l]) * k)
            cores.append(c[int(round(ys[pk])), int(round(xs[pk]))][::-1])
    if not widths:
        return {"width_fwhm_px_1440": None, "n": 0}
    return {"width_fwhm_px_1440": round(float(np.median(widths)), 2), "width_p25_p75": [round(float(np.percentile(widths, 25)), 2), round(float(np.percentile(widths, 75)), 2)],
            "core_hex": hexc(np.median(np.array(cores), axis=0)), "n": len(widths)}


KINDS.update({"redshare": m_redshare, "mapcolor": m_mapcolor, "xfade": m_xfade, "routedraw": m_routedraw, "glow": m_glow,
              "typing": m_typing, "reveal": m_reveal, "rgbsplit": m_rgbsplit, "string": m_string, "carad": m_carad, "stringw": m_stringw})


if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1]))
    only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    try:
        out = json.load(open(sys.argv[2])) if only else {}
    except FileNotFoundError:
        out = {}
    for it in cfg["items"]:
        if only and it["id"] not in only:
            continue
        r = KINDS[it["kind"]](it)
        out[it["id"]] = r
        print(it["id"], json.dumps({k: v for k, v in r.items() if k not in ("curve", "shots", "samples", "counts", "progress", "profile_native")}, ensure_ascii=False)[:500])
    json.dump(out, open(sys.argv[2], "w"), indent=1, ensure_ascii=False, default=float)
