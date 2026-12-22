"""ffmpeg ebur128 量响度：整段 I / LRA / 真峰值 + 指定窗口里的瞬时响度（M，400ms）中位数。
用法: python3 -I loudness.py <视频> <输出json> [标签:起秒:止秒 ...]
窗口用来比较「只有音乐」和「有解说」的片刻（窗口时间按这个文件自己的时间轴）。
"""
import json, re, subprocess, sys, statistics as st

vid, out = sys.argv[1], sys.argv[2]
wins = [w.split(":") for w in sys.argv[3:]]
p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", vid, "-vn",
                    "-af", "ebur128=peak=true:metadata=1,ametadata=print:key=lavfi.r128.M:file=-",
                    "-f", "null", "-"],
                   capture_output=True, text=True)
err = p.stderr
ts, ms = [], []
for m in re.finditer(r"pts_time:([\d.]+)\s+lavfi\.r128\.M=(-?[\d.]+)", p.stdout):
    ts.append(float(m.group(1)))
    ms.append(float(m.group(2)))
summ = err[err.rfind("Summary:"):]
I = float(re.search(r"I:\s*(-?[\d.]+) LUFS", summ).group(1))
LRA = float(re.search(r"LRA:\s*(-?[\d.]+) LU", summ).group(1))
tp = re.search(r"True peak:\s*Peak:\s*(-?[\d.]+)", summ)
valid = [m for m in ms if m > -70]
rec = {
    "file": vid.split("/")[-1], "integrated_lufs": I, "lra_lu": LRA,
    "true_peak_dbtp": float(tp.group(1)) if tp else None,
    "momentary_p10": round(sorted(valid)[len(valid) // 10], 1),
    "momentary_p50": round(st.median(valid), 1),
    "momentary_p90": round(sorted(valid)[len(valid) * 9 // 10], 1),
    "windows": {},
}
for lab, a, b in wins:
    a, b = float(a), float(b)
    v = [m for t, m in zip(ts, ms) if a + 0.4 <= t <= b and m > -70]
    rec["windows"][lab] = {"t0": a, "t1": b, "n": len(v), "M_median": round(st.median(v), 1) if v else None}
try:
    allr = json.load(open(out))
except Exception:
    allr = {}
allr[rec["file"]] = rec
json.dump(allr, open(out, "w"), indent=1, ensure_ascii=False)
print(json.dumps(rec, ensure_ascii=False))
