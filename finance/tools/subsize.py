"""量烧录字幕的字高、位置、每字宽（720p 抽帧，每 1 秒一帧）。
做法: 画面底部 y 540-715、x 200-1080 内找近白像素 (R,G,B>=232)，逐行计数，取最长的连续文字带当字幕；
      字幕带两侧最外的白像素算文字宽度，除以当时那句字幕的字数得到每字宽（≈字号）。
只保留带高 18-60 px、且这句字幕字数 >= 4 的帧。
用法: python3 -I subsize.py <out_json> <subs_json> <clip> <起点秒> [<clip> <起点秒> ...]
"""
import json
import re
import sys

import cv2
import numpy as np

COUNT = re.compile(r"[\u4e00-\u9fff]|[A-Za-z0-9]+|[，。！？、“”\"~]")


def main():
    out_json, subs = sys.argv[1:3]
    cues = json.load(open(subs, encoding="utf-8"))["cues"]
    args = sys.argv[3:]
    rows = []
    for clip, off in zip(args[0::2], args[1::2]):
        off = float(off)
        cap = cv2.VideoCapture(clip)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        i = 0
        while True:
            ok = cap.grab()
            if not ok:
                break
            if i % int(fps) == 0:
                ok, fr = cap.retrieve()
                t = i / fps + off
                cue = next((c for c in cues if c["start"] + 0.1 <= t <= c["end"] - 0.05), None)
                if cue:
                    n = len(COUNT.findall(cue["text"]))
                    band = fr[540:715, 200:1080]
                    m = (band >= 232).all(axis=2)
                    prof = m.sum(1)
                    on = prof > 4
                    best, cur, start = (0, 0, 0), 0, 0
                    for y, v in enumerate(on):
                        if v:
                            if cur == 0:
                                start = y
                            cur += 1
                            if cur > best[0]:
                                best = (cur, start, y)
                        else:
                            cur = 0
                    h, y0, y1 = best
                    if 18 <= h <= 60 and n >= 4:
                        cols = np.where(m[y0:y1 + 1].any(0))[0]
                        w = int(cols[-1] - cols[0] + 1)
                        rows.append({"t": round(t, 1), "glyph_h_px": int(h), "y_center_px": int(540 + (y0 + y1) / 2),
                                     "x_center_px": int(200 + (cols[0] + cols[-1]) / 2), "width_px": w,
                                     "chars": n, "em_px": round(w / n, 1)})
            i += 1
        cap.release()
    def med(k):
        return round(float(np.median([r[k] for r in rows])), 1)
    def q(k, p):
        return round(float(np.percentile([r[k] for r in rows], p)), 1)
    summ = {"frames_used": len(rows), "glyph_h_px_median": med("glyph_h_px"), "glyph_h_p25_p75": [q("glyph_h_px", 25), q("glyph_h_px", 75)],
            "em_px_median": med("em_px"), "em_px_p25_p75": [q("em_px", 25), q("em_px", 75)],
            "y_center_px_median": med("y_center_px"), "x_center_px_median": med("x_center_px"),
            "chars_per_line_median": med("chars"), "chars_per_line_max": int(max(r["chars"] for r in rows)),
            "frame_h_px": 720}
    summ["em_pct_of_height"] = round(100 * summ["em_px_median"] / 720, 2)
    summ["y_center_pct_of_height"] = round(100 * summ["y_center_px_median"] / 720, 1)
    json.dump({"summary": summ, "rows": rows}, open(out_json, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False))


if __name__ == "__main__":
    main()
