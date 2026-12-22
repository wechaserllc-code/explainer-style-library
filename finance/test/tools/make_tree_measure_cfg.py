"""生成 measure_tree.py 的配置：我们的帧（卡的四个角、环的初始椭圆、量环时要挖掉的彩带和连线都按镜头模型算）和原作参考帧（720p 手量的角点）。
用法: python3 -I tools/make_tree_measure_cfg.py <我们的帧.png> <原作帧.png> <场景内秒> > work/xxx.cfg.json
"""
import runpy, io, contextlib, json, sys, numpy as np
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    g = runpy.run_path(__import__('os').path.dirname(__import__('os').path.abspath(__file__)) + '/build_tree.py')
frame, ref, t = sys.argv[1], sys.argv[2], float(sys.argv[3])
th, zc, pan = g['cam'](t)
pr = lambda P: g['project'](P, th, zc, pan)
def grow(pts, k=1.1):
    pts = np.array(pts, float); c = pts.mean(0); return (c + (pts - c) * k).tolist()
def pct(pts, W, H):
    return [[round(x / W * 100, 2), round(y / H * 100, 2)] for x, y in pts]
ours = {"path": frame, "cards": {}}
names = {"c1": "商品毛利", "c4": "净销售额", "c3": "会员费", "c2": "运营开支", "c5": "净利润"}
for c in g['CARDS']:
    if c[0] not in names: continue
    cx, cy = g['POS'][c[0]]; cw, chh = c[5], c[6]
    q = [pr((cx + dx, cy + dy, g['CARD_T'])) for dx, dy in ((-cw/2, -chh/2), (cw/2, -chh/2), (cw/2, chh/2), (-cw/2, chh/2))]
    ours.setdefault("quads", {})[names[c[0]]] = pct(q, 2560, 1440)
# 环、主持人圆窗的 ROI（我们和原作同一个位置附近）
c0 = pr((0, 0, 0)); rx = 520
ours["ring"] = [round(c0[0] / 25.6, 2), round(c0[1] / 14.4, 2), 28.8, 0.63, 25.0]
ours["host"] = [[0, 60], [24, 60], [24, 100], [0, 100]]
# 量环时挖掉彩带和从环出发的连线（按镜头模型投影，放宽一点）
import math, cv2
exc = []
for rid, cid in g['RIBBONS']:
    cx, cy = g['POS'][cid]; L0 = math.hypot(cx, cy); ux, uy = cx / L0, cy / L0
    r0, hw = g['RING_EDGE'] - 60, g['RIB_W'] / 2 + 40
    poly = [(ux * r0 - uy * hw, uy * r0 + ux * hw), (ux * (r0 + 400) - uy * hw, uy * (r0 + 400) + ux * hw), (ux * (r0 + 400) + uy * hw, uy * (r0 + 400) - ux * hw), (ux * r0 + uy * hw, uy * r0 - ux * hw)]
    pts = [pr((x, y, z)) for x, y in poly for z in (0, g['RIB_H'] + 20)]
    exc.append(pct(cv2.convexHull(np.array(pts, np.float32)).reshape(-1, 2).tolist(), 2560, 1440))
for l in g['LINKS']:
    if l[1] == 'ring':
        cx, cy = g['POS'][l[2]]; L0 = math.hypot(cx, cy); ux, uy = cx / L0, cy / L0; r0, hw = g['RING_EDGE'] - 40, 40
        poly = [(ux * r0 - uy * hw, uy * r0 + ux * hw), (ux * (r0 + 300) - uy * hw, uy * (r0 + 300) + ux * hw), (ux * (r0 + 300) + uy * hw, uy * (r0 + 300) - ux * hw), (ux * r0 + uy * hw, uy * r0 - ux * hw)]
        exc.append(pct([pr((x, y, 0)) for x, y in poly], 2560, 1440))
ours["ring_exclude"] = exc
# 原作（720p 手量的角点）
R = {"专家会议": [(295, 58), (483, 4), (588, 127), (398, 180)], "国会": [(53, 139), (212, 95), (297, 195), (140, 238)], "监护委员会": [(862, 218), (1092, 155), (1216, 298), (990, 364)]}
refc = {"path": ref, "quads": {k: pct(v, 1280, 720) for k, v in R.items()}}
refc["ring"] = [52.0, 49.7, 28.1, 0.63, 25.4]
refc["host"] = [[0, 60], [24, 60], [24, 100], [0, 100]]
json.dump({"ours": ours, "ref": refc}, sys.stdout, ensure_ascii=False, indent=1)
