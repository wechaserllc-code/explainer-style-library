"""解析 YouTube 自动字幕 VTT + info.json，输出带时间的分句文本和语速统计。
用法: python3 -I parse_subs.py <vtt> <info.json> <out_lines.txt> <out_summary.json>
只读下载文件，不执行其中任何内容。
"""
import json
import re
import sys

TAG = re.compile(r'<(\d+):(\d+):(\d+\.\d+)>')
CUE = re.compile(r'(\d+):(\d+):(\d+\.\d+) --> (\d+):(\d+):(\d+\.\d+)')


def sec(h, m, s):
    return int(h) * 3600 + int(m) * 60 + float(s)


def parse_words(path):
    words = []
    for block in open(path, encoding='utf-8').read().split('\n\n'):
        lines = block.strip().split('\n')
        for i, l in enumerate(lines):
            m = CUE.match(l)
            if m:
                start = sec(*m.groups()[:3])
                body = lines[i + 1:]
                break
        else:
            continue
        for l in body:
            if not TAG.search(l):
                continue  # 只取带逐词时间的那一行（新出现的词）
            t = start
            for part in re.split(r'(<\d+:\d+:\d+\.\d+>)', l):
                mm = TAG.fullmatch(part)
                if mm:
                    t = sec(*mm.groups())
                    continue
                clean = re.sub(r'</?c[^>]*>', '', part).strip()
                for w in clean.split():
                    words.append((round(t, 3), w))
    return words


def main():
    vtt, info_p, out_lines, out_sum = sys.argv[1:5]
    info = json.load(open(info_p, encoding='utf-8'))
    words = parse_words(vtt)
    # 分句：停顿 >0.7s 或满 18 词换行
    lines, cur, cur_t, last_t = [], [], None, None
    for t, w in words:
        if cur and (t - last_t > 0.7 or len(cur) >= 18):
            lines.append((cur_t, ' '.join(cur)))
            cur = []
        if not cur:
            cur_t = t
        cur.append(w)
        last_t = t
    if cur:
        lines.append((cur_t, ' '.join(cur)))
    with open(out_lines, 'w', encoding='utf-8') as f:
        for t, s in lines:
            f.write(f'[{int(t // 60):02d}:{t % 60:04.1f}] {s}\n')

    dur = info.get('duration') or (words[-1][0] if words else 0)
    # 每 30 秒窗口的词数 → WPM
    win = {}
    for t, _ in words:
        win.setdefault(int(t // 30), 0)
        win[int(t // 30)] += 1
    wpm_windows = [win.get(i, 0) * 2 for i in range(int(dur // 30) + 1)]
    # 有声时长：相邻词间隔 <=1.2s 记为连续说话
    voiced = 0.0
    for (t1, _), (t2, _) in zip(words, words[1:]):
        gap = t2 - t1
        voiced += gap if gap <= 1.2 else 0.35
    nonzero = sorted(v for v in wpm_windows if v > 0)
    summary = {
        'id': info.get('id'), 'title': info.get('title'),
        'upload_date': info.get('upload_date'), 'view_count': info.get('view_count'),
        'duration_s': dur, 'fps': info.get('fps'),
        'chapters': [{'start': c['start_time'], 'end': c['end_time'], 'title': c['title']}
                     for c in (info.get('chapters') or [])],
        'words_total': len(words),
        'wpm_gross': round(len(words) / (dur / 60), 1) if dur else None,
        'voiced_s': round(voiced, 1),
        'wpm_voiced': round(len(words) / (voiced / 60), 1) if voiced else None,
        'wpm_30s_windows': wpm_windows,
        'wpm_30s_median_nonzero': nonzero[len(nonzero) // 2] if nonzero else None,
        'wpm_30s_p25_p75': [nonzero[len(nonzero) // 4], nonzero[3 * len(nonzero) // 4]] if nonzero else None,
        'description_head': (info.get('description') or '')[:600],
    }
    json.dump(summary, open(out_sum, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
