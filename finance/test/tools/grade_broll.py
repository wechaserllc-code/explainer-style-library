"""空镜照片离线调色：裁成 16:9、缩到 2560×1440、偏暖、降饱和、略压暗（说明书第 4 节“空镜偏暖、饱和度低”）。
用法: python3 -I grade_broll.py <原图> <输出.jpg> <裁切上沿比例 0-1> [<裁切左沿比例 0-1>]
"""
import sys

import numpy as np
from PIL import Image, ImageEnhance

src, out, top = sys.argv[1], sys.argv[2], float(sys.argv[3])
left = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
im = Image.open(src).convert("RGB")
w, h = im.size
if w / h > 16 / 9:
    cw, ch = int(h * 16 / 9), h
else:
    cw, ch = w, int(w * 9 / 16)
x0 = int((w - cw) * left)
y0 = int((h - ch) * top)
im = im.crop((x0, y0, x0 + cw, y0 + ch)).resize((2560, 1440), Image.LANCZOS)
im = ImageEnhance.Color(im).enhance(0.72)       # 降饱和
im = ImageEnhance.Brightness(im).enhance(0.86)  # 略压暗
a = np.asarray(im).astype(np.float32)
a[..., 0] *= 1.05   # 偏暖：红 +5%
a[..., 2] *= 0.90   # 蓝 -10%
Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(out, quality=90)
print(out, im.size)
