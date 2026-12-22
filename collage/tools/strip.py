"""逐帧细看转场和元素进场：每行 8 帧，每行一个时刻。
用法: python3 -I strip.py <输出.jpg> <片段.mp4>:<原片起点秒>:<步长秒> [...]
"""
import os, re, sys
import cv2
import numpy as np

W, H, N = 240, 135, 8
rows = []
for spec in sys.argv[2:]:
    path, t0, step = spec.rsplit(":", 2)
    t0, step = float(t0), float(step)
    start = int(re.match(r".+_(\d+)-(\d+)$", os.path.basename(path)[:-4]).group(1))
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    cells = []
    for k in range(N):
        t = t0 + k * step
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(round((t - start) * fps)))
        ok, fr = cap.read()
        cell = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA) if ok else np.zeros((H, W, 3), np.uint8)
        lab = f"{int(t)//60}:{t%60:05.2f}"
        cv2.putText(cell, lab, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3)
        cv2.putText(cell, lab, (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
        cells.append(cell)
    cap.release()
    rows.append(np.hstack(cells))
cv2.imwrite(sys.argv[1], np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
print(sys.argv[1], len(rows), "rows")
