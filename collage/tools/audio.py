"""声音粗测：
 1) 人声和垫乐的响度差：ebur128 的 M(400ms 瞬时响度)。说话时 = 词首 ±0.2 秒内的 M 中位数；
    句间空隙 = 词首间隔 >1.0 秒、空隙中点的 M（窗口完全落在空隙里）中位数 ≈ 垫乐 + 混响。
 2) 音效和画面事件是否对齐：4–12 kHz 能量的突增（5ms 步长的一阶差分），
    看画面事件(硬切/动作起点) ±0.15 秒内的最大突增，落在全片突增分布的第几百分位。
用法: python3 -I audio.py <片段.mp4> <ebur128日志> <auto.json3> <activity.json> <拼贴时间段 起-止,...> <输出.json>
"""
import json, os, re, subprocess, sys
import numpy as np

path, loudlog, subs, actj, ranges, out = sys.argv[1:7]
name = os.path.basename(path)[:-4]
start = int(re.match(r".+_(\d+)-(\d+)$", name).group(1))
rs = [tuple(map(float, r.split("-"))) for r in ranges.split(",")] if ranges != "-" else []
# 1) 响度
M = []
for line in open(loudlog):
    m = re.search(r"t:\s*([\d.]+)\s+TARGET.*?M:\s*(-?[\d.]+|-inf)", line)
    if m and m.group(2) != "-inf":
        M.append((start + float(m.group(1)), float(m.group(2))))
M = np.array(M)
words = []
for ev in json.load(open(subs)).get("events", []):
    for sg in ev.get("segs", []) or []:
        w = sg.get("utf8", "").strip()
        if w and not w.startswith("["):
            words.append((ev.get("tStartMs", 0) + sg.get("tOffsetMs", 0)) / 1000.0)
words = np.array(sorted(w for w in words if start <= w <= start + 200))


def m_at(t):
    i = np.argmin(np.abs(M[:, 0] - t))
    return M[i, 1]


speech = [m_at(w) for w in words if M[0, 0] <= w <= M[-1, 0]]
gaps = []
for a, b in zip(words[:-1], words[1:]):
    if b - a > 1.0:
        c = a + 0.35 + (b - a - 0.35) / 2  # 词首 + 约 0.35 秒词长之后的空隙中点
        gaps.append(m_at(c))
res = {"segment": name, "speech_M_median": round(float(np.median(speech)), 1) if speech else None,
       "gap_M_median": round(float(np.median(gaps)), 1) if gaps else None, "n_gaps": len(gaps)}
# 2) 高频突增
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"],
                                 capture_output=True).stdout, np.float32)
hop, nfft = 240, 1024
nfr = (len(x) - nfft) // hop
win = np.hanning(nfft).astype(np.float32)
f = np.fft.rfftfreq(nfft, 1 / 48000)
band = (f >= 4000) & (f <= 12000)
E = np.empty(nfr, np.float32)
for i in range(nfr):
    s = np.abs(np.fft.rfft(x[i * hop:i * hop + nfft] * win))
    E[i] = 10 * np.log10((s[band] ** 2).sum() + 1e-9)
on = np.maximum(0, E[2:] - E[:-2])  # 10ms 内的突增 dB
tt = start + (np.arange(len(on)) + 1) * hop / 48000
act = json.load(open(actj))[name]
ev = [c for c in act["hard_cuts"]] + [r[0] for r in act["action_runs"]]
if rs:
    ev = [e for e in ev if any(a <= e < b for a, b in rs)]
ev = sorted(set(round(e, 2) for e in ev))
p90 = float(np.percentile(on, 90))
hits = []
for e in ev:
    sel = (tt >= e - 0.15) & (tt <= e + 0.15)
    if sel.any():
        mx = float(on[sel].max())
        hits.append([e, round(mx, 1), round(float((on < mx).mean() * 100), 1)])
# 同样长度的随机窗口做对照
rng = np.random.default_rng(3)
rand = []
for _ in range(400):
    c = rng.uniform(tt[0] + 0.2, tt[-1] - 0.2)
    sel = (tt >= c - 0.15) & (tt <= c + 0.15)
    rand.append(float(on[sel].max()))
res.update({"hf_onset_p90_db": round(p90, 1), "n_visual_events": len(hits),
            "events_with_hf_onset_above_p99": sum(h[2] >= 99 for h in hits),
            "random_windows_above_p99_share": round(float(np.mean(np.array(rand) >= np.percentile(on, 99))), 2),
            "event_hits": hits})
print(json.dumps({k: v for k, v in res.items() if k != "event_hits"}, ensure_ascii=False))
json.dump(res, open(out, "w"), indent=1)
