"""量物体擦除：每帧绿色物件挡住画面的比例、新场景已经露出来的比例（和最后一帧的干净新场景比）、旧场景还剩多少（和第一帧比）。
原片 C3 的钞票卷和我们的叶子都是绿的，两边的旧/新场景里几乎没有绿色，所以按色相 70–150° 认物件。320×180 下量。
用法: python3 -I wipe_profile.py <视频> <起秒> <止秒>   （起秒那帧当“旧场景”，止秒那帧当“新场景”）
"""
import sys

import cv2
import numpy as np

src, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
cap = cv2.VideoCapture(src)
fps = cap.get(cv2.CAP_PROP_FPS)
frames, k = {}, 0
while True:  # 从头顺序解码，按帧号算时间
    ok, fr = cap.read()
    if not ok:
        break
    t = k / fps
    k += 1
    if t < t0 - 1e-6:
        continue
    if t > t1 + 1e-6:
        break
    frames[round(t, 4)] = cv2.resize(fr, (320, 180), interpolation=cv2.INTER_AREA)
ts = sorted(frames)
old, new = frames[ts[0]].astype(int), frames[ts[-1]].astype(int)
for t in ts:
    f = frames[t]
    hsv = cv2.cvtColor(f, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[..., 0].astype(int) * 2, hsv[..., 1], hsv[..., 2]
    green = (h >= 70) & (h <= 150) & (s > 60) & (v > 60)
    dn = np.abs(f.astype(int) - new).max(2) < 30
    do = np.abs(f.astype(int) - old).max(2) < 30
    print(f"{t:.3f}  物件 {100 * green.mean():5.1f}%  新场景 {100 * (dn & ~do).mean():5.1f}%  旧场景 {100 * (do & ~dn).mean():5.1f}%")
