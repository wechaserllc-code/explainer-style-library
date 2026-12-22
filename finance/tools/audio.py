"""响度：ffmpeg ebur128 整体值 + 用字幕时间轴分出“说话时”和“停顿时”的电平，估人声与配乐的差。
用法: python3 -I audio.py <out_json> <subs_json> <clip> <clip 在原片中的起点秒> [<clip> <起点> ...]
停顿窗口 = 字幕两句之间 >= 0.6 秒的空档（掐掉两头各 0.15 秒），这时听到的基本是配乐 / 音效。
说话窗口 = 字幕句子覆盖的时间。电平按 100 ms 窗口算 RMS (dBFS)。
"""
import json
import re
import subprocess
import sys

import numpy as np

SR = 16000


def ebur(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    txt = r.stderr[r.stderr.rfind("Summary:"):]
    get = lambda k: float(re.search(k + r":\s+(-?[0-9.]+)", txt).group(1))
    return {"I_LUFS": get("I"), "LRA_LU": get("LRA"), "TruePeak_dBFS": get("Peak")}


def pcm(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", str(SR),
                        "-f", "s16le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def main():
    out_json, subs = sys.argv[1], sys.argv[2]
    cues = json.load(open(subs, encoding="utf-8"))["cues"]
    args = sys.argv[3:]
    res = {}
    for clip, off in zip(args[0::2], args[1::2]):
        off = float(off)
        x = pcm(clip)
        dur = len(x) / SR
        win = int(0.1 * SR)
        levels = np.array([rms_db(x[i:i + win]) for i in range(0, len(x) - win, win)])
        t = np.arange(len(levels)) * 0.1
        speech = np.zeros(len(levels), bool)
        for c in cues:
            a, b = c["start"] - off, c["end"] - off
            if b < 0 or a > dur:
                continue
            speech[(t >= a) & (t < b)] = True
        gap = np.zeros(len(levels), bool)
        for c1, c2 in zip(cues, cues[1:]):
            a, b = c1["end"] - off + 0.15, c2["start"] - off - 0.15
            if b - a >= 0.3 and b > 0 and a < dur:
                gap[(t >= a) & (t < b)] = True
        sp, gp = levels[speech], levels[gap]
        res[clip.split("/")[-1]] = {
            "offset_s": off,
            "ebur128": ebur(clip),
            "speech_rms_dbfs_median": round(float(np.median(sp)), 1) if len(sp) else None,
            "gap_rms_dbfs_median": round(float(np.median(gp)), 1) if len(gp) else None,
            "gap_windows": int(gap.sum()),
            "speech_minus_gap_db": round(float(np.median(sp) - np.median(gp)), 1) if len(sp) and len(gp) else None,
            "silence_windows_below_-50dbfs": int((levels < -50).sum()),
        }
    json.dump(res, open(out_json, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
