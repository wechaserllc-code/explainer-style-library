"""概念卡树排版检查：按 build_tree 的镜头，把卡、彩带、注释、小签投到画面上，查互相压住、压到字幕/来源/主持人圆窗、出画。
不开浏览器，一秒出结果；改了 build_tree.py 的卡片表或连线表以后先跑它，再截图。
用法: python3 -I tools/check_tree_layout.py [场景内秒 ...]（默认 1.4 3.0 5.2 8.0）
"""
import runpy, io, contextlib, math, re, sys
import numpy as np, cv2
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    g = runpy.run_path(__import__('os').path.dirname(__import__('os').path.abspath(__file__)) + '/build_tree.py')
html = buf.getvalue()
OFF = g['OFF']
def tw(s, fs):
    return sum(fs if ord(ch) > 0x2e00 else fs * 0.58 for ch in s)
items = {}   # 名字 → (种类, 平面多边形)
for c in g['CARDS']:
    cid, cn, en, col, at, cw, chh, big, small, where, align = c
    cx, cy = g['POS'][cid]
    items[cid] = ('card', [(cx - cw/2, cy - chh/2), (cx + cw/2, cy - chh/2), (cx + cw/2, cy + chh/2), (cx - cw/2, cy + chh/2)])
    m = re.search(rf'id="{cid}-ann" style="left:(-?\d+)px;top:(-?\d+)px', html)
    ax, ay = int(m.group(1)) - OFF, int(m.group(2)) - OFF
    w_ = max(tw(big, 46) * (1.18 if cid == 'c3' else 1), tw(small, 29) * 1.04 if small else 0, 330 if small else 0)
    h_ = 46 + (24 + 29 if small else 0)
    x0 = {'left': ax, 'center': ax - w_/2, 'right': ax - w_}[align]
    items[cid + '-ann'] = ('ann', [(x0, ay), (x0 + w_, ay), (x0 + w_, ay + h_), (x0, ay + h_)])
fsl = float(re.search(r'\.t-lab span \{[^}]*font-size: (\d+)px', html, re.S).group(1))
for rid, cid in g['RIBBONS']:
    cx, cy = g['POS'][cid]; L0 = math.hypot(cx, cy); ux, uy = cx / L0, cy / L0
    _, _, _, _, _, cw, chh, *_ = g['card'](cid)
    ex, ey = g['edge_point'](cx, cy, cw, chh, -ux, -uy); r0 = g['RING_EDGE']; hw = g['RIB_W'] / 2
    items[rid] = ('rib', [(ux * r0 - uy * hw, uy * r0 + ux * hw), (ex - uy * hw, ey + ux * hw), (ex + uy * hw, ey - ux * hw), (ux * r0 + uy * hw, uy * r0 - ux * hw)])
for l in g['LINKS']:
    lid, lab = l[0], l[3]
    m = re.search(rf'id="{lid}-lab" style="left:(-?\d+)px;top:(-?\d+)px', html)
    lx, ly = int(m.group(1)) - OFF, int(m.group(2)) - OFF
    lab = re.sub(r'<[^>]+>', '', lab); w_ = tw(lab, fsl) * 1.08 + 46; h_ = fsl + 25
    items[lid + '-lab'] = ('lab', [(lx - w_/2, ly - h_/2), (lx + w_/2, ly - h_/2), (lx + w_/2, ly + h_/2), (lx - w_/2, ly + h_/2)])
ZONES = {'字幕': [(850, 1160), (1710, 1160), (1710, 1300), (850, 1300)], '来源': [(1880, 1360), (2491, 1360), (2491, 1410), (1880, 1410)]}
HOST = ((294, 1138), 221)
S = 4
def mask(poly):
    m = np.zeros((1440 // S + 200, 2560 // S + 200), np.uint8)
    cv2.fillPoly(m, [((np.array(poly) / S) + 100).astype(np.int32)], 1); return m
frame = mask([(0, 0), (2560, 0), (2560, 1440), (0, 1440)])
hostm = np.zeros_like(frame); cv2.circle(hostm, (HOST[0][0] // S + 100, HOST[0][1] // S + 100), HOST[1] // S, 1, -1)
def at(t):
    th, zc, pan = g['cam'](t)
    pr = lambda P: g['project'](P, th, zc, pan)
    scr = {}
    for k, (kind, poly) in items.items():
        if kind == 'rib':
            pts = [pr((x, y, z)) for x, y in poly for z in (0, g['RIB_H'])]
            hull = cv2.convexHull(np.array(pts, np.float32)).reshape(-1, 2)
            scr[k] = (kind, [tuple(p) for p in hull])
        else:
            scr[k] = (kind, [pr((x, y, g['CARD_T'] if kind == 'card' else 0)) for x, y in poly])
    ms = {k: mask(p) for k, (kind, p) in scr.items()}
    out = []
    keys = list(scr)
    for i, a in enumerate(keys):
        ka = scr[a][0]; A = ms[a].sum()
        if A == 0: continue
        vis = (ms[a] & frame).sum() / A
        if ka != 'card' and vis < 0.98: out.append(f'{a} 出画 {100 - vis * 100:.0f}%')
        if ka == 'card' and vis < 0.5: out.append(f'{a} 大半出画（{vis * 100:.0f}% 在画内）')
        for zn, zp in ZONES.items():
            ov = (ms[a] & mask(zp)).sum()
            if ov and ka != 'card': out.append(f'{a} 压到{zn} {ov * S * S}px²')
            if ov and ka == 'card' and zn == '来源': out.append(f'{a} 压到来源')
        ovh = (ms[a] & hostm).sum() / A
        if ovh > 0.05 and ka != 'card': out.append(f'{a} 被主持人圆窗挡 {ovh * 100:.0f}%')
        for b in keys[i + 1:]:
            kb = scr[b][0]
            if ka == 'card' and kb == 'card':
                ov = (ms[a] & ms[b]).sum()
                if ov * S * S > 400: out.append(f'{a} × {b} 卡压卡 {ov * S * S}px²')
                continue
            if 'rib' in (ka, kb) and 'card' in (ka, kb): continue
            if ka == 'rib' and kb == 'rib': continue
            if (a.split('-')[0] == b.split('-')[0]) and 'ann' in (a + b) and 'card' in (ka, kb): continue
            ov = (ms[a] & ms[b]).sum()
            if ov * S * S > 400:
                out.append(f'{a} × {b} 重叠 {ov * S * S}px²')
    return out, scr
for t in [float(x) for x in (sys.argv[1:] or ['1.4', '3.0', '5.2', '8.0'])]:
    out, scr = at(t)
    print(f'--- t={t}: ' + ('无冲突' if not out else ''))
    for o in out: print('   ', o)
    print('    卡中心:', ' '.join(f"{k}({np.mean([p[0] for p in v[1]]):.0f},{np.mean([p[1] for p in v[1]]):.0f})" for k, v in scr.items() if v[0] == 'card'))
