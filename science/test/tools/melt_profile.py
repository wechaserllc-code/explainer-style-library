"""量融化转场：逐帧找“旧场景”的上沿（每一列从上往下第一个不是新场景底色的像素），
输出每帧上沿的平均高度、最高波峰、最低波谷（都按画面高度的 %），和波峰个数。
新场景底色按给定颜色判（默认原片青色 #62dddf，±容差）。
用法: python3 -I melt_profile.py <视频> <起秒> <止秒> [新场景底色hex=#62dddf] [容差=40] [输出json]
"""
import json
import sys

import cv2
import numpy as np

src, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
bg_hex = sys.argv[4] if len(sys.argv) > 4 else "#62dddf"
tol = float(sys.argv[5]) if len(sys.argv) > 5 else 40
out = sys.argv[6] if len(sys.argv) > 6 else None
bg = np.array([int(bg_hex[i:i + 2], 16) for i in (5, 3, 1)], float)  # BGR

cap = cv2.VideoCapture(src)
fps = cap.get(cv2.CAP_PROP_FPS) or 30
rows = []
k = 0
while True:  # 从头顺序解码，按帧号算时间（cv2 按毫秒跳转会落到附近的关键帧，时间不准）
    ok, fr = cap.read()
    if not ok:
        break
    t = k / fps
    k += 1
    if t < t0 - 1e-6:
        continue
    if t > t1:
        break
    fr = cv2.resize(fr, (320, 180), interpolation=cv2.INTER_AREA).astype(float)
    h, w = fr.shape[:2]
    is_bg = np.linalg.norm(fr - bg, axis=2) < tol
    # 每一列：从上往下第一个“不是新场景底色”的像素；整列都是底色记为 h（旧场景已经走光）
    notbg = ~is_bg
    first = np.where(notbg.any(0), notbg.argmax(0), h).astype(float)
    # 只看画面下半部分以外不被新场景物体干扰：新场景中间有物体，所以只取左右各 30% 的列
    cols = np.r_[0:int(0.3 * w), int(0.7 * w):w]
    f = first[cols]
    sm = np.convolve(first, np.ones(5) / 5, mode="same")
    peaks = int(((sm[1:-1] < sm[:-2]) & (sm[1:-1] <= sm[2:]) & (sm[1:-1] < h - 2)).sum())
    rows.append({"t": round(t, 3), "mean_pctH": round(100 * f.mean() / h, 1), "top_peak_pctH": round(100 * f.min() / h, 1),
                 "low_pctH": round(100 * f.max() / h, 1), "peaks": peaks, "bg_share_pct": round(100 * is_bg.mean(), 1)})
cap.release()
for r in rows:
    print(r)
if out:
    json.dump(rows, open(out, "w"), ensure_ascii=False, indent=1)
