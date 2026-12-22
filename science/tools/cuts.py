"""从逐帧场景分数算切点和镜头长度统计。
用法: python3 -I cuts.py <输出json> <scores文件1> [scores文件2 ...]
每个文件按几个阈值各算一遍；两个切点间隔 < MIN_GAP 秒的只算一次（闪帧、快速推镜头）。
"""
import json, statistics as st, sys

THS = [0.15, 0.2, 0.3, 0.4]
MIN_GAP = 0.3

def load(p):
    rows = []
    for line in open(p):
        a = line.split()
        if len(a) == 2:
            rows.append((float(a[0]), float(a[1])))
    return rows

def cuts_at(rows, th):
    out = []
    for t, s in rows:
        if s >= th and (not out or t - out[-1][0] >= MIN_GAP):
            out.append((round(t, 3), round(s, 3)))
    return out

def q(xs, p):
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    i = int(k)
    return xs[i] if i + 1 >= len(xs) else xs[i] + (xs[i + 1] - xs[i]) * (k - i)

res = {}
for p in sys.argv[2:]:
    rows = load(p)
    dur = rows[-1][0] - rows[0][0]
    name = p.split("scores_")[-1].rsplit(".", 1)[0]
    res[name] = {"duration_s": round(dur, 2), "by_threshold": {}}
    for th in THS:
        c = cuts_at(rows, th)
        bounds = [rows[0][0]] + [t for t, _ in c] + [rows[-1][0]]
        shots = [b - a for a, b in zip(bounds, bounds[1:]) if b - a > 0]
        res[name]["by_threshold"][str(th)] = {
            "cuts": c,
            "n_cuts": len(c),
            "cuts_per_min": round(len(c) / dur * 60, 1),
            "shot_median_s": round(st.median(shots), 2),
            "shot_q1_s": round(q(shots, 0.25), 2),
            "shot_q3_s": round(q(shots, 0.75), 2),
            "shot_mean_s": round(st.mean(shots), 2),
        }
        r = res[name]["by_threshold"][str(th)]
        print(f"{name:10s} th={th}: cuts={r['n_cuts']:3d} /min={r['cuts_per_min']:5.1f} "
              f"median={r['shot_median_s']:5.2f} q1={r['shot_q1_s']:5.2f} q3={r['shot_q3_s']:5.2f}")
json.dump(res, open(sys.argv[1], "w"), indent=1)
