"""转场连续帧对照：上一行我们、下一行原片，各取相对转场开头同样时刻的几帧，拼成一张（只放 compare/ 里做对照，不进成片）。
两边都从头顺序解码、按帧号取帧（cv2 按毫秒跳转会落到附近的关键帧）。
用法: python3 -I seq_pairs.py <我们的.mp4> <clips目录> <片段名> <输出.jpg> <标题> <我们的秒,…> <原片的秒,…>
"""
import glob
import os
import sys

import cv2
from PIL import Image, ImageDraw, ImageFont

ours, clips_dir, clip, out, title = sys.argv[1:6]
t_ours = [float(x) for x in sys.argv[6].split(",")]
t_ref = [float(x) for x in sys.argv[7].split(",")]
assert len(t_ours) == len(t_ref)


def grab(path, times):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    want = {round(t * fps): t for t in times}
    got, k = {}, 0
    while len(got) < len(want):
        ok, fr = cap.read()
        if not ok:
            break
        if k in want:
            got[want[k]] = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)).resize((640, 360), Image.LANCZOS)
        k += 1
    cap.release()
    return got


font = ImageFont.truetype(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../assets/fonts/YuantiSC-Bold.ttf"), 22)
a = grab(ours, t_ours)
b = grab(glob.glob(os.path.join(clips_dir, clip + "_*.mp4"))[0], t_ref)
n = len(t_ours)
im = Image.new("RGB", (n * 644 + 4, 40 + 2 * 394), (24, 24, 24))
d = ImageDraw.Draw(im)
d.text((10, 8), title, fill=(255, 255, 255), font=font)
for i, (to, tr) in enumerate(zip(t_ours, t_ref)):
    x = 4 + i * 644
    im.paste(a[to], (x, 74))
    im.paste(b[tr], (x, 74 + 394))
    d.text((x + 6, 44), f"我们 {to:.3f}s", fill=(255, 255, 255), font=font)
    d.text((x + 6, 44 + 394), f"原片 {clip} {tr:.3f}s", fill=(255, 255, 255), font=font)
im.save(out, quality=88)
print(out, n)
