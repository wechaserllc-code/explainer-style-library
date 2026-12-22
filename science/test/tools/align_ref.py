"""把参考片段里挑好的帧，按“我们的时间点”摆进一条对照视频（至少 16 秒，时间点更晚就加长），给 hyperframes snapshot --against 用。
--against 只会在同一时刻取参考帧，所以先把 C1/C2 的对应帧挪到我们的时间点上（前后各 0.2 秒定格，其余黑场）。
对照视频只放在临时目录，只用来并排对照，不进试样画面。
用法: python3 -I align_ref.py <clips目录> <输出.mp4> <我们的秒:片段:参考秒> ...
例: python3 -I align_ref.py ../ref/clips /tmp/x.mp4 0.6:clip4:9.0 13.4:clip2:12.0
（科普这一版：cv2 按毫秒跳转会落到附近的关键帧，改成从头顺序解码、按帧号取帧。）
"""
import glob
import os
import subprocess
import sys
import tempfile

import cv2
import numpy as np

clips_dir, out = sys.argv[1], sys.argv[2]
pairs = []
for a in sys.argv[3:]:
    t_o, clip, t_r = a.split(":")
    pairs.append((float(t_o), clip, float(t_r)))

frames = {}
for t_o, clip, t_r in pairs:
    path = glob.glob(os.path.join(clips_dir, clip + "_*.mp4"))[0]
    cap = cv2.VideoCapture(path)
    want = round(t_r * (cap.get(cv2.CAP_PROP_FPS) or 30))
    for _ in range(want + 1):
        ok, fr = cap.read()
    cap.release()
    frames[t_o] = cv2.resize(fr, (1280, 720))

fps = 30
dur = max(16.0, max(frames) + 1.0)   # 对照视频至少 16 秒；我们的时间点更晚时跟着加长
black = np.zeros((720, 1280, 3), np.uint8)
with tempfile.TemporaryDirectory() as td:
    raw = os.path.join(td, "raw.avi")
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"MJPG"), fps, (1280, 720))
    for i in range(int(dur * fps)):
        t = i / fps
        fr = black
        for t_o in frames:
            if abs(t - t_o) <= 0.2:
                fr = frames[t_o]
        vw.write(fr)
    vw.release()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", out], check=True)
print(out)
