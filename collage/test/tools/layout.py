"""定版式和时间（都按 24 fps 的偶数帧排，动画一拍二），写 work/layout.json。make_assets.py 和 build_html.py 都读它。"""
import json
import math
import re

from fontTools.ttLib import TTCollection
from PIL import ImageFont

FPS = 24
f = lambda n: round(n / FPS - 0.002, 4)  # 帧 → 秒（提前 2 ms，保证落在这一帧上，不被四舍五入推到下一帧）

CHARTER = "/System/Library/Fonts/Supplemental/Charter.ttc"

# 口播（voice.py 产出的时长）和起点
vo = json.load(open("assets/vo/vo.json"))
vo_d = {k: v["dur"] for k, v in vo.items()}
vo_start = {"v1": 2.60, "v2": 5.45, "v3": 8.2, "v4": 11.85, "v5": 14.95, "v6": 19.75}
cap_text = {"v1": "1966年 国会改了最低工资法", "v2": "头一回准老板拿小费抵工资", "v3": "我们来看原文 最多抵最低工资的一半",
            "v4": "如今联邦最低工资是7.25美元", "v5": "小费员工的现金时薪 1991年起就停在2.13美元", "v6": "可到了加州 得先付足州最低工资 小费不许抵"}
cap_style = {"v1": "ink", "v2": "ink", "v3": "ink", "v4": "ink", "v5": "ink", "v6": "white"}

# "$2.13" 的字形尺寸（Charter Bold 300 px），给手绘圈定位
col = TTCollection(CHARTER, lazy=True)
fnt = col.fonts[3]
upm = fnt["head"].unitsPerEm
asc, desc = fnt["hhea"].ascent, -fnt["hhea"].descent
font = ImageFont.truetype(CHARTER, 300, index=3)
num_w = font.getlength("$2.13")
bb = font.getbbox("$2.13", anchor="ls")  # 相对基线
# CSS line-height=300px 时基线到行框顶的距离
base = (300 - (asc + desc) * 300 / upm) / 2 + asc * 300 / upm
glyph_mid = base + (bb[1] + bb[3]) / 2
glyph_h = bb[3] - bb[1]

card2 = {"x": 3880, "y": 1700, "w": 1040, "h": 700}
num_x, num_y = card2["x"] + 60, card2["y"] + 170
ccx, ccy = num_x + num_w / 2, num_y + glyph_mid
rx, ry = num_w / 2 + 60, glyph_h / 2 + 45
cpad = 40
circle = {"center": [ccx, ccy], "rx": rx, "ry": ry, "start_deg": -115, "sweep_deg": 395, "spiral": 0.06,
          "width": round(8 / 1.28, 2), "draw_steps": 13,
          "origin": [round(ccx - rx * 1.12 - cpad), round(ccy - ry * 1.12 - cpad)],
          "size": [round(2 * (rx * 1.12 + cpad)), round(2 * (ry * 1.12 + cpad))]}

# 推近：焦点 = 圈心，推近后落到画面 (1500, 620)，1.28 倍
s1 = 1.28
cam_c = [2560, 1440]
cam_push = [ccx - 1500 / s1, ccy - 620 / s1]

# 法条页裁切：第 2 目标行中心最后停在 y=700，开头低 221 px（原片 B 实测上滑 15.4%H）
K = 6.0
html = open("work/p830_bbox.html").read().split("</page>")[0]
words = [(float(a), float(b), float(c), float(d), w) for a, b, c, d, w in
         re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', html)]
l1 = sorted([w for w in words if abs(w[1] - 362.2) < 0.6], key=lambda w: w[0])
l2 = sorted([w for w in words if abs(w[1] - 372.1) < 0.6], key=lambda w: w[0])
but = [w for w in l1 if w[4] == "but"][0]
rate = [w for w in l2 if w[4].startswith("rate")][0]
fifty = [w for w in l2 if w[4] == "50"][0]
slide = 221
y_mid2 = (372.1 + 381.1) / 2
crop_y0 = int(round(y_mid2 * K - 700 - slide))
crop_x0 = int(round((94.5 + 410) / 2 * K - 1280))
X = lambda pt: pt * K - crop_x0
Y = lambda pt: pt * K - crop_y0
yb = (371.2 + 372.1) / 2
bright = [[X(but[0]) - 5, Y(360.9)], [X(l1[-1][2]) + 10, Y(360.9)], [X(l1[-1][2]) + 10, Y(yb)], [X(rate[2]) + 5, Y(yb)],
          [X(rate[2]) + 5, Y(382.4)], [X(l2[0][0]) - 10, Y(382.4)], [X(l2[0][0]) - 10, Y(yb)], [X(but[0]) - 5, Y(yb)]]
bar_h = 0.8 * 9.9 * K
bar_cy = Y(372.1 + 0.56 * 9.0)
ref_steps = [48.4, 51.5, 35.2, 24.1, 17.7, 13.3, 10.8, 8.4, 6.9, 5.3, 4.0, 3.3, 2.8, 1.2, 0.9]
cum, slide_steps = 0.0, []
for k, st in enumerate(ref_steps):
    cum += st * slide / sum(ref_steps)
    slide_steps.append([f(194 + 2 * k) - f(192), round(-cum, 1)])
slide_steps[-1][1] = -slide
doc = {"slide_steps": slide_steps, "crop_x0": crop_x0, "crop_y0": crop_y0, "crop_h": 1440 + slide + 1, "slide": slide,
       "bright": [[round(a, 1), round(b, 1)] for a, b in bright],
       "bar": {"x": round(X(fifty[0]) - 6, 1), "w": round(X(rate[2] - 2.4) - X(fifty[0]) + 12, 1), "y": round(bar_cy - bar_h / 2, 1), "h": round(bar_h, 1)}}

# 甩镜：华盛顿 → 加州，一拍二；先 3 步加速，3 步最快，再每步 ×0.8 减速
X0, Y0 = 0, 1900
pin_dc = (9183, 2850)
pin_ca = (1450, 2560)
Z = 1.5  # 地图放大 1.5 倍显示（原片 clipC 的地图字很大）
tx0, ty0 = 1280 - Z * (pin_dc[0] - X0), 720 - Z * (pin_dc[1] - Y0)
tx1, ty1 = 1280 - Z * (pin_ca[0] - X0), 720 - Z * (pin_ca[1] - Y0)
steps = [110, 290, 600, 820, 860, 860, 820] + [700 * 0.8 ** k for k in range(13)]
tot = sum(steps)
steps = [s * (tx1 - tx0) / tot for s in steps]
whip_f0 = 488
cum, seq = 0.0, []
for k, s in enumerate(steps):
    cum += s
    p = cum / (tx1 - tx0)
    seq.append({"t": f(whip_f0 + 2 * (k + 1)), "x": round(tx0 + cum, 1), "y": round(ty0 + (ty1 - ty0) * p, 1), "blur": abs(s) > 675})
seq[-1]["x"], seq[-1]["y"] = tx1, ty1

y3 = Y0 + (1220 - ty1) / Z
P0, P1, P2, P3 = (1060, 2156), (1765, 2156), (1755, 2822), (1755 + (y3 - 2822) / 0.833, y3)
path = [[x - X0, y - Y0] for x, y in (P0, P1, P2, P3)]

lay = {
    "fps": FPS, "duration": f(590),
    "title": ["小费为什么", "越给越多"], "ai_label": "AI 生成配音", "map_label": "加州",
    "labels": ["小费抵扣", "联邦最低工资", "小费员工现金时薪", "2009 年起", "1991 年起"],
    "scenes": {"title": [0, f(60)], "board": [f(60), f(470)], "doc": [f(192), f(280)], "map": [f(470), f(590)]},
    "t": {"type0": f(6), "year0": f(60), "clipH": f(68), "clipA": f(76), "pan": [f(120), f(148)], "photo": f(150),
          "arrow": [f(158), f(172)], "cutC": f(280), "card1": f(280), "card2": f(364), "push": [f(372), f(394)],
          "circle": [f(436), f(462)], "slide": [f(192), f(222)], "dim": f(196), "brush": [f(222), f(274)],
          "whip0": f(whip_f0), "dash": [f(530), f(538), f(546), f(554)], "maplabel": f(556)},
    "cam": {"A": [0, 0], "B": [1340, 0], "C": cam_c, "push": [round(cam_push[0], 1), round(cam_push[1], 1)], "push_s": s1},
    "photo": {"x": 3080, "y": 220, "w": 720, "h": 795},
    "card1": {"x": 2760, "y": 1700, "w": 960, "h": 700}, "card2": card2,
    "num": {"x": num_x, "y": num_y, "w": round(num_w, 1), "glyph_mid": round(glyph_mid, 1), "glyph_h": glyph_h},
    "arrow": {"origin": [2420, 540], "size": [700, 450], "start": [2470, 930], "ctrl": [2700, 600], "end": [3050, 650],
              "head_len": 62, "width": 8, "draw_steps": 7},
    "circle": circle, "doc": doc,
    "map": {"zoom": Z, "tiles": [[0, 2650], [2650, 5300], [5300, 7950], [7950, 10600]], "blur_px": 4, "h": 1750,
            "start": [tx0, ty0], "end": [tx1, ty1], "whip": seq, "path": path, "dash": [round(110 / Z, 1), round(40 / Z, 1)], "dash_w": round(46 / Z, 1), "label_fs": round(120 / Z, 1),
            "label": [round((300 - tx1) / Z, 1), round((560 - ty1) / Z, 1)]},
    "pin": {"d": 300, "head_scale": 0.58, "head_top_margin": 34, "shadow_dx": -40, "shadow_dy": 45, "shadow_sigma": 26,
            "shadow_opacity": 0.4},
    "vo": [{"id": k, "start": vo_start[k], "dur": round(vo_d[k], 3)} for k in sorted(vo_start)],
    "captions": [{"id": k, "text": cap_text[k], "start": vo_start[k], "dur": round(vo_d[k] + 0.15, 3), "style": cap_style[k]} for k in sorted(vo_start)],
    "sfx": {"keys": [f(6 + 2 * k) for k in range(9)] + [f(60 + 2 * k) for k in range(4)],
            "taps": [f(76), f(150), f(364)], "whoosh": [f(whip_f0 + 2)],
            "marker": [[f(222), 2.17]], "pen": [[f(158), 0.583], [f(436), 1.083]]},
}
json.dump(lay, open("work/layout.json", "w"), indent=1, ensure_ascii=False)
print("num_w", num_w, "glyph_h", glyph_h, "base", base, "circle", circle["origin"], circle["size"])
print("doc", doc)
print("whip", [(s["t"], s["x"], s["blur"]) for s in seq])
