"""从渲染好的成片和参考片段里各取一帧，拼成“左我们、右原片”的并排图（和 snapshot --against 同样的配对，但取的是真渲染出来的帧）。
原片 2:1 等宽缩放、上下补黑边，不拉伸。
两边都从头顺序解码、按帧号取帧。并排图只放在 compare/ 里做对照，不进成片。
用法: python3 -I pairs.py <我们的.mp4> <clips目录> <输出目录> <我们的秒:片段:参考秒> ...
"""
import glob
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ours, clips_dir, out_dir = sys.argv[1:4]
pairs = [(float(a.split(":")[0]), a.split(":")[1], float(a.split(":")[2])) for a in sys.argv[4:]]
os.makedirs(out_dir, exist_ok=True)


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
            got[want[k]] = cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)
        k += 1
    cap.release()
    return got


font = ImageFont.truetype("/System/Library/AssetsV2/com_apple_MobileAsset_Font7/3419f2a427639ad8c8e139149a287865a90fa17e.asset/AssetData/PingFang.ttc", 22, index=7)
mine = grab(ours, [p[0] for p in pairs])
tiles = []
for i, (t, clip, tr) in enumerate(pairs):
    path = glob.glob(os.path.join(clips_dir, clip + "_*.mp4"))[0]
    ref = grab(path, [tr])[tr]
    a = Image.fromarray(mine[t]).resize((960, 540), Image.LANCZOS)
    # 原片 2:1、我们 16:9：两边都等宽 960 缩放、不裁不拉伸，原片上下补黑边居中（对齐方式写进对照表）
    bh = int(round(960 * ref.shape[0] / ref.shape[1]))
    b = Image.fromarray(ref).resize((960, bh), Image.LANCZOS)
    im = Image.new("RGB", (1932, 578), (24, 24, 24))
    im.paste(a, (0, 38))
    im.paste(Image.new("RGB", (960, 540), (0, 0, 0)), (972, 38))
    im.paste(b, (972, 38 + (540 - bh) // 2))
    d = ImageDraw.Draw(im)
    d.text((10, 6), f"我们 {t:g}s", fill=(255, 255, 255), font=font)
    d.text((982, 6), f"原片 {clip} {tr:g}s", fill=(255, 255, 255), font=font)
    p = os.path.join(out_dir, f"pair-{i:02d}-at-{t:g}s.jpg")
    im.save(p, quality=88)
    tiles.append(im.resize((966, 289)))
sheet = Image.new("RGB", (1932, 289 * ((len(tiles) + 1) // 2)), (24, 24, 24))
for i, im in enumerate(tiles):
    sheet.paste(im, ((i % 2) * 966, (i // 2) * 289))
sheet.save(os.path.join(out_dir, "pairs-sheet.jpg"), quality=85)
print(out_dir, len(pairs))
