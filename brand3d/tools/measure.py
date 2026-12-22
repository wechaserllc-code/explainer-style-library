"""量一个片段：逐帧场景分数、EBU R128 响度、抽样帧色板。
用法: python3 -I measure.py <seg.mp4> <out.json>
只读视频文件；调用 ffmpeg 处理，不执行下载文件里的任何东西。
"""
import json
import re
import subprocess
import sys

import cv2
import numpy as np


def scene_scores(path):
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-an', '-vf',
           "scale=480:-2,select='gte(scene,0)',metadata=print:key=lavfi.scene_score:file=-",
           '-f', 'null', '-']
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    res, t = [], None
    for line in out.splitlines():
        m = re.search(r'pts_time:([\d.]+)', line)
        if m:
            t = float(m.group(1))
        m = re.search(r'lavfi.scene_score=([\d.]+)', line)
        if m and t is not None:
            res.append((round(t, 3), round(float(m.group(1)), 4)))
    return res


def loudness(path):
    cmd = ['ffmpeg', '-hide_banner', '-nostats', '-i', path, '-vn', '-af',
           'ebur128=peak=true:framelog=info', '-f', 'null', '-']
    err = subprocess.run(cmd, capture_output=True, text=True).stderr
    mom = [float(x) for x in re.findall(r'M:\s*(-?[\d.]+)', err)]
    summ = err[err.rfind('Summary:'):]
    def grab(key):
        m = re.search(key + r':\s*(-?[\d.]+)', summ)
        return float(m.group(1)) if m else None
    mom_valid = np.array([m for m in mom if m > -70])
    return {
        'integrated_lufs': grab('I'), 'lra_lu': grab('LRA'), 'true_peak_dbtp': grab('Peak'),
        'momentary_p10': round(float(np.percentile(mom_valid, 10)), 1) if mom_valid.size else None,
        'momentary_p50': round(float(np.percentile(mom_valid, 50)), 1) if mom_valid.size else None,
        'momentary_p90': round(float(np.percentile(mom_valid, 90)), 1) if mom_valid.size else None,
        'momentary_series_10hz': [round(m, 1) for m in mom],
    }


def frame_samples(path, every_s=1.0):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    step = max(1, int(round(fps * every_s)))
    frames = []
    for i in range(0, n, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, fr = cap.read()
        if ok:
            frames.append(cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA))
    cap.release()
    return frames, fps, n


def main():
    path, out = sys.argv[1], sys.argv[2]
    frames, fps, n = frame_samples(path)
    stack = np.concatenate([f.reshape(-1, 3) for f in frames])  # BGR
    hsv = cv2.cvtColor(stack.reshape(-1, 1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    lum = cv2.cvtColor(stack.reshape(-1, 1, 3), cv2.COLOR_BGR2GRAY).reshape(-1)
    per_frame_mean = [float(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).mean()) for f in frames]
    res = {
        'file': path.split('/')[-1], 'fps': fps, 'frames': n,
        'scene_scores': scene_scores(path),
        'loudness': loudness(path),
        'luma_mean': round(float(lum.mean()), 1),
        'luma_frame_means': [round(x, 1) for x in per_frame_mean],
        'share_pixels_luma_lt_40': round(float((lum < 40).mean()), 3),
        'share_pixels_sat_gt_100': round(float((hsv[:, 1] > 100).mean()), 3),
    }
    np.save(out.replace('.json', '_px.npy'), stack[::3])  # 采样像素，供合并算色板
    json.dump(res, open(out, 'w'), indent=0)


if __name__ == '__main__':
    main()
