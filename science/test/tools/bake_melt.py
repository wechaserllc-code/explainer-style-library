"""融化转场离线烤（说明书第 8 节组件 11）：把旧场景最后一帧做成带透明的逐帧 WebP，HyperFrames 里按帧号一张张亮。
- 上沿：和原来 clipPath 一样的 3 个关键波形（波峰 −3%→26%→102%H，波谷 2%→78%→160%H，相位 0.4→0.9→1.5），
  按 GSAP 的线性插值逐帧算（两段各占一半时长，ease none），所以上沿形状、时长、节奏都不变。
- 旧画面：每一列跟着上沿往下走；上沿下面那段（天空）被拉长，内容比上沿多沉 C_MAX·p^1.5，像颜料往下淌；
  再加逐列的“滴落”位移（相邻列沉得不一样多，横边变成竖条纹）、竖向拖影和一点横向晃动。
- 底部：往下流的内容不直接出画，在底边一段 HC_MAX·p 高的区域里越挤越扁（像流下来的颜料堆在底下），等上沿扫到底才没。
- 边缘：硬遮罩做高斯模糊（SIGMA），上沿以上露出来的半透明部分取画面最上一行的颜色（糊开的颜料）。
用法: python3 -I bake_melt.py <旧场景最后一帧.png> <输出目录> [起秒=4.55] [时长=0.9] [fps=30]
输出: 目录里 m137.webp … 和 melt.json（每帧的帧号、全片秒、裁掉的上边 top）；build.py 读 melt.json 生成 <img>。
"""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
T0 = float(sys.argv[3]) if len(sys.argv) > 3 else 4.55
DUR = float(sys.argv[4]) if len(sys.argv) > 4 else 0.9
FPS = int(sys.argv[5]) if len(sys.argv) > 5 else 30
W, H = 2560, 1440

SIGMA = 22.0      # 柔边：高斯 σ（px）。原片 B 6.95–7.5 秒竖向 10→90% 中位 32 px（720p）≈ 64 px（1440p）
C_MAX = 0.24 * H  # 内容比上沿多沉多少（p=1 时）：原片 7.17 / 7.30 秒国旗比上沿多沉约 6% / 12%H
DRIP = 70.0       # 逐列滴落位移最大值（p=1 时，px）
SMEAR = 36.0      # 竖向拖影长度（p=1 时，px）
WOB = 12.0        # 横向晃动幅度（p=1 时，px）
HC_MAX = 640.0    # 底部堆积区高度（p=1 时，px）：往下流的内容不出画，在底边挤扁堆起来（原片 7.30 秒城市从 46–100%H 挤到 86–100%H）

KEYS = [(-0.03, 0.02, 0.4), (0.26, 0.78, 0.9), (1.02, 1.60, 1.5)]   # (波峰, 波谷, 相位)，占画面高的比例
XS = np.arange(-60, W + 61, 20, dtype=np.float64)


def wave(P, V, ph):
    mean, amp = (P + V) / 2 * H, (V - P) / 2 * H
    u = 2 * np.pi * 2 * XS / W + ph
    return mean - amp * (0.75 * np.cos(u) + 0.25 * np.cos(2 * u + 1.0))


KY = [wave(*k) for k in KEYS]


def edge(p):
    a, b, s = (KY[0], KY[1], p / 0.5) if p <= 0.5 else (KY[1], KY[2], (p - 0.5) / 0.5)
    return np.interp(np.arange(W), XS, a + (b - a) * min(max(s, 0.0), 1.0)).astype(np.float32)


img = cv2.imread(src, cv2.IMREAD_COLOR)
assert img.shape[:2] == (H, W), img.shape
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(7)
drip = cv2.GaussianBlur(rng.random((1, W)).astype(np.float32), (0, 0), sigmaX=5)
drip = ((drip - drip.min()) / (drip.max() - drip.min()))[0][None, :]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
wob = np.sin(2 * np.pi * yy / 420.0 + 2 * np.pi * xx / 1300.0).astype(np.float32)

frames = []
k0, k1 = int(np.floor(T0 * FPS)) + 1, int(np.ceil((T0 + DUR) * FPS)) - 1   # 4.55–5.45 秒之间的帧：137–163
for k in range(k0, k1 + 1):
    t = k / FPS
    p = (t - T0) / DUR
    e = edge(p)[None, :]
    u = yy - e                                     # 离上沿往下多远（输出画面）
    A = np.maximum(H - e, 1.0)                     # 上沿到底边还剩多高
    hc = np.minimum(max(HC_MAX * p, 1.0), A)       # 底部堆积区：这段里越靠底挤得越扁，反推“没挤之前”的距离 ulin
    a0 = A - hc
    ulin = np.where(u <= a0, u, a0 - hc * np.log(np.maximum(1 - (u - a0) / hc, 1e-4)))
    up = np.maximum(ulin, 0)
    c = C_MAX * p ** 1.5
    lam = max(c, 1.0) * 1.6
    ysrc = ulin - c * (1 - np.exp(-up / lam)) - DRIP * p * p * drip * np.clip(up / 300.0, 0, 1)
    xsrc = xx + WOB * p * wob
    s = SMEAR * p
    acc = np.zeros((H, W, 3), np.float32)
    for j in range(5):
        acc += cv2.remap(img, xsrc, (ysrc + (j - 2) * s / 4).astype(np.float32), cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    rgb = np.clip(acc / 5 + 0.5, 0, 255).astype(np.uint8)
    alpha = cv2.GaussianBlur(np.clip(u + 0.5, 0, 1), (0, 0), SIGMA)
    top = max(0, int(e.min() - 3 * SIGMA)) // 2 * 2
    rgba = np.dstack([rgb[top:, :, ::-1], np.clip(alpha[top:] * 255 + 0.5, 0, 255).astype(np.uint8)])
    name = f"m{k}.webp"
    Image.fromarray(rgba, "RGBA").save(os.path.join(out, name), "WEBP", quality=90, method=4)
    frames.append({"k": k, "t": round(t, 4), "top": top, "h": H - top, "file": name})
    print(name, f"p={p:.3f}", "top", top, os.path.getsize(os.path.join(out, name)) // 1024, "KB")
json.dump({"t0": T0, "dur": DUR, "fps": FPS, "sigma": SIGMA, "frames": frames}, open(os.path.join(out, "melt.json"), "w"), indent=1)
