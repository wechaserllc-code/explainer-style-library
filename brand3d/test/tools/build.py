"""生成试样工程：index.html + compositions/{stage,para,grade,caps}.html，改数只改这里。
用法: python3 -I build.py [round 标签，只写进注释]
时间、镜头、字幕都从 work/lines.json、assets/vo/vo.json 推出来；数字依据见 ../STYLE.md 和 compare/对照表.md。
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.dirname(HERE)
W, H = 2560, 1440
GSAP = "https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"
THREE = "https://cdn.jsdelivr.net/npm/three@0.184.0/+esm"
ROUND = sys.argv[1] if len(sys.argv) > 1 else "r1"

# ---------------- 声音和字幕 ----------------
LINES = json.load(open(f"{T}/work/lines.json"))
VO = json.load(open(f"{T}/assets/vo/vo.json"))
VO_START = {"v1": 0.35, "v2": 2.74, "v3": 5.20, "v4": 7.60, "v5": 12.98, "v6": 17.97}
END = 21.8
# 每句拆成 ≤16 字的字幕组（按念法字数分时长）
CAP_SPLIT = {
    "v1": ["这是美国仓储超市的热狗套餐"],
    "v2": ["1985年 它卖1.5美元"],
    "v3": ["四十多年后 还是1.5美元"],
    "v4": ["拆开看", "一根略超四分之一磅的全牛肉热狗", "一杯20盎司汽水"],
    "v5": ["按官方物价指数", "当年的1.5美元", "放到今天值4.68美元"],
    "v6": ["可你付的 还是1.5", "它图什么？"],
}
CAP_READ = {  # 每组对应的念法字数（算时长用）
    "v4": [3, 15, 8], "v5": [7, 6, 11], "v6": [9, 5],
}

# ---------------- 镜头表 ----------------
# kind: tt=转台展台（3D），exp=爆炸图（3D），chart=物件旁图表（3D+HTML），par=分层视差（2.5D）
# 机位: az 方位角(度, 0=正前), el 仰角(度), d0 距离, rate 每秒推近比例(画面每秒放大), tgt 看向点
SHOTS = [
    dict(id="S1", t0=0.00, t1=1.45, kind="tt", az0=-8, az1=-8, el0=-2, el1=-2, d0=11.0, rate=0.05, tgt=[0, 1.5, 0], fov=48),
    dict(id="S2", t0=1.45, t1=2.70, kind="tt", az0=24, az1=24, el0=9, el1=9, d0=6.4, rate=0.060, tgt=[-0.1, 1.0, 0], fov=30),
    dict(id="S3", t0=2.70, t1=3.95, kind="tt", az0=-18, az1=-18, el0=7, el1=7, d0=3.9, rate=0.0, tgt=[-0.85, 0.62, 0.35], fov=30),
    dict(id="S4", t0=3.95, t1=5.15, kind="tt", az0=10, az1=10, el0=58, el1=46, d0=7.6, rate=0.03, tgt=[0, 0.6, 0], fov=30),
    dict(id="S5", t0=5.15, t1=6.30, kind="par"),
    dict(id="S6", t0=6.30, t1=7.50, kind="par"),
    dict(id="S7", t0=7.50, t1=9.20, kind="exp", az0=-40, az1=-6, el0=5, el1=5, d0=14.0, rate=0.025, tgt=[0, 1.8, 0], fov=30),
    dict(id="S8", t0=9.20, t1=12.85, kind="exp", az0=-14, az1=28, el0=15, el1=15, d0=11.0, rate=0.0, tgt=[-0.55, 2.35, 0], fov=30),
    dict(id="S9", t0=12.85, t1=14.45, kind="tt", az0=-60, az1=-28, el0=7, el1=7, d0=6.8, rate=0.0, tgt=[0, 0.9, 0], fov=30),
    dict(id="S10", t0=14.45, t1=17.90, kind="chart", az0=-10, az1=-10, el0=13, el1=13, d0=11.5, rate=0.035, tgt=[2.6, 2.3, 0], fov=30),
    dict(id="S11", t0=17.90, t1=END, kind="tt", az0=-22, az1=-22, el0=10, el1=9, d0=8.6, rate=0.06, tgt=[-0.3, 0.9, 0], fov=30),
]
TT_DEG_PER_S = 7.0          # 转台转速：原片 c7 实测约 7°/s（说明书原写 15–20°/s，推测）
EXPLODE = dict(t0=7.72, part_dur=0.45, stagger=0.15)  # 每个部件 0.45 秒缓出，依次错开 0.15 秒，总 1.2 秒（原片 c5 螺丝 0.29–0.4 秒/个）
LABEL_T0 = 9.30
PARTS = ["straw", "lid", "bunTop", "sausage", "bunBottom", "cup"]
LABELS = [  # 部件, 文字, 屏幕哪一侧, 锚点(部件局部坐标)
    ("straw", "吸管", "R", [0.0, 0.9, 0.0]),
    ("lid", "杯盖", "R", [0.5, 0.02, 0.0]),
    ("cup", "汽水杯 · 20 盎司", "R", [0.47, 1.1, 0.0]),
    ("bunTop", "面包 · 上半", "L", [-0.55, 0.22, 0.0]),
    ("sausage", "全牛肉热狗 · 略超¼磅", "L", [-0.95, 0.0, 0.0]),
    ("bunBottom", "面包 · 下半", "L", [-0.55, -0.12, 0.0]),
]
CHART = dict(t0=14.45, dur=3.45, grow0=0.35, grow=1.8,
             title="1.5 美元的购买力",
             rows=[("1985 年", 1.50, "$1.50"), ("2026 年 11 月（按物价指数折算）", 4.68, "$4.68")],
             source="数据：美国劳工统计局 CPI-U，1985 年均值 107.6，2026 年 11 月 336.040")
TAG_AI = "AI 生成画面和配音"
TAG_DEMO = "示意画面"
GRAIN_OPACITY = 0.09
GRAIN_FPS = 12


def caps():
    out = []
    for L in LINES:
        vid = L["id"]
        st, dur = VO_START[vid], VO[vid]["dur"]
        groups = CAP_SPLIT[vid]
        w = CAP_READ.get(vid, [1] * len(groups))
        tot = sum(w)
        t = st
        for i, (g, wi) in enumerate(zip(groups, w)):
            d = dur * wi / tot
            out.append((f"cap-{vid}-{i}", g, round(t, 3), round(d + (0.15 if i == len(groups) - 1 else 0.0), 3)))
            t += d
    return out


def layout_json():
    txt = [c[1] for c in caps()] + [l[1] for l in LABELS] + [CHART["title"], CHART["source"], TAG_AI, TAG_DEMO]
    txt += [r[0] + r[2] for r in CHART["rows"]]
    json.dump({"all_text": txt, "shots": SHOTS, "vo_start": VO_START, "end": END, "caps": caps()},
              open(f"{T}/work/layout.json", "w"), ensure_ascii=False, indent=1)


# ---------------- index.html ----------------
def tint_div(dur, skip=None):
    # 调色层的暗部偏色（写实修补，2026-12-18）：整屏一层很暗的主角红，screen 混合——只抬暗部、带一点红，亮部（白圈、标签、图表）几乎不动。
    # 放在根合成里、视差层之上、颗粒暗角之下：grade.html 这种子合成内部是隔离混合，混不到底下的 3D 和视差画面。
    # skip：不加偏色的时段（视差段：它的暗部本来就是说明书的冷灰，加了红对说明书底色 ΔE 超 5）
    r, g, b = TINT
    wins = [(0, dur)] if skip is None else [(0, skip[0]), (skip[1], dur)]
    return "\n".join(f'      <div id="grade-tint{i}" class="clip" data-start="{t0}" data-duration="{round(t1 - t0, 3)}" data-track-index="5" data-layout-ignore\n'
                     f'        style="position:absolute; left:0; top:0; width:{W}px; height:{H}px; z-index:4; background:rgb({r},{g},{b}); mix-blend-mode:screen; pointer-events:none"></div>'
                     for i, (t0, t1) in enumerate(wins))


def index_html():
    par = [s for s in SHOTS if s["kind"] == "par"]
    p0, p1 = par[0]["t0"], par[-1]["t1"]
    audio = "\n".join(
        f'      <audio id="vo-{v}" class="clip" src="assets/vo/{v}.wav" data-start="{VO_START[v]}" data-duration="{VO[v]["dur"]}" data-track-index="10" data-volume="1"></audio>'
        for v in VO_START)
    if DRAFT:
        dur = round(sum(b - a for a, b in DRAFT), 3)
        return f"""<!doctype html>
<html lang="zh-CN" data-resolution="landscape-1440p">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="{GSAP}"></script>
    <style>
      /* 草稿（{ROUND}）：只渲 3D 舞台的这几段 {DRAFT} + 暗部偏色，看内存和画面；由 tools/build.py --draft 生成 */
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: #0A0B0D; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="{W}" data-height="{H}">
      <div id="stage" data-composition-id="stage" data-composition-src="compositions/stage_draft.html" data-start="0" data-duration="{dur}"
        data-track-index="1" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:1"></div>
{tint_div(dur)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""
    return f"""<!doctype html>
<html lang="zh-CN" data-resolution="landscape-1440p">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <script src="{GSAP}"></script>
    <style>
      /* 3D 品牌拆解风格试样（{ROUND}）：热狗套餐为什么几十年不涨价。数字和版式来自 ../STYLE.md，事实出处见 SOURCES.md；由 tools/build.py 生成 */
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {W}px; height: {H}px; overflow: hidden; background: #0A0B0D; }}
      #root {{ position: relative; width: 100%; height: 100%; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{END}" data-width="{W}" data-height="{H}">
      <div id="stage" data-composition-id="stage" data-composition-src="compositions/stage.html" data-start="0" data-duration="{END}"
        data-track-index="1" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:1"></div>
      <div id="para" data-composition-id="para" data-composition-src="compositions/para.html" data-start="{p0}" data-duration="{round(p1 - p0, 3)}"
        data-track-index="2" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:2"></div>
{tint_div(END, skip=(p0, p1))}
      <div id="grade" data-composition-id="grade" data-composition-src="compositions/grade.html" data-start="0" data-duration="{END}"
        data-track-index="3" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index:5"></div>
      <div id="caps" data-composition-id="caps" data-composition-src="compositions/caps.html" data-start="0" data-duration="{END}"
        data-track-index="4" data-track-kind="captions" data-width="{W}" data-height="{H}" style="z-index:8"></div>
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


# ---------------- stage.html（Three.js） ----------------
# 模块脚本单独放一个普通字符串（不是 f-string，JS 的花括号不用转义），__W__ 这类占位符最后统一替换。
# 写实修补（2026-12-18）改的地方：世界挂一个组（湿地面反射要整组翻过来）、顶灯换成带格栅的双管日光灯、
# 主角换成写实几何 + 物理材质（清漆、光泽、法线贴图）、环境贴图改成开场把展厅拍一次（灯管 HDR + 只进环境的竖灯条）、
# 地面和转台面加平面镜反射（竖向拉成条）。数字在 ENV、WET 两个字典里。
STAGE_JS = r"""
      import * as THREE from "__THREE__";
      const host = window.__stage;
      const C = host.cfg;
      const W = __W__, H = __H__;
      const D2R = Math.PI / 180;
      const canvas = document.getElementById("st-canvas");
      const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, powerPreference: "high-performance" });
      renderer.setPixelRatio(1);
      renderer.setSize(W, H, false);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.0;
      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x0a0a0c);
      scene.fog = new THREE.Fog(0x0a0a0c, 12, 40);
      const camera = new THREE.PerspectiveCamera(30, W / H, 0.05, 120);
      // 整个世界挂在一个组上：湿地面那一遍把它沿转台面上下翻过来再画（见“湿地面”）
      const world = new THREE.Group(); scene.add(world);

      // ---- 贴图 ----
      const loader = new THREE.TextureLoader();
      const TEX = ["floor.png", "wall.png", "floor_rough.png", "crust_n.png", "crust_c.png", "crumb_n.png", "sausage_n.png", "paper_n.png"];
      const [floorTex, wallTex, roughTex, crustN, crustC, crumbN, sausN, paperN] = await Promise.all(TEX.map((f) => loader.loadAsync("assets/tex/" + f)));
      for (const t of [floorTex, wallTex, roughTex, crustN, crustC, crumbN, sausN, paperN]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.colorSpace = THREE.NoColorSpace; }
      for (const t of [floorTex, wallTex, crustC]) t.colorSpace = THREE.SRGBColorSpace;
      floorTex.repeat.set(7, 7); roughTex.repeat.set(4, 4); wallTex.repeat.set(3, 1);
      crumbN.repeat.set(1.6, 1.6); paperN.repeat.set(3, 3);
      function radial(inner, outer, size = 256) {
        const c = document.createElement("canvas"); c.width = c.height = size;
        const g = c.getContext("2d");
        const gr = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
        gr.addColorStop(0, inner); gr.addColorStop(1, outer);
        g.fillStyle = gr; g.fillRect(0, 0, size, size);
        const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
      }
      const shadowTex = radial("rgba(0,0,0,0.75)", "rgba(0,0,0,0)");
      const glowTex = radial("rgba(255,255,255,0.55)", "rgba(255,255,255,0)");

      // ---- 灯：暖白顶光(主光) + 冷色轮廓光 + 暗环境，共 3 盏，不开实时阴影 ----
      const key = new THREE.SpotLight(0xfff1e4, 900, 0, 0.27, 0.5, 2); key.position.set(-2.0, 9.5, 5.5); key.target.position.set(0, 0.8, 0); world.add(key, key.target);
      const rim = new THREE.DirectionalLight(0xc8d6ff, 1.3); rim.position.set(5, 4, -7); world.add(rim, rim.target);
      const hemi = new THREE.HemisphereLight(0x34373e, 0x070708, 0.22); world.add(hemi);
      const KEY_I = key.intensity, HEMI_I = hemi.intensity;

      // ---- 展厅：水泥地（粗糙度和反射强弱都跟积水图走，见 addMirror）、墙、天花、道具 ----
      const floorMat = new THREE.MeshStandardMaterial({ map: floorTex, color: 0x8e8a86, roughness: C.wet.roughDry, metalness: 0.0, envMapIntensity: C.wet.floorEnv });
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(90, 90), floorMat);
      floor.rotation.x = -Math.PI / 2; world.add(floor);
      const wallMat = new THREE.MeshBasicMaterial({ map: wallTex });  // 墙面亮度烤在贴图里，不吃实时光
      const back = new THREE.Mesh(new THREE.PlaneGeometry(40, 10), wallMat); back.position.set(0, 5, -10); world.add(back);
      const front = new THREE.Mesh(new THREE.PlaneGeometry(40, 10), wallMat); front.position.set(0, 5, 20); front.rotation.y = Math.PI; world.add(front);
      for (const s of [-1, 1]) {
        const side = new THREE.Mesh(new THREE.PlaneGeometry(30, 10), wallMat); side.position.set(s * 13, 5, 5); side.rotation.y = -s * Math.PI / 2; world.add(side);
      }
      const ceil = new THREE.Mesh(new THREE.PlaneGeometry(70, 50), new THREE.MeshStandardMaterial({ color: 0x141415, roughness: 1 }));
      ceil.rotation.x = Math.PI / 2; ceil.position.y = 10; world.add(ceil);
      // 道具：墙上管线、左边靠墙的托盘、右边一摞箱子（原片 c1 展厅里有托盘和椅子），全灰
      const propMat = new THREE.MeshStandardMaterial({ color: 0x3b3a39, roughness: 0.85 });
      for (const y of [3.0, 3.35]) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 26, 10), propMat); p.rotation.z = Math.PI / 2; p.position.set(0, y, -9.85); world.add(p); }
      for (const x of [-6.5, 5.2]) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 10, 10), propMat); p.position.set(x, 5, -9.85); world.add(p); }
      const pallet = new THREE.Group();
      for (let i = 0; i < 6; i++) { const sl = new THREE.Mesh(new THREE.BoxGeometry(1.3, 0.16, 0.05), propMat); sl.position.set(0, 0.15 + i * 0.36, 0); pallet.add(sl); }
      for (const x of [-0.55, 0, 0.55]) { const r = new THREE.Mesh(new THREE.BoxGeometry(0.14, 2.1, 0.14), propMat); r.position.set(x, 1.05, -0.08); pallet.add(r); }
      pallet.position.set(-8.6, 0, -9.5); pallet.rotation.x = -0.18; world.add(pallet);
      for (const [x, y, z, sx, sy] of [[8.4, 0.55, -8.6, 1.5, 1.1], [8.5, 1.6, -8.7, 1.3, 1.0], [10.0, 0.5, -8.2, 1.2, 1.0]]) { const b = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, 1.1), propMat); b.position.set(x, y, z); world.add(b); }

      // ---- 顶灯：原片 c1 那种工业日光灯：浅灰金属灯槽、朝下的反光板（亮度烤死）、两根灯管、横向格栅、端盖、吊杆 ----
      const tubeMat = new THREE.MeshStandardMaterial({ color: 0x000000, emissive: 0xf4f7f6, emissiveIntensity: C.env.tubeMain, fog: false });
      const housingMat = new THREE.MeshStandardMaterial({ color: 0xb4b7b8, roughness: 0.45, metalness: 0.3 });
      const reflMat = new THREE.MeshBasicMaterial({ color: 0x8f9394, fog: false });
      const glowMat = new THREE.MeshBasicMaterial({ map: glowTex, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false });
      const fixtures = [];
      const box = (w, h, d, m, x, y, z, parent) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); parent.add(b); return b; };
      for (const [x, y, z, len, rot] of C.fixtures) {
        const g = new THREE.Group(), wd = 0.6;
        box(len + 0.2, 0.05, wd, housingMat, 0, 0.2, 0, g);
        for (const s of [-1, 1]) { box(len + 0.2, 0.2, 0.03, housingMat, 0, 0.1, s * wd / 2, g); box(0.03, 0.2, wd, housingMat, s * (len / 2 + 0.1), 0.1, 0, g); }
        const rp = new THREE.Mesh(new THREE.PlaneGeometry(len + 0.15, wd - 0.04), reflMat); rp.rotation.x = Math.PI / 2; rp.position.y = 0.17; g.add(rp);
        for (const s of [-1, 1]) { const tb = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, len, 12), tubeMat); tb.rotation.z = Math.PI / 2; tb.position.set(0, 0.08, s * 0.13); g.add(tb); }
        const glow = new THREE.Mesh(new THREE.PlaneGeometry(len * 1.2, 0.75), glowMat.clone()); glow.position.z = 0.05; g.add(glow);
        for (const sx of [-len / 2.6, len / 2.6]) { const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 10 - y, 6), housingMat); rod.position.set(sx, (10 - y) / 2 + 0.2, 0); g.add(rod); }
        g.position.set(x, y, z); g.rotation.y = rot; world.add(g); fixtures.push(glow);
      }

      // ---- 转台 + 地面白圈 + 接触阴影 ----
      const stand = new THREE.Group(); world.add(stand);
      const plateMat = new THREE.MeshStandardMaterial({ map: floorTex, color: 0x5a5856, roughness: 0.45, metalness: 0.1, envMapIntensity: C.wet.plateEnv });
      const plate = new THREE.Mesh(new THREE.CylinderGeometry(2.1, 2.14, 0.14, 128), plateMat);
      plate.position.y = 0.07; stand.add(plate);
      const ring = new THREE.Mesh(new THREE.RingGeometry(2.5, 2.58, 192), new THREE.MeshBasicMaterial({ color: 0xe6ebe8 }));
      ring.rotation.x = -Math.PI / 2; ring.position.y = 0.006; world.add(ring);
      const floorShadow = new THREE.Mesh(new THREE.PlaneGeometry(6.2, 6.2), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, opacity: 0.8 }));
      floorShadow.rotation.x = -Math.PI / 2; floorShadow.position.y = 0.003; world.add(floorShadow);
      const top = new THREE.Group(); top.position.y = 0.14; stand.add(top);

      // ---- 主角：热狗套餐（真实颜色 + 物理材质；其余全是灰） ----
      const sp = (v, e) => Math.sign(v) * Math.pow(Math.abs(v), e);
      const sstep = (a, b, x) => { const u = Math.min(1, Math.max(0, (x - a) / (b - a))); return u * u * (3 - 2 * u); };
      const wob = (x, y, z) => Math.sin(3.1 * x + 1.7 * z + 0.3) * 0.5 + Math.sin(5.3 * x - 2.9 * z + 1.3 * y + 1.1) * 0.3 + Math.sin(11.7 * x + 7.1 * z - 4.3 * y + 0.7) * 0.2;
      function smoothSeams(g) {  // 接缝和两极的重合顶点把法线取平均，不然车床体、胶囊体上会有一条暗线
        g.computeVertexNormals();
        const p = g.attributes.position, n = g.attributes.normal, m = new Map();
        for (let i = 0; i < p.count; i++) { const k = p.getX(i).toFixed(4) + "," + p.getY(i).toFixed(4) + "," + p.getZ(i).toFixed(4); if (!m.has(k)) m.set(k, []); m.get(k).push(i); }
        for (const ids of m.values()) if (ids.length > 1) {
          let x = 0, y = 0, z = 0; for (const i of ids) { x += n.getX(i); y += n.getY(i); z += n.getZ(i); }
          const l = Math.hypot(x, y, z) || 1; for (const i of ids) n.setXYZ(i, x / l, y / l, z / l);
        }
      }
      // 面包：上下两半，各是一块“超椭球”曲面（两头圆钝、侧面直），外皮顶上烤得深、侧面发白（烤盘里挨着的那面）、
      // 切口是白色面心；外皮带低频起伏 + 法线贴图细节 + 斑驳颜色贴图，轻清漆和光泽让灯条在顶上拉出一道柔和亮条
      const crustMat = new THREE.MeshPhysicalMaterial({ vertexColors: true, map: crustC, roughness: 0.6, normalMap: crustN, normalScale: new THREE.Vector2(0.3, 0.3),
        clearcoat: 0.3, clearcoatRoughness: 0.3, sheen: 0.5, sheenRoughness: 0.5, sheenColor: new THREE.Color(0xffd8a0) });
      const crumbMat = new THREE.MeshStandardMaterial({ color: 0xb59c74, roughness: 0.95, normalMap: crumbN, normalScale: new THREE.Vector2(0.9, 0.9) });
      function bunHalf(isTop) {
        const NU = 128, NV = 40, A = 0.98, HH = isTop ? 0.30 : 0.24, WD = 0.375, sg = isTop ? 1 : -1;
        const pos = [], uv = [], col = [], idx = [], rim0 = [], rim1 = [];
        const dark = new THREE.Color(isTop ? 0x8e4314 : 0xa0561f), gold = new THREE.Color(0xbb7430), pale = new THREE.Color(0xdcc08e);
        for (let i = 0; i <= NU; i++) {
          const a = Math.PI * i / NU, X = -Math.cos(a), S = Math.sin(a);
          for (let j = 0; j <= NV; j++) {
            const b = Math.PI * j / NV, Y = S * Math.sin(b), Z = S * Math.cos(b);
            const x = A * sp(X, 0.5), y = HH * sp(Y, 0.85), z = WD * sp(Z, 0.7);
            const k = 1 + 0.014 * wob(x * 2.4, y * 2.4, z * 2.4) * Math.min(1, Y * 4);  // 外皮起伏，切口那一圈不动
            pos.push(x * (1 + 0.004 * wob(z * 5, x, y)), sg * y * k, z * k);
            uv.push(i / NU, j / NV);
            const c = pale.clone().lerp(gold, sstep(0.18, 0.5, Y)).lerp(dark, sstep(0.55, 0.98, Y) * (0.75 + 0.25 * Math.abs(X)));
            col.push(c.r, c.g, c.b);
            if (j === 0) rim0.push([x, z]);
            if (j === NV) rim1.push([x, z]);
          }
        }
        for (let i = 0; i < NU; i++) for (let j = 0; j < NV; j++) {
          const p = i * (NV + 1) + j, q = p + NV + 1;
          if (isTop) idx.push(p, q, p + 1, q, q + 1, p + 1); else idx.push(p, p + 1, q, q, p + 1, q + 1);
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
        g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
        g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
        g.setIndex(idx); smoothSeams(g);
        // 切面：沿切口那一圈围成的平面，面心材质
        const shape = new THREE.Shape();
        rim0.forEach(([x, z], n) => (n ? shape.lineTo(x, z) : shape.moveTo(x, z)));
        for (let n = rim1.length - 2; n >= 1; n--) shape.lineTo(rim1[n][0], rim1[n][1]);
        const cg = new THREE.ShapeGeometry(shape, 1); cg.rotateX(isTop ? Math.PI / 2 : -Math.PI / 2);
        const half = new THREE.Group();
        half.add(new THREE.Mesh(g, crustMat), new THREE.Mesh(cg, crumbMat));
        return half;
      }
      // 香肠：胶囊体，中段略粗、两头扎口处收一圈、整根往前微弯；红褐色，清漆 1.0（粗糙度 0.08）拉出灯条亮条
      function sausageMesh() {
        const g = new THREE.CapsuleGeometry(0.17, 1.86, 16, 48, 48);
        g.rotateZ(Math.PI / 2);
        const p = g.attributes.position, col = [];
        const base = new THREE.Color(0x87301a), topc = new THREE.Color(0x9c4022), endc = new THREE.Color(0x5a1d0e);
        for (let i = 0; i < p.count; i++) {
          let x = p.getX(i), y = p.getY(i), z = p.getZ(i);
          const u = x / 1.1, ax = Math.abs(x);
          const r = 1 + 0.03 * Math.cos(u * Math.PI / 2) - 0.07 * Math.exp(-Math.pow((ax - 1.0) / 0.045, 2)) + 0.012 * Math.sin(17 * x + 3 * Math.atan2(y, z));
          y *= r; z *= r; z += 0.045 * (1 - u * u);
          p.setXYZ(i, x, y, z);
          const c = base.clone().lerp(topc, Math.max(0, y / 0.17) * 0.6).lerp(endc, sstep(0.85, 1.05, ax));
          col.push(c.r, c.g, c.b);
        }
        g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
        smoothSeams(g);
        return new THREE.Mesh(g, new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.4, normalMap: sausN, normalScale: new THREE.Vector2(0.12, 0.12), clearcoat: 1.0, clearcoatRoughness: 0.12 }));
      }
      const parts = {};
      const hotdog = new THREE.Group(); hotdog.position.set(-0.85, 0, 0.35); hotdog.rotation.y = 0.26; top.add(hotdog);
      parts.bunBottom = bunHalf(false); parts.bunBottom.position.y = 0.25;
      const crumbShadow = new THREE.Mesh(new THREE.PlaneGeometry(2.1, 0.55), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, opacity: 0.6 }));
      crumbShadow.rotation.x = -Math.PI / 2; crumbShadow.position.y = 0.002; parts.bunBottom.add(crumbShadow);  // 香肠压在面心上的接触阴影
      parts.bunTop = bunHalf(true); parts.bunTop.position.y = 0.37;
      const sausage = new THREE.Group();
      sausage.add(sausageMesh());
      // 芥末：沿香肠顶面走的 Z 字，截面压扁（酱是摊在上面的），有光泽
      const mpts = [];
      for (let i = 0; i <= 28; i++) {
        const x = -0.84 + (1.68 * i) / 28, u = x / 1.1, dz = 0.065 * Math.sin(i * 1.15);
        mpts.push(new THREE.Vector3(x, Math.sqrt(Math.max(0, 0.176 * 0.176 - dz * dz)) + 0.004, 0.045 * (1 - u * u) + dz));
      }
      const mg = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(mpts), 220, 0.036, 10);
      mg.translate(0, -0.175, 0); mg.scale(1, 0.6, 1); mg.translate(0, 0.175, 0);
      sausage.add(new THREE.Mesh(mg, new THREE.MeshPhysicalMaterial({ color: 0xd9a017, roughness: 0.32, clearcoat: 0.8, clearcoatRoughness: 0.12 })));
      sausage.position.y = 0.33; parts.sausage = sausage;
      for (const k of ["bunBottom", "sausage", "bunTop"]) hotdog.add(parts[k]);
      const hdShadow = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 1.3), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, opacity: 0.9 }));
      hdShadow.rotation.x = -Math.PI / 2; hdShadow.position.y = 0.004; hotdog.add(hdShadow);

      // 杯子：车床旋转体（杯底、外壁、卷边、内壁）；淋膜纸杯有半光泽（清漆 0.6），红带同样
      const drink = new THREE.Group(); drink.position.set(0.9, 0, -0.25); top.add(drink);
      const cupProf = [[0, 0.004], [0.28, 0.004], [0.302, 0.014], [0.312, 0.03]];
      for (let k = 1; k <= 30; k++) { const u = k / 30; cupProf.push([0.312 + 0.152 * u, 0.03 + 1.548 * u]); }
      for (let k = 0; k <= 12; k++) { const th = (-70 + (250 * k) / 12) * D2R; cupProf.push([0.47 + 0.019 * Math.cos(th), 1.594 + 0.019 * Math.sin(th)]); }
      cupProf.push([0.45, 1.585], [0.3, 0.07], [0, 0.07]);
      const cupG = new THREE.Group();
      const cupMat = new THREE.MeshPhysicalMaterial({ color: 0xedebe6, roughness: 0.5, normalMap: paperN, normalScale: new THREE.Vector2(0.08, 0.08), clearcoat: 0.6, clearcoatRoughness: 0.16, side: THREE.DoubleSide });
      const cupGeo = new THREE.LatheGeometry(cupProf.map(([x, y]) => new THREE.Vector2(x, y)), 128); smoothSeams(cupGeo);
      cupG.add(new THREE.Mesh(cupGeo, cupMat));
      const bandProf = [];
      for (let k = 0; k <= 8; k++) { const y = 0.24 + (0.58 * k) / 8; bandProf.push(new THREE.Vector2(0.312 + (0.152 * (y - 0.03)) / 1.548 + 0.004, y)); }
      const bandGeo = new THREE.LatheGeometry(bandProf, 128); smoothSeams(bandGeo);
      cupG.add(new THREE.Mesh(bandGeo, new THREE.MeshPhysicalMaterial({ color: 0xc41d2b, roughness: 0.45, clearcoat: 0.6, clearcoatRoughness: 0.16, side: THREE.DoubleSide })));
      const soda = new THREE.Mesh(new THREE.CircleGeometry(0.43, 64), new THREE.MeshPhysicalMaterial({ color: 0x1e0d07, roughness: 0.06 })); soda.rotation.x = -Math.PI / 2; soda.position.y = 1.42; cupG.add(soda);
      parts.cup = cupG;
      // 杯盖：带拱顶和一圈凸棱的车床体，包住杯口卷边；半透明白塑料，清漆 1.0
      const lidProf = [[0, 0.115], [0.12, 0.112], [0.22, 0.1], [0.27, 0.085], [0.3, 0.075], [0.34, 0.075], [0.37, 0.09], [0.41, 0.09], [0.44, 0.075], [0.47, 0.06],
        [0.5, 0.045], [0.515, 0.025], [0.522, -0.01], [0.518, -0.05], [0.505, -0.06], [0.493, -0.035], [0.488, 0.0], [0, 0.0]].map(([x, y]) => new THREE.Vector2(x, y));
      const lidGeo = new THREE.LatheGeometry(lidProf, 128); smoothSeams(lidGeo);
      const lid = new THREE.Mesh(lidGeo, new THREE.MeshPhysicalMaterial({ color: 0xf2f2ef, roughness: 0.25, clearcoat: 1.0, clearcoatRoughness: 0.05, transparent: true, opacity: 0.95, side: THREE.DoubleSide }));
      lid.position.y = 1.6; parts.lid = lid;
      const straw = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.036, 2.3, 24), new THREE.MeshPhysicalMaterial({ color: 0xf3f3f1, roughness: 0.3, clearcoat: 1.0, clearcoatRoughness: 0.04 }));
      straw.position.set(0.05, 1.62 + 0.55, 0); straw.rotation.z = -0.12; parts.straw = straw;
      for (const k of ["cup", "lid", "straw"]) drink.add(parts[k]);
      const cupShadow = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.5), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, opacity: 0.95 }));
      cupShadow.rotation.x = -Math.PI / 2; cupShadow.position.y = 0.004; drink.add(cupShadow);

      // ---- 湿地面和转台面的反射：每帧把整个世界沿转台面（y = MY）上下翻过来，从同一台摄影机在半分辨率里画一遍；
      //      地面着色器在自己的屏幕位置取这张图，竖向 15 点加权平均拉成竖条（湿地面映出灯条的样子），乘菲涅尔和积水遮罩后叠上去 ----
      const MY = 0.14;
      const mirrorRT = new THREE.WebGLRenderTarget(W / 2, H / 2, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
      const clipMirror = [new THREE.Plane(new THREE.Vector3(0, -1, 0), MY - 0.002)], noClip = [];
      const floorK = { value: C.wet.k }, plateK = { value: C.wet.plateK };
      function addMirror(mat, o) {
        mat.customProgramCacheKey = () => "mirror|" + o.wet + "|" + o.s0 + "|" + o.s1 + "|" + o.dry + "|" + (o.rough || "");  // 默认键是 onBeforeCompile 的源码，地面和转台面一样，会共用一个着色器
        mat.onBeforeCompile = (sh) => {
          sh.uniforms.tMirror = { value: mirrorRT.texture };
          sh.uniforms.uRes = { value: new THREE.Vector2(W, H) };
          sh.uniforms.uK = o.k;
          sh.uniforms.tWet = { value: roughTex };
          sh.fragmentShader = sh.fragmentShader
            .replace("#include <common>", "#include <common>\nuniform sampler2D tMirror; uniform sampler2D tWet; uniform vec2 uRes; uniform float uK;")
            .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\n" + (o.rough ? `roughnessFactor = ${o.rough};` : ""))
            .replace("#include <opaque_fragment>", `{
              float wet = ${o.wet};
              vec2 suv = gl_FragCoord.xy / uRes;
              float spread = mix(${o.s1.toFixed(4)}, ${o.s0.toFixed(4)}, wet);
              vec3 acc = vec3(0.0); float ws = 0.0;
              float lod = log2(max(1.0, spread * uRes.y * 0.5));  // 点距（镜像图像素）对应的 mipmap 层
              for (int i = -7; i <= 7; i++) { float fi = float(i); float w = exp(-fi * fi / 20.0); acc += textureLod(tMirror, suv + vec2(fi * spread * 0.1, fi * spread), lod).rgb * w; ws += w; }
              float NoV = saturate(dot(geometryNormal, geometryViewDir));
              float fres = 0.02 + 0.98 * pow(1.0 - NoV, 5.0);
              outgoingLight += acc / ws * fres * mix(${o.dry.toFixed(3)}, 1.0, wet) * uK;  // 干处也有一层糊的反光
            }
            #include <opaque_fragment>`);
        };
      }
      // 积水图（粗糙度图的绿通道：积水 0.12、干处 0.5）按地面贴图坐标再缩小 0.6 倍铺，积水斑块约 2 个单位大
      addMirror(floorMat, { wet: "1.0 - smoothstep(0.12, 0.5, texture2D(tWet, vMapUv * 0.6).g)", s0: C.wet.s0, s1: C.wet.s1, dry: C.wet.dry, k: floorK,
                            rough: `mix(${C.wet.roughWet.toFixed(3)}, ${C.wet.roughDry.toFixed(3)}, smoothstep(0.12, 0.5, texture2D(tWet, vMapUv * 0.6).g))` });
      addMirror(plateMat, { wet: C.wet.plateWet.toFixed(3), s0: C.wet.plateS0, s1: C.wet.plateS1, dry: C.wet.dry, k: plateK });

      // ---- 环境反射：开场把展厅拍一次（PMREM 512）。拍的时候主角藏起来、灯管调到 HDR 亮度、灯罩反光板加亮，
      //      再加几根只进环境贴图的竖灯条（画面里看不到）：香肠、杯子、杯盖上才拉得出原片车漆那样的亮条 ----
      const envOnly = new THREE.Group(); world.add(envOnly);
      const stripMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(C.env.strip, C.env.strip, C.env.strip), fog: false });
      for (const az of C.env.stripAz) {
        const m = new THREE.Mesh(new THREE.PlaneGeometry(C.env.stripW, C.env.stripH), stripMat);
        m.position.set(C.env.stripR * Math.sin(az * D2R), C.env.stripY, C.env.stripR * Math.cos(az * D2R)); m.lookAt(0, C.env.stripY, 0); envOnly.add(m);
      }
      envOnly.visible = false;
      const pmrem = new THREE.PMREMGenerator(renderer);
      {
        const tube0 = tubeMat.emissiveIntensity, refl0 = reflMat.color.clone();
        top.visible = false; envOnly.visible = true; floorK.value = 0; plateK.value = 0;
        tubeMat.emissiveIntensity = C.env.tube; reflMat.color.multiplyScalar(C.env.reflBoost);
        scene.environment = pmrem.fromScene(scene, 0, 0.1, 80, { size: 512, position: new THREE.Vector3(0, 1.1, 0) }).texture;
        top.visible = true; envOnly.visible = false; floorK.value = C.wet.k; plateK.value = C.wet.plateK;
        tubeMat.emissiveIntensity = tube0; reflMat.color.copy(refl0);
        pmrem.dispose();
      }
      scene.environmentIntensity = C.env.intensity;

      // 爆炸方向：每个部件沿自己的方向分开（缓出）
      const base = {};
      for (const k of C.parts) base[k] = parts[k].position.clone();
      const OFF = {
        straw: new THREE.Vector3(0.16, 1.4, 0), lid: new THREE.Vector3(0.05, 0.78, 0), bunTop: new THREE.Vector3(-0.1, 1.1, 0),
        sausage: new THREE.Vector3(-0.05, 0.58, 0), bunBottom: new THREE.Vector3(0, 0.0, 0), cup: new THREE.Vector3(0, 0, 0),
      };
      const easeOut = (u) => 1 - Math.pow(1 - u, 3);
      function explodeAt(t) {
        const E = C.explode;
        const inExp = C.shots.some((s) => s.kind === "exp" && t >= s.t0 && t < s.t1);
        C.parts.forEach((k, i) => {
          let e = 0;
          if (inExp) e = easeOut(Math.min(1, Math.max(0, (t - (E.t0 + i * E.stagger)) / E.part_dur)));
          parts[k].position.copy(base[k]).addScaledVector(OFF[k], e);
        });
        // 两组整体左右散开（和第一个部件同时起步）
        const g = inExp ? easeOut(Math.min(1, Math.max(0, (t - E.t0) / (E.part_dur + 0.3)))) : 0;
        hotdog.position.set(-0.85 - 0.75 * g, 0, 0.35 + 0.25 * g);
        drink.position.set(0.9 + 0.55 * g, 0, -0.25 - 0.2 * g);
      }

      // ---- 时间 → 画面 ----
      function shotAt(t) { for (const s of C.shots) if (t >= s.t0 && t < s.t1) return s; return C.shots[C.shots.length - 1]; }
      function ttAngle(t) {
        // 转台全程 7°/s，爆炸图镜头里停转（摄影机环绕）
        let paused = 0;
        for (const s of C.shots) if (s.kind === "exp") paused += Math.max(0, Math.min(t, s.t1) - s.t0);
        return (t - paused) * C.tt * D2R + 0.35;
      }
      function lightsOn(t) {
        // 片头灯一闪一闪亮起（原片 A 片 0:01 的开灯），0.36 秒后常亮
        if (t < 0.06) return 0; if (t < 0.12) return 1; if (t < 0.2) return 0.12; if (t < 0.28) return 0.9; if (t < 0.34) return 0.35; return 1;
      }
      const v3 = new THREE.Vector3();
      function placeCamera(s, t) {
        const u = (t - s.t0) / (s.t1 - s.t0);
        const az = (s.az0 + (s.az1 - s.az0) * u) * D2R + ttAngle(s.t0), el = (s.el0 + (s.el1 - s.el0) * u) * D2R;
        const d = s.d0 / (1 + s.rate * (t - s.t0));  // 匀速推近：画面每秒放大 rate
        const th = ttAngle(s.t0), c0 = Math.cos(th), s0 = Math.sin(th);
        const tx = s.tgt[0] * c0 + s.tgt[2] * s0, ty = s.tgt[1], tz = -s.tgt[0] * s0 + s.tgt[2] * c0;
        camera.position.set(tx + d * Math.cos(el) * Math.sin(az), ty + d * Math.sin(el), tz + d * Math.cos(el) * Math.cos(az));
        camera.fov = s.fov; camera.updateProjectionMatrix();
        camera.lookAt(tx, ty, tz);
        camera.updateMatrixWorld(true);
      }
      const ann = {};
      for (const [p] of C.labels) ann[p] = { ln: document.getElementById("ln-" + p), dt: document.getElementById("dt-" + p), lb: document.getElementById("lb-" + p) };
      function project(obj, local) {
        v3.set(local[0], local[1], local[2]); obj.localToWorld(v3); v3.project(camera);
        return [(v3.x * 0.5 + 0.5) * W, (-v3.y * 0.5 + 0.5) * H];
      }
      const LBL_X = { L: 0.27 * W, R: 0.765 * W };
      let labelY = null;
      function annotate(t) {
        const [a0, a1] = C.labShot;
        if (!ann[C.labels[0][0]].ln || t < a0 || t >= a1) return;
        if (!labelY) {
          // 标签竖直位置按镜头中段各部件的投影高度排，左右两列各自保持 ≥ 96 px 间距
          const mid = (a0 + a1) / 2; const s = shotAt(mid); placeCamera(s, mid); explodeAt(mid); top.rotation.y = ttAngle(mid); scene.updateMatrixWorld(true);
          labelY = {};
          for (const side of ["L", "R"]) {
            const rows = C.labels.filter((l) => l[2] === side).map(([p, , , a]) => [p, project(parts[p], a)[1]]).sort((x, y) => x[1] - y[1]);
            for (const r of rows) r[1] = Math.min(Math.max(r[1], 170), 1150);
            for (let i = 1; i < rows.length; i++) rows[i][1] = Math.max(rows[i][1], rows[i - 1][1] + 100);
            const over = rows[rows.length - 1][1] - 1150;
            if (over > 0) for (const r of rows) r[1] -= over;
            for (const [p, y] of rows) labelY[p] = y;
          }
          placeCamera(shotAt(t), t); explodeAt(t); top.rotation.y = ttAngle(t); scene.updateMatrixWorld(true);
        }
        C.labels.forEach(([p, txt, side, a], i) => {
          const [ax, ay] = project(parts[p], a);
          const ly = labelY[p];
          const lx = LBL_X[side];
          const st = C.labelT0 + i * 0.12;
          const pl = Math.min(1, Math.max(0, (t - st) / 0.2));           // 引线 0.2 秒画出
          const nch = Math.floor(Math.max(0, (t - st - 0.15)) * 24);     // 标签逐字打出，每秒 24 字（原片 c5 英文约 32 字母/秒）
          const e = ann[p];
          const ex = side === "L" ? lx + 14 : lx - 14;
          e.ln.setAttribute("x1", ax.toFixed(1)); e.ln.setAttribute("y1", ay.toFixed(1));
          e.ln.setAttribute("x2", (ax + (ex - ax) * pl).toFixed(1)); e.ln.setAttribute("y2", (ay + (ly - ay) * pl).toFixed(1));
          e.dt.setAttribute("cx", ax.toFixed(1)); e.dt.setAttribute("cy", ay.toFixed(1));
          e.ln.style.opacity = pl > 0 ? 1 : 0; e.dt.style.opacity = pl > 0 ? 1 : 0;
          const full = e.lb.dataset.full;
          e.lb.textContent = full.slice(0, Math.min(full.length, nch));
          const bx = side === "L" ? lx - 760 - 10 : lx + 10;
          e.lb.style.transform = `translate(${bx.toFixed(1)}px, ${(ly - 32).toFixed(1)}px)`;
        });
      }
      const gp = new THREE.Vector3();
      host.render = (t) => {
        const s = shotAt(t);
        if (s.kind === "par") { return; }  // 分层视差镜头由 para 盖住，这里不画，省渲染时间
        const L = lightsOn(t);
        tubeMat.emissiveIntensity = C.env.tubeMain * L; key.intensity = KEY_I * (0.25 + 0.75 * L); hemi.intensity = HEMI_I * L;
        scene.environmentIntensity = C.env.intensity * (0.15 + 0.85 * L);  // 环境贴图是开着灯拍的，开灯闪烁时跟着变
        top.rotation.y = ttAngle(t);
        explodeAt(t);
        placeCamera(s, t);
        scene.updateMatrixWorld(true);
        annotate(t);
        camera.updateMatrixWorld();
        for (const g of fixtures) {
          gp.setFromMatrixPosition(g.matrixWorld).project(camera);
          const inF = Math.min(1, Math.max(0, (1.08 - Math.max(Math.abs(gp.x), Math.abs(gp.y))) / 0.16));
          g.material.opacity = gp.z < 1 ? L * inF : 0;
        }
        // 镜像那一遍：世界沿 y = MY 翻过来（缩放 -1，Three.js 自动翻正反面），只留翻过去以后在镜面以下的部分；
        // 地面和转台面本身不画（它们要读这张图，同时写会成反馈环）
        floor.visible = plate.visible = false;
        world.scale.y = -1; world.position.y = 2 * MY; world.updateMatrixWorld(true);
        renderer.clippingPlanes = clipMirror; tubeMat.emissiveIntensity = C.wet.tubeMirror * L;
        renderer.setRenderTarget(mirrorRT); renderer.render(scene, camera);
        renderer.setRenderTarget(null); renderer.clippingPlanes = noClip; tubeMat.emissiveIntensity = C.env.tubeMain * L;
        world.scale.y = 1; world.position.y = 0; world.updateMatrixWorld(true);
        floor.visible = plate.visible = true;
        renderer.render(scene, camera);
      };
      host.render(host.clock.t);
      host.ready();
"""

# 写实修补的数（2026-12-18）：环境贴图拍摄、湿地面反射、暗部偏色。依据见 ../STYLE.md §11 修补记录和 compare/对照表.md 第 10、13、14、22、23 项
FIXTURES = [[0, 5.9, -8.2, 7.5, 0], [0, 5.3, -6.6, 5.6, 0], [-6.6, 5.3, -6.0, 3.0, 0.45], [6.6, 5.3, -6.0, 3.0, -0.45]]  # x, y, z, 长, 转角
ENV = dict(tubeMain=5.0, tube=14.0, reflBoost=3.0, strip=5.0, stripAz=[-35, 55, 145, 235], stripR=4.2, stripY=1.55, stripW=0.45, stripH=2.9, intensity=1.0)
WET = dict(k=1.3, s0=0.006, s1=0.012, dry=0.35, roughWet=0.62, roughDry=0.8, tubeMirror=16.0, floorEnv=0.0, plateK=0.7, plateWet=0.75, plateS0=0.0015, plateS1=0.004, plateEnv=0.3)
TINT = (5, 0, 1)  # 暗部偏色：根合成里一层 screen 混合的暗红（子合成内部是隔离混合，放进 grade.html 混不到底下的画面）
DRAFT = None      # 草稿：[(起秒, 止秒), ...] 几段拼在一起，只出 3D 舞台 + 暗部偏色，写 draft.html


def stage_js():
    return STAGE_JS.strip("\n").replace("__THREE__", THREE).replace("__W__", str(W)).replace("__H__", str(H))


def stage_html():
    exp = [s for s in SHOTS if s["kind"] == "exp"]
    lab_shot = exp[-1]
    ch = CHART
    labels_html = "\n".join(
        f'        <div id="lb-{p}" class="lbl lbl-{side}" data-full="{txt}"></div>' for p, txt, side, _ in LABELS)
    lines_svg = "\n".join(
        f'          <line id="ln-{p}" x1="0" y1="0" x2="0" y2="0" /><circle id="dt-{p}" cx="-20" cy="-20" r="6" />' for p, *_ in LABELS)
    vmax = max(r[1] for r in ch["rows"])
    rows_html = "\n".join(
        f'''        <div class="crow" style="top:{215 + i * 118}px">
          <div class="clab">{lab}</div>
          <div id="cbar{i}" class="cbar" style="width:{round(900 * v / vmax)}px"></div>
          <div id="cval{i}" class="cval" style="left:{round(900 * v / vmax) + 24}px">{val}</div>
        </div>''' for i, (lab, v, val) in enumerate(ch["rows"]))
    js_cfg = json.dumps(dict(shots=SHOTS, tt=TT_DEG_PER_S, explode=EXPLODE, parts=PARTS, labels=LABELS,
                             labelT0=LABEL_T0, labShot=[lab_shot["t0"], lab_shot["t1"]], end=END, env=ENV, wet=WET, fixtures=FIXTURES), ensure_ascii=False)
    segs = DRAFT if DRAFT else [(0.0, END)]
    dur = round(sum(b - a for a, b in segs), 3)
    ann_chart = "" if DRAFT else f"""      <div id="st-ann" class="clip" data-start="{lab_shot['t0']}" data-duration="{round(lab_shot['t1'] - lab_shot['t0'], 3)}" data-track-index="2" data-layout-allow-overflow>
        <svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">
{lines_svg}
        </svg>
{labels_html}
      </div>
      <div id="st-chart" class="clip" data-start="{ch['t0']}" data-duration="{ch['dur']}" data-track-index="3">
        <div id="ch-title">{ch['title']}</div>
{rows_html}
        <div id="ch-src">{ch['source']}</div>
      </div>
"""
    chart_js = "" if DRAFT else f"""        // 物件旁图表：条形依次从左长出，整组 {ch['grow']} 秒长满（原片 A 片实测 1.8 秒），数值在条尾淡入；不做退场，跟着硬切走
        var g0 = {ch['t0'] + ch['grow0']}, per = {ch['grow'] / len(ch['rows'])};
        tl.fromTo("#ch-title", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.25, ease: "power1.out" }}, {ch['t0'] + 0.05});
{"".join(f'''        tl.fromTo("#cbar{i}", {{ scaleX: 0 }}, {{ scaleX: 1, duration: per, ease: "power2.out" }}, g0 + {i} * per);
        tl.fromTo("#cval{i}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.2, ease: "power1.out" }}, g0 + {i + 1} * per - 0.1);
''' for i in range(len(ch['rows'])))}        tl.fromTo("#ch-src", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.2 }}, {ch['t0'] + 0.3});
"""
    return f"""<!doctype html>
<!-- 3D 舞台：转台展台、爆炸图、物件旁图表。全部镜头在一个 Three.js 场景里换机位；每帧 render(t) 只由时间决定。由 tools/build.py 生成。 -->
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <script src="{GSAP}"></script>
    <style>
      @font-face {{ font-family: "PFMed"; src: url("assets/fonts/PingFangSC-Medium-sub.ttf"); }}
      @font-face {{ font-family: "PFSemi"; src: url("assets/fonts/PingFangSC-Semibold-sub.ttf"); }}
      #st-root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; background: #0A0B0D; }}
      #st-canvas {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
      #st-ann {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
      #st-ann svg {{ position: absolute; left: 0; top: 0; }}
      #st-ann line {{ stroke: #F2F3F4; stroke-width: 2.5; }}
      #st-ann circle {{ fill: #F2F3F4; }}
      .lbl {{ position: absolute; left: 0; top: 0; font-family: "PFMed"; font-size: 52px; line-height: 64px; height: 64px; color: #F2F3F4; white-space: nowrap; }}
      .lbl-L {{ text-align: right; width: 760px; }}
      .lbl-R {{ text-align: left; width: 760px; }}
      #st-chart {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
      #ch-title {{ position: absolute; left: 1382px; top: 120px; font-family: "PFSemi"; font-size: 48px; line-height: 60px; color: #DDDFE2; }}
      .crow {{ position: absolute; left: 1382px; width: 1100px; height: 110px; }}
      .clab {{ position: absolute; left: 0; top: 0; font-family: "PFMed"; font-size: 40px; line-height: 48px; color: rgba(221,223,226,0.78); }}
      .cbar {{ position: absolute; left: 0; top: 58px; height: 40px; background: #DDDFE2; transform-origin: 0 50%; }}
      .cval {{ position: absolute; top: 50px; font-family: "PFSemi"; font-size: 48px; line-height: 56px; color: #F2F3F4; }}
      #ch-src {{ position: absolute; left: 1382px; top: 470px; font-family: "PFMed"; font-size: 37px; line-height: 46px; color: rgba(242,243,244,0.6); }}
    </style>
  </head>
  <body>
    <div id="st-root" data-composition-id="stage" data-start="0" data-duration="{dur}" data-width="{W}" data-height="{H}">
      <canvas id="st-canvas" class="clip" data-start="0" data-duration="{dur}" data-track-index="1" width="{W}" height="{H}"></canvas>
{ann_chart}    </div>
    <script>
      (function () {{
        var CFG = {js_cfg};
        var clock = {{ t: 0 }};
        var host = {{ cfg: CFG, clock: clock, render: null }};
        window.__stage = host;
        window.__hf = window.__hf || {{}};
        window.__hf.buildReady = window.__hf.buildReady || {{}};
        window.__hf.buildReady["stage"] = new Promise(function (resolve) {{ host.ready = resolve; }});
        var tl = gsap.timeline({{ paused: true }});
        // 时钟：正式工程一段 0→{END}；草稿把几段拼在一起（u 是草稿里的秒数，换算回原片的秒数）
        var SEG = {json.dumps(segs)}, drv = {{ u: 0 }};
        function seek(u) {{ var acc = 0; for (var i = 0; i < SEG.length; i++) {{ var L = SEG[i][1] - SEG[i][0]; if (u < acc + L || i === SEG.length - 1) return SEG[i][0] + Math.min(L, u - acc); acc += L; }} }}
        tl.fromTo(drv, {{ u: 0 }}, {{ u: {dur}, duration: {dur}, ease: "none", immediateRender: true, onUpdate: function () {{ clock.t = seek(drv.u); if (host.render) host.render(clock.t); }} }}, 0);
{chart_js}        window.__timelines = window.__timelines || {{}};
        window.__timelines["stage"] = tl;
      }})();
    </script>
    <script type="module">
{stage_js()}
    </script>
  </body>
</html>
"""


# ---------------- para.html（Seedream 静帧拆三层视差） ----------------
def para_html():
    par = [s for s in SHOTS if s["kind"] == "par"]
    p0 = par[0]["t0"]
    a0, a1 = par[0]["t1"] - p0, par[1]["t1"] - p0
    # 三层速度比 0.15 / 0.5 / 1.0：原片 c2 真 3D 镜头实测远 0.05–0.18、中 0.48–0.57（说明书原写 0.3/0.6/1.0）；近层每秒放大 4.5%（2 秒 9%）
    R = {"l0": 0.15, "l1": 0.5, "l2": 1.0}
    Z = 0.045
    shots = [  # (起, 止, 初始放大, 放大中心 x,y(画面比例), 每秒横移 px(近层))
        (0.0, a0, 1.04, 0.42, 0.55, -36),
        (a0, a1, 1.42, 0.20, 0.60, 30),
    ]
    tw = []
    for i, (s0, s1, sc, cx, cy, dx) in enumerate(shots):
        dur = round(s1 - s0, 4)
        for k, r in R.items():
            z0 = sc
            z1 = sc * (1 + Z * r * dur)
            x1 = dx * r * dur
            tw.append(f'      tl.fromTo("#{k}", {{ scale: {z0:.4f}, x: 0, y: 0, transformOrigin: "{cx * 100:.0f}% {cy * 100:.0f}%" }}, '
                      f'{{ scale: {z1:.4f}, x: {x1:.1f}, duration: {dur}, ease: "none", immediateRender: {"true" if i == 0 else "false"} }}, {s0});')
        tw.append(f'      tl.fromTo("#fog", {{ x: {-256 if i == 0 else -120}, scale: {sc:.3f}, transformOrigin: "{cx * 100:.0f}% {cy * 100:.0f}%" }}, '
                  f'{{ x: {-256 + 46 * dur if i == 0 else -120 + 46 * dur:.1f}, duration: {dur}, ease: "none", immediateRender: {"true" if i == 0 else "false"} }}, {s0});')
    tws = "\n".join(tw)
    return f"""<template>
  <!-- 分层视差：Seedream 出的仓储店小吃区静帧，按 Depth-Anything-V2-Small 深度图拆远、中、近三层，加雾；由 tools/build.py 生成 -->
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; background: #0A0B0D; }}
    .pl {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
    #fog {{ position: absolute; left: 0; top: 0; width: {W + 512}px; height: {H}px; }}
  </style>
  <div id="root" data-composition-id="para" data-width="{W}" data-height="{H}">
    <img id="l0" class="pl clip" src="assets/img/par_l0.jpg" data-start="0" data-duration="{a1}" data-track-index="1" alt="" />
    <img id="fog" class="clip" src="assets/img/fog.png" data-start="0" data-duration="{a1}" data-track-index="2" alt="" />
    <img id="l1" class="pl clip" src="assets/img/par_l1.png" data-start="0" data-duration="{a1}" data-track-index="3" alt="" />
    <img id="l2" class="pl clip" src="assets/img/par_l2.png" data-start="0" data-duration="{a1}" data-track-index="4" alt="" />
  </div>
  <script>
    (function () {{
      const tl = gsap.timeline({{ paused: true }});
{tws}
      window.__timelines["para"] = tl;
    }})();
  </script>
</template>
"""


# ---------------- grade.html（颗粒 + 暗角） ----------------
def grade_html():
    n = 6
    steps = int(END * GRAIN_FPS)
    sets = []
    for k in range(steps):
        t = round(k / GRAIN_FPS - 0.002, 4) if k else 0
        cur, prev = k % n, (k - 1) % n
        if k:
            sets.append(f'tl.set("#gr{prev}", {{ opacity: 0 }}, {t}); tl.set("#gr{cur}", {{ opacity: {GRAIN_OPACITY} }}, {t});')
    imgs = "\n".join(f'    <img id="gr{i}" class="gr" src="assets/tex/grain{i}.png" alt="" />' for i in range(n))
    return f"""<template>
  <!-- 调色层：胶片颗粒（离线烤的 6 张噪声，每秒换 {GRAIN_FPS} 次，overlay 混合）+ 暗角（四角压暗约 7%，原片平坦画面实测 4.5–6.8%）。
       去饱和做在素材里：3D 环境本身是灰的，Seedream 静帧离线把非主角像素饱和度 ×0.3，主角（热狗、杯子红带）单独一层保色。由 tools/build.py 生成 -->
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


# ---------------- caps.html（字幕 + 标签） ----------------
def caps_html():
    cs = caps()
    divs = "\n".join(
        f'    <div id="{cid}" class="clip cap" data-start="{st}" data-duration="{d}" data-track-index="1" data-layout-allow-caption-zone><span>{txt}</span></div>'
        for cid, txt, st, d in cs)
    par = [s for s in SHOTS if s["kind"] in ("par", "exp")]
    demo0, demo1 = par[0]["t0"], par[-1]["t1"]
    return f"""<template>
  <!-- 字幕：思源黑体的本机替身苹方 Semibold 54 px，白字 + 2 px 黑描边 + 柔和黑影（花哨、很暗的底上都看得清）；中心 90%H，单行 ≤16 字。
       右上标签 37 px（check 的手机可读下限），60% 黑底。由 tools/build.py 生成 -->
  <style>
    @font-face {{ font-family: "PFSemi"; src: url("assets/fonts/PingFangSC-Semibold-sub.ttf"); }}
    @font-face {{ font-family: "PFMed"; src: url("assets/fonts/PingFangSC-Medium-sub.ttf"); }}
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    .cap {{ position: absolute; left: 0; width: {W}px; top: {round(0.90 * H - 38)}px; height: 76px; text-align: center; font-family: "PFSemi"; font-size: 54px; line-height: 76px; letter-spacing: 1px; }}
    .cap span {{ color: #FFFFFF; -webkit-text-stroke: 4px #000000; paint-order: stroke fill; text-shadow: 0 0 14px rgba(0,0,0,0.85), 0 3px 8px rgba(0,0,0,0.7); }}
    .tag {{ position: absolute; right: {round(0.015 * W)}px; top: {round(0.04 * H - 30)}px; height: 60px; padding: 0 22px; font-family: "PFMed"; font-size: 37px; line-height: 60px; color: rgba(255,255,255,0.92); background: rgba(0,0,0,0.6); border-radius: 4px; }}
  </style>
  <div id="root" data-composition-id="caps" data-width="{W}" data-height="{H}">
    <div id="tag-ai" class="clip tag" data-start="0" data-duration="3" data-track-index="2">{TAG_AI}</div>
    <div id="tag-demo" class="clip tag" data-start="{demo0}" data-duration="{round(demo1 - demo0, 3)}" data-track-index="2">{TAG_DEMO}</div>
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
    if "--draft" in sys.argv:  # python3 -I build.py <标签> --draft 0.6:0.9,3.0:3.3 → draft.html + compositions/stage_draft.html（不动正式工程）
        DRAFT = [tuple(float(x) for x in seg.split(":")) for seg in sys.argv[sys.argv.index("--draft") + 1].split(",")]
        files = {"draft.html": index_html(), "compositions/stage_draft.html": stage_html()}
    else:
        layout_json()
        files = {"index.html": index_html(), "compositions/stage.html": stage_html(), "compositions/para.html": para_html(),
                 "compositions/grade.html": grade_html(), "compositions/caps.html": caps_html()}
    for p, s in files.items():
        open(f"{T}/{p}", "w").write(s)
        print(p, len(s))
