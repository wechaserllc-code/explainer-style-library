"""量融化边缘有多软：在选定帧、每隔 16 列，沿竖直方向看“离新场景底色多远”从 10% 涨到 90% 用了几个像素（取中位数）。
视频先缩到 1280×720 再量，所以原片（720p）和我们（1440p）用同一把尺子；结果另给 ×2 的 1440p 值。
用法: python3 -I edge_soft.py <视频> <新场景底色hex> <秒> ..."""
import sys, cv2, numpy as np
src, bg_hex = sys.argv[1], sys.argv[2]; ts = [float(x) for x in sys.argv[3:]]
bg = np.array([int(bg_hex[i:i + 2], 16) for i in (5, 3, 1)], float)
cap = cv2.VideoCapture(src); fps = cap.get(cv2.CAP_PROP_FPS); want = {round(t * fps): t for t in ts}; k = 0; frames = {}
while want and k <= max(want):
    ok, fr = cap.read()
    if not ok: break
    if k in want: frames[want[k]] = cv2.resize(fr, (1280, 720), interpolation=cv2.INTER_AREA).astype(float)
    k += 1
for t, fr in frames.items():
    h, w = fr.shape[:2]; widths = []
    for x in range(20, w - 20, 16):
        d = np.linalg.norm(fr[:, x] - bg, axis=1)
        d = np.convolve(d, np.ones(3) / 3, mode="same")
        i = int(np.argmax(d > 40))          # 第一个明显不是底色的像素
        if i < 5 or i > h - 60: continue
        plateau = np.median(d[i + 25:i + 45])  # 边缘下方 25–45 px 的颜色差当“完全不透明”
        if plateau < 120: continue
        seg = d[max(0, i - 30):i + 45]
        lo = np.argmax(seg > 0.1 * plateau); hi = np.argmax(seg > 0.9 * plateau)
        if hi > lo: widths.append(hi - lo)
    if widths:
        print(f"{t:.3f}s  列数 {len(widths)}  10→90% 宽度 中位 {np.median(widths):.1f}px（四分位 {np.percentile(widths,25):.0f}–{np.percentile(widths,75):.0f}），换到 1440p ≈ {2*np.median(widths):.0f}px")
