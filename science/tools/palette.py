"""在一段视频里按步长抽帧，用 OpenCV k-means 算主色。
用法: python3 -I palette.py <视频> <起秒> <止秒> <步长秒> <k> <标签> <输出jsonl>
输出一行 JSON：标签、帧数、每个颜色的 hex / 占比 / HSV（H 0-360, S/V 0-100）。
"""
import json, sys
import cv2
import numpy as np

vid, t0, t1, step, k, label, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5]), sys.argv[6], sys.argv[7]
cap = cv2.VideoCapture(vid)
px = []
t = t0
n = 0
while t <= t1:
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, fr = cap.read()
    if ok:
        fr = cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA)
        px.append(fr.reshape(-1, 3))
        n += 1
    t += step
cap.release()
X = np.concatenate(px).astype(np.float32)
lab = cv2.cvtColor(X.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
cv2.setRNGSeed(7)
_, lbl, _ = cv2.kmeans(lab, k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
lbl = lbl.ravel()
cols = []
for c in range(k):
    m = lbl == c
    if not m.any():
        continue
    bgr = np.median(X[m], axis=0)  # 用中位数，避免边缘抗锯齿把颜色拉灰
    b, g, r = [int(round(v)) for v in bgr]
    hsv = cv2.cvtColor(np.uint8([[[b, g, r]]]), cv2.COLOR_BGR2HSV)[0, 0]
    cols.append({
        "hex": f"#{r:02x}{g:02x}{b:02x}",
        "share": round(float(m.mean()), 3),
        "h": int(hsv[0]) * 2, "s": round(hsv[1] / 2.55), "v": round(hsv[2] / 2.55),
    })
cols.sort(key=lambda c: -c["share"])
rec = {"label": label, "video": vid.split("/")[-1], "t0": t0, "t1": t1, "frames": n, "colors": cols}
with open(out, "a") as f:
    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
print(label, n, " ".join(f"{c['hex']}:{c['share']:.2f}" for c in cols))
