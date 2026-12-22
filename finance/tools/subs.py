"""解析 YouTube 上传字幕 (vtt)，算语速、停顿，按时间桶导出文本。
用法: python3 -I subs.py <vtt> <out_json> <out_txt> [bucket_seconds]
字数口径: 中日韩汉字每字算 1；连续的英文字母或数字串整体算 1。标点、空格、表情不算。
"""
import json
import re
import sys

CJK = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
ALNUM_RUN = re.compile(r"[A-Za-z0-9]+(?:[.,%][0-9]+)*%?")


def ts(s):
    h, m, rest = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


def count_chars(text):
    return len(CJK.findall(text)) + len(ALNUM_RUN.findall(text))


def parse(path):
    cues = []
    with open(path, encoding="utf-8") as f:
        blocks = f.read().split("\n\n")
    for b in blocks:
        lines = [l for l in b.strip().split("\n") if l.strip()]
        for i, l in enumerate(lines):
            if "-->" in l:
                a, z = l.split("-->")
                text = " ".join(lines[i + 1:]).strip()
                text = re.sub(r"<[^>]+>", "", text)
                if text:
                    cues.append({"start": round(ts(a.strip()), 3),
                                 "end": round(ts(z.strip().split(" ")[0]), 3),
                                 "text": text})
                break
    return cues


def main():
    vtt, out_json, out_txt = sys.argv[1:4]
    bucket = float(sys.argv[4]) if len(sys.argv) > 4 else 20.0
    cues = parse(vtt)
    for c in cues:
        c["chars"] = count_chars(c["text"])
    total_chars = sum(c["chars"] for c in cues)
    first, last = cues[0]["start"], cues[-1]["end"]
    speak = sum(c["end"] - c["start"] for c in cues)
    gaps = []
    for a, b in zip(cues, cues[1:]):
        g = b["start"] - a["end"]
        if g > 0.05:
            gaps.append({"at": round(a["end"], 2), "len": round(g, 2)})
    # 每 60 秒窗口语速（按句子开始时间归桶，字数 / 60）
    per_min = {}
    for c in cues:
        k = int(c["start"] // 60)
        per_min[k] = per_min.get(k, 0) + c["chars"]
    mins = [per_min.get(k, 0) / 60 for k in range(int(last // 60))]
    mins_sorted = sorted(mins)

    def q(p):
        return round(mins_sorted[int(p * (len(mins_sorted) - 1))], 2)

    # 连续说话段（停顿 < 0.4 s 视为同一口气）
    runs, cur = [], [cues[0]]
    for a, b in zip(cues, cues[1:]):
        if b["start"] - a["end"] < 0.4:
            cur.append(b)
        else:
            runs.append(cur)
            cur = [b]
    runs.append(cur)
    run_rates = [sum(x["chars"] for x in r) / max(0.1, r[-1]["end"] - r[0]["start"])
                 for r in runs if r[-1]["end"] - r[0]["start"] >= 3]
    run_rates.sort()
    summary = {
        "cues": len(cues),
        "total_chars": total_chars,
        "span_s": round(last - first, 1),
        "speaking_s_sum_of_cues": round(speak, 1),
        "gross_rate_chars_per_s": round(total_chars / (last - first), 2),
        "net_rate_chars_per_s": round(total_chars / speak, 2),
        "breath_run_rate_median": round(run_rates[len(run_rates) // 2], 2),
        "breath_run_rate_p25_p75": [round(run_rates[len(run_rates) // 4], 2),
                                    round(run_rates[3 * len(run_rates) // 4], 2)],
        "per_minute_rate_min_p25_med_p75_max": [q(0), q(0.25), q(0.5), q(0.75), q(1)],
        "first_60s_chars": sum(c["chars"] for c in cues if c["start"] < 60),
        "gaps_ge_0_5s": sum(1 for g in gaps if g["len"] >= 0.5),
        "gaps_ge_1s": sum(1 for g in gaps if g["len"] >= 1.0),
        "gaps_ge_2s": sum(1 for g in gaps if g["len"] >= 2.0),
        "longest_gaps": sorted(gaps, key=lambda g: -g["len"])[:12],
        "mean_cue_chars": round(total_chars / len(cues), 2),
    }
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "cues": cues}, f, ensure_ascii=False, indent=1)
    with open(out_txt, "w", encoding="utf-8") as f:
        b0 = 0
        line = []
        for c in cues:
            while c["start"] >= b0 + bucket:
                f.write(f"[{int(b0//60)}:{int(b0%60):02d}] {''.join(line)}\n")
                line = []
                b0 += bucket
            line.append(c["text"] + "/")
        f.write(f"[{int(b0//60)}:{int(b0%60):02d}] {''.join(line)}\n")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
