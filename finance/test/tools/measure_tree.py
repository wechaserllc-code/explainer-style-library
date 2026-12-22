"""概念卡树对照：在我们的帧和原作参考帧上，用同一套量法量 7 类东西，输出 JSON 和一张标注图。
  卡片外框四个角（亮奶油色细边的最大连通块 → 凸包 → 四边形） → 外接框占画面多少、上沿角度、侧边斜度
  平面倾角：亮环拟合椭圆 → 高宽比 = cos(倾角)（近似平行投影）、长轴角度 = 镜头歪头角度
  卡面颜色（四边形缩进 18%，去掉亮字以后的中位色）
  字高：沿卡片上沿的方向把字区转正，量墨迹的行高（卡片中英文标题、注释大小字、小标签的字和框）
  细连线：垂直截面的线宽、线色
  发光环：椭圆圆心、长短轴、亮环颜色、环外小亮点数量
  主持人圆窗：拟合金色细边的圆
用法: python3 -I measure_tree.py <配置.json> <输出.json> <标注图目录>
配置里每张图给：path、cards（卡名 → ROI 多边形，按 %W/%H）、text（名字 → {quad, angle}）、link（线段两端）、ring（ROI）、host（ROI）
"""
import json
import math
import sys

import cv2
import numpy as np


def pct2px(poly, W, H):
    return np.array([[x / 100 * W, y / 100 * H] for x, y in poly], np.float32)


def roi_mask(shape, poly):
    m = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(m, [poly.astype(np.int32)], 1)
    return m.astype(bool)


def rim_mask(im):
    b, g, r = [im[..., i].astype(int) for i in range(3)]
    return (r > 175) & (g > 160) & (b > 95) & (r - b > 25) & (r - b < 120)


def card_quad(im, poly):
    H, W = im.shape[:2]
    m = (rim_mask(im) & roi_mask(im.shape, poly)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    if n < 2:
        return None
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    ys, xs = np.nonzero(lab == k)
    hull = cv2.convexHull(np.stack([xs, ys], 1).astype(np.float32))
    for eps in np.linspace(0.01, 0.08, 15):
        ap = cv2.approxPolyDP(hull, eps * cv2.arcLength(hull, True), True)
        if len(ap) == 4:
            break
    q = ap.reshape(-1, 2).astype(float)
    # 排成 左上、右上、右下、左下（按 x+y 和 x−y）
    s = q.sum(1); d = q[:, 0] - q[:, 1]
    tl, br = q[np.argmin(s)], q[np.argmax(s)]
    tr, bl = q[np.argmax(d)], q[np.argmin(d)]
    return np.array([tl, tr, br, bl])


def edge_angles(q):
    top = q[1] - q[0]; left = q[3] - q[0]
    return round(math.degrees(math.atan2(-top[1], top[0])), 1), round(math.degrees(math.atan2(left[0], left[1])), 1)


def srgb2lab(c):
    c = np.array(c, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = M @ c / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def de2000(c1, c2):
    L1, a1, b1 = srgb2lab(c1); L2, a2, b2 = srgb2lab(c2)
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2); Cb = (C1 + C2) / 2
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360; h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    if C1p * C2p == 0: dh = 0
    elif dh > 180: dh -= 360
    elif dh < -180: dh += 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dh / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hb = (h1p + h2p) / 2 if abs(h1p - h2p) <= 180 else (h1p + h2p + 360) / 2
    T = 1 - 0.17 * math.cos(math.radians(hb - 30)) + 0.24 * math.cos(math.radians(2 * hb)) + 0.32 * math.cos(math.radians(3 * hb + 6)) - 0.20 * math.cos(math.radians(4 * hb - 63))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / math.sqrt(20 + (Lbp - 50) ** 2); Sc = 1 + 0.045 * Cbp; Sh = 1 + 0.015 * Cbp * T
    Rt = -2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7)) * math.sin(math.radians(60 * math.exp(-((hb - 275) / 25) ** 2)))
    return math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


def rim_color(im, q):
    """沿四条边，每隔一段在垂直方向 ±4 px（720p）里找最亮的像素，取中位色"""
    k = im.shape[0] / 720
    cols = []
    for i in range(4):
        p, r = q[i], q[(i + 1) % 4]
        d = (r - p) / np.linalg.norm(r - p); n = np.array([-d[1], d[0]])
        for t in np.linspace(0.15, 0.85, 15):
            c = p + (r - p) * t
            best = None
            for s_ in np.arange(-4, 4.01, 0.5) * k:
                x, y = (c + n * s_).round().astype(int)
                if 0 <= x < im.shape[1] and 0 <= y < im.shape[0]:
                    px = im[y, x].astype(int); l = px @ [0.114, 0.587, 0.299]
                    if best is None or l > best[0]: best = (l, px[::-1])
            if best: cols.append(best[1])
    med = np.median(np.array(cols), 0)
    return "#%02X%02X%02X" % tuple(int(v) for v in med)


def face_color(im, q):
    c = q.mean(0)
    inner = c + (q - c) * 0.82
    m = roi_mask(im.shape, inner)
    px = im[m].astype(int)
    luma = px @ np.array([0.114, 0.587, 0.299])
    px = px[luma < np.percentile(luma, 70)]          # 去掉字和花饰
    med = np.median(px, 0)[::-1]
    return "#%02X%02X%02X" % tuple(int(v) for v in med), med.tolist()


def card_text(im, q, aspect=1.42):
    """把卡面按四个角拉正成 600 宽的长方形，量中文标题、英文小字的墨迹高度（占卡高的比例），再按卡左边在画面上的竖直高度换成画面像素"""
    H0 = int(round(600 / aspect))
    M = cv2.getPerspectiveTransform(q.astype(np.float32), np.float32([[0, 0], [600, 0], [600, H0], [0, H0]]))
    w = cv2.warpPerspective(im, M, (600, H0))
    g = cv2.cvtColor(w, cv2.COLOR_BGR2GRAY).astype(float)
    m = np.zeros_like(g, bool); m[int(H0 * 0.12):int(H0 * 0.88), int(600 * 0.1):int(600 * 0.9)] = True
    ink = (g > 150) & m
    rows = ink.sum(1) > 600 * 0.012
    bands, start = [], None
    for i, r in enumerate(list(rows) + [False]):
        if r and start is None: start = i
        if not r and start is not None:
            if i - start >= 3: bands.append((start, i))
            start = None
    # 合并间隔不到 2% 卡高的段
    merged = []
    for b in bands:
        if merged and b[0] - merged[-1][1] < H0 * 0.02: merged[-1] = (merged[-1][0], b[1])
        else: merged.append(b)
    if not merged:
        return None
    title = max(merged, key=lambda b: b[1] - b[0])
    below = [b for b in merged if b[0] >= title[1]]
    en = below[0] if below else None
    vy = abs(q[3][1] - q[0][1]) * 1440 / im.shape[0]     # 卡左边在画面上的竖直高度（1440p）
    res = dict(title_pct_of_card=round((title[1] - title[0]) / H0 * 100, 1), title_px_1440=round((title[1] - title[0]) / H0 * vy, 1))
    if en:
        res.update(en_pct_of_card=round((en[1] - en[0]) / H0 * 100, 1), en_px_1440=round((en[1] - en[0]) / H0 * vy, 1))
    return res


def deskew_profile(im, quad_pct, angle, H):
    """把标题区按卡片上沿的角度转正，量墨迹的行高（像素，按 1440p 换算）"""
    h, w = im.shape[:2]
    poly = pct2px(quad_pct, w, h)
    m = roi_mask(im.shape, poly)
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(float)
    bg = np.median(g[m])
    ink = (g > max(bg + 70, 150)) & m
    ys, xs = np.nonzero(ink)
    if len(xs) < 20:
        return None
    a = math.radians(angle)
    # 沿“上沿方向”的垂直分量
    v = xs * math.sin(a) + ys * math.cos(a)
    hist, edges = np.histogram(v, bins=np.arange(v.min() - 1, v.max() + 2, 1))
    full = (edges[np.nonzero(hist)[0][-1] + 1] - edges[np.nonzero(hist)[0][0]])
    dense = hist > hist.max() * 0.2
    idx = np.nonzero(dense)[0]
    core = edges[idx[-1] + 1] - edges[idx[0]]
    s = 1440 / h
    return dict(full_px=round(full * s, 1), core_px=round(core * s, 1), full_pctH=round(full / h * 100, 2), core_pctH=round(core / h * 100, 2))


def line_width(im, p_pct, q_pct):
    h, w = im.shape[:2]
    p = np.array([p_pct[0] / 100 * w, p_pct[1] / 100 * h]); q = np.array([q_pct[0] / 100 * w, q_pct[1] / 100 * h])
    d = (q - p) / np.linalg.norm(q - p); n = np.array([-d[1], d[0]])
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(float)
    widths, cols = [], []
    for t in np.linspace(0.3, 0.7, 9):
        c = p + (q - p) * t
        prof = []
        for s in np.arange(-12, 12.01, 0.25):
            x, y = c + n * s
            prof.append(cv2.getRectSubPix(g.astype(np.float32), (1, 1), (float(x), float(y)))[0, 0])
        prof = np.array(prof)
        base, peak = np.percentile(prof, 10), prof.max()
        half = base + (peak - base) / 2
        widths.append((prof > half).sum() * 0.25)
        x, y = c + n * (np.argmax(prof) * 0.25 - 12)
        cols.append(im[int(round(y)), int(round(x))][::-1])
    s = 1440 / h
    col = np.median(np.array(cols), 0)
    return dict(width_px_1440=round(float(np.median(widths)) * s, 1), color="#%02X%02X%02X" % tuple(int(v) for v in col))


def ring_stats(im, guess, exclude=()):
    """亮环：先按初始椭圆（guess：圆心 %W,%H、长轴 %W、高宽比、长轴角度）只留 0.8–1.2 倍半径环带里的亮暖色、低饱和像素
    （去掉饱和的彩带；exclude 里的多边形也挖掉，给彩带、连线用），再拟合椭圆、去离群三轮"""
    h, w = im.shape[:2]
    b, g, r = [im[..., i].astype(float) for i in range(3)]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    yy, xx = np.mgrid[0:h, 0:w]
    gx, gy, gmaj, gasp, gang = guess[0] / 100 * w, guess[1] / 100 * h, guess[2] / 100 * w, guess[3], math.radians(guess[4])
    c0, s0 = math.cos(gang), math.sin(gang)
    u = ((xx - gx) * c0 + (yy - gy) * s0) / (gmaj / 2); v = (-(xx - gx) * s0 + (yy - gy) * c0) / (gmaj * gasp / 2)
    band0 = np.abs(np.hypot(u, v) - 1) < 0.2
    sat = 1 - np.minimum(np.minimum(r, g), b) / np.maximum(np.maximum(r, g), np.maximum(b, 1))
    bright = (lum > 170) & (r > g * 0.95) & (r > b * 1.15) & (sat < 0.45) & band0
    for poly in exclude:
        bright &= ~roi_mask(im.shape, pct2px(poly, w, h))
    ys, xs = np.nonzero(bright)
    if len(xs) < 50:
        return None
    pts = np.stack([xs, ys], 1).astype(np.float32)
    (cx, cy), (ea, eb), ang = cv2.fitEllipse(pts)
    keep = np.ones(len(pts), bool)
    for it in range(3):
        c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        dx, dy = pts[:, 0] - cx, pts[:, 1] - cy
        rr = np.hypot((dx * c + dy * s_) / (ea / 2), (-dx * s_ + dy * c) / (eb / 2))
        keep = np.abs(rr - 1) < 0.12
        (cx, cy), (ea, eb), ang = cv2.fitEllipse(pts[keep])
    if ea > eb:
        ea, eb, ang = eb, ea, ang + 90
    major_deg = (ang - 90) % 180          # 长轴方向（y 向下，顺时针为正）
    core = im[ys[keep], xs[keep]][:, ::-1].astype(int)
    col = np.median(core[(core @ np.array([0.299, 0.587, 0.114])) >= np.percentile(core @ np.array([0.299, 0.587, 0.114]), 60)], 0)
    # 小亮点：椭圆外 1.08–1.45 倍环带里面积很小的亮块
    c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    dx, dy = xx - cx, yy - cy
    e = np.hypot((dx * c + dy * s_) / (ea / 2), (-dx * s_ + dy * c) / (eb / 2))
    band = (e > 1.08) & (e < 1.45)
    lumi = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    spark = ((lumi > 150) & band).astype(np.uint8)
    n, _, st, _ = cv2.connectedComponentsWithStats(spark, 8)
    sc = 1440 / h
    small = int(((st[1:, cv2.CC_STAT_AREA] * sc * sc) < 60).sum()) if n > 1 else 0
    asp = ea / eb
    return dict(center_pct=[round(cx / w * 100, 1), round(cy / h * 100, 1)], major_pctW=round(eb / w * 100, 1), minor_pctH=round(ea / h * 100, 1),
                aspect=round(asp, 3), major_axis_deg=round(major_deg, 1), tilt_deg_from_aspect=round(math.degrees(math.acos(min(asp, 1))), 1),
                ring_color="#%02X%02X%02X" % tuple(int(v) for v in col), sparks=small, _ellipse=[cx, cy, ea, eb, ang])


def host_circle(im, roi_pct):
    """主持人圆窗：ROI 里金色/奶油色像素，RANSAC 找内点最多的圆（半径限 8–20%H），再用内点最小二乘"""
    h, w = im.shape[:2]
    m = roi_mask(im.shape, pct2px(roi_pct, w, h))
    b, g, r = [im[..., i].astype(int) for i in range(3)]
    gold = (r > 150) & (g > 130) & (r - b > 25) & m
    ys, xs = np.nonzero(gold)
    pts = np.stack([xs, ys], 1).astype(float)
    rng = np.random.default_rng(0)
    best, tol = None, 2.5 * h / 720
    for _ in range(3000):
        p = pts[rng.choice(len(pts), 3, replace=False)]
        A = np.c_[2 * p[:, 0], 2 * p[:, 1], np.ones(3)]
        try:
            sol = np.linalg.solve(A, (p ** 2).sum(1))
        except np.linalg.LinAlgError:
            continue
        cx, cy = sol[0], sol[1]; rr = math.sqrt(max(sol[2] + cx ** 2 + cy ** 2, 0))
        if not (0.08 * h < rr < 0.2 * h):
            continue
        n = (np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - rr) < tol).sum()
        if best is None or n > best[0]:
            best = (n, cx, cy, rr)
    _, cx, cy, rr = best
    keep = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - rr) < tol
    A = np.c_[2 * pts[keep, 0], 2 * pts[keep, 1], np.ones(keep.sum())]
    sol, *_ = np.linalg.lstsq(A, (pts[keep] ** 2).sum(1), rcond=None)
    cx, cy = sol[0], sol[1]; rr = math.sqrt(sol[2] + cx ** 2 + cy ** 2)
    border = im[pts[keep, 1].astype(int), pts[keep, 0].astype(int)][:, ::-1]
    return dict(center_pct=[round(cx / w * 100, 1), round(cy / h * 100, 1)], diameter_pctH=round(2 * rr / h * 100, 1), border_color="#%02X%02X%02X" % tuple(int(v) for v in np.median(border, 0)), n=int(keep.sum()))


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    res = {}
    for name, c in cfg.items():
        im = cv2.imread(c["path"]); H, W = im.shape[:2]
        dbg = im.copy()
        r = {"mean_luma": round(float(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).mean()), 1)}
        quads = {}
        src = [(k, pct2px(v, W, H), True) for k, v in c.get("quads", {}).items()] + [(k, pct2px(v, W, H), False) for k, v in c.get("cards", {}).items()]
        for cname, poly, exact in src:
            q = poly.astype(float) if exact else card_quad(im, poly)
            if q is None:
                continue
            quads[cname] = q
            cv2.polylines(dbg, [q.astype(np.int32)], True, (0, 255, 0), 2)
            x0, y0 = q.min(0); x1, y1 = q.max(0)
            col, _ = face_color(im, q)
            r[cname] = dict(bbox_pctW=round((x1 - x0) / W * 100, 1), bbox_pctH=round((y1 - y0) / H * 100, 1), corners_pct=(q / [W / 100, H / 100]).round(1).tolist(),
                            top_edge_deg=edge_angles(q)[0], left_edge_lean_deg=edge_angles(q)[1], face=col, rim=rim_color(im, q), text=card_text(im, q))
        for key, t in c.get("text", {}).items():
            r["text_" + key] = deskew_profile(im, t["quad"], t["angle"], H)
            cv2.polylines(dbg, [pct2px(t["quad"], W, H).astype(np.int32)], True, (255, 160, 0), 1)
        if "link" in c:
            r["link"] = line_width(im, *c["link"])
        if "ring" in c:
            r["ring"] = ring_stats(im, c["ring"], c.get("ring_exclude", ()))
            if r["ring"]:
                cx, cy, ea, eb, ang = r["ring"].pop("_ellipse")
                cv2.ellipse(dbg, ((cx, cy), (ea, eb), ang), (0, 255, 255), 2)
        if "host" in c:
            r["host"] = host_circle(im, c["host"])
        res[name] = r
        cv2.imwrite(f"{sys.argv[3]}/measure_{name}.jpg", cv2.resize(dbg, (1280, 720)), [cv2.IMWRITE_JPEG_QUALITY, 85])
    json.dump(res, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
