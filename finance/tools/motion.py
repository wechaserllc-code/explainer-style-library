"""元素进出场计时：在画面的一个区域里逐帧算和上一帧的平均差，连续变化的帧段 = 一次动画，给出起止和时长。
用法: python3 -I motion.py <clip> <片段起点秒(原片)> <x0> <y0> <x1> <y1> <起秒(片段内)> <止秒(片段内)> [阈值=2.0]
输出每段连续变化: 原片起止时间、时长、峰值差、差值曲线（看缓动：前快后慢=ease-out）。
"""
import sys

import cv2
import numpy as np


def main():
    clip = sys.argv[1]
    off = float(sys.argv[2])
    x0, y0, x1, y1 = (int(v) for v in sys.argv[3:7])
    a, b = float(sys.argv[7]), float(sys.argv[8])
    th = float(sys.argv[9]) if len(sys.argv) > 9 else 2.0
    cap = cv2.VideoCapture(clip)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.set(cv2.CAP_PROP_POS_MSEC, a * 1000)
    prev, diffs, t = None, [], a
    while t <= b:
        ok, fr = cap.read()
        if not ok:
            break
        roi = cv2.cvtColor(fr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev is not None:
            diffs.append((t, float(np.abs(roi - prev).mean())))
        prev = roi
        t += 1 / fps
    segs, cur = [], []
    for t, d in diffs:
        if d >= th:
            cur.append((t, d))
        elif cur:
            segs.append(cur)
            cur = []
    if cur:
        segs.append(cur)
    for s in segs:
        ds = [d for _, d in s]
        pk = int(np.argmax(ds))
        print(f"{s[0][0] + off:8.2f} -> {s[-1][0] + off:8.2f}  dur {s[-1][0] - s[0][0] + 1 / fps:5.2f}s  frames {len(s):3d}  peak {max(ds):5.1f} at frame {pk + 1}  curve {' '.join(f'{d:.0f}' for d in ds[:24])}")


if __name__ == "__main__":
    main()
