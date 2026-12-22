"""读 ffmpeg scene_score（metadata=print 输出），找切点和连续运动段。
用法: python3 -I cuts.py <scores目录> [阈值,逗号分隔]
文件名形如 <id>_<起>-<止>.txt，起点加回原片时间。
相邻帧（间隔 ≤ 0.1 秒）都过阈值的连成一个事件：
  只有 1–2 帧过阈值 = 硬切；3 帧以上 = 带动画的转场或镜头运动。
输出 JSON 到 stdout：每段每档阈值的事件 [起(原片秒), 止, 峰值, 帧数, 类别]。
"""
import json, os, re, sys

d = sys.argv[1]
ths = [float(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "0.1,0.2,0.3,0.4").split(",")]
gap = 0.1
out = {}
for fn in sorted(os.listdir(d)):
    m = re.match(r"(.+)_(\d+)-(\d+)\.txt$", fn)
    if not m:
        continue
    start = int(m.group(2))
    frames = []
    t = None
    for line in open(os.path.join(d, fn)):
        if line.startswith("frame:"):
            t = float(re.search(r"pts_time:([\d.]+)", line).group(1))
        elif "scene_score" in line and t is not None:
            frames.append((t, float(line.strip().split("=")[1])))
    seg = {"start": start, "dur": frames[-1][0] if frames else 0, "n_frames": len(frames), "events": {}}
    for th in ths:
        ev = []  # [起, 止, 峰, 帧数]
        for t, s in frames:
            if t < 0.2 or s < th:
                continue
            if ev and t - ev[-1][1] <= gap:
                ev[-1][1] = t
                ev[-1][2] = max(ev[-1][2], s)
                ev[-1][3] += 1
            else:
                ev.append([t, t, s, 1])
        seg["events"][str(th)] = [[round(start + a, 2), round(start + b, 2), round(p, 3), n, "cut" if n <= 2 else "move"] for a, b, p, n in ev]
    out[fn[:-4]] = seg
print(json.dumps(out))
