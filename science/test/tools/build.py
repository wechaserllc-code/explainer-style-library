"""生成试样的全部 HyperFrames 文件（index.html + compositions/*.html）。改数字只改这里，再跑一遍。
题目：地球上有多少只蚂蚁（Schultheiss 等 2022 PNAS），约 21 秒，2560x1440，30fps。
场景：S1 分层插画冷开场（路线 B）→ 融化变形 → S2 跷跷板（米黄 ③）→ 前景叶子擦除 → S3 圆柱柱状图（紫 ②）。
用法: python3 -I build.py <项目目录>
"""
import json
import math
import os
import re
import sys

ROOT = sys.argv[1]
W, H = 2560, 1440

# ---------------- 时间轴（全片秒） ----------------
VO = json.load(open(os.path.join(ROOT, "assets/vo/vo.json")))
VO_START = {"v1": 0.25, "v2": 2.75, "v3": 7.05, "v4": 10.45, "v5": 11.85, "v6": 14.85, "v7": 17.85}
MELT0, MELT_DUR = 4.55, 0.9          # 融化：旧场景 0.9 秒化到底（原片 6.85–7.75 实测）；画面由 tools/bake_melt.py 离线烤好
S1_END = MELT0 + MELT_DUR            # 5.45
S2_START = MELT0
SWITCH = 11.52                       # S3 入场动画（标题条、蚂蚁柱）的时间起点，修补前就是 S2→S3 的切点
WIPE0, WIPE_DUR = 11.20, 0.5         # 叶子擦除：0.5 秒（原片 C3 2.70–3.15 实测物件在画面里 0.45 秒）
S2_END = WIPE0 + WIPE_DUR            # 叶子扫完，旧场景才走完
S3_START = WIPE0                     # 新场景从叶子一进画就垫在后面
TOTAL = 21.3

CAPS = [  # (起, 止, 文字)：按配音开口和句中停顿（silencedetect −35 dB）切
    (0.25, 2.55, "地球上，有两亿亿只蚂蚁"),
    (2.75, 5.30, "我们把它们全部晒干、只称碳"),
    (5.44, 6.95, "大约1200万吨"),
    (7.05, 10.30, "比全世界的野生鸟类和哺乳动物加起来还重"),
    (10.45, 11.45, "它们赢了"),
    (11.85, 13.10, "可放到人类旁边"),
    (13.21, 14.70, "它们只有五分之一"),
    (14.85, 16.20, "而一只蚂蚁晒干"),
    (16.32, 17.70, "才一毫克出头"),
    (17.85, 19.05, "这么小的东西"),
    (19.13, 20.60, "怎么会这么多？"),
]

FONTS = """
    @font-face { font-family: "YuantiB"; src: url("assets/fonts/YuantiSC-Bold-sub.ttf"); font-weight: 700; }
    @font-face { font-family: "RoundB"; src: url("assets/fonts/ArialRoundedMTBold.ttf"); font-weight: 700; }
"""

# ---------------- 颜色（说明书第 4 节 + 本次在 kf10 上复取） ----------------
ANT_L, ANT_M, ANT_D, ANT_LEG = "#c75a3f", "#a6402e", "#7a2b22", "#5e1f1a"
EYE = "#2a0f14"


def f(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


# ---------------- 角色 SVG ----------------
def hero_svg(p, w=360):
    """圆滚滚的蚂蚁（说明书第 8 节组件 1）：大圆头、圆腹，两颗点眼，三色平涂（暗色整块 → 中间色偏左上 → 亮色更偏左上），
    受光边一道浅色边，不描边。viewBox 360x280，脚底 y=262。可动的部分：#{p}-eyes（眨眼）、#{p}-ant1/#{p}-ant2（触角）、#{p}-head（歪头）。"""
    h = w * 280 / 360

    def tri(cid, cx, cy, rx, ry):
        return (f'<clipPath id="{p}-{cid}"><ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"/></clipPath>'
                f'<g clip-path="url(#{p}-{cid})"><ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{ANT_D}"/>'
                f'<ellipse cx="{cx - rx * 0.1:.1f}" cy="{cy - ry * 0.12:.1f}" rx="{rx * 0.92:.1f}" ry="{ry * 0.88:.1f}" fill="{ANT_M}"/>'
                f'<ellipse cx="{cx - rx * 0.38:.1f}" cy="{cy - ry * 0.45:.1f}" rx="{rx * 0.5:.1f}" ry="{ry * 0.42:.1f}" fill="{ANT_L}"/></g>')
    return f'''<svg viewBox="0 0 360 280" width="{w}" height="{h:.0f}" style="overflow:visible">
  <ellipse cx="185" cy="264" rx="150" ry="15" fill="rgba(40,10,40,0.22)"/>
  <g stroke-linecap="round" stroke-linejoin="round" fill="none">
    <path d="M178 190 Q140 214 112 262" stroke="{ANT_LEG}" stroke-width="11"/>
    <path d="M200 194 Q196 228 186 262" stroke="{ANT_LEG}" stroke-width="11"/>
    <path d="M220 190 Q252 220 262 262" stroke="{ANT_LEG}" stroke-width="11"/>
    <path d="M186 192 Q160 226 146 262" stroke="{ANT_D}" stroke-width="12"/>
    <path d="M210 194 Q222 230 226 262" stroke="{ANT_D}" stroke-width="12"/>
    <path d="M228 188 Q270 210 296 258" stroke="{ANT_D}" stroke-width="12"/>
  </g>
  {tri("gc", 108, 172, 94, 80)}
  {tri("tc", 206, 170, 44, 37)}
  <g id="{p}-head">
    <g id="{p}-ant1" stroke="{ANT_M}" stroke-width="10" stroke-linecap="round" fill="none">
      <path d="M252 62 Q236 20 204 16"/><circle cx="204" cy="16" r="9" fill="{ANT_M}" stroke="none"/></g>
    <g id="{p}-ant2" stroke="{ANT_M}" stroke-width="10" stroke-linecap="round" fill="none">
      <path d="M290 56 Q304 14 334 10"/><circle cx="334" cy="10" r="9" fill="{ANT_M}" stroke="none"/></g>
    {tri("hc", 274, 120, 72, 70)}
    <path d="M214 98 A72 70 0 0 1 262 51" stroke="#e98a63" stroke-width="5" fill="none" stroke-linecap="round"/>
    <g id="{p}-eyes">
      <ellipse cx="262" cy="112" rx="9" ry="12" fill="{EYE}"/><circle cx="265" cy="107" r="3" fill="#fff"/>
      <ellipse cx="300" cy="108" rx="9" ry="12" fill="{EYE}"/><circle cx="303" cy="103" r="3" fill="#fff"/>
    </g>
  </g>
</svg>'''


def mini_ant(p, flip=False):
    """路上的小蚂蚁：54x34，朝右走（flip 朝左）。"""
    t = ' transform="translate(54 0) scale(-1 1)"' if flip else ""
    return f'''<g{t}><g stroke="{ANT_LEG}" stroke-width="3" stroke-linecap="round" fill="none">
<path d="M20 18 L12 31"/><path d="M26 18 L26 32"/><path d="M31 18 L40 31"/><path d="M42 12 Q48 2 54 2"/></g>
<ellipse cx="13" cy="17" rx="12" ry="9" fill="{ANT_D}"/><ellipse cx="11.5" cy="15.5" rx="10.5" ry="7.8" fill="{ANT_M}"/><ellipse cx="9" cy="13" rx="5" ry="3.6" fill="{ANT_L}"/>
<ellipse cx="27" cy="17" rx="6" ry="5" fill="{ANT_D}"/><ellipse cx="26.4" cy="16.4" rx="5" ry="4.2" fill="{ANT_M}"/>
<circle cx="40" cy="15" r="8" fill="{ANT_D}"/><circle cx="39" cy="14" r="7" fill="{ANT_M}"/><circle cx="37.4" cy="12" r="3.2" fill="{ANT_L}"/></g>'''


def penguin_svg(w=170):
    h = w * 230 / 190
    return f'''<svg viewBox="0 0 190 230" width="{w}" height="{h:.0f}" style="overflow:visible">
  <ellipse cx="95" cy="222" rx="80" ry="10" fill="rgba(60,40,10,0.2)"/>
  <ellipse cx="66" cy="216" rx="22" ry="10" fill="#e0782f"/><ellipse cx="124" cy="216" rx="22" ry="10" fill="#e0782f"/>
  <ellipse cx="95" cy="120" rx="78" ry="98" fill="#1d2140"/>
  <ellipse cx="88" cy="112" rx="72" ry="92" fill="#2d3259"/>
  <ellipse cx="66" cy="74" rx="34" ry="40" fill="#3f4680"/>
  <ellipse cx="22" cy="136" rx="16" ry="44" fill="#1d2140" transform="rotate(14 22 136)"/>
  <ellipse cx="168" cy="136" rx="16" ry="44" fill="#1d2140" transform="rotate(-14 168 136)"/>
  <ellipse cx="100" cy="146" rx="50" ry="64" fill="#e9ecf5"/><ellipse cx="94" cy="140" rx="40" ry="54" fill="#ffffff"/>
  <g id="peng-eyes"><circle cx="76" cy="70" r="8" fill="#ffffff"/><circle cx="118" cy="70" r="8" fill="#ffffff"/>
  <circle cx="78" cy="71" r="4" fill="#111"/><circle cx="120" cy="71" r="4" fill="#111"/></g>
  <path d="M86 84 L110 84 L98 100 Z" fill="#f59a3c" stroke="#f59a3c" stroke-width="6" stroke-linejoin="round"/>
</svg>'''


def elephant_svg(w=300):
    h = w * 250 / 330
    L, M, D = "#aab2e4", "#8b94cf", "#6a73ad"
    return f'''<svg viewBox="0 0 330 250" width="{w}" height="{h:.0f}" style="overflow:visible">
  <ellipse cx="165" cy="242" rx="150" ry="11" fill="rgba(60,40,10,0.2)"/>
  <g fill="{D}"><rect x="62" y="160" width="40" height="80" rx="18"/><rect x="190" y="160" width="40" height="80" rx="18"/></g>
  <ellipse cx="150" cy="140" rx="112" ry="80" fill="{D}"/>
  <ellipse cx="142" cy="132" rx="104" ry="74" fill="{M}"/>
  <ellipse cx="110" cy="104" rx="52" ry="32" fill="{L}"/>
  <g fill="{M}"><rect x="92" y="168" width="40" height="72" rx="18"/><rect x="220" y="168" width="40" height="72" rx="18"/></g>
  <path d="M42 120 Q20 130 24 150" stroke="{D}" stroke-width="8" stroke-linecap="round" fill="none"/>
  <path d="M286 120 Q318 150 306 200 Q302 214 292 206" stroke="{D}" stroke-width="30" stroke-linecap="round" fill="none"/>
  <path d="M284 118 Q314 148 302 196" stroke="{M}" stroke-width="24" stroke-linecap="round" fill="none"/>
  <circle cx="258" cy="96" r="62" fill="{D}"/><circle cx="252" cy="90" r="58" fill="{M}"/><circle cx="236" cy="70" r="26" fill="{L}"/>
  <ellipse cx="212" cy="104" rx="40" ry="52" fill="{D}"/><ellipse cx="208" cy="100" rx="32" ry="44" fill="#b7a3df"/>
  <g id="ele-eye"><circle cx="276" cy="80" r="8" fill="#1f2240"/><circle cx="278" cy="77" r="2.6" fill="#fff"/></g>
</svg>'''


def human_svg(w=180):
    h = w * 300 / 200
    return f'''<svg viewBox="0 0 200 300" width="{w}" height="{h:.0f}" style="overflow:visible">
  <ellipse cx="100" cy="292" rx="82" ry="10" fill="rgba(20,0,40,0.35)"/>
  <g fill="#2d3259"><rect x="66" y="210" width="30" height="82" rx="14"/><rect x="104" y="210" width="30" height="82" rx="14"/></g>
  <rect x="44" y="118" width="112" height="118" rx="50" fill="#b5531d"/>
  <rect x="40" y="114" width="112" height="114" rx="48" fill="#eb6623"/>
  <ellipse cx="74" cy="146" rx="22" ry="20" fill="#f48a4c"/>
  <rect x="22" y="128" width="28" height="86" rx="14" fill="#c4521b"/><rect x="150" y="128" width="28" height="86" rx="14" fill="#c4521b"/>
  <circle cx="100" cy="72" r="50" fill="#d9946a"/><circle cx="96" cy="68" r="47" fill="#f2b58c"/><circle cx="82" cy="54" r="20" fill="#f7c9a6"/>
  <path d="M52 66 Q54 20 102 20 Q146 22 150 64 Q128 44 100 46 Q72 46 52 66 Z" fill="#2d3259"/>
  <g id="hum-eyes"><ellipse cx="84" cy="78" rx="6" ry="8" fill="#22152a"/><ellipse cx="118" cy="78" rx="6" ry="8" fill="#22152a"/></g>
</svg>'''


def hex_label(id_, color, digits, suffix="", width=300, height=138, digit_px=90, suffix_px=52, dark=None):
    """数值标签（组件 3）：圆角六边形，数字是里程表式滚动的一列列数字（Arial Rounded MT Bold），后缀用圆体。
    返回 (html, 每列数字的 (id, 目标数字) 列表)。"""
    dark = dark or color
    hw = width
    k = height * 0.32
    pts = f"{k:.0f},0 {hw - k:.0f},0 {hw},{height / 2:.0f} {hw - k:.0f},{height} {k:.0f},{height} 0,{height / 2:.0f}"
    cols, html_digits = [], []
    lh = digit_px * 1.1
    for i, ch in enumerate(digits):
        if ch.isdigit():
            cid = f"{id_}-d{i}"
            strip = "".join(f"<span>{n}</span>" for n in range(10))
            html_digits.append(f'<span class="odo" data-layout-allow-overflow style="height:{lh:.0f}px"><span class="strip" id="{cid}">{strip}</span></span>')
            cols.append((cid, int(ch)))
        else:
            html_digits.append(f'<span class="odo-ch">{ch}</span>')
    suf = f'<span class="hex-suf" style="font-size:{suffix_px}px">{suffix}</span>' if suffix else ""
    html = f'''<div id="{id_}" class="hex" style="width:{hw}px;height:{height}px">
  <svg class="hex-bg" width="{hw}" height="{height}" viewBox="0 0 {hw} {height}" style="overflow:visible">
    <polygon points="{pts}" fill="{color}" stroke="{color}" stroke-width="18" stroke-linejoin="round"/>
    <polygon points="{pts}" transform="translate(0 {height - 6}) scale(1 0.045)" fill="{dark}"/>
  </svg>
  <div class="hex-txt" style="font-size:{digit_px}px;line-height:{lh:.0f}px">{''.join(html_digits)}{suf}</div>
</div>'''
    return html, cols, lh


HEX_CSS = """
    .hex { position: absolute; }
    .hex-bg { position: absolute; left: 0; top: 0; }
    .hex-txt { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 2px;
      font-family: "RoundB", sans-serif; color: #fff; font-variant-numeric: tabular-nums; }
    .odo { display: inline-block; overflow: hidden; vertical-align: middle; }
    .odo .strip { display: flex; flex-direction: column; }
    .odo .strip span { display: block; text-align: center; }
    .odo-ch { display: inline-block; }
    .hex-suf { font-family: "YuantiB", sans-serif; margin-left: 10px; position: relative; top: 4px; }
"""


def roll_js(cols, lh, at, step=0.15):
    """里程表滚动：每跳一档 0.15 秒（0.12 秒滑过去 + 0.03 秒停一下），各列同时开始（说明书第 5 节）。"""
    out = []
    for cid, n in cols:
        for k in range(1, n + 1):
            t0 = at + (k - 1) * step
            out.append(f'tl.to("#{cid}", {{ y: {-k * lh:.0f}, duration: 0.12, ease: "power2.out" }}, {t0:.3f});')
    return "\n".join(out)


def pop_js(sel, at, peak=1.11, origin="50% 50%"):
    """弹出（说明书第 5 节，原片实测）：从中心 scale 0 放大，0.23 秒主动作冲过头 11%，再 0.3 秒回弹到位
    （第 2 轮按原片三个窗口实测改：过冲 10.8/11.1/11.6%，回到最终宽度 ±1% 用 0.30–0.33 秒）。"""
    return (f'tl.fromTo("{sel}", {{ scale: 0, transformOrigin: "{origin}" }}, {{ scale: {peak}, duration: 0.23, ease: "power1.out" }}, {at:.3f});\n'
            f'tl.to("{sel}", {{ scale: 1, duration: 0.3, ease: "sine.inOut" }}, {at + 0.23:.3f});')


def expand_js(sel, at):
    """数值标签（组件 3）：先横向展开 scaleX 0→1，0.25 秒。"""
    return f'tl.fromTo("{sel}", {{ scaleX: 0, transformOrigin: "50% 50%" }}, {{ scaleX: 1, duration: 0.25, ease: "power2.out" }}, {at:.3f});'


def breathe_js(sel, t0, t1, amp=0.02, period=2.5, origin="50% 100%"):
    """呼吸：1.00↔1.02，一个来回 2.5 秒（组件 1）。"""
    n = max(1, int((t1 - t0) / (period / 2)) - 1)
    return (f'tl.set("{sel}", {{ transformOrigin: "{origin}" }}, {t0:.3f});\n'
            f'tl.to("{sel}", {{ scaleY: {1 + amp}, scaleX: {1 - amp * 0.4:.4f}, duration: {period / 2}, ease: "sine.inOut", yoyo: true, repeat: {n} }}, {t0:.3f});')


def blink_js(sel, times):
    out = []
    for t in times:
        out.append(f'tl.to("{sel}", {{ scaleY: 0.1, transformOrigin: "50% 50%", duration: 0.07, ease: "power1.in" }}, {t:.3f});')
        out.append(f'tl.to("{sel}", {{ scaleY: 1, duration: 0.08, ease: "power1.out" }}, {t + 0.07:.3f});')
    return "\n".join(out)


def twitch_js(sel, times, deg, origin):
    out = []
    for t in times:
        out.append(f'tl.to("{sel}", {{ rotation: {deg}, svgOrigin: "{origin}", duration: 0.16, ease: "power2.out" }}, {t:.3f});')
        out.append(f'tl.to("{sel}", {{ rotation: 0, svgOrigin: "{origin}", duration: 0.3, ease: "sine.inOut" }}, {t + 0.16:.3f});')
    return "\n".join(out)


def scene(cid, css, body, js, comment):
    js = "\n".join(re.sub(r"^tl\.set\((.*), 0(?:\.0+)?\);$", r"gsap.set(\1);", ln) for ln in js.split("\n"))
    return f'''<template>
  <!-- {comment} -->
  <style>
    {FONTS}
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    {css}
  </style>
  <div id="root" data-composition-id="{cid}" data-width="{W}" data-height="{H}">
{body}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
{js}
      window.__timelines["{cid}"] = tl;
    }})();
  </script>
</template>
'''


# ======================= S1 分层插画冷开场 =======================
def build_s1():
    D = S1_END
    # 蚁丘：抠好的图 1860x835，按 0.634 缩放放在画面正中偏下（地面空地上）
    hill_w, hill_h = 1180, 1180 * 835 / 1860
    hill_x, hill_y = 1280 - hill_w / 2, 1150 - hill_h
    # 洞口（原图坐标 → 画面坐标）：左下洞、右下洞
    s = hill_w / 1860
    holeL = (hill_x + 654 * s, hill_y + 485 * s)
    holeR = (hill_x + 1238 * s, hill_y + 565 * s)
    hero_w = 330
    hero_x, hero_y = 1280 - hero_w * 0.52, hill_y + 22 - hero_w * 262 / 360  # 脚踩在丘顶
    # 两队小蚂蚁：屏外 → 丘脚 → 洞口，匀速；开场时已经排满一路
    trails = [
        {"pts": [(-140, 1330), (520, 1205), (holeL[0] - 40, holeL[1] + 120), holeL], "flip": False, "n": 11, "T": 6.2},
        {"pts": [(2720, 1350), (2050, 1230), (holeR[0] + 60, holeR[1] + 120), holeR], "flip": True, "n": 11, "T": 6.0},
    ]
    ants_svg, ants_js = [], []
    k = 0
    for tr in trails:
        P = tr["pts"]
        seg = [math.dist(P[i], P[i + 1]) for i in range(len(P) - 1)]
        L = sum(seg)
        cums = [0.0]
        for sl in seg:
            cums.append(cums[-1] + sl / L)

        def pos(fr):
            for i in range(len(seg)):
                if fr <= cums[i + 1] + 1e-9:
                    u = (fr - cums[i]) / (cums[i + 1] - cums[i])
                    return P[i][0] + (P[i + 1][0] - P[i][0]) * u, P[i][1] + (P[i + 1][1] - P[i][1]) * u
            return P[-1]

        def sc(y):  # 离镜头越近越大（透视）
            return 0.75 + 0.55 * (y - 900) / 450
        for j in range(tr["n"]):
            aid = f"s1-ant{k}"
            k += 1
            fr = j / tr["n"]
            ants_svg.append(f'<g id="{aid}"><g id="{aid}-w">{mini_ant(aid, tr["flip"])}</g></g>')
            t = 0.0
            x0, y0 = pos(fr)
            ants_js.append(f'tl.set("#{aid}", {{ x: {x0:.0f}, y: {y0:.0f}, scale: {sc(y0):.3f}, opacity: 1 }}, 0);')
            while t < D:
                nxt = min(c for c in cums if c > fr + 1e-9)
                t1 = t + (nxt - fr) * tr["T"]
                x1, y1 = pos(nxt)
                ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
                ang = ang - 180 if tr["flip"] else ang
                ants_js.append(f'tl.set("#{aid}-w", {{ rotation: {ang:.1f}, transformOrigin: "27px 17px" }}, {t:.3f});')
                ants_js.append(f'tl.to("#{aid}", {{ x: {x1:.0f}, y: {y1:.0f}, scale: {sc(y1):.3f}, duration: {t1 - t:.3f}, ease: "none" }}, {t:.3f});')
                t, fr, x0, y0 = t1, nxt, x1, y1
                if fr >= 1 - 1e-9 and t < D:   # 钻进洞：0.12 秒缩小变淡，0.15 秒后从屏外重新出发
                    ants_js.append(f'tl.to("#{aid}", {{ opacity: 0, scale: {sc(y1) * 0.6:.3f}, duration: 0.12 }}, {t:.3f});')
                    t += 0.15
                    fr = 0.0
                    x0, y0 = pos(0.0)
                    ants_js.append(f'tl.set("#{aid}", {{ x: {x0:.0f}, y: {y0:.0f}, scale: {sc(y0):.3f}, opacity: 1 }}, {t:.3f});')
            # 走路的小颠簸
            ants_js.append(f'tl.fromTo("#{aid}-w", {{ y: 0 }}, {{ y: -3, duration: 0.11, ease: "sine.inOut", yoyo: true, repeat: {int(D / 0.11)} }}, {0.037 * k:.3f});')

    motes = []
    motes_js = []
    for i, (x, y, r) in enumerate([(380, 520, 7), (760, 330, 5), (1050, 610, 6), (1460, 380, 8), (1830, 560, 5), (2140, 300, 7), (2350, 700, 6)]):
        motes.append(f'<circle id="s1-mote{i}" cx="{x}" cy="{y}" r="{r}" fill="#fffbe0"/>')
        motes_js.append(f'tl.fromTo("#s1-mote{i}", {{ x: 0, y: 0, opacity: 0.55 }}, {{ x: {18 + 6 * i}, y: {-70 - 10 * (i % 3)}, duration: {D}, ease: "none" }}, 0);')
        motes_js.append(f'tl.to("#s1-mote{i}", {{ opacity: 0.95, duration: 0.8, ease: "sine.inOut", yoyo: true, repeat: 5 }}, {0.2 * i:.2f});')

    # 融化：tools/bake_melt.py 把旧场景最后一帧（4.533 秒，不带字幕）离线烤成 27 张带透明的 WebP（软边波浪上沿 +
    # 旧画面跟着波浪扭曲、往下流、在底边挤扁），这里按帧号一张张亮：第 k 张只在 k/30 秒前后各半帧内显示。
    # 上沿形状和时长照旧（原片 B 6.85–7.78 逐帧量：波峰先慢后快、约 0.92 秒到底；波谷几乎匀速、约 0.55 秒到底）。
    melt = json.load(open(os.path.join(ROOT, "assets/img/melt/melt.json")))
    assert abs(melt["t0"] - MELT0) < 1e-6 and abs(melt["dur"] - MELT_DUR) < 1e-6
    seq = [f'<img id="s1-m{f_["k"]}" class="s1-mf" src="assets/img/melt/{f_["file"]}" alt="" style="top:{f_["top"]}px;height:{f_["h"]}px" />'
           for f_ in melt["frames"]]
    half = 0.5 / melt["fps"]
    melt_js = [f'tl.set("#s1-sink", {{ opacity: 0 }}, {MELT0:.4f});']
    for f_ in melt["frames"]:
        melt_js.append(f'tl.set("#s1-m{f_["k"]}", {{ opacity: 1 }}, {f_["t"] - half:.4f});')
        melt_js.append(f'tl.set("#s1-m{f_["k"]}", {{ opacity: 0 }}, {f_["t"] + half:.4f});')

    hero = hero_svg("s1h", hero_w)
    css = f"""
    #s1-melt, #s1-seq {{ position: absolute; inset: 0; }}
    .s1-mf {{ position: absolute; left: 0; width: {W}px; opacity: 0; }}
    #s1-sink, #s1-bgl, #s1-midl, #s1-fgl {{ position: absolute; inset: 0; }}
    #s1-bgl img {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
    #s1-hill {{ position: absolute; left: {hill_x:.0f}px; top: {hill_y:.0f}px; width: {hill_w:.0f}px; height: {hill_h:.0f}px; }}
    #s1-hero {{ position: absolute; left: {hero_x:.0f}px; top: {hero_y:.0f}px; width: {hero_w}px; }}
    #s1-ants, #s1-motes {{ position: absolute; left: 0; top: 0; overflow: visible; }}
    #s1-leaf {{ position: absolute; left: 0; top: 560px; width: 940px; height: 880px; }}
    #s1-flower {{ position: absolute; left: 1710px; top: 780px; width: 700px; height: 660px; }}
"""
    body = f'''    <div id="s1-melt"><div id="s1-sink">
      <div id="s1-bgl"><img id="s1-bg" src="assets/img/bg_graded.png" alt="" /></div>
      <div id="s1-midl">
        <img id="s1-hill" src="assets/img/hill.png" alt="" />
        <svg id="s1-ants" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(ants_svg)}</svg>
        <div id="s1-hero">{hero}</div>
      </div>
      <div id="s1-fgl">
        <img id="s1-leaf" src="assets/img/fg_leaf.png" alt="" />
        <img id="s1-flower" src="assets/img/fg_flower.png" alt="" />
        <svg id="s1-motes" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(motes)}</svg>
      </div>
    </div></div>
    <div id="s1-seq">
      {(chr(10) + "      ").join(seq)}
    </div>'''
    js = "\n".join([
        "// 镜头：慢推约 0.5%/秒 + 横漂；三层速度不同＝视差（远 0.27%/s、中 0.51%/s、近 1.0%/s）",
        f'tl.fromTo("#s1-bgl", {{ scale: 1.03, x: 15, transformOrigin: "50% 60%" }}, {{ scale: 1.045, x: -15, duration: {D}, ease: "none" }}, 0);',
        f'tl.fromTo("#s1-midl", {{ scale: 1.0, x: 0, transformOrigin: "50% 70%" }}, {{ scale: 1.028, x: -60, duration: {D}, ease: "none" }}, 0);',
        f'tl.fromTo("#s1-fgl", {{ scale: 1.0, x: 0, transformOrigin: "50% 85%" }}, {{ scale: 1.055, x: -120, duration: {D}, ease: "none" }}, 0);',
        "// 局部待机：主角呼吸、眨眼、触角抖；花摆、叶子晃；花粉漂",
        breathe_js("#s1-hero", 0, D),
        blink_js("#s1h-eyes", [1.45, 3.95]),
        twitch_js("#s1h-ant1", [0.7, 2.6, 4.2], -10, "252 62"),
        twitch_js("#s1h-ant2", [1.1, 3.2], 9, "290 56"),
        f'tl.fromTo("#s1h-head", {{ rotation: -2, svgOrigin: "250 170" }}, {{ rotation: 3, svgOrigin: "250 170", duration: 1.6, ease: "sine.inOut", yoyo: true, repeat: 2 }}, 0.3);',
        f'tl.fromTo("#s1-flower", {{ rotation: -1.6, transformOrigin: "69% 100%" }}, {{ rotation: 1.6, duration: 1.4, ease: "sine.inOut", yoyo: true, repeat: 3 }}, 0);',
        f'tl.fromTo("#s1-leaf", {{ rotation: 0.6, transformOrigin: "0% 100%" }}, {{ rotation: -0.8, duration: 2.2, ease: "sine.inOut", yoyo: true, repeat: 1 }}, 0);',
        *motes_js,
        "// 小蚂蚁两队",
        *ants_js,
        "// 融化变形转场（组件 11，按原片 B 6.85–7.75 实测）：4.55 秒起藏起活的场景，换成离线烤好的逐帧图（软边、旧画面跟着波浪扭曲往下流）",
        *melt_js,
    ])
    return scene("s1", css, body, js, "S1 分层插画冷开场（路线 B）：背景、蚁丘、前景三层 Seedream 图 + SVG 主角和小蚂蚁；结尾 0.9 秒融化露出 S2")


# ======================= S2 跷跷板（米黄 ③） =======================
def build_s2():
    D = S2_END - S2_START          # 7.15：叶子扫完才走
    LW = leaf_wipe()
    o = S2_START                   # 全片时间 → 本场时间：t - o
    PX, PY = 1280, 880             # 支点
    hero_w = 300
    pile_w, pile_h = 600, 300
    pile_cx = -470
    hero_left = pile_cx - hero_w * 0.5
    hero_top = -31 - pile_h + 26 - hero_w * 262 / 360
    lab_html, lab_cols, lab_lh = hex_label("s2-lab", "#da1bab", "1200", "万吨", width=430, dark="#a80f84")
    th = math.radians(-8)
    endL = (PX + pile_cx * math.cos(th), PY + pile_cx * math.sin(th))
    css = f"""
    #s2-cw {{ position: absolute; inset: 0; clip-path: url(#s2-wclip); }}
    #s2-bg {{ position: absolute; inset: 0; background: #fbfeb9; }}
    #s2-floor {{ position: absolute; left: {PX - 300}px; top: {PY + 186}px; width: 600px; height: 60px; border-radius: 50%; background: #efe99c; }}
    #s2-pivot {{ position: absolute; left: {PX}px; top: {PY}px; width: 0; height: 0; }}
    #s2-fulcrum {{ position: absolute; left: -150px; top: -10px; }}
    #s2-plank {{ position: absolute; left: 0; top: 0; width: 0; height: 0; }}
    #s2-board {{ position: absolute; left: -760px; top: -32px; }}
    #s2-pile {{ position: absolute; left: {pile_cx - pile_w / 2:.0f}px; top: {-31 - pile_h + 8}px; width: {pile_w}px; height: {pile_h}px; }}
    #s2-hero {{ position: absolute; left: {hero_left:.0f}px; top: {hero_top:.0f}px; width: {hero_w}px; }}
    #s2-peng {{ position: absolute; left: {300 - 110}px; top: {-31 - 220 * 230 / 190 + 10:.0f}px; width: 220px; }}
    #s2-ele {{ position: absolute; left: {570 - 190}px; top: {-31 - 380 * 250 / 330 + 10:.0f}px; width: 380px; }}
    #s2-labwrap {{ position: absolute; left: {endL[0] - 215:.0f}px; top: {endL[1] + 70:.0f}px; }}
    #s2-name {{ position: absolute; left: {PX + 520 - 420}px; top: {PY + 60}px; width: 840px; text-align: center;
      font-family: "YuantiB", sans-serif; font-size: 50px; color: #c4762f; }}
    #s2-title {{ position: absolute; left: 0; top: 100px; width: {W}px; height: 104px; display: flex; justify-content: center; }}
    #s2-title-bar {{ height: 104px; padding: 0 46px; border-radius: 6px; background: #eb2853; box-shadow: inset 0 -4px 0 #b81d40;
      display: flex; align-items: center; font-family: "YuantiB", sans-serif; font-size: 48px; color: #fff; letter-spacing: 2px; }}
    .s2-walker {{ position: absolute; left: 0; top: -76px; width: 70px; height: 44px; }}
    {HEX_CSS}
"""
    board = f'''<svg id="s2-board" width="1520" height="64" viewBox="0 0 1520 64" style="overflow:visible">
      <rect x="0" y="0" width="1520" height="64" rx="32" fill="#4c1a99"/>
      <rect x="0" y="0" width="1520" height="52" rx="26" fill="#6b2acc"/>
      <rect x="24" y="6" width="1472" height="12" rx="6" fill="#8d55e8"/></svg>'''
    fulcrum = '''<svg id="s2-fulcrum" width="300" height="200" viewBox="0 0 300 200" style="overflow:visible">
      <path d="M150 10 L285 190 L15 190 Z" fill="#7d3bd6" stroke="#7d3bd6" stroke-width="26" stroke-linejoin="round"/>
      <path d="M150 10 L285 190 L150 190 Z" fill="#5b22b0" stroke="#5b22b0" stroke-width="26" stroke-linejoin="round"/>
      <path d="M150 12 L22 184" stroke="#9a62ea" stroke-width="8" stroke-linecap="round"/>
      <circle cx="150" cy="12" r="26" fill="#f7e182"/><circle cx="146" cy="8" r="14" fill="#fbf0b0"/></svg>'''
    body = f'''    <svg width="0" height="0" style="position:absolute"><defs><clipPath id="s2-wclip" clipPathUnits="userSpaceOnUse"><path id="s2-wcp" transform="{LW["T0"]}" d="{LW["below_d"]}"/></clipPath></defs></svg>
    <div id="s2-cw">
    <div id="s2-bg"></div>
    <div id="s2-floor"></div>
    <div id="s2-pivot">
      {fulcrum}
      <div id="s2-plank">
        {board}
        <img id="s2-pile" src="assets/img/pile.png" alt="" />
        <div id="s2-hero">{hero_svg("s2h", hero_w)}</div>
        <div id="s2-peng">{penguin_svg(220)}</div>
        <div id="s2-ele">{elephant_svg(380)}</div>
        <svg class="s2-walker" id="s2-w1" viewBox="0 0 54 34" style="overflow:visible"><g id="s2-w1-f">{mini_ant("s2w1")}</g></svg>
        <svg class="s2-walker" id="s2-w2" viewBox="0 0 54 34" style="overflow:visible"><g id="s2-w2-f">{mini_ant("s2w2")}</g></svg>
      </div>
    </div>
    <div id="s2-labwrap">{lab_html}</div>
    <div id="s2-name">野生鸟类 + 哺乳动物</div>
    <div id="s2-title"><div id="s2-title-bar">谁更重？</div></div>
    </div>'''
    L = lambda t: t - o  # 全片秒 → 本场秒
    tilt = []

    def rot(a, dur, ease, at):
        tilt.append(f'tl.to("#s2-plank", {{ rotation: {a}, duration: {dur}, ease: "{ease}" }}, {at:.3f});')
    tilt.append('tl.set("#s2-plank", { rotation: -8, transformOrigin: "0px 0px" }, 0);')
    tp, te = L(7.86), L(8.70)      # 企鹅、大象落下（“野生鸟类”“哺乳动物”出口）
    rot(-5.4, 0.16, "power2.out", tp + 0.32)
    rot(-8.3, 0.36, "sine.inOut", tp + 0.48)
    rot(-8.0, 0.2, "sine.inOut", tp + 0.84)
    rot(-3.2, 0.18, "power2.out", te + 0.32)
    rot(-8.6, 0.42, "sine.inOut", te + 0.5)
    rot(-7.4, 0.25, "sine.inOut", te + 0.92)
    rot(-9.0, 0.45, "back.out(2)", te + 1.17)   # “还重”：蚂蚁这头压到底
    drop = lambda sel, t, h: (f'tl.fromTo("{sel}", {{ y: -{h} }}, {{ y: 0, duration: 0.32, ease: "power2.in" }}, {t:.3f});\n'
                              f'tl.fromTo("{sel}", {{ scaleY: 0.82, scaleX: 1.12, transformOrigin: "50% 100%" }}, {{ scaleY: 1.04, scaleX: 0.98, duration: 0.23, ease: "power2.out", immediateRender: false }}, {t + 0.32:.3f});\n'
                              f'tl.to("{sel}", {{ scaleY: 1, scaleX: 1, duration: 0.23, ease: "sine.inOut" }}, {t + 0.55:.3f});')
    walk = []
    for wid, x0, x1, t0, sp in (("s2-w1", -150, 130, 0.0, 115), ("s2-w2", 120, -140, 0.9, 100)):
        # 两只小蚂蚁在木板中段来回走（木板转，它们跟着转）；到头掉个头
        t, a, b = t0, x0, x1
        walk.append(f'tl.set("#{wid}", {{ x: {a} }}, {t:.3f});')
        walk.append(f'tl.set("#{wid}-f", {{ scaleX: {1 if b > a else -1}, y: 0, transformOrigin: "27px 17px" }}, 0);')
        while t < D:
            dur = abs(b - a) / sp
            walk.append(f'tl.to("#{wid}", {{ x: {b}, duration: {dur:.3f}, ease: "none" }}, {t:.3f});')
            walk.append(f'tl.to("#{wid}-f", {{ y: -3, duration: 0.11, ease: "sine.inOut", yoyo: true, repeat: {int(dur / 0.11) // 2 * 2 - 1} }}, {t:.3f});')
            t += dur + 1.6          # 走到头停 1.6 秒，掉头再走（第 3 轮：原片米黄图表 66.7% 的时间在动）
            a, b = b, a
            walk.append(f'tl.set("#{wid}-f", {{ scaleX: {1 if b > a else -1} }}, {t - 0.8:.3f});')
    js = "\n".join([
        "// 数据场景镜头锁死（说明书第 5 节）；动作跟着解说里的词走",
        pop_js("#s2-title-bar", L(5.55)),
        *walk,
        *tilt,
        drop("#s2-peng", tp, 900),
        drop("#s2-ele", te, 1000),
        "// 数值标签：说到“1200”时横向展开（0.25 秒），数字里程表滚动（每档 0.15 秒）",
        expand_js("#s2-lab", L(5.80)),
        roll_js(lab_cols, lab_lh, L(5.80) + 0.25),
        pop_js("#s2-name", L(9.00)),
        "// 主角：呼吸、眨眼、触角；“它们赢了”时蹦一下",
        breathe_js("#s2-hero", 0, L(10.5)),
        blink_js("#s2h-eyes", [L(6.2), L(8.95), L(10.62)]),
        twitch_js("#s2h-ant1", [L(5.9), L(6.9), L(8.1), L(9.6), L(11.0)], -10, "252 62"),
        twitch_js("#s2h-ant2", [L(6.4), L(7.5), L(8.6), L(10.1)], 9, "290 56"),
        f'tl.to("#s2-hero", {{ y: -70, scaleY: 1.08, scaleX: 0.95, transformOrigin: "50% 100%", duration: 0.22, ease: "power2.out" }}, {L(10.52):.3f});',
        f'tl.to("#s2-hero", {{ y: 0, scaleY: 1, scaleX: 1, duration: 0.2, ease: "power2.in" }}, {L(10.74):.3f});',
        f'tl.to("#s2-hero", {{ scaleY: 0.86, scaleX: 1.08, duration: 0.1, ease: "power2.out" }}, {L(10.94):.3f});',
        f'tl.to("#s2-hero", {{ scaleY: 1, scaleX: 1, duration: 0.23, ease: "back.out(2)" }}, {L(11.04):.3f});',
        "// 企鹅、大象：落下后眨眼",
        blink_js("#peng-eyes", [L(9.2), L(10.9)]),
        blink_js("#ele-eye", [L(9.9)]),
        breathe_js("#s2-ele", te + 0.8, D, amp=0.015, period=2.2),
        "// 叶子擦除（组件 9）：裁剪线跟着叶子中脉往下扫，旧场景只剩叶子下方那块；和 wipe.html 的叶子是同一串补间",
        f'tl.fromTo("#s2-wcp", {{ attr: {{ transform: "{LW["T0"]}" }} }}, {{ attr: {{ transform: "{LW["T1"]}" }}, duration: {WIPE_DUR}, ease: "{LEAF_EASE}" }}, {L(WIPE0):.3f});',
    ])
    return scene("s2", css, body, js, "S2 跷跷板（米黄 ③）：左边一堆蚂蚁和主角，右边企鹅和大象；数值标签 1200 万吨")


# ======================= S3 圆柱柱状图（紫 ②） =======================
def cylinder(id_, cx, base, w, hmax, body="#9326e1", band="#ae3cea", rim="#a447ea", inner="#7129da", shadow="#3e128a"):
    """圆柱柱状图的一根（组件 7，按 kf10 放大复取）：柱身 + 左侧 22% 亮带（右边略斜）+ 顶面（亮一圈的边 + 暗一号的内盘）+ 脚下深色椭圆。
    长高：柱身 scaleY 0→1（底边为原点），顶面跟着 y 往上走。"""
    eh = w * 0.3
    return f'''<div id="{id_}" style="position:absolute;left:{cx - w / 2 - 50:.0f}px;top:{base - hmax - eh:.0f}px;width:{w + 100:.0f}px;height:{hmax + eh * 1.6:.0f}px">
  <svg style="position:absolute;left:0;top:{hmax + eh * 0.5 - eh * 0.1:.0f}px;overflow:visible" width="{w + 100:.0f}" height="{eh * 1.2:.0f}"><ellipse cx="{(w + 100) / 2:.0f}" cy="{eh * 0.6:.0f}" rx="{w / 2 + 48:.0f}" ry="{eh * 0.6:.0f}" fill="{shadow}"/></svg>
  <svg style="position:absolute;left:50px;top:{hmax:.0f}px;overflow:visible" width="{w}" height="{eh:.0f}"><ellipse cx="{w / 2:.0f}" cy="{eh / 2:.0f}" rx="{w / 2:.0f}" ry="{eh / 2:.0f}" fill="{body}"/>
    <path d="M0 {eh / 2:.0f} A{w / 2:.0f} {eh / 2:.0f} 0 0 0 {w * 0.2:.0f} {eh * 0.93:.0f} L{w * 0.2:.0f} {eh / 2:.0f} Z" fill="{band}"/></svg>
  <div id="{id_}-body" style="position:absolute;left:50px;top:{eh / 2:.0f}px;width:{w}px;height:{hmax:.0f}px;
    background:linear-gradient(97deg,{band} 0 21%,{body} 21% 100%)"></div>
  <svg id="{id_}-top" style="position:absolute;left:50px;top:0;overflow:visible" width="{w}" height="{eh:.0f}">
    <ellipse cx="{w / 2:.0f}" cy="{eh / 2:.0f}" rx="{w / 2:.0f}" ry="{eh / 2:.0f}" fill="{rim}"/>
    <ellipse cx="{w / 2:.0f}" cy="{eh / 2 + 4:.0f}" rx="{w / 2 - 16:.0f}" ry="{eh / 2 - 12:.0f}" fill="{inner}"/></svg>
</div>''', eh


def build_s3():
    D = TOTAL - S3_START
    o = S3_START
    L = lambda t: t - o
    a = SWITCH - S3_START                   # 入场动画的起点：修补前 S3 从 SWITCH 开始，现在提前到叶子进画，动画时间不动
    W_C, BASE = 340, 1050
    AX, HX = 880, 1700
    A_H, H_H = 120, 600                     # 1200 : 6000 = 1 : 5（论文：蚂蚁约 12 Mt C，人类约 60 Mt C）
    cylA, eh = cylinder("s3-cA", AX, BASE, W_C, A_H)
    cylH, _ = cylinder("s3-cH", HX, BASE, W_C, H_H)
    labA, colsA, lh = hex_label("s3-labA", "#da1bab", "1200", width=300, dark="#a80f84")
    labH, colsH, _ = hex_label("s3-labH", "#da1bab", "6000", width=300, dark="#a80f84")
    labM, colsM, lhM = hex_label("s3-labM", "#eb6623", "1.24", "毫克", width=400, dark="#b84a14")
    hero_w = 290
    seg = []
    for i in range(1, 5):
        y = BASE - i * A_H
        seg.append(f'<svg id="s3-seg{i}" style="position:absolute;left:{HX - W_C / 2:.0f}px;top:{y - eh / 2:.0f}px;overflow:visible" width="{W_C}" height="{eh:.0f}">'
                   f'<path d="M4 {eh / 2:.0f} A{W_C / 2 - 4} {eh / 2 - 2:.0f} 0 0 0 {W_C - 4} {eh / 2:.0f}" stroke="#c88cf5" stroke-width="7" fill="none" stroke-linecap="round" opacity="0.85"/></svg>')
    css = f"""
    #s3-bg {{ position: absolute; inset: 0; background: linear-gradient(180deg, #9b1e9c 0%, #7e21a5 22%, #6420a7 40%, #501ba7 60%, #48159e 80%, #46139c 100%); }}
    #s3-title {{ position: absolute; left: 0; top: 100px; width: {W}px; height: 104px; display: flex; justify-content: center; }}
    #s3-title-bar {{ height: 104px; padding: 0 46px; border-radius: 6px; background: #eb2853; box-shadow: inset 0 -4px 0 #b81d40;
      display: flex; align-items: center; font-family: "YuantiB", sans-serif; font-size: 48px; color: #fff; letter-spacing: 2px; }}
    #s3-sub {{ position: absolute; left: 0; top: 226px; width: {W}px; text-align: center; font-family: "YuantiB", sans-serif; font-size: 44px; color: #d9a8f5; }}
    .s3-name {{ position: absolute; top: {BASE + 82}px; width: 400px; text-align: center; font-family: "YuantiB", sans-serif; font-size: 50px; color: #fff; }}
    #s3-heroA {{ position: absolute; left: {AX - hero_w * 0.5:.0f}px; top: {BASE - A_H - hero_w * 262 / 360 + 4:.0f}px; width: {hero_w}px; }}
    #s3-hum {{ position: absolute; left: {HX - 120}px; top: {BASE - H_H - 360 + 8:.0f}px; width: 240px; }}
    #s3-cam {{ position: absolute; inset: 0; }}
    #s3-q {{ position: absolute; left: {AX + 15}px; top: {BASE - A_H - 300:.0f}px; width: 120px; height: 120px; border-radius: 60px; background: #fff;
      display: flex; align-items: center; justify-content: center; font-family: "RoundB", sans-serif; font-size: 84px; color: #6b2acc; }}
    #s3-src {{ position: absolute; right: 80px; bottom: 60px; padding: 6px 18px; border-radius: 6px; background: #5b1fd1;
      font-family: "RoundB", sans-serif; font-size: 37px; color: #fff; }}
    {HEX_CSS}
"""
    body = f'''    <div id="s3-bg"></div>
    <div id="s3-cam" data-layout-allow-overflow>
    <div id="s3-title"><div id="s3-title-bar">全球干重碳（万吨）</div></div>
    <div id="s3-sub">2022 年估算</div>
    {cylA}
    {cylH}
    {"".join(seg)}
    <div id="s3-heroA">{hero_svg("s3h", hero_w)}</div>
    <div id="s3-hum">{human_svg(240)}</div>
    <div style="position:absolute;left:{AX - 150}px;top:{BASE - 69}px">{labA}</div>
    <div style="position:absolute;left:{HX - 150}px;top:{BASE - 69}px">{labH}</div>
    <div class="s3-name" id="s3-nA" style="left:{AX - 200}px">蚂蚁</div>
    <div class="s3-name" id="s3-nH" style="left:{HX - 200}px">人类</div>
    <div style="position:absolute;left:{AX + 160}px;top:{BASE - A_H - 250:.0f}px">{labM}</div>
    <div id="s3-q">?</div>
    </div>
    <div id="s3-src">PNAS 2022</div>'''
    grow = lambda id_, h, at, dur: (f'tl.fromTo("#{id_}-body", {{ scaleY: 0, transformOrigin: "50% 100%" }}, {{ scaleY: 1, duration: {dur}, ease: "power2.out" }}, {at:.3f});\n'
                                    f'tl.fromTo("#{id_}-top", {{ y: {h} }}, {{ y: 0, duration: {dur}, ease: "power2.out" }}, {at:.3f});')
    js = "\n".join([
        "// 数据场景镜头锁死；标题条和标签弹出都是 0.23 + 0.23 秒（说明书第 5 节）",
        pop_js("#s3-title-bar", a + 0.25),
        f'tl.fromTo("#s3-sub", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }}, {a + 0.5:.3f});',
        "// 蚂蚁柱：开场就长，主角骑在顶上",
        grow("s3-cA", A_H, a + 0.15, 0.6),
        f'tl.fromTo("#s3-heroA", {{ y: {A_H} }}, {{ y: 0, duration: 0.6, ease: "power2.out" }}, {a + 0.15:.3f});',
        expand_js("#s3-labA", a + 0.7), roll_js(colsA, lh, a + 0.95),
        pop_js("#s3-nA", a + 0.8),
        "// “人类”出口时长人类柱（5 倍高）",
        grow("s3-cH", H_H, L(12.42), 0.8),
        f'tl.fromTo("#s3-hum", {{ y: {H_H}, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.8, ease: "power2.out" }}, {L(12.42):.3f});',
        expand_js("#s3-labH", L(13.05)), roll_js(colsH, lh, L(13.3)),
        pop_js("#s3-nH", L(13.15)),
        "// “五分之一”：人类柱上一格一格亮出 4 条分隔线，每格正好一根蚂蚁柱高",
        *[f'tl.fromTo("#s3-seg{i}", {{ opacity: 0, scaleX: 0.6, transformOrigin: "50% 50%" }}, {{ opacity: 1, scaleX: 1, duration: 0.2, ease: "back.out(2)" }}, {L(13.9) + 0.12 * (i - 1):.3f});' for i in range(1, 5)],
        "// “一毫克出头”：主角旁边弹出 1.24 毫克",
        expand_js("#s3-labM", L(16.35)), roll_js(colsM, lhM, L(16.6)),
        "// “怎么会这么多？”：主角抬头看人类柱，问号弹出",
        f'tl.to("#s3h-head", {{ rotation: -9, svgOrigin: "250 170", duration: 0.4, ease: "power2.inOut" }}, {L(18.4):.3f});',
        pop_js("#s3-q", L(19.2)),
        f'tl.fromTo("#s3-q", {{ y: 0 }}, {{ y: -12, duration: 0.6, ease: "sine.inOut", yoyo: true, repeat: 1 }}, {L(19.75):.3f});',
        "// “而一只蚂蚁晒干”：一刀切到近景（镜头 1.4 倍对准主角和 1.24 毫克），之后锁死",
        f'tl.set("#s3-cam", {{ scale: 1.4, x: -243, y: -456, transformOrigin: "0px 0px" }}, {L(14.85):.3f});',
        "// 待机：主角和人呼吸、眨眼；触角每 1.2 秒抖一下；人轻轻左右晃",
        breathe_js("#s3-heroA", a + 0.8, D),
        'tl.set("#s3-heroA", { rotation: 0, transformOrigin: "50% 100%" }, 0);',
        *[f'tl.to("#s3-heroA", {{ rotation: 3, duration: 0.4, ease: "sine.inOut" }}, {t:.3f});\n'
          f'tl.to("#s3-heroA", {{ rotation: -3, duration: 0.6, ease: "sine.inOut" }}, {t + 0.4:.3f});\n'
          f'tl.to("#s3-heroA", {{ rotation: 0, duration: 0.3, ease: "sine.inOut" }}, {t + 1.0:.3f});' for t in [a + 0.9 + 2.4 * i for i in range(4)]],
        breathe_js("#s3-hum", L(13.3), D, period=2.8),
        f'tl.fromTo("#s3-hum", {{ rotation: -2.5, transformOrigin: "50% 100%" }}, {{ rotation: 2.5, duration: 0.8, ease: "sine.inOut", yoyo: true, repeat: {int((D - L(13.3)) / 0.8) - 1} }}, {L(13.3):.3f});',
        blink_js("#s3h-eyes", [L(13.6), L(16.4), L(19.6)]),
        blink_js("#hum-eyes", [L(14.4), L(17.2)]),
        twitch_js("#s3h-ant1", [L(12.3) + 1.2 * i for i in range(8)], -10, "252 62"),
        twitch_js("#s3h-ant2", [L(12.9) + 1.2 * i for i in range(7)], 9, "290 56"),
    ])
    return scene("s3", css, body, js, "S3 圆柱柱状图（紫 ②）：蚂蚁 1200 万吨 vs 人类约 6000 万吨（干重碳），标题条 + 数值标签 + 圆柱")


# ======================= 叶子擦除转场（组件 9） =======================
# 原片 C3 2.70–3.15（钞票卷）逐帧量（60fps）：物件斜着横跨画面、整体往下掉（看得见的部分从右上移到左下），
# 最多挡住 32% 画面，边缘清楚；新场景在它身后（上方）一路露出来：露出 1% 在 2.93 秒、50% 在 3.11、90% 在 3.23。
# 我们：一片扁平矢量绿叶（叶片 2520×700 + 叶柄 520，三色平涂 + 受光边 + 中脉叶脉），斜 22°→27°、往左飘 120 px，
# 0.5 秒 power1.in（二次方加速）从画面上方掉到下方。S2 套 clipPath，裁剪线就是叶子中脉（两头顺切线延长到画外），
# 和叶子用同一串 translate/rotate 补间，换场的缝永远压在叶子下面（build 时逐帧检查）。
LEAF_LP, LEAF_LB, LEAF_WD, LEAF_ARCH = 520, 2520, 700, 60     # 叶柄长、叶片长、叶片最宽、中脉拱起（px）
LEAF_LT = LEAF_LP + LEAF_LB
LEAF_A0, LEAF_A1, LEAF_DRIFT, LEAF_XMID = 22.0, 27.0, 120, 1290
LEAF_EASE = "power1.in"   # GSAP 的 power1 才是二次方（power2 是三次方，修补第 1 轮用错过：叶子晚到、挤在后半段）
LEAF_COL = {"light": "#7ccd4c", "mid": "#4fae3b", "dark": "#3a8a31", "rim": "#b8ec88", "rib": "#dcf7a8",
            "vein_u": "#a6e07a", "vein_l": "#6cc248"}


def _leaf_mid(x):            # 中脉：局部坐标 x 从叶柄头 -LT/2 到叶尖 LT/2，y 向下；中段拱起
    r = x / (LEAF_LT / 2)
    return -LEAF_ARCH * (1 - r * r)


def _leaf_n(x):              # 中脉的法向（朝 +y）
    dy = 2 * LEAF_ARCH * x / (LEAF_LT / 2) ** 2
    l_ = math.hypot(dy, 1.0)
    return -dy / l_, 1.0 / l_


def _leaf_hw(s):             # 叶片半宽：s 从叶基 0 到叶尖 1，最宽处在 s≈0.41，叶基圆、叶尖尖
    return 0.0 if s <= 0 or s >= 1 else LEAF_WD / 2 * math.sin(math.pi * s ** 0.78) ** 0.8


def _leaf_x(s):
    return -LEAF_LT / 2 + LEAF_LP + s * LEAF_LB


def _leaf_edge(side, k=1.0, inset=0.0, n=120):
    """叶片一侧的边（side=-1 上半、+1 下半），从叶基到叶尖"""
    pts = []
    for i in range(n + 1):
        s = i / n
        x = _leaf_x(s)
        w = max(_leaf_hw(s) * k - inset, 0.0)
        nx, ny = _leaf_n(x)
        pts.append((x + side * nx * w, _leaf_mid(x) + side * ny * w))
    return pts


def _leaf_strip(x0, x1, w0, w1, n=40):
    """沿中脉的一条渐变宽度的带子（叶柄、中脉）"""
    up, lo = [], []
    for i in range(n + 1):
        t = i / n
        x, w = x0 + (x1 - x0) * t, w0 + (w1 - w0) * t
        nx, ny = _leaf_n(x)
        up.append((x - nx * w, _leaf_mid(x) - ny * w))
        lo.append((x + nx * w, _leaf_mid(x) + ny * w))
    return up + lo[::-1]


def _poly_d(pts):
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z"


def _xf(pts, X, Y, A):
    c, s = math.cos(math.radians(A)), math.sin(math.radians(A))
    return [(X + c * x - s * y, Y + s * x + c * y) for x, y in pts]


_LEAF = {}


def leaf_wipe():
    """叶子的 SVG、裁剪多边形、起止 transform；逐帧检查缝线有没有露在叶子外面，并算挡住/露出的比例"""
    if _LEAF:
        return _LEAF
    mid_pts = [(_leaf_x(i / 120), _leaf_mid(_leaf_x(i / 120))) for i in range(121)]
    half_lo = _leaf_edge(+1, 0.96) + mid_pts[::-1]
    half_up = _leaf_edge(-1, 1.04) + mid_pts[::-1]
    band_lo = _leaf_edge(+1, 0.96) + _leaf_edge(+1, 0.96 * 0.82)[::-1]          # 下沿暗色带
    rim_up = _leaf_edge(-1, 1.04) + _leaf_edge(-1, 1.04, inset=7)[::-1]          # 上沿受光边 7 px
    petiole = _leaf_strip(-LEAF_LT / 2, _leaf_x(0) + 80, 15, 20)
    midrib = _leaf_strip(_leaf_x(0), _leaf_x(1) - 40, 9, 1.5, n=100)
    veins = []
    for side, col in ((-1, LEAF_COL["vein_u"]), (+1, LEAF_COL["vein_l"])):
        for i in range(7):
            s0 = 0.08 + i * 0.12
            s1, sc = min(s0 + 0.11, 0.97), s0 + 0.035
            x0, x1, xc = _leaf_x(s0), _leaf_x(s1), _leaf_x(sc)
            (n1x, n1y), (ncx, ncy) = _leaf_n(x1), _leaf_n(xc)
            w1, wc = _leaf_hw(s1) * 0.78, _leaf_hw(sc) * 0.45
            veins.append(f'<path d="M{x0:.1f} {_leaf_mid(x0):.1f} Q{xc + side * ncx * wc:.1f} {_leaf_mid(xc) + side * ncy * wc:.1f} '
                         f'{x1 + side * n1x * w1:.1f} {_leaf_mid(x1) + side * n1y * w1:.1f}" stroke="{col}"/>')
    xe = -LEAF_LT / 2
    svg = (f'<path d="{_poly_d(petiole)}" fill="{LEAF_COL["dark"]}"/>'
           f'<circle cx="{xe:.1f}" cy="{_leaf_mid(xe):.1f}" r="15" fill="{LEAF_COL["dark"]}"/>\n'
           f'        <path d="{_poly_d(half_lo)}" fill="{LEAF_COL["mid"]}"/>\n'
           f'        <path d="{_poly_d(band_lo)}" fill="{LEAF_COL["dark"]}"/>\n'
           f'        <path d="{_poly_d(half_up)}" fill="{LEAF_COL["light"]}"/>\n'
           f'        <path d="{_poly_d(rim_up)}" fill="{LEAF_COL["rim"]}"/>\n'
           f'        <g fill="none" stroke-width="8" stroke-linecap="round">{"".join(veins)}</g>\n'
           f'        <path d="{_poly_d(midrib)}" fill="{LEAF_COL["rib"]}"/>')
    # 裁剪多边形（旧场景还看得见的区域＝缝线下方）：中脉两头顺切线各延长 4000 px，再往下 8000 px 封口
    seam_mid = [(xe + i * LEAF_LT / 240, _leaf_mid(xe + i * LEAF_LT / 240)) for i in range(241)]
    (ax, ay), (bx, by) = seam_mid[0], seam_mid[1]
    (cx_, cy_), (dx_, dy_) = seam_mid[-2], seam_mid[-1]
    ext_l = (ax - 4000, ay - 4000 * (by - ay) / (bx - ax))
    ext_r = (dx_ + 4000, dy_ + 4000 * (dy_ - cy_) / (dx_ - cx_))
    below = [ext_l] + seam_mid + [ext_r, (ext_r[0], ext_r[1] + 8000), (ext_l[0], ext_l[1] + 8000)]
    # 起止位置：开始时整片叶子在画面上方（最低点 y=-8），结束时在下方（最高点 y=H+8）
    outline = _leaf_edge(-1, 1.04) + _leaf_edge(+1, 0.96)[::-1] + petiole
    lo0 = max(y for _, y in _xf(outline, 0, 0, LEAF_A0))
    hi1 = min(y for _, y in _xf(outline, 0, 0, LEAF_A1))
    X0, Y0 = LEAF_XMID + LEAF_DRIFT / 2, -8 - lo0
    X1, Y1 = LEAF_XMID - LEAF_DRIFT / 2, H + 8 - hi1
    tf = lambda X, Y, A: f"translate({X:.1f} {Y:.1f}) rotate({A:.2f})"
    # 逐帧检查：缝线（含两头延长线）落在画面里的点，必须在叶柄头往里 6 px 到叶尖往里 10 px 之间（也就是压在叶子下面）
    ease = lambda p: p * p                     # power1.in，和 LEAF_EASE 一致
    seam_all = [ext_l] + seam_mid + [ext_r]
    samples = []
    for i in range(len(seam_all) - 1):
        (xa, ya), (xb, yb) = seam_all[i], seam_all[i + 1]
        n = max(2, int(math.hypot(xb - xa, yb - ya) / 3))
        samples += [(xa + (xb - xa) * j / n, ya + (yb - ya) * j / n) for j in range(n)]
    stats, bad = [], 0
    from PIL import Image, ImageDraw
    nf = round(WIPE_DUR * 30)
    for f in range(nf + 1):
        e = ease(f / nf)
        X, Y, A = X0 + (X1 - X0) * e, Y0 + (Y1 - Y0) * e, LEAF_A0 + (LEAF_A1 - LEAF_A0) * e
        for (lx, ly), (sx, sy) in zip(samples, _xf(samples, X, Y, A)):
            if -2 <= sx <= W + 2 and -2 <= sy <= H + 2 and not (xe + 6 <= lx <= LEAF_LT / 2 - 10):
                bad += 1
        q = 4
        m_leaf, m_old = Image.new("L", (W // q, H // q)), Image.new("L", (W // q, H // q))
        ImageDraw.Draw(m_leaf).polygon([(x / q, y / q) for x, y in _xf(outline, X, Y, A)], fill=255)
        ImageDraw.Draw(m_old).polygon([(x / q, y / q) for x, y in _xf(below, X, Y, A)], fill=255)
        lf = [v > 127 for v in m_leaf.tobytes()]
        od = [v > 127 for v in m_old.tobytes()]
        npx = len(lf)
        stats.append({"t": round(WIPE0 + f / 30, 3), "leaf_pct": round(100 * sum(lf) / npx, 1),
                      "new_pct": round(100 * sum(1 for a_, b_ in zip(lf, od) if not a_ and not b_) / npx, 1),
                      "old_pct": round(100 * sum(1 for a_, b_ in zip(lf, od) if not a_ and b_) / npx, 1)})
    assert bad == 0, f"叶子擦除：缝线有 {bad} 个点露在叶子外面"
    _LEAF.update({"svg": svg, "below_d": _poly_d(below), "T0": tf(X0, Y0, LEAF_A0), "T1": tf(X1, Y1, LEAF_A1), "stats": stats})
    json.dump(stats, open(os.path.join(ROOT, "work/wipe_stats.json"), "w"), ensure_ascii=False, indent=1)
    return _LEAF


def build_wipe():
    LW = leaf_wipe()
    css = """
    #wp-svg { position: absolute; left: 0; top: 0; overflow: visible; }
"""
    body = f'''    <svg id="wp-svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="overflow:visible">
      <g id="wp-leaf" transform="{LW["T0"]}">
        {LW["svg"]}
      </g>
    </svg>'''
    js = "\n".join([
        f'tl.fromTo("#wp-leaf", {{ attr: {{ transform: "{LW["T0"]}" }} }}, {{ attr: {{ transform: "{LW["T1"]}" }}, duration: {WIPE_DUR}, ease: "{LEAF_EASE}" }}, 0);',
    ])
    return scene("wipe", css, body, js, f"前景物体擦除（组件 9）：一片绿叶斜着从上方掉下去，{WIPE_DUR} 秒扫过；S2 的裁剪线跟着叶子中脉走，S3 在叶子身后露出来")


# ======================= 字幕 =======================
def build_caps():
    css = """
    .cap { position: absolute; left: 0; width: 2560px; top: 1240px; height: 104px; display: flex; justify-content: center; align-items: center; overflow: visible; }
    .cap span { display: inline-block; padding: 14px 36px 16px; border-radius: 18px; background: rgba(24, 14, 46, 0.62);
      font-family: "YuantiB", sans-serif; font-size: 60px; line-height: 74px; color: #ffffff; letter-spacing: 1px; }
"""
    rows, js = [], []
    for i, (a, b, t) in enumerate(CAPS, 1):
        rows.append(f'    <div id="cap-{i}" class="clip cap" data-start="{a}" data-duration="{b - a:.2f}" data-track-index="1" data-layout-allow-caption-zone><span id="cap-{i}-t">{t}</span></div>')
        js.append(f'tl.fromTo("#cap-{i}-t", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.1, ease: "power1.out" }}, {a:.3f});')
    return scene("caps", css, "\n".join(rows), "\n".join(js), "字幕（组件 13）：圆体 60 px 白字 + 半透明深色底，放下方；原作不烧字幕，这是给中文平台加的")


def build_index():
    audio = []
    for k, t in VO_START.items():
        audio.append(f'      <audio id="vo-{k}" class="clip" src="assets/vo/{k}.wav" data-start="{t}" data-duration="{VO[k]["dur"]}" data-track-index="10" data-volume="1"></audio>')
    hosts = [
        ("s1", 0, S1_END, 1, 3),
        ("s2", S2_START, S2_END - S2_START, 2, 2),
        ("s3", S3_START, TOTAL - S3_START, 3, 1),
        ("wipe", WIPE0, WIPE_DUR, 4, 5),
    ]
    hh = []
    for cid, st, du, tr, z in hosts:
        hh.append(f'''      <div id="{cid}" data-composition-id="{cid}" data-composition-src="compositions/{cid}.html" data-start="{st}" data-duration="{du:.2f}"
        data-track-index="{tr}" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:{z}"></div>''')
    hh.append(f'''      <div id="caps" data-composition-id="caps" data-composition-src="compositions/caps.html" data-start="0" data-duration="{TOTAL}"
        data-track-index="6" data-track-kind="captions" data-width="{W}" data-height="{H}" style="z-index:8"></div>''')
    return f'''<!doctype html>
<html lang="zh-CN" data-resolution="landscape-1440p">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      /* 动画科普风格试样：地球上有多少只蚂蚁。数字和版式来自 ../STYLE.md，原始依据见 SOURCES.md */
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: #fbfeb9; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="{W}" data-height="{H}">
{chr(10).join(hh)}
      <!-- 克隆声配音，每句一条（voice.py lines 产出） -->
{chr(10).join(audio)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
'''


os.makedirs(os.path.join(ROOT, "compositions"), exist_ok=True)
files = {"compositions/s1.html": build_s1(), "compositions/s2.html": build_s2(), "compositions/s3.html": build_s3(),
         "compositions/wipe.html": build_wipe(), "compositions/caps.html": build_caps(), "index.html": build_index()}
for p, s in files.items():
    open(os.path.join(ROOT, p), "w").write(s)
    print(p, len(s))

# 字体子集：只留用到的字（圆体 2700 万字节太大，无头 Chrome 每个 worker 都要载）
txt = "".join(files.values())
chars = sorted(set(ch for ch in txt if ord(ch) > 127)) + [chr(c) for c in range(32, 127)]
open(os.path.join(ROOT, "work/font_chars.txt"), "w").write("".join(chars))
print("字体子集字符数", len(chars))
