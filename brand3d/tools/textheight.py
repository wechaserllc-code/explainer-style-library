"""在关键帧的框内量文字像素高度：亮于阈值(或暗于阈值)的像素所在行的连续范围。
用法: python3 -I textheight.py <img> <x0> <y0> <x1> <y1> <bright|dark> <阈值> <标签>
输出: 文字行顶/底、高度 px、占画面高 %、左缘 x 占画面宽 %、中心 y 占画面高 %
"""
import sys

import cv2
import numpy as np

p, x0, y0, x1, y1, mode, thr, label = sys.argv[1:9]
x0, y0, x1, y1, thr = map(int, (x0, y0, x1, y1, thr))
im = cv2.imread(p)
H, W = im.shape[:2]
g = cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
mask = g > thr if mode == 'bright' else g < thr
rows = np.where(mask.sum(1) >= 2)[0]
cols = np.where(mask.sum(0) >= 1)[0]
if rows.size == 0:
    print(label, 'no text'); sys.exit()
top, bot = rows.min() + y0, rows.max() + y0
print(f'{label}: h={bot - top + 1}px ({(bot - top + 1) / H * 100:.1f}% of H={H}), left x={(cols.min() + x0) / W * 100:.1f}%W, '
      f'right x={(cols.max() + x0) / W * 100:.1f}%W, center y={((top + bot) / 2) / H * 100:.1f}%H')
