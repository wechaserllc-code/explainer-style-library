"""联系表：每 N 秒一帧，宽 256 保持原比例，10 列，左上角印原片时间（分:秒）。
用法: python3 -I sheet.py <out.jpg> <每几秒一帧> <片段.mp4> <原片起点秒> [<片段.mp4> <原片起点秒> ...]
"""
import sys

import cv2
import numpy as np

out, every = sys.argv[1], float(sys.argv[2])
pairs = list(zip(sys.argv[3::2], map(float, sys.argv[4::2])))
tiles = []
for path, off in pairs:
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    t = 0.0
    while t * fps < n - 1:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, fr = cap.read()
        if not ok:
            break
        h = int(round(fr.shape[0] * 256 / fr.shape[1]))
        fr = cv2.resize(fr, (256, h), interpolation=cv2.INTER_AREA)
        s = off + t
        cv2.rectangle(fr, (0, 0), (58, 16), (0, 0, 0), -1)
        cv2.putText(fr, f'{int(s // 60)}:{s % 60:04.1f}', (2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1, cv2.LINE_AA)
        tiles.append(fr)
        t += every
    cap.release()
h = max(x.shape[0] for x in tiles)
tiles = [cv2.copyMakeBorder(x, 0, h - x.shape[0] + 4, 0, 4, cv2.BORDER_CONSTANT, value=(32, 32, 32)) for x in tiles]
while len(tiles) % 10:
    tiles.append(np.full_like(tiles[0], 32))
grid = np.vstack([np.hstack(tiles[i:i + 10]) for i in range(0, len(tiles), 10)])
cv2.imwrite(out, grid, [cv2.IMWRITE_JPEG_QUALITY, 82])
print(out, grid.shape[1], 'x', grid.shape[0], len(tiles), 'tiles')
