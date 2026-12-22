"""抽关键帧（长边 1280 的 JPG）。
用法: python3 -I keyframes.py <out_dir> <seg.mp4> <片段内秒> <名字> [<seg.mp4> <秒> <名字> ...]
"""
import os
import sys

import cv2

out = sys.argv[1]
args = sys.argv[2:]
for mp4, sec, name in zip(args[0::3], args[1::3], args[2::3]):
    cap = cv2.VideoCapture(mp4)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(float(sec) * fps))
    ok, fr = cap.read()
    cap.release()
    if not ok:
        print('FAIL', name)
        continue
    h, w = fr.shape[:2]
    s = 1280 / max(h, w)
    if s != 1:
        fr = cv2.resize(fr, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(out, name + '.jpg'), fr, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(name, fr.shape[1], 'x', fr.shape[0])
