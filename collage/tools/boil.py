"""查手绘元素有没有“抖动重绘”(boil)：静止画面里逐帧变化像素占比，看是否每隔几帧跳一次。
用法: python3 -I boil.py <片段.mp4> <原片起> <原片止>
"""
import os, re, sys
import cv2
import numpy as np
path, a, b = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
start = int(re.match(r".+_(\d+)-(\d+)$", os.path.basename(path)[:-4]).group(1))
cap = cv2.VideoCapture(path); fps = cap.get(cv2.CAP_PROP_FPS)
cap.set(cv2.CAP_PROP_POS_FRAMES, int((a - start) * fps))
prev, fr_list = None, []
for _ in range(int((b - a) * fps)):
    ok, fr = cap.read()
    if not ok: break
    g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
    if prev is not None:
        fr_list.append(float((cv2.absdiff(g, prev) > 12).mean() * 100))
    prev = g
v = np.array(fr_list)
on = v > 0.05
idx = np.where(on)[0]
gaps = np.diff(idx) if len(idx) > 1 else []
print(f"{os.path.basename(path)} {a}-{b}: frames {len(v)}, changed-frame share {on.mean():.2f}, median gap between changes {np.median(gaps) if len(gaps) else None} frames, mean changed px% when changing {v[on].mean() if on.any() else 0:.3f}")
print(" seq:", "".join("#" if x else "." for x in on[:72]))
