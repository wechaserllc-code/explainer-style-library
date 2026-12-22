"""声音细量（结果都算推测，方法写在输出里）：
A. 压低配乐（ducking）：40-150 Hz 低频电平在“说话时”和“停顿时”的差。女声基频 > 150 Hz，低频主要来自配乐。
B. 纯配乐段的响度：给定的无人声时间窗跑 ebur128。
C. 切点上的音效：3-8 kHz 起音峰值落在镜头切点 ±0.3 s 内的比例，和随机时间点比。
D. CLAP 给每 8 秒窗口打标签（配乐类型、有没有音效）。
用法: python3 -I audio2.py <out_json> <subs_json> <scenes_json> <music_windows_json> <clip> <起点秒> [<clip> <起点秒> ...]
music_windows_json: {"片段文件名": [[起秒, 止秒], ...]}（片段内时间）
"""
import json
import os
import re
import subprocess
import sys

import librosa
import numpy as np

SR = 22050
HOP = 512


def dec(path, sr):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def lufs(path, a, b):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", str(a), "-t", str(b - a), "-i", path,
                        "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True)
    txt = r.stderr[r.stderr.rfind("Summary:"):]
    m = re.search(r"I:\s+(-?[0-9.]+)", txt)
    return float(m.group(1)) if m else None


def main():
    out_json, subs, scenes_json, mw_json = sys.argv[1:5]
    cues = json.load(open(subs, encoding="utf-8"))["cues"]
    scenes = json.load(open(scenes_json))
    mw = json.load(open(mw_json))
    args = sys.argv[5:]
    rng = np.random.default_rng(3)
    res = {}
    labels = ["upbeat corporate background music", "lo-fi hip hop beat", "cinematic orchestral music with tension",
              "ambient synth pad", "electronic pop music", "solo piano music", "acoustic guitar music",
              "Middle Eastern traditional music", "epic trailer music with big drums", "playful quirky pizzicato music",
              "a woman speaking", "whoosh sound effect", "explosion and gunfire", "crowd noise"]
    try:
        import torch
        from transformers import ClapModel, ClapProcessor
        mid = "laion/larger_clap_general"
        cm = ClapModel.from_pretrained(mid).eval()
        cp = ClapProcessor.from_pretrained(mid)
        with torch.no_grad():
            te = torch.nn.functional.normalize(cm.get_text_features(**cp(text=labels, return_tensors="pt", padding=True)), dim=-1)
    except Exception as e:  # CLAP 不可用就跳过 D
        cm = None
        print("CLAP skipped:", e)
    for clip, off in zip(args[0::2], args[1::2]):
        off = float(off)
        name = os.path.basename(clip)
        y = dec(clip, SR)
        dur = len(y) / SR
        S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP)) ** 2
        f = librosa.fft_frequencies(sr=SR, n_fft=2048)
        t = librosa.frames_to_time(np.arange(S.shape[1]), sr=SR, hop_length=HOP)
        low = 10 * np.log10(S[(f >= 40) & (f <= 150)].sum(0) + 1e-10)
        speech = np.zeros(len(t), bool)
        gap = np.zeros(len(t), bool)
        for c in cues:
            speech[(t >= c["start"] - off) & (t < c["end"] - off)] = True
        for c1, c2 in zip(cues, cues[1:]):
            a, b = c1["end"] - off + 0.15, c2["start"] - off - 0.15
            if b - a >= 0.3:
                gap[(t >= a) & (t < b)] = True
        duck = float(np.median(low[gap]) - np.median(low[speech])) if gap.sum() > 10 else None
        # C. 高频起音
        hb = S[(f >= 3000) & (f <= 8000)].sum(0)
        hdb = 10 * np.log10(hb + 1e-10)
        flux = np.maximum(0, np.diff(hdb, prepend=hdb[0]))
        flux = np.convolve(flux, np.ones(3) / 3, "same")
        thr = np.percentile(flux, 97)
        peaks = t[(flux > thr) & (flux >= np.roll(flux, 1)) & (flux >= np.roll(flux, -1))]
        cuts = scenes[name]["by_threshold"]["0.3"]["cuts"]

        def hit(times):
            return float(np.mean([np.any(np.abs(peaks - x) <= 0.3) for x in times])) if len(times) else None

        rand = rng.uniform(0.5, dur - 0.5, 400)
        r = {"offset_s": off,
             "ducking_lowband_gap_minus_speech_db": None if duck is None else round(duck, 1),
             "cut_with_hf_onset_pct": None if not cuts else round(100 * hit(cuts), 1),
             "random_time_with_hf_onset_pct": round(100 * hit(rand), 1),
             "n_cuts_th0_3": len(cuts)}
        if name in mw:
            r["music_only_windows"] = [{"win": w, "I_LUFS": lufs(clip, *w)} for w in mw[name]]
        if cm is not None:
            y48 = dec(clip, 48000)
            wins = []
            for a in np.arange(0, dur - 3, 8):
                seg = y48[int(a * 48000):int(min(dur, a + 8) * 48000)]
                with torch.no_grad():
                    ae = torch.nn.functional.normalize(cm.get_audio_features(**cp(audios=[seg], return_tensors="pt", sampling_rate=48000)), dim=-1)
                q = (ae @ te.T)[0].numpy()
                o = q.argsort()[::-1][:3]
                wins.append([round(float(a + off), 1)] + [f"{labels[i]} {q[i]:.2f}" for i in o])
            r["clap_top3_per_8s"] = wins
        res[name] = r
    json.dump(res, open(out_json, "w"), ensure_ascii=False, indent=1)
    for k, v in res.items():
        print(k, {x: v[x] for x in v if x != "clap_top3_per_8s"})
        for w in v.get("clap_top3_per_8s", []):
            print("   ", w)


if __name__ == "__main__":
    main()
