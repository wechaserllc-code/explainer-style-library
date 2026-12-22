"""镜头长度统计：硬切(阈值 0.15、1–2 帧)把每段切成镜头；每段首尾镜头被截断，不计。
按镜头中点所在的类别(拼贴/实拍素材/采访/字幕)分组，算中位数、四分位、每分钟切数。
用法: python3 -I shots.py <cuts.json> <类别.json> <输出.json>
"""
import json, sys
import numpy as np
cuts, cats, out = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3]
def cat_of(vid, t):
    for c, rs in cats[vid].items():
        if any(a <= t < b for a, b in rs): return c
    return "other"
shots, cover = [], {}
for name, seg in cuts.items():
    vid = name.split("_")[0]; s0 = seg["start"]; s1 = s0 + seg["dur"]
    cs = [e[0] for e in seg["events"]["0.15"] if e[4] == "cut"]
    b = [s0] + cs + [s1]
    for i in range(1, len(b) - 2):  # 去掉首尾截断镜头
        a, z = b[i], b[i + 1]
        shots.append({"vid": vid, "a": a, "z": z, "len": round(z - a, 2), "cat": cat_of(vid, (a + z) / 2)})
    # 每类覆盖时长和切点数（算每分钟切数）
    for t in np.arange(s0, s1, 0.1):
        c = cat_of(vid, t); cover[c] = cover.get(c, 0) + 0.1
    for t in cs:
        c = cat_of(vid, t); cover[c + "_cuts"] = cover.get(c + "_cuts", 0) + 1
res = {"by_cat": {}, "shots": shots}
for c in sorted(set(s["cat"] for s in shots) | {"all"}):
    L = np.array([s["len"] for s in shots if c == "all" or s["cat"] == c])
    if not len(L): continue
    secs = sum(v for k, v in cover.items() if not k.endswith("_cuts") and (c == "all" or k == c))
    ncut = sum(v for k, v in cover.items() if k.endswith("_cuts") and (c == "all" or k == c + "_cuts"))
    res["by_cat"][c] = {"n_shots": int(len(L)), "median": round(float(np.median(L)), 2), "p25": round(float(np.percentile(L, 25)), 2),
                        "p75": round(float(np.percentile(L, 75)), 2), "mean": round(float(L.mean()), 2),
                        "covered_s": round(secs, 1), "cuts": int(ncut), "cuts_per_min": round(ncut / secs * 60, 1) if secs else None}
    print(c, res["by_cat"][c])
json.dump(res, open(out, "w"), indent=1)
