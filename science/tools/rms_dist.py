"""50ms 窗 RMS（dBFS）分布，粗估「句间/字间停顿里只剩音乐」的电平和有人声时的电平差。
用法: python3 -I rms_dist.py <wav> [...]
"""
import sys
import numpy as np
import soundfile as sf
for p in sys.argv[1:]:
    x, sr = sf.read(p)
    n = int(sr * 0.05)
    fr = x[: len(x) // n * n].reshape(-1, n)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)
    q = np.percentile(db, [3, 5, 10, 25, 50, 75, 90])
    print(p.split('/')[-1], "p3/p5/p10/p25/p50/p75/p90 =", " ".join(f"{v:.1f}" for v in q), "| p50-p5 =", f"{q[4]-q[1]:.1f} dB", "| p75-p5 =", f"{q[5]-q[1]:.1f} dB")
