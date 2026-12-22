"""量运镜和转场：按 0.15 阈值切出的每个镜头里，用 LK 光流 + 仿射拟合估算平移速度和推拉速度；
另外数黑场过渡和疑似叠化。
用法: python3 -I motion.py <style_dir> <out.json>
读 <style_dir>/dl/*.seg.json（切点）和同名 .mp4。
"""
import glob
import json
import os
import sys

import cv2
import numpy as np

W, H = 320, 160


def frames_lowres(path):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    out = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        out.append(cv2.cvtColor(cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY))
    cap.release()
    return out, fps


def affine_step(a, b):
    pts = cv2.goodFeaturesToTrack(a, 200, 0.01, 6)
    if pts is None or len(pts) < 12:
        return None
    nxt, st, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None)
    good = st.ravel() == 1
    if good.sum() < 12:
        return None
    m, inl = cv2.estimateAffinePartial2D(pts[good], nxt[good], method=cv2.RANSAC, ransacReprojThreshold=2.0)
    if m is None:
        return None
    s = float(np.hypot(m[0, 0], m[1, 0]))
    return float(m[0, 2]), float(m[1, 2]), s


def main():
    d, outp = sys.argv[1], sys.argv[2]
    shots, dips, dissolves, total = [], 0, 0, 0.0
    for p in sorted(glob.glob(os.path.join(d, 'dl', '*.seg.json'))):
        seg = json.load(open(p))
        frames, fps = frames_lowres(p.replace('.seg.json', '.mp4'))
        n = len(frames)
        total += n / fps
        luma = np.array([f.mean() for f in frames])
        # 黑场：连续 >=2 帧平均亮度 <6，前后 1 秒内有正常画面
        dark = luma < 6
        i = 0
        while i < n:
            if dark[i]:
                j = i
                while j < n and dark[j]:
                    j += 1
                if j - i >= 2 and i > 0 and j < n and luma[max(0, i - int(fps)):i].max() > 20 and luma[j:j + int(fps)].max() > 20:
                    dips += 1
                i = j
            else:
                i += 1
        sc = np.zeros(n)
        for t, s in seg['scene_scores']:
            k = int(round(t * fps))
            if k < n:
                sc[k] = s
        # 疑似叠化：连续 >=5 帧分数 >=0.04、峰值 <0.3、总和 >0.4
        i = 0
        while i < n:
            if sc[i] >= 0.04:
                j = i
                while j < n and sc[j] >= 0.04:
                    j += 1
                if j - i >= 5 and sc[i:j].max() < 0.3 and sc[i:j].sum() > 0.4:
                    dissolves += 1
                i = j
            else:
                i += 1
        cuts = [0.0] + [t for t, s in seg['scene_scores'] if s >= 0.15] + [n / fps]
        cuts = [c for k, c in enumerate(cuts) if k == 0 or c - cuts[k - 1] >= 0.25]
        step = max(1, int(round(fps / 5)))
        for a, b in zip(cuts, cuts[1:]):
            fa, fb = int(a * fps) + 1, int(b * fps) - 1
            if fb - fa < step * 3:
                continue
            tx = ty = ls = 0.0
            ok_steps = 0
            for k in range(fa, fb - step, step):
                r = affine_step(frames[k], frames[k + step])
                if r is None:
                    continue
                tx += r[0]
                ty += r[1]
                ls += np.log(max(r[2], 1e-3))
                ok_steps += 1
            if ok_steps < 2:
                continue
            dur = ok_steps * step / fps
            shots.append({'seg': os.path.basename(p)[:-9], 'start': round(a, 2), 'dur': round(b - a, 2),
                          'pan_pctW_per_s': round(tx / W * 100 / dur, 2),
                          'tilt_pctH_per_s': round(ty / H * 100 / dur, 2),
                          'zoom_pct_per_s': round((np.exp(ls / dur) - 1) * 100, 2)})
    def cls(s):
        z, px, py = s['zoom_pct_per_s'], abs(s['pan_pctW_per_s']), abs(s['tilt_pctH_per_s'])
        if abs(z) < 0.8 and px < 1.0 and py < 1.0:
            return 'static_or_micro'
        if abs(z) >= 0.8 and abs(z) * 1.5 >= max(px, py):
            return 'push_in' if z > 0 else 'pull_out'
        return 'pan_truck_orbit' if px >= py else 'tilt_crane'
    groups = {}
    for s in shots:
        s['class'] = cls(s)
        groups.setdefault(s['class'], []).append(s)
    summary = {}
    for c, xs in groups.items():
        summary[c] = {
            'share_of_shots': round(len(xs) / len(shots), 2),
            'median_dur_s': round(float(np.median([x['dur'] for x in xs])), 2),
            'median_abs_zoom_pct_per_s': round(float(np.median([abs(x['zoom_pct_per_s']) for x in xs])), 2),
            'median_abs_pan_pctW_per_s': round(float(np.median([abs(x['pan_pctW_per_s']) for x in xs])), 2),
            'p75_abs_pan_pctW_per_s': round(float(np.percentile([abs(x['pan_pctW_per_s']) for x in xs], 75)), 2),
        }
    res = {'shots_analysed': len(shots), 'seconds': round(total, 1), 'class_summary': summary,
           'dip_to_black_count': dips, 'dissolve_like_count': dissolves, 'shots': shots}
    json.dump(res, open(outp, 'w'), indent=0)
    print(json.dumps({k: v for k, v in res.items() if k != 'shots'}, indent=0))


if __name__ == '__main__':
    main()
