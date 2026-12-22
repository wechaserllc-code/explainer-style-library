"""抽关键帧（原片 1280x720 原样存 JPG），再拼一张带 10% 网格的总览图（只给自己量位置用）。
用法: python3 -I keyframes.py <输出目录> <总览.jpg> <片段.mp4>:<原片秒>:<短名> [...]
"""
import os, re, sys
import cv2
import numpy as np

outdir, overview = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
cells = []
for k, spec in enumerate(sys.argv[3:], 1):
    path, t, short = spec.rsplit(":", 2)
    t = float(t)
    start = int(re.match(r".+_(\d+)-(\d+)$", os.path.basename(path)[:-4]).group(1))
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(round((t - start) * fps)))
    ok, fr = cap.read()
    cap.release()
    vid = os.path.basename(path).split("_")[0][:4]
    fn = f"kf{k:02d}_{vid}_{int(t)//60}m{t%60:04.1f}s_{short}.jpg"
    cv2.imwrite(os.path.join(outdir, fn), fr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    c = cv2.resize(fr, (640, 360), interpolation=cv2.INTER_AREA)
    for i in range(1, 10):
        cv2.line(c, (64 * i, 0), (64 * i, 359), (0, 200, 0), 1)
        cv2.line(c, (0, 36 * i), (639, 36 * i), (0, 200, 0), 1)
        cv2.putText(c, str(i), (64 * i + 2, 10), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 150, 0), 1)
        cv2.putText(c, str(i), (2, 36 * i - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 150, 0), 1)
    cv2.putText(c, f"kf{k:02d}", (560, 350), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
    cells.append(c)
    print(fn)
cols = 3
while len(cells) % cols:
    cells.append(np.zeros((360, 640, 3), np.uint8))
cv2.imwrite(overview, np.vstack([np.hstack(cells[r * cols:(r + 1) * cols]) for r in range(len(cells) // cols)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
