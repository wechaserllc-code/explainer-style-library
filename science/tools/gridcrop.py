"""量像素用：从几张关键帧各裁一块，叠坐标网格（原片 1280x720 坐标），拼成 2 列。
用法: python3 -I gridcrop.py <输出.jpg> <网格步长px> <图,x,y,w,h,缩放> [...]
"""
import sys
import cv2
import numpy as np

out, g = sys.argv[1], int(sys.argv[2])
tiles = []
for spec in sys.argv[3:]:
    p, x, y, w, h, s = spec.split(",")
    x, y, w, h, s = int(x), int(y), int(w), int(h), float(s)
    im = cv2.imread(p)[y:y + h, x:x + w]
    im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_NEAREST if s >= 1 else cv2.INTER_AREA)
    for gx in range((x // g + 1) * g, x + w, g):
        X = int((gx - x) * s)
        cv2.line(im, (X, 0), (X, im.shape[0]), (0, 255, 0) if gx % 100 == 0 else (90, 160, 90), 1)
        if gx % 100 == 0:
            cv2.putText(im, str(gx), (X + 2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
    for gy in range((y // g + 1) * g, y + h, g):
        Y = int((gy - y) * s)
        cv2.line(im, (0, Y), (im.shape[1], Y), (0, 255, 0) if gy % 100 == 0 else (90, 160, 90), 1)
        if gy % 100 == 0:
            cv2.putText(im, str(gy), (2, Y - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
    tiles.append(im)
W = max(t.shape[1] for t in tiles)
H = max(t.shape[0] for t in tiles)
rows = (len(tiles) + 1) // 2
img = np.full((rows * (H + 4), 2 * (W + 4), 3), 255, np.uint8)
for i, t in enumerate(tiles):
    r, c = divmod(i, 2)
    img[r * (H + 4):r * (H + 4) + t.shape[0], c * (W + 4):c * (W + 4) + t.shape[1]] = t
cv2.imwrite(out, img, [cv2.IMWRITE_JPEG_QUALITY, 90])
print(out, img.shape[1], "x", img.shape[0])
