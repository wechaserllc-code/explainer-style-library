"""从视频里按固定步长抽帧，拼成带时间码的联系表（只供对照，不进成片）。
用法: python3 -I strip.py <视频> <输出.jpg> <起秒> <止秒> <步长秒> [每行几张=8] [每张宽=320]
"""
import sys

import cv2
import numpy as np

src, out = sys.argv[1], sys.argv[2]
t0, t1, step = float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5])
cols = int(sys.argv[6]) if len(sys.argv) > 6 else 8
tw = int(sys.argv[7]) if len(sys.argv) > 7 else 320

cap = cv2.VideoCapture(src)
fps = cap.get(cv2.CAP_PROP_FPS) or 30
want = []
t = t0
while t <= t1 + 1e-6:
    want.append(round(t, 4))
    t = round(t + step, 4)
frames, k = {}, 0
idx = {w_: int(round(w_ * fps)) for w_ in want}  # brand3d 版：按帧号取最近的帧（25 fps 时半秒落在两帧之间，原写法会漏）
last = max(idx.values())
while k <= last:  # 从头顺序解码（cv2 按毫秒跳转不准）
    ok, fr = cap.read()
    if not ok:
        break
    for w_, n in idx.items():
        if n == k:
            frames[w_] = fr
    k += 1
tiles = []
for t in want:
    if t not in frames:
        break
    fr = frames[t]
    h, w = fr.shape[:2]
    th = int(round(tw * h / w))
    fr = cv2.resize(fr, (tw, th), interpolation=cv2.INTER_AREA)
    cv2.rectangle(fr, (0, 0), (78, 22), (0, 0, 0), -1)
    cv2.putText(fr, f"{t:.2f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    tiles.append(fr)
cap.release()
th = tiles[0].shape[0]
while len(tiles) % cols:
    tiles.append(np.zeros((th, tw, 3), np.uint8))
rows = [np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]
cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
print(out, len(tiles))
