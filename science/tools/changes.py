"""找「画面单元切换」：硬切和几帧到一秒的动画转场都算。
做法：30fps 抽帧、缩到 160x90，算 HSV 颜色直方图，比较 t 和 t-LAG 秒两帧的巴氏距离；
距离曲线的峰值超过阈值、且和上一个峰隔开 MIN_SEP 秒，就记一次切换。
同时输出相邻帧平均像素差（运动量），用来看转场持续多久。
用法: python3 -I changes.py <视频> <原片偏移秒> <输出前缀>
输出: <前缀>.csv（t, 运动量, 直方图距离）, 打印几个阈值下的切换时间（原片时间）
"""
import sys
import cv2
import numpy as np

vid, off, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
LAG, MIN_SEP = 0.5, 1.5
cap = cv2.VideoCapture(vid)
fps = cap.get(cv2.CAP_PROP_FPS) or 60
step = max(1, int(round(fps / 30)))
ts, frames, hists = [], [], []
i = 0
while True:
    ok = cap.grab()
    if not ok:
        break
    if i % step == 0:
        ok, fr = cap.retrieve()
        if not ok:
            break
        sm = cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(sm, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1, 2], None, [18, 4, 4], [0, 180, 0, 256, 0, 256])
        cv2.normalize(h, h)
        ts.append(i / fps)
        frames.append(sm.astype(np.int16))
        hists.append(h)
    i += 1
cap.release()
n = len(ts)
lag = int(round(LAG * 30))
mot = [0.0] + [float(np.abs(frames[k] - frames[k - 1]).mean()) for k in range(1, n)]
hd = [0.0] * n
for k in range(lag, n):
    hd[k] = float(cv2.compareHist(hists[k - lag], hists[k], cv2.HISTCMP_BHATTACHARYYA))
with open(out + ".csv", "w") as f:
    f.write("t,motion,histdist\n")
    for k in range(n):
        f.write(f"{ts[k] + off:.3f},{mot[k]:.2f},{hd[k]:.3f}\n")
for th in (0.3, 0.4, 0.5):
    peaks = []
    for k in range(1, n - 1):
        if hd[k] >= th and hd[k] >= hd[k - 1] and hd[k] >= hd[k + 1]:
            t = ts[k] + off
            if peaks and t - peaks[-1][0] < MIN_SEP:
                if hd[k] > peaks[-1][1]:
                    peaks[-1] = (t, hd[k])
                continue
            peaks.append((t, hd[k]))
    print(f"th={th}: {len(peaks)} ->", " ".join(f"{t:.1f}({v:.2f})" for t, v in peaks))
