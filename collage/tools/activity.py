"""画面活动量分析：什么时候在动、动多久、多久来一个新动作；软转场；镜头运动的时长和缓动。
用法: python3 -I activity.py <cuts.json> <输出.json> <片段.mp4> [...]
做法:
  1) 每帧缩到 160x90 灰度，和上一帧比，变化像素(差>10)占比 > 0.4% 记为“在动”。
     连续在动 = 一个动作段；动作段之间静止 ≥ 0.25 秒才算分开。
     “节拍” = 每个动作段的起点；硬切也算一个节拍。
  2) 软转场候选：和 0.5 秒前比变化 > 35% 像素，且 ±0.3 秒内没有硬切。
  3) 镜头运动：对 cuts.json 里 “move” 事件(阈值0.15)，前后各放 0.4 秒，
     ORB + RANSAC 估相邻帧的平移和缩放，得到运动时长、总位移、速度峰值出现在第几成(判断缓动)。
"""
import json, os, re, sys
import cv2
import numpy as np

cuts = json.load(open(sys.argv[1]))
out_path = sys.argv[2]
res = {}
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
    return float(M[0, 2]), float(M[1, 2]), s, int(inl.sum())


for path in sys.argv[3:]:
    name = os.path.basename(path)[:-4]
    start = int(re.match(r".+_(\d+)-(\d+)$", name).group(1))
    hard = [e[0] for e in cuts[name]["events"]["0.15"] if e[4] == "cut"]
    moves = [e for e in cuts[name]["events"]["0.15"] if e[4] == "move"]
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    win = [(int((e[0] - start - 0.4) * fps) - 1, int((e[1] - start + 0.4) * fps) + 1) for e in moves]
    small, mid, k = [], {}, 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        small.append(cv2.resize(g, (160, 90), interpolation=cv2.INTER_AREA))
        if any(a <= k <= b for a, b in win):
            mid[k] = cv2.resize(g, (640, 360), interpolation=cv2.INTER_AREA)
        k += 1
    cap.release()
    n = len(small)
    t = np.arange(n) / fps + start
    frac = np.zeros(n)
    for i in range(1, n):
        frac[i] = (cv2.absdiff(small[i], small[i - 1]) > 10).mean()
    moving = frac > 0.004
    # 动作段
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
    # 合并静止不足 0.25 秒的间隙
    gap = int(round(0.25 * fps))
    merged = []
    for a, b in runs:
        if merged and a - merged[-1][1] <= gap:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    act = [[round(t[a], 2), round(t[b], 2), round((b - a + 1) / fps, 2)] for a, b in merged]
    # 软转场
    lag = int(round(0.5 * fps))
    soft = []
    for i in range(lag, n):
        f = (cv2.absdiff(small[i], small[i - lag]) > 10).mean()
        if f > 0.35 and not any(abs(t[i] - h) < 0.8 for h in hard):
            if not soft or t[i] - soft[-1][1] > 0.6:
                soft.append([round(t[i - lag], 2), round(t[i], 2), round(float(f), 3)])
            else:
                soft[-1][1] = round(t[i], 2)
    # 镜头运动
    cam = []
    for e in moves:
        a = max(1, int((e[0] - start - 0.4) * fps))
        b = min(n - 1, int((e[1] - start + 0.4) * fps))
        tx, ty, sc, ok = [], [], [], 0
        for i in range(a, b + 1):
            r = affine(mid[i - 1], mid[i])
            if r is None:
                tx.append(np.nan); ty.append(np.nan); sc.append(np.nan)
            else:
                ok += 1
                tx.append(r[0]); ty.append(r[1]); sc.append(r[2])
        tx, ty, sc = map(np.array, (tx, ty, sc))
        sp = np.hypot(tx, ty) * 2  # 换算到 1280 宽的像素
        zs = np.abs(np.log(sc)) * 100  # 每帧缩放百分比
        speed = np.nan_to_num(sp) + np.nan_to_num(zs) * 5
        if ok < 3 or speed.max() <= 0:
            cam.append({"event": e, "ok_frames": ok})
            continue
        thr = 0.1 * speed.max()
        idx = np.where(speed > thr)[0]
        i0, i1 = idx[0], idx[-1]
        dur = (i1 - i0 + 1) / fps
        peak = (np.argmax(speed) - i0) / max(1, (i1 - i0))
        cam.append({
            "event": e, "ok_frames": ok, "start": round(t[a + i0], 2), "dur_s": round(dur, 2),
            "pan_px_1280": [round(float(np.nansum(tx[i0:i1 + 1]) * 2), 1), round(float(np.nansum(ty[i0:i1 + 1]) * 2), 1)],
            "zoom_total": round(float(np.nanprod(sc[i0:i1 + 1])), 3),
            "peak_at_fraction": round(float(peak), 2),
            "speed_profile": [round(float(x), 1) for x in speed[i0:i1 + 1][::2]],
        })
    res[name] = {"fps": fps, "n": n, "moving_share": round(float(moving.mean()), 3),
                 "action_runs": act, "soft_transitions": soft, "camera_moves": cam, "hard_cuts": hard}
    print(name, "moving", round(float(moving.mean()), 3), "runs", len(act), "soft", len(soft), "cam", len(cam))
json.dump(res, open(out_path, "w"), indent=1)
