"""拼联系表：按固定步长抽帧，左上标原片时间；两帧之间如果 cuts.json 里有硬切，格子顶上画红条，有连续运动画黄条。
用法: python3 -I sheet.py <cuts.json> <阈值> <步长秒> <列数> <输出.jpg> <片段1.mp4> [片段2.mp4 ...]
片段文件名形如 <id>_<起>-<止>.mp4。
"""
import json, os, re, sys
import cv2
import numpy as np

cuts = json.load(open(sys.argv[1]))
th, step, cols, out = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
W, H = 320, 180
cells = []
for path in sys.argv[6:]:
    name = os.path.basename(path)[:-4]
    start = int(re.match(r".+_(\d+)-(\d+)$", name).group(1))
    ev = cuts[name]["events"][th]
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    want, i, prev_t = 0.0, 0, None
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        t = i / fps
        i += 1
        if t + 1e-6 < want:
            continue
        cell = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA)
        ot = start + t
        if prev_t is not None:
            hard = any(prev_t < e[0] <= ot and e[4] == "cut" for e in ev)
            move = any(prev_t < e[0] <= ot and e[4] == "move" for e in ev)
            if hard:
                cv2.rectangle(cell, (0, 0), (W - 1, 5), (0, 0, 255), -1)
            elif move:
                cv2.rectangle(cell, (0, 0), (W - 1, 5), (0, 220, 255), -1)
        lab = f"{int(ot)//60}:{ot%60:04.1f}"
        cv2.putText(cell, lab, (5, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
        cv2.putText(cell, lab, (5, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        cells.append(cell)
        prev_t = ot
        want += step
    cap.release()
    cells.append(np.full((H, W, 3), 40, np.uint8))  # 段与段之间空一格
cells = cells[:-1]
while len(cells) % cols:
    cells.append(np.full((H, W, 3), 40, np.uint8))
rows = [np.hstack(cells[r * cols:(r + 1) * cols]) for r in range(len(cells) // cols)]
cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 82])
print(out, len(cells), "cells")
