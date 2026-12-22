"""按 work/layout.json 写出 HyperFrames 工程：index.html + compositions/{title,board,doc,map,caps}.html。
所有动画都一拍二（12 fps 跳一次），和原片 A–D 四段实测一致。"""
import json

from fontTools.ttLib import TTFont

L = json.load(open("work/layout.json"))
T = L["t"]
SC = L["scenes"]
INK, PAPER, RED, HL = "#15120F", "#F7F7EC", "#E8492F", "#F6FC22"  # 荧光黄按原片 D 两处实测均值
GSAP = '<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>'
Q_JS = """const Q = (name, dur) => { const e = gsap.parseEase(name); const n = Math.max(1, Math.round(dur * 12));
        return p => e(Math.min(1, Math.floor(p * n + 1e-6) / n)); };"""
FONTS = """
    @font-face { font-family: "SongBlack"; src: url("assets/fonts/SongtiSC-Black-sub.ttf"); }
    @font-face { font-family: "SongBold"; src: url("assets/fonts/SongtiSC-Bold-sub.ttf"); }
    @font-face { font-family: "PFMed"; src: url("assets/fonts/PingFangSC-Medium-sub.ttf"); }
    @font-face { font-family: "CharterB"; src: url("assets/fonts/Charter-Bold-sub.ttf"); }
    @font-face { font-family: "Hand"; src: url("assets/fonts/HannotateSC-Bold-sub.ttf"); }"""
r = lambda x: round(x, 4)


def pop(sel, t, js):
    """进场：出现即 105%，0.25 秒 power2.out 落回 100%（一拍二，3 步）。说明书 §5 的写法。"""
    js.append(f'tl.set("{sel}", {{ opacity: 1 }}, {r(t)});')
    js.append(f'tl.fromTo("{sel}", {{ scale: 1.05 }}, {{ scale: 1, duration: 0.25, ease: Q("power2.out", 0.25), immediateRender: false }}, {r(t)});')


def seq_imgs(prefix, n_draw, t0, t_end, js):
    """手绘线：画出过程每 1/12 秒换一张，画完 3 张轮播（12 fps）直到 t_end。"""
    step = 1 / 12
    cur = None
    k = 0
    t = t0
    while t < t_end - 1e-6:
        name = f"{prefix}-d{k}" if k < n_draw else f"{prefix}-b{(k - n_draw) % 3}"
        if cur:
            js.append(f'tl.set("#{cur}", {{ opacity: 0 }}, {r(t)});')
        js.append(f'tl.set("#{name}", {{ opacity: 1 }}, {r(t)});')
        cur = name
        k += 1
        t += step
    return [f"{prefix}-d{i}" for i in range(n_draw)] + [f"{prefix}-b{i}" for i in range(3)]


def comp(cid, body, style, js):
    return f"""<template>
  <style>{FONTS}
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
{style}
  </style>
  <div id="root" data-composition-id="{cid}" data-width="2560" data-height="1440">
{body}
  </div>
  <script>
    (function () {{
      {Q_JS}
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join('      ' + l for l in js).strip()}
      window.__timelines["{cid}"] = tl;
    }})();
  </script>
</template>
"""


# ---------------- S1 片名卡 ----------------
s0 = SC["title"][0]
chars = list(L["title"][0]) + list(L["title"][1])
spans1 = "".join(f'<span id="tc{i}" class="ch">{c}</span>' for i, c in enumerate(L["title"][0]))
spans2 = "".join(f'<span id="tc{i + len(L["title"][0])}" class="ch">{c}</span>' for i, c in enumerate(L["title"][1]))
js = []
for i in range(len(chars)):
    js.append(f'tl.set("#tc{i}", {{ opacity: 1 }}, {r(T["type0"] + i / 12 - s0)});')
title_html = comp("title", f"""    <div class="paper"></div>
    <img id="t-photo" src="assets/img/photo_sue.jpg" alt="">
    <div id="t-l1" class="tline">{spans1}</div>
    <div id="t-l2" class="tline">{spans2}</div>""", f"""    .paper {{ position: absolute; inset: 0; background: {PAPER}; }}
    #t-photo {{ position: absolute; left: 1660px; top: 250px; width: 720px; height: 795px; }}
    .tline {{ position: absolute; left: 102px; font-family: "SongBlack"; font-size: 260px; line-height: 260px; color: {INK}; white-space: nowrap; }}
    #t-l1 {{ top: 270px; }} #t-l2 {{ top: 570px; }}
    .ch {{ opacity: 0; }}""", js)

# ---------------- S2 + S4 大纸面 ----------------
b0 = SC["board"][0]
lt = lambda t: r(t - b0)
cam = L["cam"]
ph, c1, c2, nm = L["photo"], L["card1"], L["card2"], L["num"]
ar, ci = L["arrow"], L["circle"]
js = []
# 1966 打字
for i in range(4):
    js.append(f'tl.set("#yr{i}", {{ opacity: 1 }}, {lt(T["year0"] + i / 12)});')
pop("#b-clipH", lt(T["clipH"]), js)
pop("#b-clipA", lt(T["clipA"]), js)
js.append(f'tl.fromTo("#cam", {{ x: 0 }}, {{ x: {-cam["B"][0]}, duration: {r(T["pan"][1] - T["pan"][0])}, ease: Q("power2.inOut", {r(T["pan"][1] - T["pan"][0])}), immediateRender: false }}, {lt(T["pan"][0])});')
pop("#b-photo", lt(T["photo"]), js)
arrow_ids = seq_imgs("ar", ar["draw_steps"], lt(T["arrow"][0]), lt(SC["doc"][0]), js)
# 硬切到 C 区
js.append(f'tl.set("#cam", {{ x: {-cam["C"][0]}, y: {-cam["C"][1]} }}, {lt(T["cutC"])});')
pop("#b-card1", lt(T["card1"]), js)
pop("#b-card2", lt(T["card2"]), js)
js.append(f'tl.set("#b-card1-in", {{ opacity: 0.6 }}, {lt(T["card2"])});')
js.append(f'tl.set("#b-card1-in", {{ opacity: 0.2 }}, {lt(T["card2"] + 1 / 24)});')
s = cam["push_s"]
pd = r(T["push"][1] - T["push"][0])
js.append(f'tl.fromTo("#cam", {{ x: {-cam["C"][0]}, y: {-cam["C"][1]}, scale: 1 }}, {{ x: {r(-cam["push"][0] * s)}, y: {r(-cam["push"][1] * s)}, scale: {s}, duration: {pd}, ease: Q("power2.inOut", {pd}), immediateRender: false }}, {lt(T["push"][0])});')
circle_ids = seq_imgs("ci", ci["draw_steps"], lt(T["circle"][0]), lt(SC["board"][1]), js)

imgs_ar = "\n".join(f'        <img id="{i}" class="hand" src="assets/hand/{i.replace("ar-", "arrow_")}.png" alt="">' for i in arrow_ids)
imgs_ci = "\n".join(f'        <img id="{i}" class="hand" src="assets/hand/{i.replace("ci-", "circle_")}.png" alt="">' for i in circle_ids)
year = "".join(f'<span id="yr{i}" class="ch">{c}</span>' for i, c in enumerate("1966"))
board_html = comp("board", f"""    <div id="cam">
      <div id="b-year">{year}</div>
      <img id="b-clipH" class="clipimg" src="assets/img/clip_header.png" alt="">
      <img id="b-clipA" class="clipimg" src="assets/img/clip_act.png" alt="">
      <div id="b-photo"><img src="assets/img/photo_sue.jpg" alt=""><div class="lab">小费抵扣</div></div>
      <div id="b-arrow">
{imgs_ar}
      </div>
      <div id="b-card1" class="card"><div id="b-card1-in"><div class="lab">联邦最低工资</div><div class="num">$7.25</div><div class="small">2009 年起</div></div></div>
      <div id="b-card2" class="card"><div class="lab">小费员工现金时薪</div><div class="num">$2.13</div><div class="small">1991 年起</div></div>
      <div id="b-circle">
{imgs_ci}
      </div>
    </div>""", f"""    #cam {{ position: absolute; left: 0; top: 0; width: 5120px; height: 2880px; background: {PAPER}; transform-origin: 0 0; }}
    .ch {{ opacity: 0; }}
    #b-year {{ position: absolute; left: 102px; top: 250px; font-family: "CharterB"; font-size: 480px; line-height: 480px; color: {INK}; }}
    .clipimg {{ position: absolute; opacity: 0; mix-blend-mode: multiply; transform-origin: 50% 50%; }}
    #b-clipH {{ left: 1330px; top: 330px; }}
    #b-clipA {{ left: 700px; top: 800px; width: 1750px; }}
    #b-photo {{ position: absolute; left: {ph["x"]}px; top: {ph["y"]}px; width: {ph["w"]}px; opacity: 0; transform-origin: 50% 50%; }}
    #b-photo img {{ display: block; width: {ph["w"]}px; height: {ph["h"]}px; }}
    .lab {{ font-family: "SongBold"; font-size: 80px; line-height: 80px; color: {INK}; white-space: nowrap; }}
    #b-photo .lab {{ margin-top: 35px; }}
    #b-arrow {{ position: absolute; left: {ar["origin"][0]}px; top: {ar["origin"][1]}px; width: {ar["size"][0]}px; height: {ar["size"][1]}px; }}
    #b-circle {{ position: absolute; left: {ci["origin"][0]}px; top: {ci["origin"][1]}px; width: {ci["size"][0]}px; height: {ci["size"][1]}px; }}
    .hand {{ position: absolute; left: 0; top: 0; opacity: 0; }}
    .card {{ position: absolute; background: #FFFFFD; opacity: 0; transform-origin: 50% 50%; }}
    #b-card1 {{ left: {c1["x"]}px; top: {c1["y"]}px; width: {c1["w"]}px; height: {c1["h"]}px; }}
    #b-card2 {{ left: {c2["x"]}px; top: {c2["y"]}px; width: {c2["w"]}px; height: {c2["h"]}px; }}
    .card .lab {{ position: absolute; left: 60px; top: 50px; }}
    .card .num {{ position: absolute; left: 60px; top: 170px; font-family: "CharterB"; font-size: 300px; line-height: 300px; color: {INK}; white-space: nowrap; }}
    .card .small {{ position: absolute; left: 60px; top: 560px; font-family: "SongBold"; font-size: 48px; line-height: 48px; color: {INK}; }}
    #b-card1-in {{ position: absolute; inset: 0; }}""", js)

# ---------------- S3 文件聚焦 ----------------
d0 = SC["doc"][0]
D = L["doc"]
poly = ", ".join(f"{x}px {y}px" for x, y in D["bright"])
js = []
sd = r(T["slide"][1] - T["slide"][0])
for t_, y_ in D["slide_steps"]:
    js.append(f'tl.set("#d-page", {{ y: {y_} }}, {r(t_)});')
js.append(f'tl.set("#d-dim", {{ opacity: 0.45 }}, {r(T["dim"] - d0)});')
js.append(f'tl.set("#d-dim", {{ opacity: 0.9 }}, {r(T["dim"] - d0 + 1 / 24)});')
bd = r(T["brush"][1] - T["brush"][0])
js.append(f'tl.fromTo("#d-bar", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {bd}, ease: Q("none", {bd}), immediateRender: false }}, {r(T["brush"][0] - d0)});')
bar = D["bar"]
doc_html = comp("doc", f"""    <div class="white"></div>
    <div id="d-page">
      <img id="d-img" src="assets/img/doc830.jpg" alt="">
      <div id="d-dim"></div>
      <img id="d-bright" src="assets/img/doc830.jpg" alt="">
      <div id="d-bar"></div>
    </div>""", f"""    .white {{ position: absolute; inset: 0; background: #FDFDFD; }}
    #d-page {{ position: absolute; left: 0; top: 0; width: 2560px; height: {D["crop_h"]}px; }}
    #d-page img {{ position: absolute; left: 0; top: 0; width: 2560px; height: {D["crop_h"]}px; }}
    #d-dim {{ position: absolute; inset: 0; background: #FDFDFD; opacity: 0; }}
    #d-bright {{ clip-path: polygon({poly}); }}
    #d-bar {{ position: absolute; left: {bar["x"]}px; top: {bar["y"]}px; width: {bar["w"]}px; height: {bar["h"]}px; background: {HL};
      mix-blend-mode: multiply; transform-origin: 0 50%; transform: scaleX(0); }}""", js)
# #d-bar 的初始 scaleX(0) 写在 CSS 里会和 GSAP 冲突，改成在脚本外 gsap.set
doc_html = doc_html.replace(" transform-origin: 0 50%; transform: scaleX(0); }", " transform-origin: 0 50%; }")
doc_html = doc_html.replace('const tl = gsap.timeline({ paused: true });', 'gsap.set("#d-bar", { scaleX: 0 });\n      const tl = gsap.timeline({ paused: true });')

# ---------------- S5 地图 + 定位针 + 甩镜 + 红虚线 ----------------
m0 = SC["map"][0]
M = L["map"]
js = []
for st in M["whip"]:
    js.append(f'tl.set("#m-band", {{ x: {st["x"]}, y: {st["y"]} }}, {r(st["t"] - m0)});')
prev = False
for st in M["whip"]:
    if st["blur"] != prev:
        js.append(f'tl.set(".tb", {{ opacity: {1 if st["blur"] else 0} }}, {r(st["t"] - m0)});')
        prev = st["blur"]
if prev:
    js.append(f'tl.set(".tb", {{ opacity: 0 }}, {r(M["whip"][-1]["t"] - m0)});')
P = M["path"]
segs = []
for i in range(3):
    (x0, y0), (x1, y1) = P[i], P[i + 1]
    ln = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
    segs.append((x0, y0, x1, y1, ln))
    ta, tb = T["dash"][i], T["dash"][i + 1]
    n = round((tb - ta) * 12)
    for k in range(1, n + 1):
        js.append(f'tl.set("#mk{i}p", {{ attr: {{ "stroke-dashoffset": {r(ln * (1 - k / n))} }} }}, {r(ta + (k - 1) / 12 - m0)});')
pop("#m-label", r(T["maplabel"] - m0), js)
span = lambda a, b: (max(0, a - 2), min(M["tiles"][-1][1], b + 2))
tiles = "\n".join(f'      <img class="tile" src="assets/map/t{i}.jpg" style="left:{span(a, b)[0]}px; width:{span(a, b)[1] - span(a, b)[0]}px" alt="">' for i, (a, b) in enumerate(M["tiles"]))
tiles_b = "\n".join(f'      <img class="tile tb" src="assets/map/t{i}_b.jpg" style="left:{span(a, b)[0]}px; width:{span(a, b)[1] - span(a, b)[0]}px" alt="">' for i, (a, b) in enumerate(M["tiles"]))
masks = "\n".join(f'          <mask id="mk{i}" maskUnits="userSpaceOnUse" x="0" y="0" width="2300" height="1750"><path id="mk{i}p" d="M {a} {b} L {c} {d}" stroke="#fff" stroke-width="{round(90 / M["zoom"], 1)}" fill="none" stroke-dasharray="{r(ln)} {r(ln)}" stroke-dashoffset="{r(ln)}"/></mask>' for i, (a, b, c, d, ln) in enumerate(segs))
paths = "\n".join(f'        <path d="M {a} {b} L {c} {d}" stroke="{RED}" stroke-width="{M["dash_w"]}" stroke-dasharray="{M["dash"][0]} {M["dash"][1]}" fill="none" mask="url(#mk{i})"/>' for i, (a, b, c, d, ln) in enumerate(segs))
map_html = comp("map", f"""    <div id="m-band">
{tiles}
{tiles_b}
      <svg id="m-svg" width="2300" height="1750" viewBox="0 0 2300 1750">
        <defs>
{masks}
        </defs>
{paths}
      </svg>
      <div id="m-label">{L["map_label"]}</div>
    </div>
    <img id="m-pin" src="assets/img/pin_sue.png" alt="">""", f"""    #root {{ background: #F6EED1; }}
    #m-band {{ position: absolute; left: 0; top: 0; width: {M["tiles"][-1][1]}px; height: {M["h"]}px; }}
    .tile {{ position: absolute; top: 0; height: {M["h"]}px; }}
    .tb {{ opacity: 0; }}
    #m-svg {{ position: absolute; left: 0; top: 0; }}
    #m-label {{ position: absolute; left: {M["label"][0]}px; top: {M["label"][1]}px; font-family: "Hand"; font-size: {M["label_fs"]}px; line-height: {M["label_fs"]}px; color: {RED}; opacity: 0; transform-origin: 50% 50%; }}
    #m-pin {{ position: absolute; left: 960px; top: 400px; width: 640px; height: 640px; }}""", js)
map_html = map_html.replace('const tl = gsap.timeline({ paused: true });', f'gsap.set("#m-band", {{ x: {M["start"][0]}, y: {M["start"][1]}, scale: {M["zoom"]}, transformOrigin: "0 0" }});\n      const tl = gsap.timeline({{ paused: true }});')

# ---------------- 字幕 + AI 标识 ----------------
pf = TTFont("assets/fonts/PingFangSC-Medium-sub.ttf")
upm = pf["head"].unitsPerEm
asc, desc = pf["hhea"].ascent, -pf["hhea"].descent
fs, lh = 60, 84
base_off = (lh - (asc + desc) * fs / upm) / 2 + asc * fs / upm
cap_top = round(0.93 * 1440 - base_off, 1)
caps = []
js = []
for c in L["captions"]:
    cls = "cap ink" if c["style"] == "ink" else "cap white"
    caps.append(f'    <div id="cap-{c["id"]}" class="clip {cls}" data-start="{c["start"]}" data-duration="{c["dur"]}" data-track-index="1" data-layout-allow-caption-zone><span>{c["text"]}</span></div>')
caps_html = comp("caps", f"""    <div id="ai" class="clip" data-start="0" data-duration="3" data-track-index="2"><span>{L["ai_label"]}</span></div>
""" + "\n".join(caps), f"""    .cap {{ position: absolute; left: 0; width: 2560px; top: {cap_top}px; height: {lh}px; text-align: center; font-family: "PFMed"; font-size: {fs}px; line-height: {lh}px; letter-spacing: 1px; }}
    .cap.ink span {{ color: {INK}; }}
    .cap.white span {{ color: #FFFFFF; -webkit-text-stroke: 4px #0C0D0F; paint-order: stroke fill; }}
    #ai {{ position: absolute; left: 60px; top: 44px; font-family: "PFMed"; font-size: 37px; line-height: 44px; color: {INK}; opacity: 0.75; }}""", js)

open("compositions/title.html", "w").write(title_html)
open("compositions/board.html", "w").write(board_html)
open("compositions/doc.html", "w").write(doc_html)
open("compositions/map.html", "w").write(map_html)
open("compositions/caps.html", "w").write(caps_html)

dur = L["duration"]
host = lambda cid, a, b, z, tr: f'      <div id="{cid}" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{a}" data-duration="{r(b - a)}"\n        data-track-index="{tr}" data-track-kind="graphics" data-width="2560" data-height="1440" style="z-index:{z}"></div>'
vo = "\n".join(f'      <audio id="vo-{v["id"]}" class="clip" src="assets/vo/{v["id"]}.wav" data-start="{v["start"]}" data-duration="{v["dur"]}" data-track-index="10" data-volume="1"></audio>' for v in L["vo"])
index = f"""<!doctype html>
<html lang="zh-CN" data-resolution="landscape-1440p">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=2560, height=1440" />
    {GSAP}
    <style>
      /* 拼贴讲解风格试样：小费为什么越给越多。数字和版式来自 ../STYLE.md，事实和素材出处见 SOURCES.md */
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 2560px; height: 1440px; overflow: hidden; background: {PAPER}; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="2560" data-height="1440">
{host("title", *SC["title"], 4, 1)}
{host("board", *SC["board"], 1, 2)}
{host("doc", *SC["doc"], 3, 3)}
{host("map", *SC["map"], 2, 4)}
      <div id="caps" data-composition-id="caps" data-composition-src="compositions/caps.html" data-start="0" data-duration="{dur}"
        data-track-index="6" data-track-kind="captions" data-width="2560" data-height="1440" style="z-index:8"></div>
      <!-- 克隆声配音，每句一条（video-toolkit voice.py 产出） -->
{vo}
      <!-- 音效：本地合成（打字机按键、纸张轻拍、甩镜风声、荧光笔、记号笔），比人声低 12 dB 以上 -->
      <audio id="sfx" class="clip" src="assets/sfx.wav" data-start="0" data-duration="{dur}" data-track-index="11" data-volume="1"></audio>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
open("index.html", "w").write(index)
print("cap_top", cap_top, "ok")
