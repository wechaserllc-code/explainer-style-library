"""量一个画面区域里"亮文字/元素"出现和消失的时间：每帧统计框内亮于阈值的像素占比，
找 10%→90% 的上升时间、保持时长、下降时间。
用法: python3 -I elem_timing.py <seg.mp4> <起秒> <止秒> <x0%> <y0%> <x1%> <y1%> <阈值> <标签>
"""
import sys

import cv2
import numpy as np

p, a, b, x0, y0, x1, y1, thr, label = sys.argv[1:10]
a, b, x0, y0, x1, y1, thr = float(a), float(b), float(x0), float(y0), float(x1), float(y1), int(thr)
cap = cv2.VideoCapture(p)
fps = cap.get(cv2.CAP_PROP_FPS) or 25
cap.set(cv2.CAP_PROP_POS_FRAMES, int(a * fps))
vals = []
for i in range(int((b - a) * fps)):
    ok, fr = cap.read()
    if not ok:
        break
    H, W = fr.shape[:2]
    g = cv2.cvtColor(fr[int(y0 * H / 100):int(y1 * H / 100), int(x0 * W / 100):int(x1 * W / 100)], cv2.COLOR_BGR2GRAY)
    vals.append(float((g > thr).mean()))
v = np.array(vals)
lo, hi = np.percentile(v, 5), v.max()
r = (v - lo) / (hi - lo + 1e-9)
t = a + np.arange(len(v)) / fps
on = np.where(r >= 0.9)[0]
if on.size == 0:
    print(label, 'no rise'); sys.exit()
first90, last90 = on[0], on[-1]
pre = np.where(r[:first90] <= 0.1)[0]
rise_start = pre[-1] if pre.size else 0
post = np.where(r[last90:] <= 0.1)[0]
fall_end = last90 + post[0] if post.size else None
print(f'{label}: 出现 {t[rise_start]:.2f}s→{t[first90]:.2f}s（上升 {(first90 - rise_start) / fps:.2f}s），'
      f'满亮保持到 {t[last90]:.2f}s（{(last90 - first90) / fps:.2f}s），'
      + (f'消失 {(fall_end - last90) / fps:.2f}s' if fall_end else '片段内未消失'))
