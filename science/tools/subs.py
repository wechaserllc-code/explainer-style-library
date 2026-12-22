"""读 YouTube json3 字幕：输出带时间码的文本稿 + 语速统计。
用法: python3 -I subs.py <字幕.json3> <输出前缀>
输出: <前缀>.txt（每句一行 [mm:ss.s] 文本）, <前缀>.json（统计）
"""
import json, re, sys

src, out = sys.argv[1], sys.argv[2]
ev = json.load(open(src, encoding="utf-8"))["events"]
cues = []
for e in ev:
    segs = e.get("segs")
    if not segs:
        continue
    t = "".join(s.get("utf8", "") for s in segs).replace("\n", " ").strip()
    if not t:
        continue
    s = e["tStartMs"] / 1000
    d = e.get("dDurationMs", 0) / 1000
    cues.append((s, s + d, t))

def words(t):
    return len(re.findall(r"[A-Za-z0-9'’\-]+", t))

def mmss(x):
    return f"{int(x // 60):02d}:{x % 60:04.1f}"

with open(out + ".txt", "w", encoding="utf-8") as f:
    for s, e, t in cues:
        f.write(f"[{mmss(s)}] {t}\n")

total_w = sum(words(t) for _, _, t in cues)
span = cues[-1][1] - cues[0][0]
# 每 60 秒窗口的词数
win = {}
for s, e, t in cues:
    k = int(s // 60)
    win[k] = win.get(k, 0) + words(t)
gaps = []
for a, b in zip(cues, cues[1:]):
    g = b[0] - a[1]
    if g >= 1.0:
        gaps.append([round(a[1], 2), round(g, 2)])
stats = {
    "cues": len(cues),
    "first_cue_s": round(cues[0][0], 2),
    "last_cue_end_s": round(cues[-1][1], 2),
    "total_words": total_w,
    "wpm_over_span": round(total_w / span * 60, 1),
    "words_per_min_window": win,
    "gaps_ge_1s": gaps,
}
json.dump(stats, open(out + ".json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in stats.items() if k not in ("words_per_min_window", "gaps_ge_1s")}, ensure_ascii=False))
print("wpm by minute:", " ".join(f"{k}:{v}" for k, v in sorted(win.items())))
print("gaps>=1s count:", len(gaps))
