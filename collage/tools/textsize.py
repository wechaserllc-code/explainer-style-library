"""在关键帧上量字高：给裁切框，按行投影找出文字行，报每行像素高和占画面高的百分比。
用法: python3 -I textsize.py <关键帧目录> <清单.json> <输出.json>
清单: [{"kf": 文件名, "what": 说明, "box": [x0,y0,x1,y1], "mode": "dark"|"light"|"red"}]
  dark  = 浅底深字（墨色像素 = 比裁切框 90 分位亮度暗 80 以上）
  light = 深底白字（墨色像素 = 亮度 > 235）
  red   = 红色圆章：最大红色连通块的外接框
"""
import json, os, sys
import cv2
import numpy as np

kdir, spec, out = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3]
res = []
for it in spec:
    img = cv2.imread(os.path.join(kdir, it["kf"]))
    H = img.shape[0]
    x0, y0, x1, y1 = it["box"]
    crop = img[y0:y1, x0:x1]
    r = dict(it)
    if it["mode"] == "red":
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        m = (((hsv[..., 0] < 10) | (hsv[..., 0] > 170)) & (hsv[..., 1] > 120) & (hsv[..., 2] > 120)).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m)
        if n > 1:
            i = 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
            w, h = st[i, cv2.CC_STAT_WIDTH], st[i, cv2.CC_STAT_HEIGHT]
            r.update(w_px=int(w), h_px=int(h), h_pct=round(100 * h / H, 1))
        res.append(r)
        continue
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY).astype(np.int32)
    if it["mode"] == "dark":
        ink = g < (np.percentile(g, 90) - 80)
    else:
        ink = g > 235
    prof = ink.mean(axis=1)
    on = prof > 0.01
    bands, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j + 1 < len(on) and (on[j + 1] or (j + 3 < len(on) and on[j + 2:j + 4].any())):
                j += 1
            if j - i >= 3:
                cols = np.where(ink[i:j + 1].any(axis=0))[0]
                bands.append({"y": [y0 + i, y0 + j], "h_px": j - i + 1, "h_pct": round(100 * (j - i + 1) / H, 1),
                              "x": [int(x0 + cols[0]), int(x0 + cols[-1])] if len(cols) else None})
            i = j + 1
        else:
            i += 1
    r["bands"] = bands
    res.append(r)
    print(it["kf"][:4], it["what"], [(b["h_px"], b["h_pct"], b["x"]) for b in bands])
json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
