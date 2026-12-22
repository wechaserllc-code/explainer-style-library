"""量「静止」镜头里的慢推/慢移：ORB 特征 + 相似变换，算每秒缩放和平移（1280x720 像素）。
用法: python3 -I camdrift.py <视频> <原片偏移> <起秒> <止秒> <标签>
"""
import sys
import cv2
import numpy as np
v, off, a, b, lab = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
cap = cv2.VideoCapture(v)
def grab(t):
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = cap.read()
    return cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) if ok else None
orb = cv2.ORB_create(2000)
bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
sc, tx, ty = [], [], []
t = a
while t + 1 <= b:
    g1, g2 = grab(t), grab(t + 1)
    k1, d1 = orb.detectAndCompute(g1, None)
    k2, d2 = orb.detectAndCompute(g2, None)
    if d1 is None or d2 is None:
        t += 1; continue
    m = bf.match(d1, d2)
    if len(m) < 20:
        t += 1; continue
    p1 = np.float32([k1[x.queryIdx].pt for x in m]); p2 = np.float32([k2[x.trainIdx].pt for x in m])
    M, inl = cv2.estimateAffinePartial2D(p1, p2, method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if M is not None and inl is not None and inl.sum() >= 15:
        s = float(np.sqrt(M[0, 0] ** 2 + M[0, 1] ** 2))
        sc.append(s); tx.append(float(M[0, 2])); ty.append(float(M[1, 2]))
    t += 1
if sc:
    print(f"{lab} ({a+off:.0f}-{b+off:.0f}s): 每秒缩放 中位 {np.median(sc):.4f} (范围 {min(sc):.3f}-{max(sc):.3f}), 平移 x 中位 {np.median(tx):.1f}px/s y {np.median(ty):.1f}px/s, 样本 {len(sc)}")
else:
    print(lab, "no estimate")
