"""把 Seedream 在纯绿底上出的图抠成带透明通道的 PNG（说明书第 6 节路线 B）。
做法：
  1. 绿色程度 g = G - max(R, B)（0–255）。g ≥ hi 的是背景，g ≤ lo 的是物体，中间按线性给半透明。
  2. 去绿边（despill）：半透明和贴边的像素，把 G 压到 max(R, B)，免得边上一圈绿光。
  3. 透明通道先收 1 px（腐蚀）再 0.6 px 高斯羽化，边缘干净不发毛；去掉面积 < min_area 的小碎块（底上的噪点）。
  4. 裁到物体外框（留 pad 像素），同时输出外框在原图里的位置，方便 HTML 里按原构图摆放。
用法: python3 -I key_green.py <输入.png> <输出.png> [--lo 40] [--hi 110] [--pad 8] [--no-crop]
打印 JSON：外框（原图像素）、物体像素占比、边缘残留绿色像素数。
"""
import argparse
import json

import cv2
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("src")
ap.add_argument("dst")
ap.add_argument("--lo", type=float, default=40)
ap.add_argument("--hi", type=float, default=110)
ap.add_argument("--pad", type=int, default=8)
ap.add_argument("--min-area", type=int, default=400)
ap.add_argument("--no-crop", action="store_true")
a = ap.parse_args()

im = cv2.imread(a.src, cv2.IMREAD_COLOR).astype(np.float32)
b, g, r = im[..., 0], im[..., 1], im[..., 2]
green = g - np.maximum(r, b)
alpha = np.clip((a.hi - green) / (a.hi - a.lo), 0, 1)

# 去掉小碎块：只留面积够大的连通块
solid = (alpha > 0.5).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(solid, 8)
keep = np.zeros(n, bool)
keep[1:] = st[1:, cv2.CC_STAT_AREA] >= a.min_area
solid = keep[lab]
# 物体内部的洞（比如被判成背景的小块）补上：用闭运算
solid = cv2.morphologyEx(solid.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)).astype(bool)
alpha = np.where(solid, np.maximum(alpha, 0.0), 0.0)
alpha = np.where(cv2.dilate(solid.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0, alpha, 0)

# 收 1 px，再轻微羽化
alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8), iterations=1)
alpha = cv2.GaussianBlur(alpha, (0, 0), 0.6)
alpha[alpha < 0.02] = 0

# 去绿边：所有像素的 G 不超过 max(R,B) + 少量余量（物体本身没有绿色，提示词里要求过）
mx = np.maximum(r, b)
g2 = np.where(g > mx + 6, mx + 6, g)
out = np.dstack([b, g2, r, alpha * 255]).clip(0, 255).astype(np.uint8)

ys, xs = np.where(alpha > 0.02)
x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
H, W = alpha.shape
if not a.no_crop:
    x0, y0 = max(0, x0 - a.pad), max(0, y0 - a.pad)
    x1, y1 = min(W - 1, x1 + a.pad), min(H - 1, y1 + a.pad)
    out = out[y0:y1 + 1, x0:x1 + 1]
cv2.imwrite(a.dst, out)

# 检查：半透明边上还有没有偏绿的像素
edge = (alpha > 0.05) & (alpha < 0.95)
o = out if a.no_crop else np.zeros((H, W, 4), np.uint8)
if not a.no_crop:
    o[y0:y1 + 1, x0:x1 + 1] = out
gg = o[..., 1].astype(int) - np.maximum(o[..., 0], o[..., 2]).astype(int)
print(json.dumps({"src_size": [W, H], "bbox_xywh": [x0, y0, x1 - x0 + 1, y1 - y0 + 1], "obj_pct": round(100 * float((alpha > 0.5).mean()), 1),
                  "edge_px": int(edge.sum()), "edge_green_px": int((edge & (gg > 12)).sum())}, ensure_ascii=False))
