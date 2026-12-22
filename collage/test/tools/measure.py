"""拼贴讲解试样的统一量法：原片片段和我们的成片用同一套函数量，数都换算到 1440p 像素。
用法: python3 -I measure.py <配置.json> <输出.json>
配置: {"items": [{"id": 名字, "kind": 量法, "video": 路径, "t0": 起秒, "t1": 止秒, "roi": [x0,y0,x1,y1](画面比例), ...}]}
量法(kind):
  activity   160x90 灰度逐帧差(>10)像素占比 >0.4% 记为在动；动作段间隔 <0.25 秒合并；切点=ffmpeg scene>=0.15 且只有 1-2 帧；
             节拍=动作段起点 ∪ 切点。和 collage/tools/activity.py、cuts.py 同一个做法。
  paper      区域里最多的颜色(量化到 4 级后取众数，再取众数附近像素的中位色)。
  whip       逐帧相位相关估平移(挖掉画面中间的定位针)，导数自相关估水平运动模糊长度。
  pin        画面中心附近最大的红色连通块 → 外接圆圆心和直径，量漂移。
  dash       定位针以外的红色像素随时间增长 → 画出时长；最后一帧的虚线段长、宽、间隔。
  docdim     文件压暗：非目标句的墨色不透明度 = (纸 - 压暗墨)/(纸 - 正常墨)；逐帧看压暗用了多久、整页上滑多少。
  highlight  荧光黄(HSV H 22-38、S>110、V>150)的横向范围随时间增长 → 刷出时长、速度、颜色、条高。
  stroke     黑色手绘线：画出时长(墨色像素 5%→95%)、线宽(距离变换脊线中位数×2)、画完后的抖动(逐帧变化>12 的像素 >0.05%)。
  pop        区域里非纸色像素的外接框宽度随时间 → 过冲幅度和时长。
  typing     区域里墨色像素随时间增长 → 每秒几个字(给字数)、每次跳变间隔几帧。
  caption    字幕：底部区域白/黑字的字身高、底边位置、水平中心。
  camera     ORB+RANSAC 估相邻帧平移和缩放 → 运动时长、总位移、速度峰在第几成(和 activity.py 同法)。
"""
import json
import math
import subprocess
import sys

import cv2
import numpy as np


# ---------- 基础 ----------
def frames(path, t0, t1, every=1):
    """从头顺序解码，返回 [(t, bgr)]（t0<=t<t1）。cv2 按毫秒跳转不准，所以顺序读。"""
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 24
    out, k = [], 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        t = k / fps
        if t >= t1:
            break
        if t >= t0 - 1e-6 and (k % every == 0):
            out.append((t, fr))
        k += 1
    cap.release()
    return out, fps


def crop(fr, roi):
    h, w = fr.shape[:2]
    x0, y0, x1, y1 = roi
    return fr[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]


def hexc(bgr):
    b, g, r = [int(round(float(v))) for v in bgr]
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


def scene_cuts(path, t0, t1, th=0.15):
    """ffmpeg scene_score：相邻帧(≤0.1 秒)都过阈值的连成一个事件，1–2 帧=硬切，≥3 帧=运动。"""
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
    cuts = [round(a, 3) for a, b, s, n in ev if n <= 2]
    moves = [[round(a, 3), round(b, 3), round(s, 3), n] for a, b, s, n in ev if n > 2]
    return cuts, moves


# ---------- 各量法 ----------
def m_activity(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    small = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA) for _, f in fr]
    ts = np.array([t for t, _ in fr])
    n = len(small)
    frac = np.zeros(n)
    for i in range(1, n):
        frac[i] = (cv2.absdiff(small[i], small[i - 1]) > 10).mean()
    moving = frac > 0.004
    cuts, moves = scene_cuts(it["video"], it["t0"], it["t1"])
    cutset = [c for c in cuts]
    # 切点那一帧不算“在动”
    for c in cutset:
        i = int(np.argmin(np.abs(ts - c)))
        moving[i] = False
    runs, i = [], 1
    while i < n:
        if moving[i]:
            j = i
            while j + 1 < n and moving[j + 1]:
                j += 1
            runs.append([i, j])
            i = j + 1
        else:
            i += 1
    gap = int(round(0.25 * fps))
    merged = []
    for a, b in runs:
        if merged and a - merged[-1][1] <= gap:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    act = [[round(ts[a], 2), round(ts[b], 2), round((b - a + 1) / fps, 2)] for a, b in merged]
    beats = sorted(set([round(r[0], 2) for r in act] + [round(c, 2) for c in cutset]))
    # 镜头 = 切点之间（片段首尾截断的镜头只在 include_edges 时计入）
    bounds = [it["t0"]] + cutset + [it["t1"]]
    shots = []
    for k in range(len(bounds) - 1):
        a, z = bounds[k], bounds[k + 1]
        edge = (k == 0 and not it.get("start_is_cut")) or (k == len(bounds) - 2 and not it.get("end_is_cut"))
        shots.append({"a": round(a, 2), "z": round(z, 2), "len": round(z - a, 2), "truncated": bool(edge)})
    # 镜头内的节拍间隔
    intervals = []
    for s in shots:
        bs = [b for b in beats if s["a"] - 0.05 <= b < s["z"]]
        if s["a"] not in bs:
            bs = [s["a"]] + bs
        bs = sorted(set(bs))
        intervals += [round(bs[k + 1] - bs[k], 2) for k in range(len(bs) - 1)]
    # 最长静止
    still, best, cur = [], 0, 0
    for mv in moving:
        cur = 0 if mv else cur + 1
        best = max(best, cur)
    return {"fps": fps, "n": n, "moving_share": round(float(moving.mean()), 3), "longest_still_s": round(best / fps, 2),
            "cuts": cutset, "scene_moves": moves, "action_runs": act, "beats": beats, "shots": shots,
            "beat_intervals": intervals,
            "beat_interval_median": round(float(np.median(intervals)), 2) if intervals else None}


def m_paper(it):
    fr, _ = frames(it["video"], it["t0"], it["t1"], every=6)
    cols = []
    for _, f in fr:
        c = crop(f, it.get("roi", [0, 0, 1, 1])).reshape(-1, 3).astype(np.int32)
        q = c // 4
        key = q[:, 0] * 4096 + q[:, 1] * 64 + q[:, 2]
        v, cnt = np.unique(key, return_counts=True)
        m = v[np.argmax(cnt)]
        mode = np.array([(m // 4096) * 4 + 2, ((m // 64) % 64) * 4 + 2, (m % 64) * 4 + 2])
        near = c[np.abs(c - mode).max(axis=1) <= 6]
        cols.append((np.median(near, axis=0), len(near) / len(c)))
    med = np.median(np.array([c for c, _ in cols]), axis=0)
    h = hexc(med)
    r = {"hex": h, "share_near_mode": round(float(np.median([s for _, s in cols])), 3), "frames": len(cols)}
    if it.get("target"):
        r["de2000_vs_target"] = de_hex(h, it["target"])
    return r


def blur_len(gray, maxlag=200):
    """水平运动模糊长度：每行求 d/dx，自相关在 lag=L 处出现最深的负峰。返回 (L, 负峰深度)。"""
    g = gray.astype(np.float32)
    d = np.diff(g, axis=1)
    d -= d.mean(axis=1, keepdims=True)
    n = d.shape[1]
    F = np.fft.rfft(d, n=2 * n, axis=1)
    ac = np.fft.irfft(F * np.conj(F), axis=1)[:, :n].sum(axis=0)
    ac /= ac[0] + 1e-9
    lo, hi = 3, min(maxlag, n // 3)
    k = lo + int(np.argmin(ac[lo:hi]))
    return k, float(ac[k])


def phase_shift(a, b, mask=None):
    a = a.astype(np.float32)
    b = b.astype(np.float32)
    if mask is not None:
        a = np.where(mask, a.mean(), a)
        b = np.where(mask, b.mean(), b)
    win = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)
    (dx, dy), resp = cv2.phaseCorrelate(a, b, win)
    return dx, dy, resp


def dir_ratio(g):
    g = g.astype(np.float32)
    gx = np.abs(np.diff(g, axis=1)).mean()
    gy = np.abs(np.diff(g, axis=0)).mean()
    return gx / max(gy, 1e-6)


def bands(g):
    h = g.shape[0]
    return np.vstack([g[: int(h * 0.30)], g[int(h * 0.70):]])


def edge_width(g):
    """竖直边缘的横向过渡宽度(像素)：对强的竖向阶跃边，宽度≈对比度/最大横向梯度；运动模糊 L 会把它加大约 L。"""
    g = cv2.GaussianBlur(g.astype(np.float32), (1, 5), 0)
    gx = np.zeros_like(g); gx[:, 1:-1] = (g[:, 2:] - g[:, :-2]) / 2
    gy = np.zeros_like(g); gy[1:-1, :] = (g[2:, :] - g[:-2, :]) / 2
    a = np.abs(gx)
    loc = (a >= np.roll(a, 1, axis=1)) & (a >= np.roll(a, -1, axis=1)) & (a > 12) & (np.abs(gy) < 0.35 * a)
    ys, xs = np.where(loc[:, 10:-10])
    xs = xs + 10
    if len(xs) < 50:
        return None, 0
    c = np.abs(g[ys, xs + 8] - g[ys, xs - 8])
    keep = c > 70
    if keep.sum() < 30:
        return None, int(keep.sum())
    w = c[keep] / a[ys[keep], xs[keep]]
    return float(np.median(w)), int(keep.sum())


def m_whip(it):
    """都先缩到 1280x720 再量（原片就是 720p），长度最后 ×2 换成 1440p。
    模糊长度：横向梯度/纵向梯度之比 R，拿同片静止地图帧做横向方框模糊得到 R(L) 曲线，反查 L（近似值）。"""
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    fr = [(t, cv2.resize(f, (1280, 720), interpolation=cv2.INTER_AREA)) for t, f in fr]
    k1440 = 2.0
    W, Hs = 640, 360
    gs = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (W, Hs), interpolation=cv2.INTER_AREA) for _, f in fr]
    full = [bands(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)) for _, f in fr]
    # 标定：静止帧
    st, _ = frames(it["video"], it["static_t"][0], it["static_t"][1], every=3)
    st = [bands(cv2.cvtColor(cv2.resize(f, (1280, 720), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)).astype(np.float32) for _, f in st]
    r0 = float(np.median([dir_ratio(s) for s in st]))
    s0 = st[len(st) // 2]
    Ls = np.arange(1, 121)
    curve = np.array([dir_ratio(cv2.filter2D(s0, -1, np.ones((1, L), np.float32) / L)) / dir_ratio(s0) for L in Ls])
    yy, xx = np.mgrid[0:Hs, 0:W]
    pr = it.get("pin_r", 0.13)
    mask = (xx - W / 2) ** 2 + (yy - Hs / 2) ** 2 < (pr * Hs * 1.4) ** 2
    rows = []
    for i in range(1, len(gs)):
        dx, dy, resp = phase_shift(gs[i - 1], gs[i], mask)
        q = dir_ratio(full[i]) / r0
        L = float(np.interp(-q, -curve, Ls)) if q < 0.97 else 0.0
        ew, ne = edge_width(full[i])
        rows.append({"t": round(fr[i][0], 3), "dx": round(dx * 2 * k1440, 1), "dy": round(dy * 2 * k1440, 1),
                     "resp": round(resp, 3), "q": round(q, 3), "blur": round(L * k1440, 1),
                     "edge_w": round(ew * k1440, 2) if ew else None, "edge_n": ne})
    sp = np.array([math.hypot(r["dx"], r["dy"]) if r["resp"] > 0.03 else 0 for r in rows])
    bl = np.array([r["blur"] for r in rows])
    moving = (sp > 20) | (bl > 6)
    idx = np.where(moving)[0]
    if not len(idx):
        return {"rows": rows}
    i0, i1 = idx[0], idx[-1]
    thr = 0.1 * sp.max()
    idx2 = np.where(sp > thr)[0]
    return {"start": rows[i0]["t"], "end": rows[i1]["t"], "dur_s": round((i1 - i0 + 1) / fps, 2),
            "dur_s_10pct_speed": round((idx2[-1] - idx2[0] + 1) / fps, 2) if len(idx2) else None,
            "peak_px_per_frame_measured": round(float(sp.max()), 1), "total_px_measured": round(float(sp.sum()), 0),
            "blur_max_px": round(float(bl.max()), 1), "blur_t_max": rows[int(np.argmax(bl))]["t"],
            "blur_frames_over_10px": int((bl > 10).sum()), "r0": round(r0, 3),
            "edge_w_static": round(float(np.median([e for e in [edge_width(x)[0] for x in st] if e])) * k1440, 2),
            "edge_w_moving_max": round(float(max([r["edge_w"] for r in rows[i0:i1 + 1] if r["edge_w"]] or [0])), 2),
            "edge_w_moving_median": round(float(np.median([r["edge_w"] for r in rows[i0:i1 + 1] if r["edge_w"]] or [0])), 2),
            "rows": rows}


def red_mask(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return (((hsv[..., 0] < 10) | (hsv[..., 0] > 170)) & (hsv[..., 1] > 120) & (hsv[..., 2] > 120)).astype(np.uint8)


def m_pin(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"], every=it.get("every", 1))
    res = []
    for t, f in fr:
        h, w = f.shape[:2]
        k = 1440 / h
        x0, y0, x1, y1 = it.get("roi", [0.3, 0.2, 0.7, 0.8])
        sub = f[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        m = red_mask(sub)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, lab, st, cen = cv2.connectedComponentsWithStats(m)
        if n < 2:
            continue
        # 选最“圆”的大块：面积大且外接框接近正方形
        best, bs = None, 0
        for j in range(1, n):
            ww, hh, area = st[j, cv2.CC_STAT_WIDTH], st[j, cv2.CC_STAT_HEIGHT], st[j, cv2.CC_STAT_AREA]
            if area < 200:
                continue
            sq = min(ww, hh) / max(ww, hh)
            score = area * sq ** 3
            if score > bs:
                bs, best = score, j
        if best is None:
            continue
        cnts, _ = cv2.findContours((lab == best).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        (cx, cy), r = cv2.minEnclosingCircle(max(cnts, key=cv2.contourArea))
        res.append((t, (cx + x0 * w) * k, (cy + y0 * h) * k, 2 * r * k))
    a = np.array([[x, y, d] for _, x, y, d in res])
    med = np.median(a, axis=0)
    dev = np.hypot(a[:, 0] - med[0], a[:, 1] - med[1])
    return {"frames": len(res), "center_px": [round(med[0], 1), round(med[1], 1)], "diameter_px": round(med[2], 1),
            "diameter_pctH": round(med[2] / 14.4, 1), "drift_max_px": round(float(dev.max()), 1),
            "drift_p95_px": round(float(np.percentile(dev, 95)), 1)}


def m_dash(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    cnt, last = [], None
    pin = it.get("pin_circle")  # [cx, cy, r] 画面比例(按高)
    for t, f in fr:
        h, w = f.shape[:2]
        m = red_mask(crop(f, it.get("roi", [0, 0, 1, 1])))
        if pin:
            yy, xx = np.mgrid[0:m.shape[0], 0:m.shape[1]]
            ox, oy = it.get("roi", [0, 0, 1, 1])[0] * w, it.get("roi", [0, 0, 1, 1])[1] * h
            inside = (xx + ox - pin[0] * w) ** 2 + (yy + oy - pin[1] * h) ** 2 < (pin[2] * h) ** 2
            m[inside] = 0
        cnt.append((t, int(m.sum())))
        last = (f, m)
    c = np.array([v for _, v in cnt], float)
    ts = np.array([t for t, _ in cnt])
    final = np.median(c[-6:])
    on = np.where(c > 0.05 * final)[0]
    full = np.where(c >= 0.95 * final)[0]
    t_start = float(ts[on[0]]) if len(on) else None
    t_full = float(ts[full[0]]) if len(full) else None
    # 最后一帧的虚线段几何
    f, m = last
    k = 1440 / f.shape[0]
    n, lab, st, cen = cv2.connectedComponentsWithStats(m)
    segs = []
    for j in range(1, n):
        if st[j, cv2.CC_STAT_AREA] < 20:
            continue
        cnts, _ = cv2.findContours((lab == j).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        (cx, cy), (a, b), ang = cv2.minAreaRect(max(cnts, key=cv2.contourArea))
        segs.append((cx, cy, max(a, b) * k, min(a, b) * k))
    segs.sort(key=lambda s: (s[1], s[0]))
    L = [s[2] for s in segs]
    Wd = [s[3] for s in segs]
    gaps = []
    for i in range(1, len(segs)):
        d = math.hypot(segs[i][0] - segs[i - 1][0], segs[i][1] - segs[i - 1][1]) * k
        gaps.append(d - (segs[i][2] + segs[i - 1][2]) / 2)
    return {"t_first": t_start, "t_95": t_full, "draw_s": round(t_full - t_start, 2) if t_start is not None and t_full is not None else None,
            "n_dashes": len(segs), "dash_len_px": round(float(np.median(L)), 1) if L else None,
            "dash_w_px": round(float(np.median(Wd)), 1) if Wd else None,
            "gap_px": round(float(np.median(gaps)), 1) if gaps else None,
            "path_len_px": round(float(sum(L) + sum(g for g in gaps if g > 0)), 0) if L else None,
            "series": [[round(t, 3), v] for t, v in cnt[:: max(1, len(cnt) // 60)]]}


def m_docdim(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    rows = []
    for t, f in fr:
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
        paper = float(np.percentile(crop(g, it["paper_roi"]), 90))
        tgt = float(np.percentile(crop(g, it["target_roi"]), 1))
        oth = float(np.percentile(crop(g, it["other_roi"]), 1))
        rows.append((t, paper, tgt, oth))
    a = np.array([[p, tg, o] for _, p, tg, o in rows])
    # 结束状态：最后 1/4 的中位
    end = np.median(a[-max(3, len(a) // 4):], axis=0)
    op = (end[0] - end[2]) / max(1e-6, end[0] - end[1])
    # 压暗用了多久：非目标墨色从起始值到结束值的 10%→90%
    o = a[:, 2]
    o0, o1 = np.median(o[:3]), end[2]
    ts = np.array([r[0] for r in rows])
    if abs(o1 - o0) > 5:
        f10 = np.where((o - o0) / (o1 - o0) >= 0.1)[0]
        f90 = np.where((o - o0) / (o1 - o0) >= 0.9)[0]
        fade = (float(ts[f90[0]] - ts[f10[0]]), float(ts[f10[0]]), float(ts[f90[0]])) if len(f10) and len(f90) else None
    else:
        fade = None
    r = {"paper_gray": round(end[0], 1), "target_ink": round(end[1], 1), "other_ink": round(end[2], 1),
         "other_opacity": round(float(op), 3), "fade_s_10_90": [round(x, 2) for x in fade] if fade else None}
    # 整页上滑：文件区域相邻帧的竖向相位相关
    if it.get("slide_roi"):
        gs = [cv2.resize(cv2.cvtColor(crop(f, it["slide_roi"]), cv2.COLOR_BGR2GRAY), None, fx=0.5, fy=0.5) for _, f in fr]
        H0 = fr[0][1].shape[0]
        dys = []
        for i in range(1, len(gs)):
            dx, dy, resp = phase_shift(gs[i - 1], gs[i])
            dys.append(dy * 2 * 1440 / H0 if resp > 0.05 else 0.0)
        dys = np.array(dys)
        sp = np.abs(dys)
        if sp.max() > 1:
            idx = np.where(sp > 0.1 * sp.max())[0]
            i0, i1 = idx[0], idx[-1]
            r["slide"] = {"start": round(float(ts[i0 + 1]), 2), "dur_s": round((i1 - i0 + 1) / fps, 2),
                          "total_px": round(float(dys[i0:i1 + 1].sum()), 1), "total_pctH": round(float(dys[i0:i1 + 1].sum()) / 14.4, 1),
                          "peak_at_fraction": round((int(np.argmax(sp)) - i0) / max(1, i1 - i0), 2)}
    return r


def yellow_mask(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    return ((hsv[..., 0] >= 22) & (hsv[..., 0] <= 38) & (hsv[..., 1] > 110) & (hsv[..., 2] > 150)).astype(np.uint8)


def m_highlight(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    rows, lastf = [], None
    for t, f in fr:
        sub = crop(f, it["roi"])
        m = yellow_mask(sub)
        cols = np.where(m.sum(axis=0) >= max(2, 0.25 * m.shape[0] * 0.3))[0]
        k = 1440 / f.shape[0]
        if len(cols):
            rows.append((t, (cols[-1] - cols[0] + 1) * k, cols[0] * k))
        else:
            rows.append((t, 0.0, None))
        lastf = (f, sub, m)
    ts = np.array([r[0] for r in rows])
    wd = np.array([r[1] for r in rows])
    final = np.median(wd[-5:])
    on = np.where(wd > 0.03 * final)[0]
    full = np.where(wd >= 0.97 * final)[0]
    f, sub, m = lastf
    k = 1440 / f.shape[0]
    ys = np.where(m.sum(axis=1) >= 0.3 * m.sum(axis=1).max())[0]
    bar_h = (ys[-1] - ys[0] + 1) * k if len(ys) else None
    hsv = cv2.cvtColor(sub, cv2.COLOR_BGR2HSV)
    px = sub[(m > 0) & (hsv[..., 2] >= np.percentile(hsv[..., 2][m > 0], 50))]
    col = hexc(np.median(px, axis=0)) if len(px) else None
    r = {"t_first": round(float(ts[on[0]]), 3) if len(on) else None, "t_97": round(float(ts[full[0]]), 3) if len(full) else None,
         "final_width_px": round(float(final), 1), "bar_h_px": round(float(bar_h), 1) if bar_h else None, "color": col,
         "series": [[round(t, 3), round(w, 1)] for t, w, _ in rows]}
    if len(on) and len(full):
        r["brush_s"] = round(float(ts[full[0]] - ts[on[0]]), 2)
        r["speed_px_s"] = round(float(final / max(1e-6, ts[full[0]] - ts[on[0]])), 0)
    if it.get("target") and col:
        r["de2000_vs_target"] = de_hex(col, it["target"])
    return r


def stroke_width(mask):
    dt = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)
    mx = cv2.dilate(dt, np.ones((3, 3), np.uint8))
    ridge = (dt > 0) & (dt >= mx - 1e-6)
    v = dt[ridge]
    return float(np.median(v) * 2) if len(v) else 0.0


def m_stroke(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    thr = it.get("ink_thr", 90)
    cnt, chg, masks = [], [], []
    prev = None
    base_m = None
    if it.get("base_t") is not None:  # 减掉画线前就有的墨色（数字、照片），只量新画的线
        bf, _ = frames(it["video"], it["base_t"], it["base_t"] + 0.05)
        base_m = cv2.dilate((cv2.cvtColor(crop(bf[0][1], it["roi"]), cv2.COLOR_BGR2GRAY) < thr).astype(np.uint8), np.ones((5, 5), np.uint8))
    for t, f in fr:
        sub = crop(f, it["roi"])
        g = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY)
        m = (g < thr).astype(np.uint8)
        if base_m is not None:
            m = m * (1 - base_m)
        cnt.append((t, int(m.sum())))
        masks.append(m)
        if prev is not None:
            chg.append(float((cv2.absdiff(g, prev) > 12).mean() * 100))
        prev = g
    k = 1440 / fr[0][1].shape[0]
    c = np.array([v for _, v in cnt], float)
    ts = np.array([t for t, _ in cnt])
    final = np.median(c[-5:])
    base = np.median(c[:2])
    r = {"width_px": round(stroke_width(masks[-1]) * k, 1)}
    if final - base > 50:
        p = (c - base) / (final - base)
        a = np.where(p >= 0.05)[0]
        b = np.where(p >= 0.95)[0]
        if len(a) and len(b):
            r["draw_s"] = round(float(ts[b[0]] - ts[a[0]]), 2)
            r["draw_start"] = round(float(ts[a[0]]), 2)
    # 画完后的抖动：只看画完 0.2 秒以后
    t_settle = r.get("draw_start", it["t0"]) + r.get("draw_s", 0) + 0.2 if "draw_s" in r else it.get("boil_from", it["t0"])
    seq = [x for (t, _), x in zip(cnt[1:], chg) if t >= t_settle]
    on = np.array(seq) > it.get("boil_px_pct", 0.05)
    idx = np.where(on)[0]
    gaps = np.diff(idx) if len(idx) > 1 else []
    r["boil"] = {"frames": len(seq), "changed_share": round(float(on.mean()), 2) if len(on) else None,
                 "median_gap_frames": float(np.median(gaps)) if len(gaps) else None,
                 "fps_equiv": round(fps / float(np.median(gaps)), 1) if len(gaps) else None,
                 "changed_px_pct_when_changing": round(float(np.array(seq)[on].mean()), 2) if on.any() else 0,
                 "seq": "".join("#" if x else "." for x in on[:72])}
    return r


def m_pop(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    rows = []
    for t, f in fr:
        sub = crop(f, it["roi"])
        g = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY).astype(np.int32)
        if it.get("mode") == "red":
            m = red_mask(sub)
        elif it.get("mode") == "dark_px":
            m = (g < it.get("dark_thr", 60)).astype(np.uint8)
        else:
            bg = np.array(it.get("bg_bgr", [236, 247, 247]))
            m = (np.abs(sub.astype(np.int32) - bg).max(axis=2) > it.get("bg_tol", 18)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        ys, xs = np.where(m > 0)
        k = 1440 / f.shape[0]
        if len(xs) > it.get("min_px", 300):
            w = (np.percentile(xs, 99.5) - np.percentile(xs, 0.5)) * k
            h = (np.percentile(ys, 99.5) - np.percentile(ys, 0.5)) * k
            rows.append((t, w, h))
        else:
            rows.append((t, 0.0, 0.0))
    ts = np.array([r[0] for r in rows])
    wd = np.array([r[1] for r in rows])
    final = np.median(wd[-5:])
    on = np.where(wd > 0.05 * final)[0]
    r = {"final_w_px": round(float(final), 1), "series": [[round(t, 3), round(w, 1)] for t, w, _ in rows]}
    if len(on):
        i0 = on[0]
        pk = i0 + int(np.argmax(wd[i0:]))
        r["t_appear"] = round(float(ts[i0]), 3)
        r["first_w_pct"] = round(float(wd[i0] / final * 100), 1)
        r["overshoot_pct"] = round(float((wd[pk] / final - 1) * 100), 1)
        r["t_peak_s"] = round(float(ts[pk] - ts[i0]), 3)
        st = np.where(np.abs(wd[pk:] / final - 1) <= 0.01)[0]
        r["t_settle_s"] = round(float(ts[pk + st[0]] - ts[i0]), 3) if len(st) else None
    return r


def m_typing(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    thr = it.get("ink_thr", 100)
    c = []
    for t, f in fr:
        g = cv2.cvtColor(crop(f, it["roi"]), cv2.COLOR_BGR2GRAY)
        c.append((t, int((g < thr).sum())))
    ts = np.array([t for t, _ in c])
    v = np.array([x for _, x in c], float)
    final = np.median(v[-4:])
    base = np.median(v[:2])
    p = (v - base) / max(1, final - base)
    a = np.where(p > 0.02)[0]
    b = np.where(p >= 0.98)[0]
    steps = np.where(np.diff(v) > 0.01 * (final - base))[0]
    gaps = np.diff(steps)
    r = {"t_first": round(float(ts[a[0]]), 3) if len(a) else None, "t_full": round(float(ts[b[0]]), 3) if len(b) else None,
         "n_steps": int(len(steps)), "median_step_gap_frames": float(np.median(gaps)) if len(gaps) else None}
    if len(a) and len(b):
        dur = float(ts[b[0]] - ts[a[0]]) + 1 / fps
        r["type_s"] = round(dur, 3)
        if it.get("n_chars"):
            r["chars_per_s"] = round(it["n_chars"] / dur, 1)
            r["frames_per_char"] = round(dur * fps / it["n_chars"], 2)
    return r


def m_caption(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"], every=3)
    res = []
    for t, f in fr:
        h, w = f.shape[:2]
        sub = crop(f, it["roi"])
        g = cv2.cvtColor(sub, cv2.COLOR_BGR2GRAY)
        m = (g < 60) if it.get("ink") == "dark" else (g > 235)
        prof = m.mean(axis=1)
        rows = np.where(prof > 0.003)[0]
        if len(rows) < 5:
            continue
        cols = np.where(m.any(axis=0))[0]
        y0 = it["roi"][1] * h
        k = 1440 / h
        res.append(((rows[0] + y0) * k, (rows[-1] + y0) * k, ((cols[0] + cols[-1]) / 2 + it["roi"][0] * w) * k))
    a = np.array(res)
    return {"frames": len(res), "glyph_h_px": round(float(np.median(a[:, 1] - a[:, 0])), 1),
            "top_px": round(float(np.median(a[:, 0])), 1), "bottom_px": round(float(np.median(a[:, 1])), 1),
            "bottom_pctH": round(float(np.median(a[:, 1])) / 14.4, 1), "center_x_px": round(float(np.median(a[:, 2])), 1)}


orb = cv2.ORB_create(1500)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)


def affine(a, b):
    ka, da = orb.detectAndCompute(a, None)
    kb, db = orb.detectAndCompute(b, None)
    if da is None or db is None or len(ka) < 20 or len(kb) < 20:
        return None
    m = bf.match(da, db)
    if len(m) < 20:
        return None
    pa = np.float32([ka[x.queryIdx].pt for x in m])
    pb = np.float32([kb[x.trainIdx].pt for x in m])
    M, inl = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if M is None or inl.sum() < 15:
        return None
    s = float(np.sqrt(M[0, 0] ** 2 + M[1, 0] ** 2))
    return float(M[0, 2]), float(M[1, 2]), s


def m_camera(it):
    fr, fps = frames(it["video"], it["t0"], it["t1"])
    H0 = fr[0][1].shape[0]
    g = [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (640, 360), interpolation=cv2.INTER_AREA) for _, f in fr]
    tx, ty, sc = [], [], []
    for i in range(1, len(g)):
        r = affine(g[i - 1], g[i])
        if r is None:
            tx.append(np.nan); ty.append(np.nan); sc.append(np.nan)
        else:
            tx.append(r[0]); ty.append(r[1]); sc.append(r[2])
    tx, ty, sc = map(np.array, (tx, ty, sc))
    k = 1440 / 360
    sp = np.hypot(np.nan_to_num(tx), np.nan_to_num(ty)) * k
    zs = np.abs(np.log(np.where(np.isnan(sc), 1, sc))) * 100
    speed = sp + zs * 5
    if speed.max() <= 0.5:
        return {"moving": False}
    idx = np.where(speed > 0.1 * speed.max())[0]
    i0, i1 = idx[0], idx[-1]
    return {"start": round(fr[i0 + 1][0], 2), "dur_s": round((i1 - i0 + 1) / fps, 2),
            "pan_px_1440": [round(float(np.nansum(tx[i0:i1 + 1]) * k), 1), round(float(np.nansum(ty[i0:i1 + 1]) * k), 1)],
            "zoom_total": round(float(np.nanprod(sc[i0:i1 + 1])), 3),
            "peak_at_fraction": round((int(np.argmax(speed)) - i0) / max(1, i1 - i0), 2)}


KINDS = {"activity": m_activity, "paper": m_paper, "whip": m_whip, "pin": m_pin, "dash": m_dash, "docdim": m_docdim,
         "highlight": m_highlight, "stroke": m_stroke, "pop": m_pop, "typing": m_typing, "caption": m_caption, "camera": m_camera}

if __name__ == "__main__":
    cfg = json.load(open(sys.argv[1]))
    out = {}
    only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    try:
        out = json.load(open(sys.argv[2])) if only else {}
    except Exception:
        out = {}
    for it in cfg["items"]:
        if only and it["id"] not in only:
            continue
        try:
            out[it["id"]] = KINDS[it["kind"]](it)
        except Exception as e:  # 一项失败不影响别的
            out[it["id"]] = {"error": repr(e)}
        brief = {k: v for k, v in out[it["id"]].items() if k not in ("rows", "series", "action_runs", "beats", "shots", "beat_intervals", "scene_moves")}
        print(it["id"], json.dumps(brief, ensure_ascii=False, default=float)[:400])
    json.dump(out, open(sys.argv[2], "w"), indent=1, ensure_ascii=False, default=float)
