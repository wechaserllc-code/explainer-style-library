"""离线做质感底图（硬规矩：纸纹、颗粒、烟雾这类质感不在浏览器里实时画）。
stage.png   深色舞台：#0D0C10 底 + #292228 暗纹烟雾 + 细颗粒 + 暗角，给图表段、大数字卡、片名卡用。
set.png     主持人占位的棚景：暖色暗房间 + 右上暖灯光晕 + 左侧冷色补光 + 颗粒。
固定随机种子，每次生成一样。用法: python3 -I make_textures.py <输出目录>
"""
import sys

import numpy as np
from PIL import Image, ImageFilter

W, H = 2560, 1440
out = sys.argv[1]
rng = np.random.default_rng(7)


def hex2rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32)


def smoke(scale, seed):
    """低频噪声：小图随机后放大再模糊，得到烟雾状的大块明暗。"""
    r = np.random.default_rng(seed)
    small = Image.fromarray((r.random((H // scale, W // scale)) * 255).astype(np.uint8))
    big = small.resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(scale * 0.8))
    a = np.asarray(big).astype(np.float32) / 255
    return (a - a.min()) / (a.max() - a.min() + 1e-6)


yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
vign = 1 - 0.55 * (((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
vign = np.clip(vign, 0.35, 1)[..., None]

# 1) 深色舞台
base, dark = hex2rgb("#0D0C10"), hex2rgb("#292228")
m = smoke(48, 1) * 0.7 + smoke(16, 2) * 0.3
m = np.clip((m - 0.35) / 0.5, 0, 1) ** 1.6
img = base + (dark - base) * m[..., None] * 1.15
img = img * vign + rng.normal(0, 2.2, (H, W, 1))
Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(f"{out}/stage.png", optimize=True)

# 2) 主持人占位棚景（暖色暗房间）
room = hex2rgb("#8C7B70") * (0.85 + 0.3 * smoke(64, 3)[..., None])
lamp = np.exp(-(((xx - W * 0.86) / (W * 0.16)) ** 2 + ((yy - H * 0.26) / (H * 0.26)) ** 2))[..., None]
fill = np.exp(-(((xx - W * 0.10) / (W * 0.20)) ** 2 + ((yy - H * 0.45) / (H * 0.45)) ** 2))[..., None]
room = room + lamp * (hex2rgb("#E2BD86") - room) * 0.7 + fill * (hex2rgb("#3E4670") - room) * 0.35
vign2 = np.clip(1 - 0.28 * (((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2), 0.6, 1)[..., None]
room = room * vign2 + rng.normal(0, 2.0, (H, W, 1))
Image.fromarray(np.clip(room, 0, 255).astype(np.uint8)).save(f"{out}/set.png", optimize=True)
print("ok")
