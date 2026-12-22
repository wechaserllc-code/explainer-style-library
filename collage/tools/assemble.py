"""把 dl/ 里的各项测量汇总成 ref/measure.json（原始数据，供以后对照）。
用法: python3 -I assemble.py <dl目录> <输出 measure.json>
"""
import json, os, sys
import numpy as np

d, out = sys.argv[1], sys.argv[2]
J = lambda f: json.load(open(os.path.join(d, f)))
cuts, act, shots, pal, txt, cats = J("cuts.json"), J("activity.json"), J("shots.json"), J("palette.json"), J("textsize.json"), J("cats.json")
refs = []
for vid in ("OBFX4EuAWHc", "BC4RZE8a7vM"):
    m = J(f"sb/{vid}.json")
    refs.append({"id": vid, "title": m["title"], "url": f"https://www.youtube.com/watch?v={vid}", "upload_date": m["upload_date"],
                 "views_at_2026-12-17": m["view_count"], "duration_s": m["duration"],
                 "chapters": [[c["start_time"], c["title"]] for c in (m.get("chapters") or [])],
                 "segments_measured_s": [[int(k.split("_")[1].split("-")[0]), int(k.split("_")[1].split("-")[1])] for k in cuts if k.startswith(vid)]})
# 拼贴板上的“节拍”间隔：动作段起点 ∪ 硬切，0.3 秒内合并，只在同一拼贴时间段内算间隔
beats = {}
for name in ("OBFX4EuAWHc_482-542", "BC4RZE8a7vM_185-245"):
    vid = name.split("_")[0]
    ev = sorted(set([r[0] for r in act[name]["action_runs"]] + act[name]["hard_cuts"]))
    merged = []
    for e in ev:
        if not merged or e - merged[-1] > 0.3:
            merged.append(e)
    iv = []
    for a, b in cats[vid]["collage"]:
        xs = [e for e in merged if a <= e < b]
        iv += list(np.diff(xs))
    beats[name] = [round(float(x), 2) for x in iv]
allb = np.array(sum(beats.values(), []))
res = {
    "note": "对照用，永远不进成片。时间都是原片秒。阈值和做法写在各项 method 里。",
    "refs": refs,
    "cuts": {"method": "ffmpeg select=gte(scene,0)+metadata=print 逐帧 scene_score；相邻帧(≤0.1s)都过阈值连成一个事件；1–2 帧=硬切，≥3 帧=运动/动画转场。采用阈值 0.15，联系表抽查：硬切基本对，纸面上的淡入和整页滑入会漏或记成运动。",
             "counts_by_threshold": {k: {th: [sum(e[4] == "cut" for e in v["events"][th]), sum(e[4] == "move" for e in v["events"][th])] for th in v["events"]} for k, v in cuts.items()},
             "hard_cuts_0.15": {k: [[e[0], e[2]] for e in v["events"]["0.15"] if e[4] == "cut"] for k, v in cuts.items()},
             "moves_0.15": {k: [[e[0], e[1], e[2], e[3]] for e in v["events"]["0.15"] if e[4] == "move"] for k, v in cuts.items()}},
    "content_ranges": cats,
    "shots": {"method": "硬切(0.15)之间为一个镜头，各段首尾截断镜头不计；按镜头中点归类。", "by_cat": shots["by_cat"],
              "list": [[s["vid"][:4], s["a"], s["len"], s["cat"]] for s in shots["shots"]]},
    "beats_on_collage": {"method": "160x90 灰度逐帧差，变化像素(>10)占比>0.4% 记为在动；动作段起点 ∪ 硬切 = 节拍；同一拼贴段内算间隔。OBFX 开头 100 秒手绘元素一直抖动(boil)，没法用这个法子，只用两个中段。",
                         "intervals": beats, "n": int(len(allb)), "median": round(float(np.median(allb)), 2),
                         "p25": round(float(np.percentile(allb, 25)), 2), "p75": round(float(np.percentile(allb, 75)), 2)},
    "action_runs": {k: v["action_runs"] for k, v in act.items()},
    "moving_share": {k: v["moving_share"] for k, v in act.items()},
    "camera_moves": {"method": "move 事件前后各放 0.4 秒，ORB+RANSAC 估相邻帧平移和缩放(换算到 1280 宽)，速度>峰值 10% 的区间算运动时长；peak_at_fraction=速度峰在运动区间里的位置(0.5≈缓入缓出，<0.3≈先快后慢)。高速甩镜有几帧估不出(记 0)。",
                     "items": [{k: c[k] for k in c if k != "speed_profile"} for v in act.values() for c in v["camera_moves"] if "dur_s" in c]},
    "boil": {"method": "静止画面里逐帧变化像素(>12)占比>0.05% 记为“变了”。", "OBFX 38.2-42.8 手绘旗帜地图": "每 2–3 帧变一次(..#.#... 周期 6 帧)，变时 4.1% 像素", "OBFX 1.0-7.0 时间轴手绘旗": "每 2 帧变一次(12fps)，变时 2.5% 像素",
             "OBFX 18.5-26.5 排版文字+红圆章": "几乎不变(4%帧)", "OBFX 538-541.5 档案人像": "不变", "BC4R 214-219 灰纸小人图": "不变"},
    "palette": {"method": "拼贴段每秒 1 帧，128x72，Lab k-means；all_k8=全部像素 8 类；accent_k6=饱和像素(S>0.35,V>0.3) 6 类；bg_mode_top=每帧众数色(量化到 8 级)的计数。",
                **pal},
    "text_sizes": {"method": "1280x720 关键帧裁切后按行投影找文字行；h_pct=行高/画面高。混排大小写的行高 = 升部到降部，约等于字号；全大写和数字 ≈ 大写字高。",
                   "items": [{k: r[k] for k in r if k in ("kf", "what", "bands", "h_px", "w_px", "h_pct")} for r in txt]},
}
for vid in ("OBFX4EuAWHc", "BC4RZE8a7vM"):
    sp = J("speech_OBFX.json" if vid.startswith("OBFX") else "speech_BC4R.json")
    res.setdefault("speech", {"method": "YouTube 自动字幕 json3 的逐词时间；只取解说员独白的时间段(排除新闻原声、采访、广告)；WPM=词数/时段长(含句间停顿)；词首间隔>0.6 秒近似为句间停顿。句长用人工字幕(仅 OBFX)。"})[vid] = sp
res["speech"]["zh_conversion"] = {"method": "自己把 OBFX 两段解说(84 词、73 词)按口语译成中文数字数(只为量比例，译文不保存、不用于成片)",
                                  "chars_per_word": [1.39, 1.48], "used": 1.43,
                                  "vox_equiv_chars_per_s": {"OBFX 全部独白 171.5wpm": 4.1, "OBFX 开场 126.7wpm": 3.0, "OBFX 主体 169–188wpm": "4.0–4.5", "OBFX 结尾 148.5wpm": 3.5, "BC4R 165.5wpm": 3.9},
                                  "author_clone_voice": "5.2 字/秒(纯说)，成片每 100 字约 21 秒(=4.8 字/秒，含停顿)"}
loud = {}
for f in sorted(os.listdir(os.path.join(d, "loud"))):
    s = open(os.path.join(d, "loud", f)).read().split("Summary:")[-1]
    g = lambda key: float(s.split(key)[1].split()[0])
    loud[f[:-4]] = {"I_LUFS": g("I:"), "LRA_LU": g("LRA:"), "true_peak_dBFS": g("Peak:")}
au = {f[:-5]: {k: v for k, v in J("audio/" + f).items() if k != "event_hits"} for f in sorted(os.listdir(os.path.join(d, "audio")))}
res["loudness"] = {"method": "ffmpeg ebur128=peak=true，按片段分别量(不是整片)。", "segments": loud,
                   "bed_estimates": {"OBFX 735-778": "解说 M 中位 -19.6；解说结束后纯音乐 M 中位 -23.9、最高 -19.3",
                                     "BC4R 700-734": "解说 M 中位 -18.1；片尾字幕纯音乐 M 中位 -27.8",
                                     "50ms RMS 解说段 p10 比 p50 低": {"OBFX 0-100": 15.6, "OBFX 482-542": 27.2, "BC4R 185-203": 13.6},
                                     "note": "p10≈句间和字间的地板(垫乐+混响)，粗测"},
                   "per_segment": au}
res["sfx"] = {"method": "1) 4–12kHz 能量 10ms 突增，看画面事件±0.15 秒内是否有全段第 99 百分位以上的突增，和 400 个随机窗口对照；2) 本机 CLAP(laion/larger_clap_general，离线)给这些窗口贴标签，混着人声和配乐，只当参考。",
              "hf_alignment": {k: [v["events_with_hf_onset_above_p99"], v["n_visual_events"], v["random_windows_above_p99_share"]] for k, v in au.items()},
              "hf_alignment_pooled": "画面事件 47/110=43% 有强高频突增，随机窗口约 29%",
              "clap": J("clap_sfx.json")}
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
print("beats", res["beats_on_collage"]["n"], res["beats_on_collage"]["median"], res["beats_on_collage"]["p25"], res["beats_on_collage"]["p75"])
print("size", os.path.getsize(out))
