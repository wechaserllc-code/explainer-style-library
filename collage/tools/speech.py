"""语速：读 YouTube json3 字幕（自动字幕带逐词时间），在“只有解说员”的时间段里算每分钟词数、停顿。
用法: python3 -I speech.py <auto.json3> <起-止,起-止(原片秒)> [manual.json3]
输出 JSON：每段词数、WPM、词间停顿 >0.3 秒的次数和中位长度；有人工字幕时再算平均句长(词)。
"""
import json, re, sys
import numpy as np

auto = json.load(open(sys.argv[1]))
spans = [tuple(map(float, s.split("-"))) for s in sys.argv[2].split(",")]
words = []  # (t, word)
for ev in auto.get("events", []):
    t0 = ev.get("tStartMs", 0)
    for sg in ev.get("segs", []) or []:
        w = sg.get("utf8", "").strip()
        if not w or w.startswith("["):
            continue
        words.append(((t0 + sg.get("tOffsetMs", 0)) / 1000.0, w))
words.sort()
out = {"spans": []}
tot_w, tot_t, gaps_all = 0, 0.0, []
for a, b in spans:
    ws = [(t, w) for t, w in words if a <= t < b]
    n = sum(len(w.split()) for _, w in ws)
    ts = np.array([t for t, _ in ws])
    gaps = np.diff(ts) if len(ts) > 1 else np.array([])
    long_g = gaps[gaps > 0.6]  # 逐词时间是词首，词首间隔 > 0.6 秒近似为句间停顿
    out["spans"].append({"span": [a, b], "words": n, "dur": round(b - a, 1), "wpm": round(n / (b - a) * 60, 1),
                         "pauses_gt0.6_per_min": round(len(long_g) / (b - a) * 60, 1),
                         "pause_median_s": round(float(np.median(long_g)), 2) if len(long_g) else None})
    tot_w += n
    tot_t += b - a
    gaps_all += list(gaps)
out["total_words"], out["total_s"] = tot_w, round(tot_t, 1)
out["wpm"] = round(tot_w / tot_t * 60, 1)
g = np.array(gaps_all)
out["word_onset_gap_pct"] = {p: round(float(np.percentile(g, p)), 3) for p in (50, 75, 90, 95, 99)} if len(g) else {}
if len(sys.argv) > 3:
    man = json.load(open(sys.argv[3]))
    segs = []
    for ev in man.get("events", []):
        t0 = ev.get("tStartMs", 0) / 1000.0
        txt = "".join(s.get("utf8", "") for s in (ev.get("segs") or []))
        if any(a <= t0 < b for a, b in spans):
            segs.append(txt.replace("\n", " "))
    text = " ".join(segs)
    sents = [s for s in re.split(r"(?<=[.?!])\s+", text) if len(s.split()) > 1]
    L = np.array([len(s.split()) for s in sents])
    out["sentences"] = {"n": len(sents), "mean_words": round(float(L.mean()), 1) if len(L) else None,
                        "median_words": float(np.median(L)) if len(L) else None,
                        "p25": float(np.percentile(L, 25)) if len(L) else None, "p75": float(np.percentile(L, 75)) if len(L) else None,
                        "questions": sum(s.strip().endswith("?") for s in sents)}
print(json.dumps(out, ensure_ascii=False))
