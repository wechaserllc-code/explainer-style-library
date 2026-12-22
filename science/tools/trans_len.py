"""每个切换点附近（±1.2 秒）看相邻帧运动量，量「转场持续多久」。
运动量 > 峰值的 25% 且 > 4 的连续帧算转场；只有 1 帧就是硬切。
用法: python3 -I trans_len.py <chg.csv> <切换秒,逗号分隔>
"""
import csv, sys
rows = [(float(r["t"]), float(r["motion"])) for r in csv.DictReader(open(sys.argv[1]))]
for c in [float(x) for x in sys.argv[2].split(",")]:
    win = [(t, m) for t, m in rows if c - 1.2 <= t <= c + 1.2]
    if not win:
        continue
    pk_t, pk = max(win, key=lambda x: x[1])
    thr = max(4.0, 0.25 * pk)
    i = [k for k, (t, m) in enumerate(win) if t == pk_t][0]
    a = i
    while a > 0 and win[a - 1][1] > thr:
        a -= 1
    b = i
    while b < len(win) - 1 and win[b + 1][1] > thr:
        b += 1
    n = b - a + 1
    print(f"{c:7.1f}: peak {pk:5.1f} at {pk_t:7.2f}, frames>thr={n:2d} (~{n/30:.2f}s) span {win[a][0]:.2f}-{win[b][0]:.2f}")
