"""色板：在拼贴段里每秒抽 1 帧，缩到 128x72，Lab 空间 k-means。
  全部像素 k=8 → 主色和占比；饱和像素(HSV S>0.35 且 V>0.3) k=6 → 强调色和占比。
  另外统计每帧最多的颜色(背景纸色)。
用法: python3 -I palette.py <输出.json> <片段.mp4>=<起-止,起-止> [...]   (时间是原片秒)
"""
import json, os, re, sys
import cv2
import numpy as np


def km(px, k):
    px = np.float32(px)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    cv2.setRNGSeed(7)
    _, lab, cen = cv2.kmeans(px, k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
    cnt = np.bincount(lab.ravel(), minlength=k)
    order = np.argsort(-cnt)
    out = []
    for i in order:
        c = np.uint8([[cen[i]]])
        bgr = cv2.cvtColor(c, cv2.COLOR_Lab2BGR)[0, 0]
        out.append({"hex": "#%02X%02X%02X" % (bgr[2], bgr[1], bgr[0]), "share": round(float(cnt[i] / cnt.sum()), 3)})
    return out


res, groups = {}, {}
for spec in sys.argv[2:]:
    path, ranges = spec.split("=")
    name = os.path.basename(path)[:-4]
    vid = name.split("_")[0]
    start = int(re.match(r".+_(\d+)-(\d+)$", name).group(1))
    rs = [tuple(map(float, r.split("-"))) for r in ranges.split(",")]
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    i, want = 0, 0.0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        t = start + i / fps
        i += 1
        if i / fps < want:
            continue
        want += 1.0
        if not any(a <= t < b for a, b in rs):
            continue
        s = cv2.resize(fr, (128, 72), interpolation=cv2.INTER_AREA)
        groups.setdefault(vid, []).append(s)
    cap.release()
for vid, frames in groups.items():
    arr = np.stack(frames)
    lab = cv2.cvtColor(arr.reshape(-1, 128, 3), cv2.COLOR_BGR2Lab).reshape(-1, 3)
    hsv = cv2.cvtColor(arr.reshape(-1, 128, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    sat = (hsv[:, 1] > 89) & (hsv[:, 2] > 76)
    # 每帧最多的颜色（量化到 8 级后取众数）
    bg = []
    for f in frames:
        q = (f // 8).reshape(-1, 3).astype(np.int32)
        key = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
        v, c = np.unique(key, return_counts=True)
        m = v[np.argmax(c)]
        b, g, r = (m // 1024) * 8 + 4, ((m // 32) % 32) * 8 + 4, (m % 32) * 8 + 4
        bg.append(("#%02X%02X%02X" % (r, g, b), round(float(c.max() / c.sum()), 2)))
    vals, cnts = np.unique([b[0] for b in bg], return_counts=True)
    res[vid] = {
        "frames": len(frames),
        "all_k8": km(lab, 8),
        "saturated_share": round(float(sat.mean()), 3),
        "accent_k6": km(lab[sat], 6) if sat.sum() > 100 else [],
        "bg_mode_top": sorted([[v, int(c)] for v, c in zip(vals, cnts)], key=lambda x: -x[1])[:6],
    }
    print(vid, res[vid]["frames"], "frames; bg top", res[vid]["bg_mode_top"][:4])
json.dump(res, open(sys.argv[1], "w"), indent=1)
