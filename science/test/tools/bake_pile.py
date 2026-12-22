"""离线烤一堆小蚂蚁（S2 跷跷板左边那一堆），输出带透明通道的 PNG。
每只小蚂蚁三段（腹、胸、头），每段三色平涂（亮面、中间色、暗面，光从左上来），不描边；
整堆摆成一个半圆丘，后排先画、前排后画；底下一个不模糊的深色椭圆影子。2 倍超采样再缩小，边缘干净。
用法: python3 -I bake_pile.py <输出.png> [显示宽=600] [显示高=300] [只数=95]
"""
import math
import random
import sys

from PIL import Image, ImageDraw

out = sys.argv[1]
W = int(sys.argv[2]) if len(sys.argv) > 2 else 600
H = int(sys.argv[3]) if len(sys.argv) > 3 else 300
N = int(sys.argv[4]) if len(sys.argv) > 4 else 95
S = 3  # 超采样倍数
rnd = random.Random(20261217)

LIGHT, MID, DARK = (199, 90, 63), (166, 64, 46), (122, 43, 34)
LEG = (94, 31, 26)
SHADOW = (232, 222, 140, 255)  # 米黄底上的深一号（#e8de8c）

im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
# 影子：堆底下的深色椭圆
d.ellipse([W * S * 0.02, H * S * 0.86, W * S * 0.98, H * S * 1.0], fill=SHADOW)


def blob(cx, cy, rx, ry, rot, k):
    """一段身体：暗色整块 → 中间色往左上偏 → 亮色更往左上偏、更小（三色平涂）。"""
    def ell(dx, dy, sx, sy, col):
        # 旋转后的椭圆用多边形画；偏移量 dx, dy 是画面坐标（光永远从画面左上来）
        pts = []
        for i in range(40):
            a = 2 * math.pi * i / 40
            x, y = sx * math.cos(a), sy * math.sin(a)
            xr = x * math.cos(rot) - y * math.sin(rot)
            yr = x * math.sin(rot) + y * math.cos(rot)
            pts.append((cx + xr + dx, cy + yr + dy))
        d.polygon(pts, fill=col)
    ell(0, 0, rx, ry, DARK)
    m = min(rx, ry)
    ell(-0.16 * m, -0.2 * m, rx * 0.84, ry * 0.8, MID)
    ell(-0.42 * m, -0.5 * m, rx * 0.42, ry * 0.36, LIGHT)


def ant(cx, cy, size, rot):
    u = size * S
    # 腿：三条圆头短线
    for t in (-0.12, 0.04, 0.2):
        x0 = cx + u * t * math.cos(rot)
        y0 = cy + u * t * math.sin(rot)
        for side in (-1, 1):
            x1 = x0 + side * u * 0.36 * math.sin(rot) + u * (t * 0.6) * math.cos(rot)
            y1 = y0 - side * u * 0.36 * math.cos(rot) + u * (t * 0.6) * math.sin(rot)
            d.line([(x0, y0), (x1, y1)], fill=LEG, width=max(2, int(u * 0.05)))
    # 触角
    hx, hy = cx + u * 0.5 * math.cos(rot), cy + u * 0.5 * math.sin(rot)
    for side in (-1, 1):
        a = rot + side * 0.6
        d.line([(hx, hy), (hx + u * 0.3 * math.cos(a), hy + u * 0.3 * math.sin(a))], fill=LEG, width=max(2, int(u * 0.045)))
    segs = [(-0.36, 0.25, 0.19), (0.04, 0.12, 0.1), (0.34, 0.15, 0.14)]  # 腹、胸、头：沿身体轴的位置、长半轴、短半轴
    for pos, rx, ry in segs:
        bx = cx + u * pos * math.cos(rot)
        by = cy + u * pos * math.sin(rot)
        blob(bx, by, u * rx, u * ry, rot, 1)


# 在半圆丘里撒点：越靠后（越高）越先画
pts = []
tries = 0
while len(pts) < N and tries < 20000:
    tries += 1
    x = rnd.uniform(0.06, 0.94)
    y = rnd.uniform(0.08, 0.92)
    # 丘形：x 处的高度上限
    top = 0.92 - 0.84 * math.sqrt(max(0.0, 1 - ((x - 0.5) / 0.46) ** 2))
    if y < top:
        continue
    if any((x - a) ** 2 * 4 + (y - b) ** 2 < 0.0016 for a, b, _ in pts):
        continue
    pts.append((x, y, rnd.uniform(-math.pi, math.pi)))
pts.sort(key=lambda p: p[1])
for x, y, r in pts:
    size = 40 + 12 * y  # 前排略大
    ant(x * W * S, y * H * S * 0.9, size, r)

im = im.resize((W * 2, H * 2), Image.LANCZOS)  # 存 2 倍图，页面里按 W×H 显示
im.save(out)
print(out, len(pts), "只")
