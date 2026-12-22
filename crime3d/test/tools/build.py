"""生成 crime3d 试样工程：index.html + compositions/{stage,name,verdict,grade,caps}.html，改数只改这里。
用法: python3 -I build.py [轮次标签，只写进注释]
镜头、时间、字幕都在这一个文件里；数字依据见 ../STYLE.md 和 compare/对照表.md。
stage.html 是一个 Three.js 画布：0–6.7 秒地图俯冲（三层），6.7–15.45 秒证据板；name.html 是人名镜头；verdict.html 是判决卡。
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import geo  # noqa: E402

W, H = 2560, 1440
GSAP = "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"
THREE = "https://cdn.jsdelivr.net/npm/three@0.184.0/+esm"
ROUND = sys.argv[1] if len(sys.argv) > 1 else "r1"

# ---------------- 声音、镜头 ----------------
LINES = json.load(open(f"{T}/work/lines.json"))
VO = json.load(open(f"{T}/assets/vo/vo.json"))
VO_START = {"v1": 0.30, "v2": 3.70, "v3": 6.85, "v4": 9.85, "v5": 15.70, "v6": 18.85}
END = 22.3
SHOT = {"map": (0.0, 6.70), "wide": (6.70, 8.30), "eo": (8.30, 9.90), "gc": (9.90, 12.70), "plate": (12.70, 15.45),
        "name": (15.45, 18.60), "verdict": (18.60, END)}
CAP_SPLIT = {
    "v2": ["警方顺着一张金券 找到了这里"],
    "v3": ["两年前那笔赎金 编号全被记了下来"],
    "v4": ["他用其中一张10美元金券加油", "店员起疑 在钞票边上抄下了车牌"],
    "v5": ["车库里 搜出一万四千多美元赎金"],
    "v6": ["1935年2月 他被判有罪"],
}
TAG_AI = "AI 生成画面和配音"
TAG_DEMO = "示意重建"
CREDIT_MAP = "底图：Natural Earth、美国人口普查局（公有领域）"
CREDIT_BOARD = ["金券：1928 年版 10 美元同款样张，非赎金原券（公有领域）", "告示：1933 年行政令 6102 号（美国政府印刷局，公有领域）"]
LABEL = ["纽约 布朗克斯", "1934 年 9 月 19 日"]
LABEL_T0, TYPE_CPS, LABEL_HOLD, LABEL_FADE = 0.45, 30.0, 2.4, 0.4  # 原片 c1 实测 30.6 字/秒；停 2.4 秒、0.4 秒淡出（说明书）
NAME = "布鲁诺·理查德·豪普特曼"
NAME_T = 15.80
VERDICT = "陪审团裁定：有罪"
VERDICT_SRC = "1935 年 2 月 13 日 · 来源：纽约市市政档案馆"
VERDICT_CPS = 12.0
GRAIN_OPACITY = 0.05
GRAIN_NAME = 0.035  # 修补：人名镜头颗粒 r3 量到 1.08，原片 c2 人名段（10.9–15 秒）0.58
GRAIN_FPS = 12

# ---------------- 地图俯冲 ----------------
def wmerc(lon, lat):
    x, y = geo.merc(lon, lat)
    return [float(x) * 100, float(y) * 100]


GAS = (-73.9361, 40.8058)    # 曼哈顿 列克星敦大道 127 街（《时代》1934.10.1），街口约位置
HOME = (-73.8486, 40.8847)   # 布朗克斯 东 222 街 1279 号（纽约市市政档案馆），街区约位置
D2U = math.pi / 180 * 100    # 1 度经度 = 多少世界单位
# 修补（12-18）：五张瓦片按真比例放在同一个世界里（r3 把第 2 层放大 40 倍、交叉淡化时跳比例，0.3 秒里看得到两套海岸线）。
# 摄影机从美国东北海岸一路推到布朗克斯（15° → 0.48°，31 倍），速度按原片 c3：停留慢推约 1%/秒 → 俯冲加速 → 最快的那几帧里换层 → 减速落地。
MAP = {
    "W0": 15.0, "P0": (-72.4, 40.5),          # 开场取景：宽 15°，大西洋占一半左右（原片 c3 海 52%、陆 26%）
    "We": 0.34, "Pe": (-73.878, 40.846),      # 落地取景：布朗克斯 + 曼哈顿北占大块深绿（原片俯冲末段也是重点区占大半；r1 试过 0.48°，陆地 47%、偏亮）
    "hold": 0.014,                            # 停留段设定每秒 1.4%（量出来约 0.9%，原片 c3 实测 0.95%）
    "t1": 1.30, "t2": 2.85, "t3": 3.40, "t4": 4.45,   # 第 1 层俯冲加速 / 最快几帧（换层）/ 第 2 层减速落地
    "R": 2.4, "p": 2.0, "q": 2.4,             # 俯冲段末速、加减速曲线指数：设定第 1 层中位每秒 60%、第 2 层 68%（倾角回落时量出来偏低，原片 57.4%）；最快那几帧每秒约 ln 3.9
    "th0": 10.0, "thPeak": 24.0,              # 倾角：停留 10°，俯冲中升到 24° 再回落（原片 c3 停留 9–12°、俯冲末 23–32°）
    "tDive2": 5.25, "dive2Zoom": 1.8, "x23": [5.42, 5.77], "end": SHOT["map"][1],  # 最后冲向住址、淡进航拍静帧
    "route": [4.50, 0.30], "fovV": 25.0, "gamma": 1.2,
    "l3": {"s0": 1.0, "s1": 1.10, "s2": 1.135, "c": [0.5, 0.5]},
    # 按视野宽度（度）换细的那张瓦片：[开始淡入的宽度, 完全盖上的宽度]；t2a 换在最快的那几帧里（同时把重点区从纽约州换成曼哈顿 + 布朗克斯）
    "lod": {"t1c": [13.0, 9.0], "t2a": [2.6, 1.8], "t2b": [0.70, 0.50]},
}


def cam_path(step=1 / 240):
    """地图摄影机路径表：每 step 秒一组 [t, 视野宽度°, 中心 x, 中心 y, 倾角°]（世界坐标）。
    放大速度按对数写：r(t) = 每秒 ln(放大倍数)。分段：停留 r=hold → 第 1 层俯冲 r 从 0.05 按 s^p 加到 R →
    最快几帧 R + A·sin²（A 解出来，让 t4 落地时正好到 We）→ 第 2 层 r 从 R 按 (1-s)^q 降到 0.02 → 停留 → 冲向住址（1.8 倍，先慢后快）。
    中心：Pe + (P0-Pe)·((W-We)/(W0-We))^gamma（gamma>1：落点在俯冲中慢慢移到画面中间，原片 c3 也是这样）；落地后中心停在 Pe，冲向住址时移到住址。"""
    M = MAP
    t1, t2, t3, t4 = M["t1"], M["t2"], M["t3"], M["t4"]
    R, p, q, hold = M["R"], M["p"], M["q"], M["hold"]

    def rate(t, A):
        if t < t1:
            return hold
        if t < t2:
            return 0.05 + (R - 0.05) * ((t - t1) / (t2 - t1)) ** p
        if t < t3:
            return R + A * math.sin(math.pi * (t - t2) / (t3 - t2)) ** 2
        if t < t4:
            return 0.02 + (R - 0.02) * (1 - (t - t3) / (t4 - t3)) ** q
        if M["tDive2"] <= t < M["x23"][1]:
            u = (t - M["tDive2"]) / (M["x23"][1] - M["tDive2"])
            return hold + 2 * math.log(M["dive2Zoom"]) * u / (M["x23"][1] - M["tDive2"])
        return hold

    def integ(A, ta, tb, n=4000):
        h = (tb - ta) / n
        return sum(rate(ta + (i + 0.5) * h, A) for i in range(n)) * h

    need = math.log(M["W0"] / M["We"])
    base = integ(0.0, 0.0, t4)
    A = (need - base) / ((t3 - t2) / 2)   # ∫ sin² = 一半时长
    M["A"] = round(A, 4)
    P0, Pe, Hm = wmerc(*M["P0"]), wmerc(*M["Pe"]), wmerc(*HOME)
    rows, lw, t = [], math.log(M["W0"]), 0.0
    n = int(round(M["end"] / step))
    for i in range(n + 1):
        t = i * step
        W = math.exp(lw)
        if t <= t4:
            g = max(0.0, (W - M["We"]) / (M["W0"] - M["We"])) ** M["gamma"]
            c = [Pe[k] + (P0[k] - Pe[k]) * g for k in (0, 1)]
            u = min(1.0, max(0.0, (t - t1) / (t4 - t1)))
            th = M["th0"] + (M["thPeak"] - M["th0"]) * math.sin(math.pi * u) ** 1.5
        else:
            f = min(1.0, W / M["We"]) ** 3   # 冲向住址：住址慢慢移到画面中间
            c = [Hm[k] + (Pe[k] - Hm[k]) * f for k in (0, 1)]
            th = M["th0"]
        rows.append([round(t, 5), round(W, 6), round(c[0], 6), round(c[1], 6), round(th, 3)])
        lw -= rate(t + step / 2, A) * step
    return rows


def route_pts(n=96):
    """加油站 → 住址：二次贝塞尔，向西拱一点（示意线索链，不是实际行车路线）。真比例世界坐标。"""
    a, b = wmerc(*GAS), wmerc(*HOME)
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy)
    c = [mx - dy / L * 0.16 * L, my + dx / L * 0.16 * L]
    pts = []
    for i in range(n + 1):
        u = i / n
        x = (1 - u) ** 2 * a[0] + 2 * (1 - u) * u * c[0] + u * u * b[0]
        y = (1 - u) ** 2 * a[1] + 2 * (1 - u) * u * c[1] + u * u * b[1]
        pts.append([x, y])
    return pts


MAP_LABELS = [  # id, 文字, 世界坐标, 进, 出, 类（修补：r3 的地名 44px 太小，原片地名是大号窄体粗黑字带深色投影）
    ("ml-ny", "纽约州", wmerc(-75.3, 42.35), 0.9, 2.45, "ml"),
    ("ml-mh", "曼哈顿", wmerc(-73.952, 40.822), 3.75, MAP["x23"][1], "ml"),
    ("ml-bx", "布朗克斯", wmerc(-73.868, 40.852), 3.75, MAP["x23"][1], "ml"),
    ("mk-gas", "加油站", wmerc(*GAS), 4.48, MAP["x23"][1], "mk"),
    ("mk-home", "住址", wmerc(*HOME), 4.80, MAP["x23"][1], "mk"),
]

# ---------------- 证据板 ----------------
ITEMS = [  # id, 贴图, 宽, 高, x, y, 转角°, 染色
    ("gc", "assets/img/gc10.jpg", 1.62, 1.62 * 839 / 1851, -0.55, 0.28, -2.5, "#EDE6D0"),
    ("eo", "assets/img/eo6102.jpg", 0.62, 0.62 * 1004 / 671, 1.30, 0.22, 3.5, "#E6DCC4"),
    ("ransom", "assets/img/card_ransom.png", 0.80, 0.48, -1.42, -0.66, 2.2, "#FFFFFF"),
    ("plate", "assets/img/card_plate.png", 0.80, 0.48, 0.15, -0.70, -1.6, "#FFFFFF"),
    ("addr", "assets/img/card_addr.png", 0.80, 0.48, 1.36, -0.78, 2.8, "#FFFFFF"),
]
STRINGS = [("ransom", "gc", None), ("eo", "gc", None), ("gc", "plate", [11.70, 0.6]), ("plate", "addr", [14.20, 0.6])]  # 0.6 秒拉一根（说明书）
CAMS = [  # 镜头, 起, 止, 看点起, 看点止, 机位偏移起, 推近系数止（距离乘数）, 景深强度 px, 景深上限 px
    ("wide", *SHOT["wide"], [0.0, 0.02], [0.03, 0.0], [0.10, -0.55, 4.35], 1 - 0.036 * 1.6, 12, 5),  # 修补：r3 量到每秒 1.59%，原片 2.37%
    ("eo", *SHOT["eo"], [1.30, 0.52], [1.16, 0.45], [-0.42, -0.38, 1.30], 1 - 0.08 * 1.6, 70, 14),  # 修补：r3 横移每秒 1.3%W，原片近景 6.3%W
    ("gc", *SHOT["gc"], [-0.62, 0.30], [-0.26, 0.02], [-0.30, -0.55, 1.75], 0.80, 60, 13),
    ("plate", *SHOT["plate"], [0.10, -0.62], [0.34, -0.63], [-0.35, -0.45, 1.45], 0.89, 60, 13),  # 修补：r3 推 11.7%/秒、横移 15.6%/秒，原片 8.1 / 6.3
]


def caps():
    out = []
    for v, groups in CAP_SPLIT.items():
        st, dur = VO_START[v], VO[v]["dur"]
        n = [len(g.replace(" ", "")) for g in groups]
        t = st + 0.05
        nxt = [VO_START[k] for k in VO_START if VO_START[k] > st]
        end_all = min(st + dur + 0.15, (min(nxt) - 0.05) if nxt else END)
        for i, g in enumerate(groups):
            d = (end_all - t) if i == len(groups) - 1 else dur * n[i] / sum(n)
            out.append((f"cap-{v}-{i}", g, round(t, 3), round(d, 3)))
            t += d
    return out


def layout_json():
    txt = [c[1] for c in caps()] + [TAG_AI, TAG_DEMO, CREDIT_MAP] + CREDIT_BOARD + LABEL + [m[1] for m in MAP_LABELS] + [NAME, VERDICT, VERDICT_SRC]
    json.dump({"all_text": txt}, open(f"{T}/work/layout.json", "w"), ensure_ascii=False, indent=1)


def host(cid, src, t0, t1, track, kind, z):
    return (f'      <div id="{cid}" data-composition-id="{cid}" data-composition-src="compositions/{src}" data-start="{t0}" data-duration="{round(t1 - t0, 3)}"\n'
            f'        data-track-index="{track}" data-track-kind="{kind}" data-width="{W}" data-height="{H}" style="z-index:{z}"></div>')


def index_html():
    audio = "\n".join(
        f'      <audio id="vo-{v}" class="clip" src="assets/vo/{v}.wav" data-start="{VO_START[v]}" data-duration="{VO[v]["dur"]}" data-track-index="10" data-volume="1"></audio>'
        for v in VO_START)
    hosts = "\n".join([
        host("stage", "stage.html", 0, SHOT["plate"][1], 1, "graphics", 1),
        host("name", "name.html", *SHOT["name"], 2, "graphics", 2),
        host("verdict", "verdict.html", *SHOT["verdict"], 3, "graphics", 2),
        host("grade", "grade.html", 0, END, 4, "graphics", 5),
        host("caps", "caps.html", 0, END, 5, "captions", 8),
    ])
    return f"""<!doctype html>
<html lang="zh-CN" data-resolution="landscape-1440p">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="{GSAP}"></script>
    <style>
      /* 3D 罪案重现风格试样（{ROUND}）：林白案赎金金券怎么追到人。数字和版式来自 ../STYLE.md，事实出处见 SOURCES.md；由 tools/build.py 生成 */
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: #090B0F; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{END}" data-width="{W}" data-height="{H}">
{hosts}
      <!-- 克隆声配音，每句一条（video-toolkit voice.py 产出） -->
{audio}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""


# ---------------- stage.html（Three.js：地图 + 证据板） ----------------
STAGE_TMPL = r"""<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <script src="%%GSAP%%"></script>
    <style>
      /* 地图俯冲（五张真比例瓦片叠在一起，摄影机从美国东北海岸连续推到布朗克斯，最快的几帧里换细瓦片；最后淡进街区航拍静帧）+ 证据板（软木、图钉、红线，PBR 材质 + 环境贴图）。
         后期一遍：地图径向色差（红往外，±31%W 处红蓝错 1.4px，原片 c3 实测）、俯冲径向拖影、地图四边压暗、地图边缘景深 / 证据板按深度的景深、调色。由 tools/build.py 生成（%%ROUND%%） */
      @font-face { font-family: "PFSemi"; src: url("assets/fonts/PingFangSC-Semibold-sub.ttf"); }
      @font-face { font-family: "SongB"; src: url("assets/fonts/SongtiSC-Bold-sub.ttf"); }
      #st-root { position: relative; width: %%W%%px; height: %%H%%px; overflow: hidden; background: #090B0F; }
      #st-canvas { position: absolute; left: 0; top: 0; width: %%W%%px; height: %%H%%px; }
      .ml { position: absolute; left: 0; top: 0; font-family: "PFSemi"; font-size: 60px; line-height: 70px; color: #EDE6D2; letter-spacing: 1px; white-space: nowrap;
            text-shadow: 0 3px 0 rgba(0,0,0,0.6), 0 0 16px rgba(0,0,0,0.85), 0 0 4px rgba(0,0,0,0.6); opacity: 0; will-change: transform, opacity; }
      .mk { position: absolute; left: 0; top: 0; font-family: "PFSemi"; font-size: 37px; line-height: 44px; color: #E6DCC2; white-space: nowrap; opacity: 0;
            text-shadow: 0 2px 0 rgba(0,0,0,0.6), 0 0 10px rgba(0,0,0,0.8); padding-left: 30px; will-change: transform, opacity; }
      .mk::before { content: ""; position: absolute; left: -9px; top: 13px; width: 18px; height: 18px; border-radius: 50%; background: #E6DCC2; box-shadow: 0 0 0 3px rgba(20,8,8,0.7), 0 0 14px rgba(0,0,0,0.6); }
      #pdl { position: absolute; left: 102px; top: %%PDL_TOP%%px; padding: 12px 18px; opacity: 1; }
      #pdl-bg { position: absolute; inset: -6px -10px; background: rgba(0,0,0,0.35); -webkit-mask-image: url("assets/tex/tape_mask.png"); -webkit-mask-size: 100% 100%; mask-image: url("assets/tex/tape_mask.png"); mask-size: 100% 100%; }
      .pl { position: relative; display: block; font-family: "SongB"; font-size: 44px; line-height: 59px; color: #F4F1EA; white-space: nowrap; text-shadow: 0 1px 2px rgba(0,0,0,0.6); }
      .pl .dg { font-family: "IBM Plex Mono"; font-size: 40px; font-weight: 500; }
      .ch { position: relative; opacity: 0; }
    </style>
  </head>
  <body>
    <div id="st-root" data-composition-id="stage" data-start="0" data-duration="%%DUR%%" data-width="%%W%%" data-height="%%H%%">
      <canvas id="st-canvas" class="clip" data-start="0" data-duration="%%DUR%%" data-track-index="1" width="%%W%%" height="%%H%%"></canvas>
      <div id="st-ann" class="clip" data-start="0" data-duration="%%MAPEND%%" data-track-index="2" data-layout-allow-overflow data-layout-ignore>
%%MAPLABELS%%
      </div>
      <div id="pdl" class="clip" data-start="%%PDL_T0%%" data-duration="%%PDL_DUR%%" data-track-index="3">
        <div id="pdl-bg"></div>
%%PDL_LINES%%
      </div>
    </div>
    <script>
      (function () {
        var CFG = %%CFG%%;
        var clock = { t: 0 };
        var host = { cfg: CFG, clock: clock, render: null };
        window.__stage = host;
        window.__hf = window.__hf || {};
        window.__hf.buildReady = window.__hf.buildReady || {};
        window.__hf.buildReady["stage"] = new Promise(function (resolve) { host.ready = resolve; });
        // 地点日期标签：逐字打出（每秒 %%CPS%% 字，原片 c1 实测 30.6），不带光标（原片 c1 没有）；停 2.4 秒后 0.4 秒淡出
        var chars = Array.prototype.slice.call(document.querySelectorAll("#pdl .ch"));
        var P = CFG.pdl;
        function typeUpdate(t) {
          var n = t < P.t0 ? 0 : Math.min(chars.length, Math.floor((t - P.t0) * P.cps + 1e-6) + 1);
          for (var i = 0; i < chars.length; i++) chars[i].style.opacity = i < n ? "1" : "0";
          var f = Math.min(1, Math.max(0, (t - P.fade) / P.fadeDur));
          document.getElementById("pdl").style.opacity = String(1 - f);
        }
        var tl = gsap.timeline({ paused: true });
        tl.to(clock, { t: CFG.end, duration: CFG.end, ease: "none", onUpdate: function () { typeUpdate(clock.t); if (host.render) host.render(clock.t); } }, 0);
        typeUpdate(0);
        window.__timelines = window.__timelines || {};
        window.__timelines["stage"] = tl;
      })();
    </script>
    <script type="module">
      import * as THREE from "%%THREE%%";
      const host = window.__stage;
      const C = host.cfg;
      const W = %%W%%, H = %%H%%;
      const D2R = Math.PI / 180;
      const canvas = document.getElementById("st-canvas");
      const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
      renderer.setPixelRatio(1);
      renderer.setSize(W, H, false);
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;
      const depthTex = new THREE.DepthTexture(W, H);
      const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, depthTexture: depthTex, depthBuffer: true });
      const loader = new THREE.TextureLoader();
      const load = (u, srgb = true) => loader.loadAsync(u).then((t) => { t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.anisotropy = 8; return t; });

      // ---- 环境反射：几根自发光灯条的小场景（给图钉、纸面一点反光） ----
      const pmrem = new THREE.PMREMGenerator(renderer);
      const envScene = new THREE.Scene();
      envScene.background = new THREE.Color(0x050506);
      for (const [x, z, len, rot] of [[0, -2.6, 7.5, 0], [0, -1.3, 5.6, 0], [-6.4, -0.4, 3.0, 0.4], [6.4, -0.4, 3.0, -0.4]]) {
        const m = new THREE.Mesh(new THREE.BoxGeometry(len, 0.25, 0.25), new THREE.MeshBasicMaterial({ color: 0xffffff }));
        m.position.set(x, 5.6, z); m.rotation.y = rot; envScene.add(m);
      }
      const envTex = pmrem.fromScene(envScene, 0.03).texture;

      // ================= 地图 =================
      const M = C.map;
      const mapScene = new THREE.Scene();
      mapScene.background = new THREE.Color().setRGB(0.0007, 0.016, 0.017);
      // 地图是平面：不挂环境反射（r2 量到环境高光把海面暗部抬了 12 级），只用环境光 + 一盏主光
      mapScene.add(new THREE.AmbientLight(0xffffff, Math.PI * 1.0));
      const sun = new THREE.DirectionalLight(0xfff1dc, Math.PI * 0.12);
      sun.position.set(-1, 1.2, 1.5); mapScene.add(sun);
      const mapCam = new THREE.PerspectiveCamera(M.fovV, W / H, 0.1, 1000);
      const tiles = {};
      const TM = C.tiles;
      // 修补：五张瓦片都按真比例放在同一个世界里（层与层海岸线对得上），按视野宽度淡入细的那张
      const TILE_KEYS = ["t1a", "t1b", "t1c", "t2a", "t2b"];
      const tileTex = await Promise.all(TILE_KEYS.map((k) => load("assets/map/" + k + ".png")));
      TILE_KEYS.forEach((k, i) => {
        const m = TM[k];
        const g = new THREE.PlaneGeometry(m.x1 - m.x0, m.y1 - m.y0);
        tileTex[i].generateMipmaps = true; tileTex[i].minFilter = THREE.LinearMipmapLinearFilter;
        const mat = new THREE.MeshStandardMaterial({ map: tileTex[i], roughness: 0.95, metalness: 0, transparent: true, depthWrite: false, depthTest: false });
        const mesh = new THREE.Mesh(g, mat);
        mesh.position.set((m.x0 + m.x1) / 2, (m.y0 + m.y1) / 2, 0);
        mesh.renderOrder = i;
        mapScene.add(mesh);
        tiles[k] = mesh;
      });
      // ---- 红色路线：核心 + 外发光（原片 c3 实测：核心宽 13.5–18px，25% 处 13.5–20px，10% 处 40–56px），0.30 秒画完 ----
      const R = C.route;
      function ribbon(pts, halfW) {
        const n = pts.length, pos = [], al = [], ac = [], idx = [];
        let total = 0; const cum = [0];
        for (let i = 1; i < n; i++) { total += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); cum.push(total); }
        for (let i = 0; i < n; i++) {
          const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)];
          let dx = b[0] - a[0], dy = b[1] - a[1]; const l = Math.hypot(dx, dy); dx /= l; dy /= l;
          for (const s of [-1, 1]) { pos.push(pts[i][0] - dy * halfW * s, pts[i][1] + dx * halfW * s, 0); al.push(cum[i] / total); ac.push(s); }
          if (i < n - 1) { const q = i * 2; idx.push(q, q + 1, q + 2, q + 1, q + 3, q + 2); }
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute("along", new THREE.Float32BufferAttribute(al, 1));
        g.setAttribute("across", new THREE.Float32BufferAttribute(ac, 1));
        g.setIndex(idx);
        return g;
      }
      const routeVS = `attribute float along; attribute float across; varying float vA; varying float vX;
        void main(){ vA = along; vX = across; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`;
      const coreMat = new THREE.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false, side: THREE.DoubleSide,
        uniforms: { prog: { value: 0 }, op: { value: 1 }, col: { value: new THREE.Color(R.core) } },
        vertexShader: routeVS,
        fragmentShader: `uniform float prog; uniform float op; uniform vec3 col; varying float vA; varying float vX;
          void main(){ if (vA > prog) discard; float a = 1.0 - smoothstep(0.72, 1.0, abs(vX)); gl_FragColor = vec4(col, a * op); }` });
      // 修补：发光改成两段指数（近处陡、远处拖长），照原片 c3 深色底上量到的形状：离线芯 2.25px 剩 75%、9px 剩 48%、20px 剩 24%、56px 剩 10%
      const glowMat = new THREE.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false, side: THREE.DoubleSide,
        uniforms: { prog: { value: 0 }, op: { value: 1 }, col: { value: new THREE.Color(R.core) }, hw: { value: R.glowPx }, core: { value: R.corePx * 0.5 },
                    a1: { value: R.glowA1 }, f1: { value: R.glowF1 }, a2: { value: R.glowA2 }, f2: { value: R.glowF2 } },
        vertexShader: routeVS,
        fragmentShader: `uniform float prog; uniform float op; uniform vec3 col; uniform float hw; uniform float core; uniform float a1; uniform float f1; uniform float a2; uniform float f2; varying float vA; varying float vX;
          void main(){ if (vA > prog) discard; float r = max(0.0, abs(vX) * hw - core); float a = a1 * exp(-r / f1) + a2 * exp(-r / f2);
            a *= 1.0 - smoothstep(0.85, 1.0, abs(vX)); gl_FragColor = vec4(col, min(1.0, a) * op); }` });
      const rGlow = new THREE.Mesh(ribbon(R.pts, R.glowHalfW), glowMat); rGlow.renderOrder = 10; mapScene.add(rGlow);
      const rCore = new THREE.Mesh(ribbon(R.pts, R.coreHalfW), coreMat); rCore.renderOrder = 11; mapScene.add(rCore);
      const arrowG = new THREE.BufferGeometry();
      arrowG.setAttribute("position", new THREE.Float32BufferAttribute([0, 0, 0, -R.arrowLen, R.arrowW / 2, 0, -R.arrowLen, -R.arrowW / 2, 0], 3));
      const arrowMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(R.core), transparent: true, depthTest: false, depthWrite: false, opacity: 0 });
      const arrow = new THREE.Mesh(arrowG, arrowMat); arrow.renderOrder = 12; mapScene.add(arrow);
      { const p = R.pts, n = p.length; arrow.position.set(p[n - 1][0], p[n - 1][1], 0); arrow.rotation.z = Math.atan2(p[n - 1][1] - p[n - 3][1], p[n - 1][0] - p[n - 3][0]); }

      const ease2 = (u) => (u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2);
      const clamp01 = (x) => Math.min(1, Math.max(0, x));
      const smooth = (a, b, x) => { const u = clamp01((x - a) / (b - a)); return u * u * (3 - 2 * u); };
      // 修补：摄影机路径在 build.py 里按对数速度算好（每 1/240 秒一组：时间、视野宽度°、中心、倾角），这里只插值
      const PATH = C.path, PSTEP = C.pathStep;
      function mapState(t) {
        const f = Math.min(PATH.length - 1.0001, Math.max(0, t / PSTEP));
        const i = Math.floor(f), u = f - i, a = PATH[i], b = PATH[i + 1];
        const deg = Math.exp(Math.log(a[1]) + (Math.log(b[1]) - Math.log(a[1])) * u);
        return { wv: deg * %%D2U%%, deg, px: a[2] + (b[2] - a[2]) * u, py: a[3] + (b[3] - a[3]) * u, th: a[4] + (b[4] - a[4]) * u, rate: Math.log(a[1] / b[1]) / PSTEP };
      }
      const LOD = M.lod;
      const zcDive = new THREE.Vector3(C.zoomCenter[0][0], C.zoomCenter[0][1], 0), zcHome = new THREE.Vector3(C.zoomCenter[1][0], C.zoomCenter[1][1], 0);
      function placeMapCam(t) {
        const s = mapState(t);
        const tanH = Math.tan((M.fovV / 2) * D2R) * (W / H);
        const d = s.wv / (2 * tanH);
        mapCam.position.set(s.px, s.py - d * Math.sin(s.th * D2R), d * Math.cos(s.th * D2R));
        mapCam.up.set(0, 1, 0);
        mapCam.lookAt(s.px, s.py, 0);
        mapCam.near = d * 0.05; mapCam.far = d * 30; mapCam.updateProjectionMatrix();
        // 真比例叠层：粗的瓦片一直在底下，细的按视野宽度淡入（位置对齐，换层时不会出两套海岸线）
        tiles.t1c.material.opacity = smooth(LOD.t1c[0], LOD.t1c[1], s.deg);
        tiles.t2a.material.opacity = smooth(LOD.t2a[0], LOD.t2a[1], s.deg);
        tiles.t2b.material.opacity = smooth(LOD.t2b[0], LOD.t2b[1], s.deg);
        tiles.t1a.visible = tiles.t1b.visible = s.deg > 1.2;
        tiles.t1c.visible = s.deg < LOD.t1c[0] && s.deg > 0.6;
        tiles.t2a.visible = s.deg < LOD.t2a[0];
        tiles.t2b.visible = s.deg < LOD.t2b[0];
        const p = clamp01((t - R.t0) / R.dur);
        coreMat.uniforms.prog.value = glowMat.uniforms.prog.value = p > 0 ? p : -1;
        arrowMat.opacity = smooth(0.96, 1.0, p);
        const zq = (t < M.t4 + 0.5 ? zcDive : zcHome).clone().project(mapCam);  // 拖影中心：俯冲时是落地点，最后冲向住址时是住址
        s.zc = [zq.x * 0.5 + 0.5, zq.y * 0.5 + 0.5];
        return s;
      }
      const labs = C.labels.map((l) => ({ el: document.getElementById(l.id), v: new THREE.Vector3(l.p[0], l.p[1], 0), t0: l.t0, t1: l.t1, kind: l.kind }));
      function annotate(t) {
        for (const l of labs) {
          const a = Math.min(smooth(l.t0, l.t0 + 0.2, t), 1 - smooth(l.t1 - 0.28, l.t1, t));
          l.el.style.opacity = String(a);
          if (a <= 0) continue;
          const q = l.v.clone().project(mapCam);
          const x = (q.x * 0.5 + 0.5) * W, y = (-q.y * 0.5 + 0.5) * H;
          const ox = l.kind === "ml" ? -l.el.offsetWidth / 2 : 0;
          l.el.style.transform = `translate(${(x + ox).toFixed(1)}px, ${(y - l.el.offsetHeight / 2).toFixed(1)}px)`;
        }
      }

      // ================= 证据板 =================
      const B = C.board;
      const boardScene = new THREE.Scene();
      boardScene.background = new THREE.Color(0x0b0907);
      boardScene.environment = envTex;
      boardScene.environmentIntensity = 0.35;
      const boardCam = new THREE.PerspectiveCamera(30, W / H, 0.05, 50);
      const [corkTex, corkN, paperN] = await Promise.all([load("assets/tex/cork.jpg"), load("assets/tex/cork_n.png", false), load("assets/tex/paper_n.png", false)]);
      paperN.wrapS = paperN.wrapT = THREE.RepeatWrapping; paperN.repeat.set(3, 2);
      const cork = new THREE.Mesh(new THREE.PlaneGeometry(5.6, 3.4), new THREE.MeshStandardMaterial({ map: corkTex, normalMap: corkN, normalScale: new THREE.Vector2(0.7, 0.7), roughness: 0.93, metalness: 0 }));
      cork.position.set(0.1, -0.1, 0); cork.receiveShadow = true; boardScene.add(cork);
      const spot = new THREE.SpotLight(0xffe2c4, B.spotI, 0, 0.62, 0.85, 2);
      spot.position.set(-1.0, 2.4, 3.6); spot.target.position.set(0.1, -0.1, 0);
      spot.castShadow = true; spot.shadow.mapSize.set(2048, 2048); spot.shadow.bias = -0.0004; spot.shadow.normalBias = 0.004; spot.shadow.radius = 4;
      spot.shadow.camera.near = 1; spot.shadow.camera.far = 10;
      boardScene.add(spot, spot.target);
      boardScene.add(new THREE.HemisphereLight(0x8ea4b4, 0x2a1d14, B.hemiI));
      const itemTex = await Promise.all(B.items.map((it) => load(it.tex)));
      const pins = {};
      const headMat = new THREE.MeshPhysicalMaterial({ color: 0xa3121b, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.12, metalness: 0 });
      const needleMat = new THREE.MeshStandardMaterial({ color: 0xc8c8c8, metalness: 1, roughness: 0.3 });
      B.items.forEach((it, i) => {
        const g = new THREE.PlaneGeometry(it.w, it.h, 24, 12);
        const pa = g.attributes.position;
        for (let k = 0; k < pa.count; k++) {
          const x = pa.getX(k), y = pa.getY(k);
          const down = (it.h / 2 - y) / it.h;
          pa.setZ(k, 0.004 + 0.014 * Math.pow(Math.max(0, down), 1.6) * (0.45 + 0.55 * Math.abs(x) / (it.w / 2)));
        }
        g.computeVertexNormals();
        const mat = new THREE.MeshStandardMaterial({ map: itemTex[i], color: new THREE.Color(it.tint), roughness: 0.78, metalness: 0, normalMap: paperN, normalScale: new THREE.Vector2(0.35, 0.35) });
        const m = new THREE.Mesh(g, mat);
        m.position.set(it.x, it.y, 0); m.rotation.z = it.rot * D2R;
        m.castShadow = true; m.receiveShadow = true; boardScene.add(m);
        // 图钉在纸的上缘居中
        const c = Math.cos(it.rot * D2R), s = Math.sin(it.rot * D2R);
        const py = it.h / 2 - (it.id === "gc" || it.id === "eo" ? 0.06 : 0.032);
        const pp = [it.x - s * py, it.y + c * py];
        pins[it.id] = pp;
        const head = new THREE.Mesh(new THREE.SphereGeometry(0.028, 32, 20), headMat);
        head.scale.set(1, 1, 0.78); head.position.set(pp[0], pp[1], 0.046); head.castShadow = true;
        const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.02, 0.022, 24), headMat);
        collar.rotation.x = Math.PI / 2; collar.position.set(pp[0], pp[1], 0.026); collar.castShadow = true;
        const needle = new THREE.Mesh(new THREE.CylinderGeometry(0.0025, 0.0025, 0.03, 10), needleMat);
        needle.rotation.x = Math.PI / 2; needle.position.set(pp[0], pp[1], 0.012);
        boardScene.add(head, collar, needle);
      });
      // 红线：两枚图钉之间微微下垂的细绳（布质），按时间从一枚拉到另一枚
      const strMat = new THREE.MeshStandardMaterial({ color: 0x8c161c, roughness: 0.8, metalness: 0 });  // 修补：按横截面量，原片 c4 线芯 #692127，r3 是 #82353C（偏亮）
      const strings = B.strings.map((sd) => {
        const a = pins[sd.a], b = pins[sd.b];
        const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
        const pts = [];
        for (let i = 0; i <= 24; i++) {
          const u = i / 24;
          pts.push(new THREE.Vector3(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u - 0.025 * L * Math.sin(Math.PI * u), 0.03 + 0.006 * Math.sin(Math.PI * u)));
        }
        const g = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 160, 0.0100, 8, false);  // 修补：半高全宽全景 7.9 → 约 12px（原片 c4 约 17px）
        const m = new THREE.Mesh(g, strMat); m.castShadow = true; boardScene.add(m);
        return { m, g, pull: sd.pull, total: g.index.count };
      });
      function placeBoardCam(t) {
        let cam = B.cams[0];
        for (const c of B.cams) if (t >= c.t0) cam = c;
        const u = clamp01((t - cam.t0) / (cam.t1 - cam.t0));
        const e = u; // 匀速推、移（原片证据板镜头匀速）
        const tx = cam.T0[0] + (cam.T1[0] - cam.T0[0]) * e, ty = cam.T0[1] + (cam.T1[1] - cam.T0[1]) * e;
        const k = 1 + (cam.push - 1) * e;
        boardCam.position.set(tx + cam.off[0] * k, ty + cam.off[1] * k, cam.off[2] * k);
        boardCam.lookAt(tx, ty, 0);
        boardCam.updateProjectionMatrix();
        for (const s of strings) {
          let p = 1;
          if (s.pull) p = clamp01((t - s.pull[0]) / s.pull[1]);
          p = 1 - Math.pow(1 - p, 2);
          const n = Math.floor((p * s.total) / 6) * 6;
          s.g.setDrawRange(0, n);
          s.m.visible = n > 0;
        }
        return { focus: Math.hypot(cam.off[0] * k, cam.off[1] * k, cam.off[2] * k), dof: cam.dof, cocMax: cam.cocMax };
      }

      // ================= 后期：色差 + 景深 + 调色 =================
      const l3Tex = await load("assets/img/aerial.jpg");
      const post = new THREE.ShaderMaterial({
        uniforms: {
          tScene: { value: rt.texture }, tDepth: { value: depthTex }, tL3: { value: l3Tex }, res: { value: new THREE.Vector2(W, H) },
          mode: { value: 0 }, caK: { value: C.caK }, cocMax: { value: 8 }, dofK: { value: 0 }, focusZ: { value: 1 }, camNear: { value: 0.1 }, camFar: { value: 10 },
          l3Op: { value: 0 }, l3Xf: { value: new THREE.Vector3(1, 0.5, 0.5) }, exposure: { value: 1 }, sat: { value: 1 }, lift: { value: new THREE.Vector3() }, aces: { value: 0 },
          zb: { value: 0 }, zc: { value: new THREE.Vector2(0.5, 0.5) }, mvig: { value: 0 },
        },
        vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
        fragmentShader: `precision highp float;
          uniform sampler2D tScene; uniform sampler2D tDepth; uniform sampler2D tL3; uniform vec2 res;
          uniform float mode; uniform float caK; uniform float cocMax; uniform float dofK; uniform float focusZ; uniform float camNear; uniform float camFar;
          uniform float l3Op; uniform vec3 l3Xf; uniform float exposure; uniform float sat; uniform vec3 lift; uniform float aces;
          uniform float zb; uniform vec2 zc; uniform float mvig;
          varying vec2 vUv;
          vec3 src(vec2 uv){ vec3 c = texture2D(tScene, uv).rgb;
            if (l3Op > 0.0) { vec2 u3 = (uv - 0.5) / l3Xf.x + l3Xf.yz; c = mix(c, texture2D(tL3, u3).rgb, l3Op); }
            return c; }
          float linZ(float d){ float z = d * 2.0 - 1.0; return 2.0 * camNear * camFar / (camFar + camNear - z * (camFar - camNear)); }
          float coc(vec2 uv){
            if (mode < 0.5) { float e = abs(uv.y - 0.47) * 1.25 + abs(uv.x - 0.5) * 0.45; return cocMax * smoothstep(0.16, 0.62, e); }
            float z = linZ(texture2D(tDepth, uv).r); return min(cocMax, dofK * abs(z - focusZ) / z); }
          // 修补：红通道放大、蓝通道缩小（红往外），和原片 c3 同向：画面左侧红相对蓝往左、右侧往右（r3 写反了）
          vec3 tap(vec2 q){ vec2 d = q - 0.5;
            return vec3(src(0.5 + d * (1.0 - caK)).r, src(q).g, src(0.5 + d * (1.0 + caK)).b); }
          vec3 acesF(vec3 x){ return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
          vec3 toSRGB(vec3 c){ c = clamp(c, 0.0, 1.0); return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(vec3(0.0031308), c)); }
          void main(){
            float r = coc(vUv);
            vec3 c;
            if (zb > 0.0005) {
              // 修补：俯冲时沿径向拖影（180° 快门），景深盘一起叠；最快那几帧换瓦片，被拖影盖住
              float jt = fract(sin(dot(vUv * res, vec2(12.9898, 78.233))) * 43758.5453);  // 每像素错开取样位置，拖影不出台阶
              c = vec3(0.0); for (int i = 0; i < 24; i++) { float s = (float(i) + jt) / 24.0; float a = float(i) * 2.39996;
                c += tap(zc + (vUv - zc) * (1.0 - zb * s) + vec2(cos(a), sin(a)) * sqrt(s) * r / res); } c /= 24.0;
            }
            else if (r < 0.6) { c = tap(vUv); }
            else { c = vec3(0.0); for (int i = 0; i < 16; i++) { float a = float(i) * 2.39996; float rr = sqrt((float(i) + 0.5) / 16.0) * r;
              c += tap(vUv + vec2(cos(a), sin(a)) * rr / res); } c /= 16.0; }
            c *= exposure;
            if (aces > 0.5) c = acesF(c);
            float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
            c = mix(vec3(l), c, sat);
            c = lift + c * (1.0 - lift);
            // 修补：地图额外压暗四边（原片 c3 左右两边几乎压黑；全片统一暗角在 grade.html，这里只给地图加）
            if (mvig > 0.0) { vec2 e = (vUv - 0.5) * vec2(1.0, 0.78); c *= 1.0 - mvig * smoothstep(0.16, 0.6, length(e)); }
            gl_FragColor = vec4(toSRGB(c), 1.0);
          }`,
        depthTest: false, depthWrite: false,
      });
      const postScene = new THREE.Scene();
      const tri = new THREE.BufferGeometry();
      tri.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
      tri.setAttribute("uv", new THREE.Float32BufferAttribute([0, 0, 2, 0, 0, 2], 2));
      const quad = new THREE.Mesh(tri, post); quad.frustumCulled = false; postScene.add(quad);
      const postCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

      host.render = function (t) {
        const U = post.uniforms;
        if (t < M.end) {
          const s = placeMapCam(t);
          mapScene.updateMatrixWorld(true);
          annotate(t);
          renderer.setRenderTarget(rt); renderer.render(mapScene, mapCam);
          U.mode.value = 0; U.caK.value = C.caK; U.cocMax.value = C.mapCoc; U.exposure.value = 1; U.aces.value = 0; U.sat.value = 1; U.lift.value.set(0, 0, 0);
          U.zb.value = 1 - Math.exp(-Math.max(0, s.rate) / 60); U.zc.value.set(s.zc[0], s.zc[1]); U.mvig.value = C.mapVig;
          const a3 = clamp01((t - M.x23[0]) / (M.x23[1] - M.x23[0]));
          U.l3Op.value = a3;
          if (a3 > 0) {
            const L3 = M.l3; const u = t - M.x23[0];
            const sc = u < 0.28 ? L3.s0 + (L3.s1 - L3.s0) * (1 - Math.pow(1 - clamp01(u / 0.28), 2)) : L3.s1 + (L3.s2 - L3.s1) * clamp01((u - 0.28) / (M.end - M.x23[1]));
            U.l3Xf.value.set(sc, L3.c[0], L3.c[1]);
          }
        } else if (t < B.end) {
          const s = placeBoardCam(t);
          boardScene.updateMatrixWorld(true);
          renderer.setRenderTarget(rt); renderer.render(boardScene, boardCam);
          U.mode.value = 1; U.caK.value = 0; U.l3Op.value = 0; U.cocMax.value = s.cocMax; U.dofK.value = s.dof; U.focusZ.value = s.focus; U.zb.value = 0; U.mvig.value = 0;
          U.camNear.value = boardCam.near; U.camFar.value = boardCam.far;
          U.exposure.value = B.exposure; U.aces.value = 1; U.sat.value = 0.75; U.lift.value.set(B.lift[0], B.lift[1], B.lift[2]);
        } else {
          return;
        }
        renderer.setRenderTarget(null);
        renderer.render(postScene, postCam);
      };
      host.render(host.clock.t);
      host.ready();
    </script>
  </body>
</html>
"""


def stage_html():
    tiles = json.load(open(f"{T}/assets/map/meta.json"))
    upx = MAP["We"] * D2U / W  # 落地视野下每像素多少世界单位
    # 修补：核心 15 → 18px、发光改成两段指数（离线模拟按 measure.py 同一量法：核心 18px、25% 处 22px、10% 处 57px；原片 c3 深色底 18 / 20 / 56）
    route = {"pts": route_pts(), "t0": MAP["route"][0], "dur": MAP["route"][1], "core": "#E3384E",
             "corePx": 18, "coreHalfW": 9 * upx, "glowPx": 170, "glowHalfW": 170 * upx, "glowA1": 0.70, "glowF1": 6.0, "glowA2": 0.15, "glowF2": 55.0,
             "arrowLen": 46 * upx, "arrowW": 40 * upx}
    labels = [{"id": i, "p": p, "t0": a, "t1": b, "kind": k} for i, _, p, a, b, k in MAP_LABELS]
    items = [{"id": i, "tex": tex, "w": w, "h": h, "x": x, "y": y, "rot": r, "tint": c} for i, tex, w, h, x, y, r, c in ITEMS]
    cams = [{"name": n, "t0": a, "t1": b, "T0": t0, "T1": t1, "off": off, "push": push, "dof": dof, "cocMax": cm} for n, a, b, t0, t1, off, push, dof, cm in CAMS]
    strings = [{"a": a, "b": b, "pull": p} for a, b, p in STRINGS]
    tdone = LABEL_T0 + (sum(len(s) for s in LABEL) - 1) / TYPE_CPS
    cfg = {"end": SHOT["plate"][1], "map": MAP, "tiles": tiles, "route": route, "labels": labels, "caK": 0.0022, "mapCoc": 9,  # 径向色差只给地图：几何上 ±31%W 处红蓝错 3.5px，成片 yuv420 编码后量到约 1.4px（原片 c3 实测 ±1.41；c1、c4 实景量到 0）
           "path": cam_path(), "pathStep": 1 / 240, "zoomCenter": [wmerc(*MAP["Pe"]), wmerc(*HOME)], "mapVig": 0.62,
           "pdl": {"t0": LABEL_T0, "cps": TYPE_CPS, "fade": round(tdone + LABEL_HOLD, 3), "fadeDur": LABEL_FADE},
           "board": {"items": items, "cams": cams, "strings": strings, "end": SHOT["plate"][1], "spotI": 40.0, "hemiI": 0.30, "exposure": 1.1,
                     "lift": [0.0103, 0.0070, 0.0044]}}
    lab_html = "\n".join(f'        <div id="{i}" class="{k}">{txt}</div>' for i, txt, _, _, _, k in MAP_LABELS)
    lines = []
    for li, s in enumerate(LABEL):
        spans = "".join(f'<span class="ch{" dg" if c.isdigit() else ""}">{c if c != " " else "&nbsp;"}</span>' for c in s)
        lines.append(f'        <div class="pl">{spans}</div>')
    pdl_h = 2 * 59 + 24
    pdl_top = round(0.867 * H - pdl_h / 2)  # 修补：中心放到 86.7%H（说明书版式表）；r3 是 86.0%H
    pdl_end = tdone + LABEL_HOLD + LABEL_FADE + 0.05
    rep = {"%%GSAP%%": GSAP, "%%THREE%%": THREE, "%%ROUND%%": ROUND, "%%W%%": str(W), "%%H%%": str(H), "%%DUR%%": str(SHOT["plate"][1]),
           "%%MAPEND%%": str(SHOT["map"][1]), "%%MAPLABELS%%": lab_html, "%%PDL_TOP%%": str(pdl_top), "%%PDL_T0%%": str(LABEL_T0),
           "%%PDL_DUR%%": str(round(pdl_end - LABEL_T0, 3)), "%%PDL_LINES%%": "\n".join(lines), "%%CFG%%": json.dumps(cfg, ensure_ascii=False),
           "%%CPS%%": str(int(TYPE_CPS)), "%%D2U%%": repr(D2U)}
    s = STAGE_TMPL
    for k, v in rep.items():
        s = s.replace(k, v)
    return s


# ---------------- name.html（人名镜头） ----------------
def name_html():
    CA_K = 0.0027  # 修补：和 make_assets.radial_ca 同一个数（几何 ±31%W 处红蓝错 4.3px；按原片分辨率 640p 量到约 ±3.4px，原片 c2 ±3.38）
    t0, t1 = SHOT["name"]
    dur = round(t1 - t0, 3)
    nt = round(NAME_T - t0, 3)
    return f"""<template>
  <!-- 人名镜头：Seedream 车库背影静帧（离线冷雾调色），慢推 1.2%/秒（原片 c2 实测 1.18%/秒）。
       人名大字：中心 24%H、120px 奶油色；从中心往外毛边显出（0.48 秒、隔帧更新，原片 c2 实测）+ 由糊到清 0.32 秒 + 字距收紧；
       镜头式径向色差：红、绿、蓝三份字相加，红的以画面中心放大 {CA_K}、蓝的缩小 {CA_K}（±31%W 处红蓝错 3.4px，原片 c2 实测；背景静帧离线同样处理）+ 柔光。由 tools/build.py 生成 -->
  <style>
    @font-face {{ font-family: "PFSemi"; src: url("assets/fonts/PingFangSC-Semibold-sub.ttf"); }}
    #root {{ position: absolute; inset: 0; overflow: hidden; background: #090B0F; }}
    #nm-bg {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; transform-origin: 50% 46%; }}
    #nm-wrap {{ position: absolute; left: 0; top: {round(0.24 * H - 95)}px; width: {W}px; height: 190px;
      -webkit-mask-image: url("assets/tex/grunge.png"); -webkit-mask-repeat: no-repeat; -webkit-mask-position: 50% 50%; -webkit-mask-size: 0% 300%;
      mask-image: url("assets/tex/grunge.png"); mask-repeat: no-repeat; mask-position: 50% 50%; mask-size: 0% 300%; }}
    #nt-in {{ position: absolute; left: 0; top: 0; width: {W}px; height: 190px; transform-origin: 50% 50%; }}
    .nt {{ position: absolute; left: 0; top: 0; width: {W}px; height: 190px; text-align: center; font-family: "PFSemi"; font-size: 140px; line-height: 190px;
      letter-spacing: -0.02em; white-space: nowrap; }}
    .nt {{ mix-blend-mode: plus-lighter; transform-origin: {W // 2}px {H // 2 - round(0.24 * H - 95)}px; }}
    #nt-r {{ color: rgb(223,0,0); text-shadow: 0 0 26px rgba(223,0,0,0.42), 0 0 8px rgba(223,0,0,0.30); transform: scale({1 + CA_K}); }}
    #nt-g {{ color: rgb(0,213,0); text-shadow: 0 0 26px rgba(0,213,0,0.42), 0 0 8px rgba(0,213,0,0.30); }}
    #nt-b {{ color: rgb(0,0,186); text-shadow: 0 0 26px rgba(0,0,186,0.42), 0 0 8px rgba(0,0,186,0.30); transform: scale({1 - CA_K}); }}
  </style>
  <div id="root" data-composition-id="name" data-width="{W}" data-height="{H}">
    <img id="nm-bg" class="clip" src="assets/img/garage.jpg" data-start="0" data-duration="{dur}" data-track-index="1" alt="" data-layout-allow-overflow />
    <div id="nm-title" class="clip" data-start="{nt}" data-duration="{round(dur - nt, 3)}" data-track-index="2">
      <div id="nm-wrap" data-layout-allow-overlap>
        <div id="nt-in">
          <div id="nt-g" class="nt">{NAME}</div>
          <div id="nt-r" class="nt" data-layout-ignore>{NAME}</div>
          <div id="nt-b" class="nt" data-layout-ignore>{NAME}</div>
        </div>
      </div>
    </div>
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#nm-bg", {{ scale: 1.0 }}, {{ scale: {round(1 + 0.012 * dur, 4)}, duration: {dur}, ease: "none" }}, 0);
      // 从中心往外横向显出：遮罩宽 0→66%（字宽约 58%W），0.6 秒、隔帧更新（steps 9）→ 字宽 10→90% 约 0.45 秒（原片 c2 实测 0.48）
      tl.fromTo("#nm-wrap", {{ webkitMaskSize: "0% 300%", maskSize: "0% 300%" }}, {{ webkitMaskSize: "66% 300%", maskSize: "66% 300%", duration: 0.6, ease: "steps(9)" }}, {nt});
      tl.set("#nm-wrap", {{ webkitMaskSize: "400% 400%", maskSize: "400% 400%" }}, {round(nt + 0.62, 3)});
      tl.fromTo("#nm-wrap", {{ filter: "blur(9px)" }}, {{ filter: "blur(0px)", duration: 0.45, ease: "none" }}, {nt});
      tl.fromTo("#nt-in", {{ scale: 1.05 }}, {{ scale: 1.0, duration: 0.5, ease: "power2.out" }}, {nt});  // 收紧（不动字距，check 会报字距动画抖）
      tl.set({{}}, {{}}, {dur});
      window.__timelines["name"] = tl;
    }})();
  </script>
</template>
"""


# ---------------- verdict.html（判决卡） ----------------
def verdict_html():
    t0, t1 = SHOT["verdict"]
    dur = round(t1 - t0, 3)
    v0 = 0.15
    spans = "".join(f'<span id="vc{i}" class="vch">{c if c != " " else "&nbsp;"}</span>' for i, c in enumerate(VERDICT))
    sets = "\n".join(f'      tl.set("#vc{i}", {{ opacity: 1 }}, {round(v0 + i / VERDICT_CPS, 3)});' for i in range(len(VERDICT)))
    src_t = round(v0 + len(VERDICT) / VERDICT_CPS + 0.15, 3)
    return f"""<template>
  <!-- 判决卡：纯黑底，判决句逐字出现（每秒 {VERDICT_CPS:.0f} 字，说明书第 8 节），下面一行来源。由 tools/build.py 生成 -->
  <style>
    @font-face {{ font-family: "SongB"; src: url("assets/fonts/SongtiSC-Bold-sub.ttf"); }}
    @font-face {{ font-family: "PFMed"; src: url("assets/fonts/PingFangSC-Medium-sub.ttf"); }}
    #root {{ position: absolute; inset: 0; background: #050607; }}
    #vc-line {{ position: absolute; left: 0; width: {W}px; top: {round(0.46 * H - 50)}px; height: 100px; text-align: center; font-family: "SongB"; font-size: 72px; line-height: 100px; color: #E8E4D8; white-space: nowrap; }}
    .vch {{ opacity: 0; }}
    #vc-src {{ position: absolute; left: 0; width: {W}px; top: {round(0.555 * H - 24)}px; height: 48px; text-align: center; font-family: "PFMed"; font-size: 37px; line-height: 48px; color: rgba(232,228,216,0.6); }}
  </style>
  <div id="root" data-composition-id="verdict" data-width="{W}" data-height="{H}">
    <div id="vc-line" class="clip" data-start="0" data-duration="{dur}" data-track-index="1">{spans}</div>
    <div id="vc-src" class="clip" data-start="{src_t}" data-duration="{round(dur - src_t, 3)}" data-track-index="2">{VERDICT_SRC}</div>
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
{sets}
      tl.fromTo("#vc-src", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3, immediateRender: false }}, {src_t});
      tl.set({{}}, {{}}, {dur});
      window.__timelines["verdict"] = tl;
    }})();
  </script>
</template>
"""


# ---------------- grade.html（颗粒 + 暗角） ----------------
def grade_html():
    n = 6
    steps = int(END * GRAIN_FPS)
    sets = []
    for k in range(1, steps):
        t = round(k / GRAIN_FPS - 0.002, 4)
        cur, prev = k % n, (k - 1) % n
        op = GRAIN_NAME if SHOT["name"][0] <= t < SHOT["name"][1] else GRAIN_OPACITY
        sets.append(f'tl.set("#gr{prev}", {{ opacity: 0 }}, {t}); tl.set("#gr{cur}", {{ opacity: {op} }}, {t});')
    imgs = "\n".join(f'    <img id="gr{i}" class="gr" src="assets/tex/grain{i}.png" alt="" />' for i in range(n))
    return f"""<template>
  <!-- 调色层：胶片颗粒（离线烤的 6 张噪声，每秒换 {GRAIN_FPS} 次，overlay {GRAIN_OPACITY:.0%}）+ 暗角（四角压暗约 41%，原片 c2 实测 43%）。
       冷雾调色做在素材和 Three.js 后期里。由 tools/build.py 生成 -->
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    .gr {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; mix-blend-mode: overlay; opacity: 0; }}
    #gr0 {{ opacity: {GRAIN_OPACITY}; }}
    #vig {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
  </style>
  <div id="root" data-composition-id="grade" data-width="{W}" data-height="{H}">
    <div id="grain" class="clip" data-start="0" data-duration="{END}" data-track-index="1" data-layout-ignore>
{imgs}
    </div>
    <img id="vig" class="clip" src="assets/tex/vignette.png" data-start="0" data-duration="{END}" data-track-index="2" alt="" data-layout-ignore />
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      {chr(10).join("      " + s for s in sets).strip()}
      tl.set({{}}, {{}}, {END});
      window.__timelines["grade"] = tl;
    }})();
  </script>
</template>
"""


# ---------------- caps.html（字幕 + 标签 + 来源） ----------------
def caps_html():
    divs = "\n".join(
        f'    <div id="{cid}" class="clip cap" data-start="{st}" data-duration="{d}" data-track-index="1" data-layout-allow-caption-zone><span>{txt}</span></div>'
        for cid, txt, st, d in caps())
    m0, m1 = SHOT["map"]
    b0, b1 = SHOT["wide"][0], SHOT["plate"][1]
    demo0, demo1 = MAP["x23"][0], SHOT["name"][1]
    return f"""<template>
  <!-- 字幕：苹方 Semibold 54px，白字 + 2px 黑描边 + 柔和黑影 + 贴字的 35% 黑柔边底（地图这种花底、很暗的底上都看得清）；中心 90%H，单行 ≤16 字。
       右上标签 37px、60% 黑底；来源小字 37px。由 tools/build.py 生成 -->
  <style>
    @font-face {{ font-family: "PFSemi"; src: url("assets/fonts/PingFangSC-Semibold-sub.ttf"); }}
    @font-face {{ font-family: "PFMed"; src: url("assets/fonts/PingFangSC-Medium-sub.ttf"); }}
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    .cap {{ position: absolute; left: 0; width: {W}px; top: {round(0.90 * H - 38)}px; height: 76px; text-align: center; font-family: "PFSemi"; font-size: 54px; line-height: 76px; letter-spacing: 1px; }}
    .cap span {{ color: #FFFFFF; -webkit-text-stroke: 4px #000000; paint-order: stroke fill; padding: 0 18px; border-radius: 14px;
      background: rgba(0,0,0,0.35); box-shadow: 0 0 22px 14px rgba(0,0,0,0.35); text-shadow: 0 0 14px rgba(0,0,0,0.85), 0 3px 8px rgba(0,0,0,0.7); }}
    .tag {{ position: absolute; right: {round(0.015 * W)}px; top: {round(0.04 * H - 30)}px; height: 60px; padding: 0 22px; font-family: "PFMed"; font-size: 37px; line-height: 60px; color: rgba(255,255,255,0.92); background: rgba(0,0,0,0.6); border-radius: 4px; }}
    .cr {{ position: absolute; font-family: "PFMed"; font-size: 37px; line-height: 50px; color: rgba(240,236,226,0.72); text-shadow: 0 1px 2px rgba(0,0,0,0.8), 0 0 10px rgba(0,0,0,0.7); white-space: nowrap; }}
    #cr-map {{ right: {round(0.015 * W)}px; bottom: 30px; }}
    #cr-board {{ left: 60px; top: 40px; }}
  </style>
  <div id="root" data-composition-id="caps" data-width="{W}" data-height="{H}">
    <div id="tag-ai" class="clip tag" data-start="0" data-duration="3" data-track-index="2">{TAG_AI}</div>
    <div id="tag-demo" class="clip tag" data-start="{demo0}" data-duration="{round(demo1 - demo0, 3)}" data-track-index="2">{TAG_DEMO}</div>
    <div id="cr-map" class="clip cr" data-start="{m0}" data-duration="{m1 - m0}" data-track-index="3">{CREDIT_MAP}</div>
    <div id="cr-board" class="clip cr" data-start="{b0}" data-duration="{round(b1 - b0, 3)}" data-track-index="3">{CREDIT_BOARD[0]}<br />{CREDIT_BOARD[1]}</div>
{divs}
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
      tl.set({{}}, {{}}, {END});
      window.__timelines["caps"] = tl;
    }})();
  </script>
</template>
"""


if __name__ == "__main__":
    os.makedirs(f"{T}/compositions", exist_ok=True)
    layout_json()
    files = {"index.html": index_html(), "compositions/stage.html": stage_html(), "compositions/name.html": name_html(),
             "compositions/verdict.html": verdict_html(), "compositions/grade.html": grade_html(), "compositions/caps.html": caps_html()}
    for p, s in files.items():
        open(f"{T}/{p}", "w").write(s)
        print(p, len(s))
    for c in caps():
        print(c)
