"""联系表：几段视频按步长抽帧拼成一张网格，每格标「原片时间码」。
用法: python3 -I sheet.py <输出.jpg> <列数> <格宽px> <段1> [段2 ...]
段 = 视频路径,片段内起秒,时长秒,步长秒,原片偏移秒  （标出来的时间 = 偏移 + 片段内时间）
"""
import sys
import cv2
import numpy as np

out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
tiles = []
for spec in sys.argv[4:]:
    v, s, d, st, off = spec.split(",")
    s, d, st, off = float(s), float(d), float(st), float(off)
    cap = cv2.VideoCapture(v)
    t = s
    while t < s + d - 1e-6:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, fr = cap.read()
        if ok:
            h = int(fr.shape[0] * w / fr.shape[1])
            fr = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA)
            T = off + t
            lab = f"{int(T // 60)}:{T % 60:04.1f}"
            cv2.rectangle(fr, (0, 0), (8 + 9 * len(lab), 18), (0, 0, 0), -1)
            cv2.putText(fr, lab, (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
            tiles.append(fr)
        t += st
    cap.release()
h = tiles[0].shape[0]
rows = (len(tiles) + cols - 1) // cols
pad = 3
img = np.full((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), 255, np.uint8)
for i, tl in enumerate(tiles):
    r, c = divmod(i, cols)
    y, x = pad + r * (h + pad), pad + c * (w + pad)
    img[y:y + h, x:x + w] = tl
cv2.imwrite(out, img, [cv2.IMWRITE_JPEG_QUALITY, 85])
print(out, img.shape[1], "x", img.shape[0], len(tiles), "tiles")
