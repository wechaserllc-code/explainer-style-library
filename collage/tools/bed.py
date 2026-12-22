"""垫乐响度粗测：
 a) 纯音乐段（片尾字幕、解说结束后）的 M 中位数 vs 解说段 M 中位数；
 b) 解说段里 50ms RMS 的第 10 / 第 90 百分位之差（底噪≈垫乐+混响，越小说明垫乐越满）。
用法: python3 -I bed.py <片段.mp4> <ebur128日志> <解说段 起-止,...> <纯音乐段 起-止,...|->
"""
import os, re, subprocess, sys
import numpy as np
path, log, sp, mu = sys.argv[1:5]
start = int(re.match(r".+_(\d+)-(\d+)$", os.path.basename(path)[:-4]).group(1))
rng = lambda s: [tuple(map(float, r.split("-"))) for r in s.split(",")] if s != "-" else []
SP, MU = rng(sp), rng(mu)
M = []
for line in open(log):
    m = re.search(r"t:\s*([\d.]+)\s+TARGET.*?M:\s*(-?[\d.]+)\s+S:\s*(-?[\d.]+)", line)
    if m: M.append((start + float(m.group(1)), float(m.group(2)), float(m.group(3))))
M = np.array(M)
inside = lambda t, R: np.array([any(a <= x < b for a, b in R) for x in t])
ms = M[inside(M[:, 0], SP), 1]
mm = M[inside(M[:, 0], MU), 1] if MU else np.array([])
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
w = 2400
r = np.sqrt(np.mean(x[:len(x) // w * w].reshape(-1, w) ** 2, axis=1) + 1e-12)
db = 20 * np.log10(r)
tt = start + (np.arange(len(db)) + 0.5) * w / 48000
d = db[inside(tt, SP)]
print(os.path.basename(path), "speech M median", round(float(np.median(ms)), 1),
      "| music-only M median", round(float(np.median(mm)), 1) if len(mm) else None, "max", round(float(mm.max()), 1) if len(mm) else None,
      "| 50ms RMS p10/p50/p90 dBFS", [round(float(np.percentile(d, q)), 1) for q in (10, 50, 90)], "p90-p10", round(float(np.percentile(d, 90) - np.percentile(d, 10)), 1))
