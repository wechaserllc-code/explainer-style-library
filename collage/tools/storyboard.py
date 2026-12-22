"""取 YouTube 故事板（sb0，320x180 小图网格），拆成单帧，按时间均匀挑 N 帧拼成一行。
用法: python3 -I storyboard.py <yt-dlp json> <输出目录> <挑几帧>
输出: <输出目录>/<id>_strip.jpg（一行 N 帧，每帧 240x135，左上角标时间）
"""
import json, os, sys, urllib.request
import cv2
import numpy as np

src, outdir, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
meta = json.load(open(src))
vid = meta["id"]
fmt = next(f for f in meta["formats"] if f.get("format_id") == "sb0")
cols, rows = fmt["columns"], fmt["rows"]
w, h = fmt["width"], fmt["height"]
frames = []  # (时间秒, 图)
t = 0.0
for frag in fmt["fragments"]:
    data = urllib.request.urlopen(frag["url"], timeout=30).read()
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    k = cols * rows
    step = frag["duration"] / k
    for i in range(k):
        r, c = divmod(i, cols)
        tile = img[r * h:(r + 1) * h, c * w:(c + 1) * w]
        if tile.size == 0 or tile.shape[0] < h:
            continue
        frames.append((t + i * step, tile))
    t += frag["duration"]
dur = meta["duration"]
frames = [f for f in frames if f[0] < dur - 1 and f[1].mean() > 3]
idx = np.linspace(0, len(frames) - 1, n).round().astype(int)
cells = []
for i in idx:
    ts, tile = frames[i]
    cell = cv2.resize(tile, (240, 135))
    cv2.putText(cell, f"{int(ts)//60}:{int(ts)%60:02d}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3)
    cv2.putText(cell, f"{int(ts)//60}:{int(ts)%60:02d}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    cells.append(cell)
os.makedirs(outdir, exist_ok=True)
cv2.imwrite(os.path.join(outdir, f"{vid}_strip.jpg"), np.hstack(cells), [cv2.IMWRITE_JPEG_QUALITY, 88])
print(vid, "frames", len(frames), "grid", cols, rows, w, h)
