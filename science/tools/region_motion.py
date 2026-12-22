"""某块区域里逐帧（60fps）运动量，找元素出场的起止帧。
用法: python3 -I region_motion.py <视频> <原片偏移秒> <起秒> <止秒> <x,y,w,h> [阈值=3]
打印运动量超过阈值的连续片段（原片时间、帧数、峰值）。
"""
import sys
import cv2
import numpy as np
v, off, a, b, box = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
th = float(sys.argv[6]) if len(sys.argv) > 6 else 3.0
x, y, w, h = [int(t) for t in box.split(",")]
cap = cv2.VideoCapture(v)
fps = cap.get(cv2.CAP_PROP_FPS)
cap.set(cv2.CAP_PROP_POS_MSEC, a * 1000)
prev = None; seg = None; out = []
k = int(round(a * fps))
while k <= int(round(b * fps)):
    ok, fr = cap.read()
    if not ok:
        break
    c = fr[y:y + h, x:x + w].astype(np.int16)
    if prev is not None:
        m = float(np.abs(c - prev).mean())
        t = k / fps + off
        if m > th:
            seg = [t, t, 1, m] if seg is None else [seg[0], t, seg[2] + 1, max(seg[3], m)]
        elif seg is not None:
            out.append(seg); seg = None
    prev = c; k += 1
if seg: out.append(seg)
for s in out:
    print(f"{s[0]:.3f}-{s[1]:.3f}  frames={s[2]:3d} ({s[2]/fps:.2f}s) peak={s[3]:.1f}")
