"""按帧号顺序解码取帧，裁出区域，竖着拼成一张图（只供对照）。
用法: python3 -I grab.py <视频> <输出.jpg> <宽> "<秒>:<x0>,<y0>,<x1>,<y1>" ...（区域是 0–1 比例）
"""
import sys
import cv2
import numpy as np

src, out, W = sys.argv[1], sys.argv[2], int(sys.argv[3])
items = []
for a in sys.argv[4:]:
    t, r = a.split(":")
    items.append((float(t), [float(v) for v in r.split(",")]))
cap = cv2.VideoCapture(src)
fps = cap.get(cv2.CAP_PROP_FPS) or 25
want = {int(round(t * fps)): i for i, (t, _) in enumerate(items)}
got, k = {}, 0
while len(got) < len(want):
    ok, fr = cap.read()
    if not ok:
        break
    if k in want:
        got[want[k]] = fr
    k += 1
tiles = []
for i, (t, (x0, y0, x1, y1)) in enumerate(items):
    fr = got[i]
    h, w = fr.shape[:2]
    c = fr[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    c = cv2.resize(c, (W, int(round(W * c.shape[0] / c.shape[1]))), interpolation=cv2.INTER_AREA if c.shape[1] > W else cv2.INTER_CUBIC)
    cv2.rectangle(c, (0, 0), (110, 24), (0, 0, 0), -1)
    cv2.putText(c, f"{t:.2f}s", (4, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    tiles.append(c)
cv2.imwrite(out, np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(out, len(tiles))
