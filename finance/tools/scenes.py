"""镜头切点：ffmpeg 一次算出每帧的 scene 分数，再用几个阈值切。
用法: python3 -I scenes.py <out_json> <clip1> [clip2 ...]
输出每个片段在阈值 0.15/0.2/0.3/0.4/0.5 下的切点、镜头长度统计。
"""
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile

THRESHOLDS = [0.15, 0.2, 0.3, 0.4, 0.5]
MIN_SHOT = 0.4  # 小于 0.4 秒的连续切点合并（转场的多帧变化算一次）


def scores(path):
    with tempfile.TemporaryDirectory() as td:
        meta = os.path.join(td, "m.txt")
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, "-an",
            "-vf", f"scale=320:-2,select='gte(scene\\,0)',metadata=print:file={meta}",
            "-f", "null", "-"], check=True)
        out, t = [], None
        for line in open(meta):
            m = re.search(r"pts_time:([0-9.]+)", line)
            if m:
                t = float(m.group(1))
            m = re.search(r"lavfi.scene_score=([0-9.]+)", line)
            if m and t is not None:
                out.append((t, float(m.group(1))))
    return out


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return float(r.stdout.strip())


def cuts_at(sc, th):
    cuts = []
    for t, s in sc:
        if s >= th:
            if cuts and t - cuts[-1] < MIN_SHOT:
                continue
            cuts.append(round(t, 3))
    return cuts


def stats(cuts, dur):
    edges = [0.0] + cuts + [dur]
    shots = [b - a for a, b in zip(edges, edges[1:]) if b - a > 0.05]
    # 第一个和最后一个镜头被片段边界截断，不计入长度统计
    inner = shots[1:-1] if len(shots) > 2 else shots
    if not inner:
        return {}
    q = statistics.quantiles(inner, n=4) if len(inner) >= 4 else [min(inner), statistics.median(inner), max(inner)]
    return {
        "n_cuts": len(cuts),
        "cuts_per_min": round(len(cuts) / dur * 60, 1),
        "shot_median_s": round(statistics.median(inner), 2),
        "shot_q1_s": round(q[0], 2),
        "shot_q3_s": round(q[-1], 2),
        "shot_min_s": round(min(inner), 2),
        "shot_max_s": round(max(inner), 2),
    }


def main():
    out_json = sys.argv[1]
    res = {}
    for clip in sys.argv[2:]:
        sc = scores(clip)
        dur = duration(clip)
        name = os.path.basename(clip)
        res[name] = {"duration_s": round(dur, 2), "frames": len(sc), "by_threshold": {}}
        for th in THRESHOLDS:
            c = cuts_at(sc, th)
            res[name]["by_threshold"][str(th)] = {"stats": stats(c, dur), "cuts": c}
        # 分数分布，便于判断阈值
        vals = sorted(s for _, s in sc)
        res[name]["score_p50_p90_p99"] = [round(vals[int(p * (len(vals) - 1))], 4) for p in (0.5, 0.9, 0.99)]
        res[name]["top_scores"] = sorted(([round(t, 2), round(s, 3)] for t, s in sc), key=lambda x: -x[1])[:40]
    json.dump(res, open(out_json, "w"), ensure_ascii=False, indent=1)
    for name, r in res.items():
        print(name, r["duration_s"], "s; scores p50/p90/p99", r["score_p50_p90_p99"])
        for th, v in r["by_threshold"].items():
            print("  th", th, v["stats"])


if __name__ == "__main__":
    main()
