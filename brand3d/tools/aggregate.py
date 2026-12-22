"""把一个风格的各片段测量合并成 measure.json。
用法: python3 -I aggregate.py <style_dir> <out_measure.json>
读 <style_dir>/dl/*.seg.json、*_px.npy、*.summary.json。
"""
import glob
import json
import os
import sys

import cv2
import numpy as np

THRS = [0.15, 0.2, 0.3, 0.4]


def cuts_at(scores, thr, min_gap=0.25):
    cuts = []
    for t, s in scores:
        if s >= thr and (not cuts or t - cuts[-1] >= min_gap):
            cuts.append(t)
    return cuts


def shot_stats(cut_lists, durations):
    shots, ncuts, total = [], 0, 0.0
    for cuts, dur in zip(cut_lists, durations):
        ncuts += len(cuts)
        total += dur
        shots += [b - a for a, b in zip(cuts, cuts[1:])]  # 只算两端都是切点的完整镜头
    shots = np.array(shots)
    if shots.size == 0:
        return {'cuts': ncuts}
    return {
        'cuts': ncuts, 'seconds': round(total, 1),
        'cuts_per_min': round(ncuts / total * 60, 1),
        'shot_median_s': round(float(np.median(shots)), 2),
        'shot_p25_s': round(float(np.percentile(shots, 25)), 2),
        'shot_p75_s': round(float(np.percentile(shots, 75)), 2),
        'shot_mean_s': round(float(shots.mean()), 2),
        'shots_counted': int(shots.size),
    }


def kmeans_hex(px_bgr, k):
    lab = cv2.cvtColor(px_bgr.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    cv2.setRNGSeed(7)
    _, labels, centers = cv2.kmeans(lab, k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k)
    out = []
    for i in np.argsort(-counts):
        bgr = cv2.cvtColor(centers[i].reshape(1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2BGR)[0, 0]
        out.append({'hex': '#%02X%02X%02X' % (bgr[2], bgr[1], bgr[0]),
                    'share': round(float(counts[i] / counts.sum()), 3)})
    return out


def main():
    d, outp = sys.argv[1], sys.argv[2]
    segs = sorted(glob.glob(os.path.join(d, 'dl', '*.seg.json')))
    result = {'segments': {}, 'shots': {}, 'speech': {}, 'palette': {}}
    per_thr = {thr: ([], []) for thr in THRS}
    pxs, by_vid = [], {}
    for p in segs:
        s = json.load(open(p))
        dur = s['frames'] / s['fps']
        name = os.path.basename(p).replace('.seg.json', '')
        entry = {'duration_s': round(dur, 1), 'luma_mean': s['luma_mean'],
                 'share_pixels_luma_lt_40': s['share_pixels_luma_lt_40'],
                 'share_pixels_sat_gt_100': s['share_pixels_sat_gt_100'],
                 'loudness': {k: v for k, v in s['loudness'].items() if k != 'momentary_series_10hz'}}
        for thr in THRS:
            c = cuts_at(s['scene_scores'], thr)
            per_thr[thr][0].append(c)
            per_thr[thr][1].append(dur)
            entry[f'cuts_thr{thr}'] = c
        result['segments'][name] = entry
        px1 = np.load(p.replace('.seg.json', '.seg_px.npy'))
        pxs.append(px1)
        by_vid.setdefault(name.rsplit('_', 1)[0], []).append(px1)
    for thr in THRS:
        result['shots'][f'thr{thr}'] = shot_stats(*per_thr[thr])
    px = np.concatenate(pxs)
    result['palette']['all_k8'] = kmeans_hex(px, 8)
    hsv = cv2.cvtColor(px.reshape(-1, 1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    acc = px[(hsv[:, 1] > 90) & (hsv[:, 2] > 90)]
    result['palette']['accent_share_of_pixels'] = round(float(acc.shape[0] / px.shape[0]), 3)
    if acc.shape[0] > 500:
        result['palette']['accent_k6'] = kmeans_hex(acc, 6)
    for vid, arr in by_vid.items():
        result['palette'][f'{vid}_k6'] = kmeans_hex(np.concatenate(arr), 6)
    vm = os.path.join(d, 'dl', 'voice_music.json')
    if os.path.exists(vm):
        result['voice_vs_gap'] = json.load(open(vm))
    for p in sorted(glob.glob(os.path.join(d, 'dl', '*.summary.json'))):
        s = json.load(open(p))
        result['speech'][s['id']] = {k: s[k] for k in (
            'title', 'upload_date', 'view_count', 'duration_s', 'words_total', 'wpm_gross',
            'voiced_s', 'wpm_voiced', 'wpm_30s_median_nonzero', 'wpm_30s_p25_p75', 'chapters')}
    json.dump(result, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
