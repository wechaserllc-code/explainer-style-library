"""一轮试样的全部测量（对照表的数据来源）：配色色差、在动占比、视差、融化、弹出、色阶、描边、字幕、镜头。
原片的数在 work/ref_*.json(l) 里（同一套 vidstats 量法量的）；这里量我们的渲染，再和原片比。
用法: python3 -I measure_r.py <渲染.mp4> <输出.json>
"""
import json
import os
import subprocess
import sys
import tempfile
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
import vidstats as V  # noqa: E402

video, out = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 2560, 1440
res = {}

# ---------- 场景时间（和 build.py 一致） ----------
SC = {"S1": (0.0, 4.55), "S2": (5.45, 11.22), "S3": (11.82, 21.3)}
PAL_T = {"S1": (0.3, 4.4), "S2": (5.6, 11.1), "S3": (11.9, 21.2)}
REF_FOR = {"S1": ["c3_street", "c4_cyan_island"], "S2": ["c4_cream_chart"], "S3": ["c2_purple_all"]}


def hex2rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def de(h1, h2):
    return V.de2000(V.rgb2lab(hex2rgb(h1)), V.rgb2lab(hex2rgb(h2)))


ref_pal = {}
for ln in open(os.path.join(HERE, "work/ref_palettes.jsonl")):
    d = json.loads(ln)
    ref_pal[d["name"]] = d["palette"]["colors"]
ref_mot = {}
for ln in open(os.path.join(HERE, "work/ref_motion.jsonl")):
    d = json.loads(ln)
    ref_mot[d["name"]] = d["motion"]

# ---------- 配色 ----------
res["palette"] = {}
for s, (a, b) in PAL_T.items():
    ours = V.cmd_palette(NS(video=video, t0=a, t1=b, step=0.25, k=7))["colors"]
    cmp = {}
    for rn in REF_FOR[s]:
        ref = ref_pal[rn]
        o2r = sum(c["share"] * min(de(c["hex"], r["hex"]) for r in ref) for c in ours)
        r2o = sum(r["share"] * min(de(r["hex"], c["hex"]) for c in ours) for r in ref)
        cmp[rn] = {"bg_de": round(de(ours[0]["hex"], ref[0]["hex"]), 1), "ours_to_ref": round(o2r, 1), "ref_to_ours": round(r2o, 1),
                   "ref_bg": ref[0]["hex"]}
    res["palette"][s] = {"ours": [(c["hex"], c["share"]) for c in ours], "vs": cmp}

# ---------- 在动占比 ----------
res["motion"] = {}
for s, (a, b) in SC.items():
    m = V.cmd_motion(NS(video=video, t0=a, t1=b, fps=30, thr=10, min_frac=0.001))
    res["motion"][s] = {k: m[k] for k in ("moving_pct", "longest_still_s", "moving_px_pct_median")}
res["motion_ref"] = {k: {kk: v[kk] for kk in ("moving_pct", "longest_still_s")} for k, v in ref_mot.items()}

# ---------- 视差（S1 三层：远景天和草 / 中景蚁丘 / 近景叶和花；躲开中间的字幕列） ----------
res["bands"] = []
for t1, t2 in [(0.5, 1.5), (3.0, 4.0)]:
    r = V.cmd_bands(NS(video=video, t1=t1, t2=t2, rows="0-0.3,0.42-0.62,0.82-1", cols="0-0.3,0.7-1"))
    res["bands"].append(r)

# ---------- 融化（新场景底色米黄；只看两边没有新场景物体的列） ----------
bg = np.array([0xb9, 0xfe, 0xfb], float)  # BGR of #fbfeb9
cap = cv2.VideoCapture(video)
fps = cap.get(cv2.CAP_PROP_FPS) or 30
prof, k = [], 0
while True:
    ok, fr = cap.read()
    if not ok:
        break
    t = k / fps
    k += 1
    if t < 4.45:
        continue
    if t > 5.6:
        break
    fr = cv2.resize(fr, (320, 180), interpolation=cv2.INTER_AREA).astype(float)
    notbg = ~(np.linalg.norm(fr - bg, axis=2) < 45)
    first = np.where(notbg.any(0), notbg.argmax(0), 180).astype(float)
    cols = np.r_[0:int(0.19 * 320), int(0.81 * 320):320]
    f = first[cols]
    prof.append({"t": round(t, 3), "mean_pctH": round(100 * f.mean() / 180, 1), "top_peak_pctH": round(100 * f.min() / 180, 1),
                 "low_pctH": round(100 * f.max() / 180, 1)})
cap.release()
start = next(p["t"] for p in prof if p["low_pctH"] > 1)
end = next(p["t"] for p in prof if p["top_peak_pctH"] >= 99)
mid = min(prof, key=lambda p: abs(p["t"] - (start + 0.45)))
res["melt"] = {"start": start, "end": end, "dur_s": round(end - start + 1 / fps, 3), "mid": mid,
               "max_spread_pctH": max(p["low_pctH"] - p["top_peak_pctH"] for p in prof), "profile": prof}

# ---------- 弹出和展开 ----------
pops = {
    "名字标签弹出 S2 9.0": (8.9, 9.8, "1450,930,800,80", "#fbfeb9", 40),
    "问号弹出 S3 19.2": (19.1, 19.9, "990,400,200,150", "#541ca5", 60),
    "标题条弹出 S3 11.77": (11.7, 12.5, "900,95,760,115", "#8f1f9f", 60),
    "数值标签展开 S2 5.8": (5.7, 6.3, "560,1060,415,100", "#fbfeb9", 40),
}
res["pops"] = {}
for name, (a, b, box, bgc, tol) in pops.items():
    try:
        r = V.cmd_pop(NS(video=video, t0=a, t1=b, box=box, bg=bgc, tol=tol, fg=""))
        r.pop("widths")
        res["pops"][name] = r
    except StopIteration:
        res["pops"][name] = "没量到"

# ---------- 色阶、描边（整帧和单个物体） ----------
def frame_png(t, path):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"select=eq(n\\,{round(t * 30)})", "-fps_mode", "passthrough",
                    "-frames:v", "1", path], check=True)


td = tempfile.mkdtemp()
fr = {t: os.path.join(td, f"t{t}.png") for t in (2.0, 7.5, 10.9, 14.0, 20.5)}
for t, p in fr.items():
    frame_png(t, p)
objs = {
    "人类圆柱柱身 S3": (fr[14.0], "1480,628,440,56"),
    "主角蚂蚁 S2": (fr[7.5], "610,380,320,215"),
    "大象 S2": (fr[10.9], "1670,490,340,265"),
}
res["tones"] = {k: V.cmd_tones(NS(image=p, box=b, max_k=8, de=6)) for k, (p, b) in objs.items()}
res["outline"] = {f"整帧 {t}s": V.cmd_outline(NS(image=p, box=f"0,0,{W},{H}")) for t, p in fr.items()}

# ---------- 字幕：白字外框和底框 ----------
im = cv2.imread(fr[7.5]).astype(int)
band = im[1180:1400]
white = (band.min(2) > 235)
ys, xs = np.where(white)
dark = (band.max(2) < 140) & (band.min(2) < 120)
dys, dxs = np.where(dark)
res["captions"] = {"text_top": int(1180 + ys.min()), "text_bottom": int(1180 + ys.max()), "text_h": int(ys.max() - ys.min() + 1),
                   "box_top": int(1180 + dys.min()), "box_bottom": int(1180 + dys.max()), "box_left": int(dxs.min()), "box_right": int(dxs.max())}

# ---------- 镜头：ffmpeg 场景分数找切点 ----------
p = subprocess.run(["ffmpeg", "-v", "info", "-i", video, "-vf", "scale=320:180,select='gt(scene,0.25)',showinfo", "-f", "null", "-"],
                   capture_output=True, text=True)
cuts = [round(float(ln.split("pts_time:")[1].split()[0]), 2) for ln in p.stderr.splitlines() if "pts_time:" in ln]
res["cuts_scene_gt_0.25"] = cuts

json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
# 摘要
print("配色", {s: {rn: (v["bg_de"], v["ours_to_ref"], v["ref_to_ours"]) for rn, v in d["vs"].items()} for s, d in res["palette"].items()})
print("在动", res["motion"])
print("视差", [{b: (v.get("scale"), v.get("tx"), v.get("ty")) for b, v in r["bands"].items()} for r in res["bands"]])
print("融化", {k: v for k, v in res["melt"].items() if k != "profile"})
print("弹出", {k: (v if isinstance(v, str) else (v["main_s"], v["settle_s"], v["overshoot_pct"])) for k, v in res["pops"].items()})
print("色阶", {k: v.get("k") for k, v in res["tones"].items()})
print("描边", {k: v["outline_like_pct"] for k, v in res["outline"].items()})
print("字幕", res["captions"])
print("切点", cuts)
