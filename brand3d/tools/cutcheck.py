"""抽查切点：高于阈值的切点和介于两阈值之间的候选，各取若干，拼成"切前|切后"对照图。
用法: python3 -I cutcheck.py <style_dir> <out.jpg> <thr_hi> <thr_lo> <每类取几个>
"""
import glob
import json
import os
import sys

import cv2
import numpy as np


def grab(cap, fps, t):
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(round(t * fps))))
    ok, fr = cap.read()
    return cv2.resize(fr, (320, 180)) if ok else np.zeros((180, 320, 3), np.uint8)


def main():
    d, out, hi, lo, k = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
    hits, cands = [], []
    for p in sorted(glob.glob(os.path.join(d, 'dl', '*.seg.json'))):
        s = json.load(open(p))
        mp4 = p.replace('.seg.json', '.mp4')
        for t, sc in s['scene_scores']:
            if t < 0.5:
                continue
            (hits if sc >= hi else cands if sc >= lo else []).append((mp4, t, sc))
    pick = lambda xs: [xs[int(i)] for i in np.linspace(0, len(xs) - 1, min(k, len(xs)))] if xs else []
    rows = []
    for tag, xs in (('CUT', pick(hits)), ('MID', pick(cands))):
        for mp4, t, sc in xs:
            cap = cv2.VideoCapture(mp4)
            fps = cap.get(cv2.CAP_PROP_FPS) or 25
            a, b = grab(cap, fps, t - 3 / fps), grab(cap, fps, t + 1 / fps)
            cap.release()
            pair = np.hstack([a, np.full((180, 6, 3), 255, np.uint8), b])
            label = f'{tag} {os.path.basename(mp4)[:18]} t={t:.2f} s={sc:.2f}'
            cv2.putText(pair, label, (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1, cv2.LINE_AA)
            rows.append(pair)
    if len(rows) % 2:
        rows.append(np.zeros_like(rows[0]))
    grid = np.vstack([np.hstack([rows[i], np.full((180, 14, 3), 40, np.uint8), rows[i + 1]])
                      for i in range(0, len(rows), 2)])
    cv2.imwrite(out, grid, [cv2.IMWRITE_JPEG_QUALITY, 80])
    print(len(hits), 'hits;', len(cands), 'candidates')


if __name__ == '__main__':
    main()
