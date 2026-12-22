"""逐帧抽样：人脸（判断主持人在不在画面、占多大）、亮度、饱和度、色板 k-means。
用法: python3 -I frames.py <out_json> <每秒抽几帧> <clip1> [clip2 ...]
人脸用 OpenCV 自带 Haar 正脸模型，只当粗分类用（侧脸、低头会漏）。
色板: 所有抽样帧缩到 160x90，合在一起在 Lab 空间做 k-means（k=10），按占比排序。
"""
import json
import os
import sys

import cv2
import numpy as np

K = 10


def main():
    out_json, fps_s = sys.argv[1], float(sys.argv[2])
    casc = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
    res, pool = {}, []
    for clip in sys.argv[3:]:
        cap = cv2.VideoCapture(clip)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        step = max(1, int(round(fps / fps_s)))
        i, rows = 0, []
        while True:
            ok = cap.grab()
            if not ok:
                break
            if i % step == 0:
                ok, fr = cap.retrieve()
                if not ok:
                    break
                h, w = fr.shape[:2]
                g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
                faces = casc.detectMultiScale(g, scaleFactor=1.1, minNeighbors=6, minSize=(int(h * 0.06), int(h * 0.06)))
                hsv = cv2.cvtColor(fr, cv2.COLOR_BGR2HSV)
                small = cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA)
                pool.append(small.reshape(-1, 3))
                big = max(faces, key=lambda f: f[2] * f[3]) if len(faces) else None
                border = np.concatenate([fr[:8].reshape(-1, 3), fr[-8:].reshape(-1, 3),
                                         fr[:, :8].reshape(-1, 3), fr[:, -8:].reshape(-1, 3)])
                rows.append({
                    "t": round(i / fps, 2),
                    "face": None if big is None else {
                        "h_pct": round(100 * big[3] / h, 1),
                        "cx_pct": round(100 * (big[0] + big[2] / 2) / w, 1),
                        "cy_pct": round(100 * (big[1] + big[3] / 2) / h, 1)},
                    "luma_mean": round(float(g.mean()), 1),
                    "sat_mean": round(float(hsv[..., 1].mean()), 1),
                    "border_bgr_median": [int(x) for x in np.median(border, axis=0)],
                })
            i += 1
        cap.release()
        n = len(rows)
        with_face = [r for r in rows if r["face"]]
        res[os.path.basename(clip)] = {
            "samples": n,
            "face_frames_pct": round(100 * len(with_face) / max(1, n), 1),
            "face_h_pct_median": round(float(np.median([r["face"]["h_pct"] for r in with_face])), 1) if with_face else None,
            "face_cx_pct_median": round(float(np.median([r["face"]["cx_pct"] for r in with_face])), 1) if with_face else None,
            "luma_mean": round(float(np.mean([r["luma_mean"] for r in rows])), 1),
            "sat_mean": round(float(np.mean([r["sat_mean"] for r in rows])), 1),
            "rows": rows,
        }
    data = np.concatenate(pool).astype(np.float32)
    lab = cv2.cvtColor(data.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    cv2.setRNGSeed(7)
    _, labels, centers = cv2.kmeans(lab, K, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=K)
    order = np.argsort(-counts)
    cent_bgr = cv2.cvtColor(centers.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2BGR).reshape(-1, 3)
    palette = []
    for k in order:
        b, g, r = (int(x) for x in cent_bgr[k])
        palette.append({"hex": f"#{r:02X}{g:02X}{b:02X}", "share_pct": round(100 * counts[k] / counts.sum(), 1)})
    # 高饱和的强调色单独再聚一次（只取 S>90 且 V>60 的像素）
    hsv_all = cv2.cvtColor(data.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    mask = (hsv_all[:, 1] > 90) & (hsv_all[:, 2] > 60)
    accents = []
    if mask.sum() > 1000:
        acc = lab[mask]
        _, l2, c2 = cv2.kmeans(acc, 6, None, crit, 3, cv2.KMEANS_PP_CENTERS)
        n2 = np.bincount(l2.ravel(), minlength=6)
        c2b = cv2.cvtColor(c2.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2BGR).reshape(-1, 3)
        for k in np.argsort(-n2):
            b, g, r = (int(x) for x in c2b[k])
            accents.append({"hex": f"#{r:02X}{g:02X}{b:02X}", "share_of_saturated_pct": round(100 * n2[k] / n2.sum(), 1)})
    out = {"method": "k-means Lab k=10 on 160x90 downscaled samples; accents = second k-means (k=6) on pixels with S>90,V>60",
           "saturated_pixel_pct": round(100 * float(mask.mean()), 1),
           "palette": palette, "accents": accents, "clips": res}
    json.dump(out, open(out_json, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"palette": palette, "accents": accents, "saturated_pixel_pct": out["saturated_pixel_pct"]}, ensure_ascii=False))
    for k, v in res.items():
        print(k, {x: v[x] for x in v if x != "rows"})


if __name__ == "__main__":
    main()
