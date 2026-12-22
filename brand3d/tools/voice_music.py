"""用字幕逐词时间把 10Hz 瞬时响度分成"有人声"和"人声空档"两类，估算配乐垫底比人声低多少。
用法: python3 -I voice_music.py <style_dir>   （读 dl/*.seg.json 和 dl/<id>.en.vtt，文件名里的起点秒作偏移）
"""
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from parse_subs import parse_words  # noqa: E402

d = sys.argv[1]
out = {}
for p in sorted(glob.glob(os.path.join(d, 'dl', '*.seg.json'))):
    name = os.path.basename(p).replace('.seg.json', '')
    vid, rng = name.rsplit('_', 1)
    off = float(rng.split('-')[0])
    words = np.array([t for t, _ in parse_words(os.path.join(d, 'dl', vid + '.en.vtt'))])
    mom = json.load(open(p))['loudness']['momentary_series_10hz']
    sp, gap = [], []
    for i, m in enumerate(mom):
        t = off + (i + 1) * 0.1
        if m < -60:
            continue
        if ((words >= t - 0.4) & (words <= t)).any():
            sp.append(m)
        elif not ((words >= t - 1.2) & (words <= t + 0.3)).any():
            gap.append(m)
    out[name] = {'speech_median_lufs_m': round(float(np.median(sp)), 1) if sp else None,
                 'gap_median_lufs_m': round(float(np.median(gap)), 1) if gap else None,
                 'gap_samples': len(gap), 'speech_samples': len(sp)}
    if sp and gap:
        out[name]['speech_minus_gap_lu'] = round(float(np.median(sp) - np.median(gap)), 1)
print(json.dumps(out, ensure_ascii=False))
