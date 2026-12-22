"""用 CLAP（本机缓存的 laion/larger_clap_general，离线）给“画面事件处的高频突增”贴标签，粗判音效种类。
我听不到，拿它当耳朵；混着人声和配乐，只能当参考。
用法: HF_HUB_OFFLINE=1 python3 -I clap_sfx.py <audio结果目录> <片段目录> <输出.json>
取每段里突增 ≥ 第 99 百分位的画面事件，截 [事件-0.3, 事件+0.5] 秒；另取 8 个随机窗口做对照。
"""
import glob, json, os, re, subprocess, sys
import numpy as np
import torch
from transformers import ClapModel, ClapProcessor

torch.set_num_threads(2)
adir, vdir, out = sys.argv[1:4]
ID = "laion/larger_clap_general"
m = ClapModel.from_pretrained(ID, local_files_only=True).eval()
p = ClapProcessor.from_pretrained(ID, local_files_only=True)
SR = 48000
L = ["paper rustling", "paper sliding", "whoosh swoosh transition", "camera shutter click", "typewriter typing",
     "mouse click", "pop sound effect", "cinematic boom impact", "riser sound effect", "piano notes", "plucked strings",
     "drum hit", "synth pad music", "a man speaking", "a woman speaking", "crowd noise", "news broadcast"]
with torch.no_grad():
    te = torch.nn.functional.normalize(m.get_text_features(**p(text=L, return_tensors="pt", padding=True)), dim=-1)


def dec(f):
    return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                        capture_output=True).stdout, np.float32)


res = []
rng = np.random.default_rng(5)
for aj in sorted(glob.glob(os.path.join(adir, "*.json"))):
    r = json.load(open(aj))
    name = r["segment"]
    start = int(re.match(r".+_(\d+)-(\d+)$", name).group(1))
    x = dec(os.path.join(vdir, name + ".mp4"))
    wins = [("event", e) for e, mx, pct in r["event_hits"] if pct >= 99]
    wins += [("random", float(rng.uniform(start + 1, start + len(x) / SR - 1))) for _ in range(2)]
    for kind, e in wins:
        a = int((e - start - 0.3) * SR)
        seg = x[max(0, a):a + int(0.8 * SR)]
        if len(seg) < SR // 4:
            continue
        with torch.no_grad():
            ae = torch.nn.functional.normalize(m.get_audio_features(**p(audios=[seg], return_tensors="pt", sampling_rate=SR)), dim=-1)
        q = (ae @ te.T)[0].numpy()
        o = q.argsort()[::-1][:3]
        res.append({"seg": name, "kind": kind, "t": round(e, 2), "top3": [[L[i], round(float(q[i]), 3)] for i in o]})
        print(name, kind, round(e, 2), " | ".join(f"{L[i]} {q[i]:.2f}" for i in o))
json.dump(res, open(out, "w"), indent=1)
